<!-- SPDX-License-Identifier: MIT -->
# Livingplay — Guia técnico completo

Versão do programa descrita: **3.5.1** (dezembro de 2026). Este guia descreve como o Livingplay foi construído e como funciona por dentro, e lista limitações, gargalos e oportunidades de melhoria. Foi atualizado em 06/12/2026 com o resultado real da rodada de otimização (Fases 0 a 4); o relatório completo está em `bench/RELATORIO-FINAL.md`. Para instalar e usar, veja `README.md` e `docs/INSTALAR.md`; o resumo de segurança está em `SECURITY.md`.

Marcas usadas no texto: **[medido]** = observado em teste; **[estimado]** = inferido do código, sem medição; **[simulado]** = medido com TV simulada, ainda não confirmado numa TV real.

---

## 1. Visão geral

O Livingplay é um programa de desktop, feito para Windows 10/11, que toca vídeos e áudios na **TV (aparelhos compatíveis com Chromecast)** ou numa **janela própria no computador**. A fonte principal são links (YouTube e outros sites aceitos pelo yt-dlp) e arquivos locais. O conteúdo baixado fica num **cache local com limite de espaço**, e o que já está no cache toca de novo sem internet.

Em uma frase: **Tkinter (interface) + yt-dlp (obter mídia) + servidor HTTP local (entregar o arquivo) + PyChromecast (mandar a TV tocar)**, com um segundo servidor local para o **controle pelo celular**.

Princípios do projeto, que qualquer otimização precisa respeitar:

- Nada sai do computador para o autor: sem conta, telemetria ou servidor próprio.
- Os servidores locais só atendem a rede local, com código aleatório por arquivo e código de acesso para o celular.
- O programa só apaga o que ele mesmo criou.
- Não disfarça pedidos nem troca IP para driblar bloqueios; quando o site bloqueia, pausa os downloads.
- A interface só é tocada pela thread principal.

---

## 2. Tecnologias

| Camada | Tecnologia | Para quê |
| --- | --- | --- |
| Linguagem | Python 3.11+ (testado até 3.15) | Todo o programa |
| Interface | Tkinter/ttk + widgets próprios desenhados em Canvas | Janela, abas, botões, barras |
| Desenho suavizado | Pillow | Botões, ícones, capa de áudio, telas da TV |
| Obter mídia | yt-dlp (+ Deno e yt-dlp-ejs para o JavaScript do YouTube) | Ler links e playlists, baixar |
| Conversão | ffmpeg (do pacote imageio-ffmpeg) | Juntar áudio e vídeo, converter, volume uniforme, legendas, montar vídeos de tela |
| TV | PyChromecast (zeroconf, protobuf) | Descobrir, conectar e controlar o Chromecast |
| YouTube da TV | casttube (via controlador YouTube do PyChromecast) | Pedir ao app do YouTube da TV que toque um vídeo/playlist |
| Modo Computador | Microsoft Edge / Google Chrome em modo aplicativo | Tocar no PC com `<video>` HTML5 |
| Celular | HTTP local + página HTML/JS própria; segno (QR code) | Controle remoto |
| Tags de áudio | mutagen | Título, artista e capa embutida |
| Instalação | `iniciar.bat` (cria `.venv` e instala `requirements.txt`), `criar-atalho.bat` | Instalação sem administrador |

Nenhuma biblioteca de terceiros está no repositório; o `pip` instala cada uma (veja `THIRD_PARTY_NOTICES.md`).

---

## 3. Estrutura do código

| Arquivo | Linhas (aprox.) | Papel |
| --- | --- | --- |
| `livingplay.py` | 4.970 | **Núcleo.** Configuração, cache, downloads, servidores locais, classe `App` (janela inteira), fila, conexão com a TV, threads de fundo |
| `i18n.py` | 700 | Todos os textos em português e inglês (`T(chave)`) |
| `ui_widgets.py` | 725 | Botões arredondados, ícones vetoriais, controle segmentado, etiqueta de status, rolagem; renderização suavizada com Pillow |
| `visuals.py` | 375 | Tela “Capa” para itens só de áudio (imagem + áudio → MP4) |
| `winframe.py` | 350 | Barra de título própria e abertura de janelas sem piscar |
| `pc_player.py` | 330 | Modo Computador: imita a interface do Chromecast sobre uma janela do navegador |
| `tutorial.py` | 245 | Tutorial ilustrado de 8 passos |
| `dialogs.py` | 205 | Janelas de pergunta no visual do programa |
| `mediatools.py` | 195 | Legendas (SRT/VTT, embutidas, do YouTube), volume uniforme, leitura de codec |
| `tv_screens.py` | 175 | Animações “Conectado” e “Desconectado” |
| `yt_guard.py` | 130 | Classificação de erros do site e pausa de downloads depois de bloqueios |
| `remote_page.py` | 115 | Página HTML do controle pelo celular |
| `tv_youtube.py` | 110 | Tocar pelo YouTube da TV, acompanhar o fim, pedir “pular anúncio” |
| `terms.py` | 110 | Boas-vindas com aceite dos termos e janela de Avisos |
| `app_info.py` | 7 | Nome, versão, identificador, versão dos termos |
| `tests/` | 31 roteiros | Testes com TV simulada |

### 3.1 Dentro de `livingplay.py`

**Funções de módulo (sem interface):**

- Configuração: `load_cfg`, `save_cfg` (gravação atômica), `sanitize_cfg` (descarta valores inválidos).
- Ferramentas: `ensure_tools` (ffmpeg e Deno), `update_ytdlp` (no máximo 1 vez a cada 24 h, via pip).
- yt-dlp: `common` (opções com pausas e poucas repetições), `fmt_for` (formato por qualidade), `load_tracks` (playlist até 2.000 itens, “mix” até 100), `_download`, `fetch_video` (cache primeiro, depois download, com uma tentativa de atualizar o yt-dlp).
- Cache: `_cached` (procura por código do vídeo, agora num índice por pasta), `cache_inventory` (só o que o programa criou, numa única passada por `scandir`), `downloaded_files` (aba Arquivados), `prune` (limite de espaço, apaga os mais antigos), `delete_files`, `rename_download`, `prepare_local` (converte arquivos do PC que a TV não aceita).
- Rede: `FileServer` (entrega arquivos com Range), `RemoteServer` (celular e janela do PC), `serve_in_thread`, `is_lan_ip`, `Guard` (bloqueio por tentativas), `scan_chromecasts` (varredura da porta 8009).
- `Watcher`: recebe do Chromecast o aviso de fim de mídia.

**Classe `App(tk.Tk)`** (cerca de 3.200 linhas), por grupos:

- Montagem da tela: `_build`, `_page_play`, `_page_lists`, `_page_files`, `_page_settings`, `fold` (seções recolhíveis), `fit_window`, `rebuild` (troca de tema/idioma/tamanho sem perder estado), `build_menu`.
- Conexão: `discover`, `connect`, `disconnect_tv`, `reconnect`, `watch_connection`, `release`.
- Telas da TV: `connected_screen`, `farewell`, `claim`/`current` (contagem por TV para uma tela atrasada não passar por cima de outra coisa).
- Fila e reprodução: `add_url`, `add_tracks`, `play_index` (laço central), `source_for` (arquivo ou YouTube da TV), `get_info`, `play_on_tv_youtube`, `advance`, `try_early`.
- Bloqueios: `note_block`, `read_failed`, `pause_dl` (`yt_guard.Pause`).
- Threads de fundo: `poll` (a cada 0,5 s), `downloader` (a cada 2 s).
- Sessão, playlists, backup, arquivos, espaço, celular (`remote_state`, `remote_cmd`), fechamento (`on_close`, `_finish_close`).

---

## 4. Arquitetura e modelo de threads

```
                ┌──────────────── Thread principal (Tk) ────────────────┐
                │  Janela, abas, botões. Lê a fila de tarefas a cada     │
                │  100 ms (App.drain) e só ela altera a interface.       │
                └───────────────▲───────────────────────────────────────┘
                                │ App.ui(fn)  (queue.Queue)
   ┌────────────────────────────┼──────────────────────────────────────────┐
   │ poll (0,5 s)               │  downloader (2 s)     App.bg(fn): tarefas  │
   │ estado da TV, linha do     │  baixa os próximos    curtas (conectar,    │
   │ tempo, fim de vídeo,       │  itens da fila        tocar, ler link)     │
   │ pular anúncio, sessão      │                                            │
   └────────────────────────────┴──────────────────────────────────────────┘
   Servidores HTTP (uma thread por conexão): FileServer (porta aleatória),
   RemoteServer (8765). PyChromecast tem a própria thread de socket.
```

Travas principais: `play_lock` (só uma troca de item por vez; desde a otimização ela protege só o comando enviado à TV, e não mais o download ou a conversão do item), `fetch_lock` (só um download por vez), `cfg_lock` e `_CFG_LOCK` (gravação da configuração), `tools_lock`, `vis_lock` (uma capa por vez).

Cada pedido de reprodução recebe um número de geração (`play_gen`). Se o usuário clicar de novo, parar, desconectar ou trocar de TV enquanto um item é preparado, o pedido antigo vê que ficou velho (`stale()`) e é descartado, em vez de tocar por cima do novo.

Regra de ouro: código fora da thread principal chama `self.ui(...)` para mexer na tela e `self.msg(...)` para mensagens.

---

## 5. Fluxo de dados

### 5.1 Do link até a TV

1. **Entrada:** link colado, playlist salva, arquivo do PC, celular (`remote_cmd`) ou sessão anterior. `valid_media_url` aceita só `http(s)` comum.
2. **Leitura:** `load_tracks` usa o yt-dlp em modo “plano” (sem baixar) e devolve itens `{id, title, url, dur}`. Se a playlist não puder ser lida e houver Chromecast, vira um item único `{list: ...}` para a TV abrir sozinha.
3. **Escolha da fonte** (`source_for`):
   - já no cache (`offline_info` → `_cached`) → arquivo local;
   - modo “Sempre pelo YouTube da TV” → TV;
   - senão baixa (`get_info` → `fetch_video`); se o site bloquear ou recusar e o modo for automático → TV.
4. **Download:** yt-dlp com nome `Título [código].ext`, juntando vídeo H.264 e áudio M4A em MP4. Grava `<código>.<modo>.json` (arquivo de controle). Opcional: `mediatools.normalize`.
5. **Entrega:** `FileServer.url_for` registra o arquivo com um código aleatório; a TV recebe `http://<IP do PC>:<porta>/f/<código>/<nome>` e busca com pedidos parciais (Range).
6. **Só áudio:** `visual_for` gera um MP4 com a capa e o áudio, uma vez, e manda esse.
7. **Comando:** `media_controller.play_media(...)`, com legenda se houver; `block_until_active`.
8. **Fim:** `Watcher` recebe `IDLE/FINISHED` → `advance`. Para quase não haver pausa, `poll` troca de item um pouco antes do fim (`try_early`, ajustado pela latência medida).
9. **Adiantados:** `downloader` baixa os próximos `lookahead` itens (3), no máximo 30 por hora. Se o usuário pedir um item enquanto um adiantado baixa, o adiantado é interrompido (exceção `Preempted`), guarda o arquivo parcial (`.part`) e continua de onde parou depois. Cada interrupção custa até 2 pedidos a mais ao site e conta contra o limite por hora; nunca o aumenta.

### 5.2 Pelo YouTube da TV

`tv_youtube.play` pede ao Chromecast o código de tela do app do YouTube, abre uma sessão no serviço *lounge* do YouTube (casttube) e manda `setPlaylist` com vídeo, playlist e ponto de início. O computador não baixa nada. O fim é detectado por `tv_youtube.Follow` olhando o estado da TV a cada 0,5 s (com pedido de atualização a cada 10 s), ignorando anúncios curtos e percebendo quando a pessoa troca o vídeo pelo controle da TV. Se “Pular anúncio” estiver ligado em Ajustes (vem desligado), `poll` envia `SKIP_AD` a cada 1,5 s.

### 5.3 Bloqueios

`yt_guard.classify` lê a mensagem de erro e devolve `block`, `age`, `drm`, `live`, `unavailable`, `refused`, `network` ou `other`. `block` (e duas recusas seguidas) abre uma pausa de 15 min → 45 min → 2 h → 6 h, gravada em `~/.livingplay.pause` para valer depois de reabrir. Sem rede, a fila para no primeiro erro; com 5 falhas seguidas, também.

### 5.4 Celular e modo Computador

`RemoteServer` serve a página (`remote_page.py`) e duas rotas: `/api/state` (o celular pergunta o estado a cada ~1,5 s) e `/api/cmd` (comandos). No modo Computador, a janela do navegador abre `/pc`, toca com `<video>` e conversa com o programa por `/pc/sync` a cada 400 ms (relatório de estado ↔ comandos). `PCDevice` imita a interface do Chromecast, então fila, controles e celular funcionam igual nos dois modos.

### 5.5 Arquivos gravados

| Onde | O quê |
| --- | --- |
| `~/.livingplay.json` | Ajustes, playlists, sessão, código de acesso, aceite dos termos |
| `~/.livingplay.log` (+ `.old`) | Registro, até ~1 MB |
| `~/.livingplay.lock` | Uma instância por vez |
| `~/.livingplay.pause` | Pausa de downloads |
| `~/.livingplay.ytdlp` | Última atualização do yt-dlp |
| `~/.livingplay_window/` | Perfil do navegador do modo Computador |
| `~/LivingplayCache/` | Mídia, arquivos de controle, `subs/`, `visuals/`, `screens/`, `local_*.mp4` |

---

## 6. Recursos e funcionalidades

- **Tela em passos:** 1 conectar a TV (com status, Conectar, Desconectar, Procurar TV e “Reproduzir em”), 2 escolher o que assistir, 3 controlar; fila com baixar tudo, salvar e excluir baixados; ☰ Menu para o que é raro.
- **Abas:** Reproduzir, Playlists, Arquivados, Ajustes.
- **Reprodução:** fila, anterior/próximo, ±10 s, aleatório, repetir, parar, volume, qualidade (360p a 2160p), timer, retomar sessão, troca TV ↔ computador no mesmo ponto, troca de TV continuando o vídeo.
- **Fontes:** YouTube e outros sites do yt-dlp; arquivos do PC (convertidos se preciso); playlists de até 2.000 itens.
- **YouTube da TV:** automático, sempre ou nunca; pular anúncio opcional.
- **Telas na TV:** Conectado / Desconectado animadas; Capa para áudio.
- **Legendas** (arquivo, embutida, YouTube), **volume uniforme**, **H.265** opcional.
- **Cache:** limite em GB, avisos em 50/75/90/100 %, limpeza, exclusão segura, pergunta ao fechar.
- **Celular** por QR code, com código de acesso renovável.
- **Teclado** em todo o programa; **backup** de ajustes; **PT/EN**, tema claro/escuro, 3 tamanhos; **tutorial**.

---

## 7. Testes

31 roteiros em `tests/`, cada um abre o programa com uma TV simulada e imprime `OK`/`FALHOU` e `RESULTADO n / n`. Os mais recentes: `yt22` (bloqueios e YouTube da TV), `tv23` (telas da TV), `ui24` (botões, fechar, pular anúncio), `legal25` (aceite dos termos). Os criados na otimização: `dif27` (cache sem alterar arquivos), `lookup28` (busca no cache), `clean29` (limpeza), `ytdlp30` (yt-dlp sem concorrência), `stress31` (fila grande), `prio32` (primeiro plano antes do adiantado), `play33` (cliques rápidos, parar, trocar de TV, fechar, 120 operações aleatórias), `reco34` (reconexão rápida) e `leitura35` (uma leitura por arquivo).

Resultado da suíte completa depois da otimização **[medido]**: 28 roteiros passando; `func2` e `stress13` ficam sem resumo, igual à versão 3.5.1; `security21` fecha 34/34.

Limites conhecidos dos testes **[medido]**:

- No Windows, o isolamento por `HOME` não funciona (o Python do Windows não usa essa variável): rodados direto, os testes podem usar a configuração real. Precisam de um redirecionamento de `os.path.expanduser`.
- `remote12`, `pc10` e partes de outros dependem de `/usr/bin/python3`, Playwright ou `curl`; `test_cache` precisa criar links simbólicos (privilégio no Windows); `stress13` lê `/proc`.
- `files20` falha sempre em “Ctrl+Shift+Tab” no Windows (o atalho `ISO_Left_Tab` só existe no Linux).
- Não há `pytest`: os roteiros são programas comuns, sem relatório agregado.
- **Nada do caminho com Chromecast real está coberto por teste automático.**

---

## 8. Limitações

1. **Dependência do YouTube e do yt-dlp.** Mudanças do site quebram downloads até o yt-dlp acompanhar; bloqueios por IP param os downloads por horas.
2. **YouTube da TV usa serviço não documentado** (casttube/lounge). Pode parar a qualquer momento; não vale no modo Computador; qualidade, legendas e volume uniforme do programa não se aplicam; anúncios aparecem.
3. **Pulo de anúncio e telas da TV sem confirmação em aparelho real.**
4. **Um download por vez** (`fetch_lock`) e pausa de 4–8 s entre pedidos (de propósito, para evitar bloqueio). A otimização manteve as duas regras: não há download em paralelo e a pausa não foi encurtada.
5. **Qualidade:** até 1080p prefere H.264 (compatível com mais TVs); acima disso, VP9, que nem todo Chromecast toca.
6. **Rede local sem criptografia** (HTTP) para a TV e o celular.
7. **Só Windows de verdade**; outros sistemas não foram testados recentemente.
8. **Sem instalador**: depende do Python do usuário e de `pip` na primeira execução.
9. **Teclas de mídia do teclado** não chegam ao programa.
10. **Tudo depende do programa aberto**: a fila, a troca de item e o pulo de anúncio param quando ele fecha.

---

## 9. Gargalos de desempenho

A tabela abaixo é a medição original da versão 3.5.1, antes das mudanças. **O que mudou depois está na seção 9.1.**

| # | Onde | O que acontece | Impacto |
| --- | --- | --- | --- |
| G1 | `livingplay.py` monolítico (4.970 linhas, classe `App` com ~3.500) | Difícil de testar e mexer sem efeito colateral; qualquer mudança arrisca regressões | Manutenção **[estimado]** |
| G2 | Início do programa | `ensure_tools` importa yt-dlp/pychromecast; `prepare` roda `prune`, `update_ytdlp` (pip, até minutos 1 vez/dia) e monta as telas da TV (~5 s de CPU cada, só na primeira vez) **[medido: 4,7 s por tela]** | Primeira abertura lenta |
| G3 | Montagem da interface | Cada botão e ícone é desenhado 4× maior no Pillow, reduzido e virado PNG em base64. Cache de até 800 imagens; `rebuild` (tema/idioma) refaz tudo | Trocar tema/idioma leva ~1 s; CPU ao passar o mouse **[estimado]** |
| G4 | `Slider` da linha do tempo | Redesenha a barra a cada atualização (a cada 1 s) gerando imagens novas pelo Pillow | CPU contínua durante a reprodução **[estimado]** |
| G5 | `poll` a cada 0,5 s | Lê estado da TV, volume, posição; agenda tarefas na interface | Baixo, mas constante |
| G6 | `drain` a cada 100 ms | Acorda a thread principal 10×/s mesmo parado | Baixo |
| G7 | Busca no cache | `_cached` lê a pasta (com cache de 30 s) e faz regex por arquivo; `update_dl` chama `offline_info` para cada item da fila (até 2.000) | Filas enormes com cache grande: segundos de CPU **[estimado]** |
| G8 | `cache_inventory` / `downloaded_files` | Abrem e leem todos os `.json` da pasta em cada chamada (limpeza, contagem de espaço, aba Arquivados) | Pastas com milhares de vídeos ficam lentas **[estimado]** |
| G9 | Download | Um por vez, pausa de 4–8 s, junção de vídeo+áudio pelo ffmpeg; volume uniforme recodifica o áudio do arquivo inteiro | Espera antes do primeiro vídeo; ~13 s para 47 MB no teste **[medido]** |
| G10 | Capa de áudio | ffmpeg codifica o MP4 inteiro da música (10 fps, imagem parada) antes de tocar | Atraso de segundos a minutos em faixas longas |
| G11 | Leitura de playlist grande | 2.000 itens em modo plano: ~10 s **[medido em 1.597 itens]**; a interface lista todos de uma vez | Espera e lista longa |
| G12 | Conexão | Descoberta por mDNS com espera de 6 s; sem resposta, varre 254 IPs na porta 8009 | Até ~10 s para achar a TV |
| G13 | Modo Computador | Página faz `fetch` a cada 400 ms; celular a cada ~1,5 s | Tráfego local constante, pequeno |
| G14 | Servidor de arquivos | `http.server` com uma thread por conexão e leitura em blocos de 256 KB | Suficiente para 1 TV; não escala para muitas **[estimado]** |
| G15 | Configuração | `save_cfg` grava o JSON inteiro (com até 2.000 itens de sessão e todas as playlists) a cada mudança e a cada 15 s tocando | Escrita repetida em disco **[estimado]** |

### 9.1 Situação depois da otimização

Máquina de referência: Windows 10 22H2, i7-9700, 32 GB, SSD SATA, 3.000 vídeos sintéticos no cache. Medianas.

| # | Situação | Resultado |
| --- | --- | --- |
| G1 | Não mudou | `livingplay.py` continua um arquivo só (agora ~4.970 linhas) |
| G2 | **Resolvido na parte que pesava** | Ferramentas prontas na abertura: 4,04 s → 0,84 a 0,94 s **[medido]**. Adiar imports (Pillow) ganharia menos de 90 ms: dispensado. As telas da TV levam ~2 s a frio, em segundo plano, e não atrasam a conexão |
| G3 | Medido, não mexer | Cache de imagens sem custo medido |
| G4 | Medido, não mexer | 1,7 ms por quadro novo e 0,44 ms por quadro repetido |
| G5, G6 | Medido, não mexer | Sem custo medido em repouso |
| G7, G8 | **Resolvido** | 200 buscas de vídeos ausentes: 2.713 ms → 9,7 ms. Contar a fila de 2.000: 21,1 s → 0,11 a 0,44 s. Limpeza sem nada a apagar: 1.703 ms → 66 ms. "Baixar a fila toda": CPU 96% → 0,6% de um núcleo; memória 77 → 81 MB **[medido]** |
| G9 | **Parcial** | Pedido em primeiro plano com um adiantado baixando: espera 4,4 s → 1,0 s **[simulado]**. A pausa de 4–8 s e o download único foram mantidos (regra do projeto) |
| G10 | Não mexido | Ideia testada no Linux (a 1 quadro por segundo, capa de 4 min leva 3,1 s contra 23,5 s) mas não validada numa TV real, então não foi publicada |
| G11 | Medido, não mexer | Preencher a fila de 2.000: 50 ms. Abrir Arquivados com 3.000: ~0,34 s. A leitura da playlist em si não foi alterada |
| G12 | **Resolvido (simulado)** | Reabrir com a TV conhecida ligada: conecta em menos de 1 ms em vez de esperar a busca (até 6 s). Guarda só o IP da rede local (`last_host`); se mudar, volta à busca de antes **[simulado]** |
| G13, G14 | Não mexido | Sem medição que justifique |
| G15 | Medido, não mexer | 21 ms a cada 15 s com sessão de 2.000 itens (0,14% de um núcleo) |

Também melhorou, sem estar na lista original: a conversão de vídeo local lê o arquivo uma vez em vez de duas, e a trava de reprodução (`play_lock`) ficava presa por 1.878 ms ao tocar e agora fica 1,2 ms **[medido]**.

---

## 10. Oportunidades de melhoria

### 10.1 Desempenho

**Situação:** feitos na otimização: 1 (índice do cache), 2 (ferramentas primeiro), 9 (reconexão rápida). Medidos e dispensados por não darem ganho perceptível: 3, 4, 5, 8, 10. Em aberto: 6 e 7 (7 precisa de teste na TV real).

1. **Índice do cache em memória** (código do vídeo → caminho), atualizado nas criações e exclusões, no lugar de ler pasta e `.json` a cada consulta (G7, G8). Opcional: SQLite.
2. **Iniciar sem bloquear:** importar yt-dlp e pychromecast só quando forem usados; mover `update_ytdlp` para depois que a janela abrir e só quando houver erro; gerar as telas da TV em segundo plano (G2).
3. **Linha do tempo leve:** desenhar a barra com primitivas do Canvas e só redesenhar a parte que muda, ou atualizar a cada 1 s apenas se a posição visível mudou (G4).
4. **Cache de imagens dos botões por estado** (normal/hover/pressionado) gerado uma vez por tema (G3).
5. **Eventos no lugar de consultas:** usar os avisos de status do PyChromecast em vez de `poll` a cada 0,5 s; trocar `drain` por `after_idle` disparado quando há tarefa (G5, G6).
6. **Começar a tocar antes de terminar o download:** servir o arquivo enquanto baixa (formato progressivo) ou pedir o formato único `b[ext=mp4]` para o primeiro item (G9).
7. **Capa de áudio sem recodificar a música:** MP4 com imagem de 1 quadro e áudio copiado, ou mandar o áudio puro com `metadata`+imagem para a TV (G10).
8. **Lista virtual** na fila e nos Arquivados (desenhar só o visível) e leitura de playlists em páginas (G11).
9. **Conexão mais rápida:** lembrar o IP da última TV e tentar direto antes da descoberta (G12).
10. **Configuração dividida:** playlists e sessão em arquivos próprios, gravados só quando mudam (G15).

### 10.2 Funcionalidades

1. **Fila nativa do Chromecast** (`QUEUE_LOAD`) para os próximos itens já baixados: a TV passa de um ao outro sem o programa, inclusive com o PC fechado por alguns minutos.
2. **Pular anúncio e telas confirmados em aparelho real**, com registro do que a TV responde.
3. **Teclas de mídia do Windows** (via `RegisterHotKey` ou SMTC).
4. **Busca de vídeos dentro do programa** (yt-dlp `ytsearch:`).
5. **Retomar por vídeo** (lembrar onde parou em cada item, não só na sessão).
6. **Instalador** (com cuidado com as licenças GPL/LGPL do ffmpeg, mutagen e zeroconf; veja `THIRD_PARTY_NOTICES.md`).
7. **Página do celular** com envio por compartilhamento (“Compartilhar → Livingplay”) via PWA.

### 10.3 Qualidade do código

1. **Dividir `livingplay.py`** em módulos: `config`, `cache`, `downloader`, `servers`, `cast`, `queue`, e telas (`ui/play.py`, `ui/settings.py` …). A classe `App` viraria só orquestração.
2. **Testes portáveis:** `pytest`, isolamento por `monkeypatch` de `expanduser`, sem `/usr/bin/python3`, `/proc` ou `curl`; integração contínua no GitHub Actions (Windows e Linux).
3. **Tipos** (`typing`) e verificação com `mypy`/`ruff`.
4. **Registro estruturado** com níveis e rotação, no lugar de `log(texto)`.
5. **Tratamento de erros** mais estreito: hoje há muitos `except Exception` que escondem falhas.

---

## 11. Checklist para um prompt de otimização

Uma rodada com este checklist já foi feita (resultado em `bench/RELATORIO-FINAL.md`). Serve de modelo para a próxima.

Itens que uma rodada de otimização deveria pedir explicitamente, sem quebrar o que existe:

- Manter: restrição à rede local, código de acesso, regras de exclusão, “não disfarçar nem trocar IP”, textos em PT e EN, gravação atômica, aceite dos termos.
- Medir antes e depois: tempo de abertura, tempo até o primeiro vídeo tocar, CPU parado e tocando, tempo de abrir a aba Arquivados com 1.000 arquivos, tempo de ler uma playlist de 2.000 itens.
- Priorizar G2, G7/G8, G9 e G4 (maior ganho percebido).
- Exigir que os 31 roteiros de teste continuem passando e que os novos rodem no Windows.
- Validar no Chromecast real: conectar, desconectar, YouTube da TV, fim de vídeo, anúncio.

---

## 12. Pendências depois da otimização

Nada disto foi feito ou verificado, e cada item tem dono:

| Pendência | Quem resolve |
| --- | --- |
| Testar na **Chromecast real** o que a Fase 2 mudou (primeiro plano, reconexão, cliques rápidos). Roteiro em `bench/FASE-2.md` | André, na TV |
| Medir o download e a união de áudio e vídeo com **links reais do YouTube** (item N) | Precisa de links autorizados por André |
| Medir a **memória em 2 horas seguidas** (só 60 s foram medidos) | Rodar `bench/rodar-memoria.bat` por mais tempo |
| **Fase 5**: pytest, ruff e CI no GitHub | Exige dependências de desenvolvimento novas e aprovação de André |
| Primeira leitura de arquivos recém-criados continua lenta no Windows (p95 ~24 s). Suspeita: antivírus **[não investigado]** | Investigar se incomodar |
| Codificador de placa de vídeo: Intel QSV não ganhou; NVENC da GTX 1050 falhou com "Invalid argument" (suspeita: driver antigo) | Descartado; só reabrir com driver novo |
