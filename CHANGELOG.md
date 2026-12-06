# Histórico de versões / Changelog

## Não lançado / Unreleased

- **Testes:** isolamento dos dados do usuário (`tests/_isolate.py`), necessário no Windows, onde `HOME` não vale; prova em `tests/iso26.py`; executor `tests/_run_all.py`.
- **Medições:** pasta `bench/` com dados sintéticos e linha de base reproduzível.
- **Muito mais rápido com muitos vídeos guardados:** procurar o que já está baixado usa um índice da pasta; contar a fila, calcular o espaço usado e “Baixar a fila toda” deixaram de ocupar um núcleo do processador (números em `bench/FASE-1.md`).
- **Próximo comando sem espera:** a limpeza da pasta depois de cada faixa roda em segundo plano.
- **Abertura:** os componentes ficam prontos antes da limpeza e da atualização diária do yt-dlp.
- **Corrigido:** só consultar a pasta mudava a data dos vídeos (e com isso a ordem da limpeza e de “Arquivados”). Agora a data muda quando o vídeo toca.
- **Corrigido:** um vídeo do computador convertido há mais de um dia podia ser apagado pela limpeza mesmo tocando ou na fila.
- **Corrigido:** a atualização do yt-dlp podia trocar o componente enquanto outra tarefa o usava.
- **Corrigido:** erro quando um vídeo era apagado no instante em que o programa o procurava.
- **O que você pede passa na frente do download adiantado:** o adiantado é interrompido (o `.part` fica guardado) e continua depois de onde parou. Continua um download por vez; ritmo, intervalo e limite por hora não mudaram.
- **Tocar sem prender a trava:** baixar, converter e gerar capa/legenda acontecem fora do `play_lock`; pedir outro item, parar, desconectar, trocar de TV ou fechar descarta a preparação que ficou para trás.
- **Abrir mais rápido:** o programa tenta a última TV pelo endereço guardado (`last_host`, só rede local) e confere o nome; a busca completa roda depois só para completar a lista.
- **Conversão de vídeo do computador:** o arquivo é lido uma vez (antes duas). Opção `hw_encode` (desligada) usa o codificador da placa de vídeo, detectado com teste real, com volta ao libx264 se falhar; `bench/rodar-hw.bat` mede tempo, tamanho e qualidade no seu PC.
- **Capa:** opção `cover_fps` (padrão 10, como antes) para gerar mais depressa; só vale mudar depois de testar numa TV real.

## 3.5.1 — 2026-12-01

- **Aceite expresso dos termos:** na primeira execução o programa só abre depois de marcar “Li e aceito” e clicar em “Aceitar e continuar”. Fechar a janela ou “Sair” é recusa. Quem já usava verá os termos de novo (versão 2).
- **“Pular anúncio” agora é opcional e vem desligado.** Para usar, ligue em Ajustes → Reprodução. A escolha não vai para o backup de ajustes.
- Cabeçalho de licença MIT (`SPDX-License-Identifier: MIT`) em todos os arquivos de código.
- Termos de uso (versão 4): lei aplicável, aceite e referência à Lei 9.610/1998. README, aviso legal e documentação atualizados.
- Novo teste `tests/legal25.py`.

## 3.5.0 — 2026-11-30

- **Tela principal reorganizada** em passos numerados: 1 conectar a TV, 2 escolher o que assistir, 3 controlar a reprodução; depois a fila.
- O que se usa raramente (celular, tutorial, atalhos, idioma, mensagens, avisos) foi para o **☰ Menu**.
- Documentos atualizados (README com imagem da tela e uso em 3 passos, instalação, funcionamento, termos, privacidade, segurança e avisos de terceiros) e aviso claro sobre o pulo automático de anúncio.

## 3.4.0 — 2026-11-30

- **Corrigido:** botões e ícones sumiam depois de alguns minutos aberto.
- **Pular anúncio sozinho** quando a TV toca pelo YouTube dela e o anúncio já permite pular.
- Botões **Conectar** e **Desconectar** sempre visíveis.
- Botão **Excluir vídeos baixados** na tela principal.
- Ao fechar, se algo foi baixado desde a abertura, o programa pergunta se deve excluir ou manter.

## 3.3.0 — 2026-11-30

### Novidades
- **Tocar pelo YouTube da própria TV** (Chromecast / Google TV): quando o download é recusado ou bloqueado, a TV abre o vídeo no aplicativo dela, sem o computador baixar nada. Em **Ajustes → Reprodução** dá para escolher: automático (padrão), sempre pela TV ou só o que for baixado. Transmissões ao vivo também passam a tocar assim.
- **Telas "Conectado" e "Desconectado" na TV**, animadas (podem ser desligadas em Ajustes → TV / Conexão).
- **Botão "Desconectar"**.
- **Playlists grandes:** até 2.000 itens (antes 100). Vídeos privados ou apagados são pulados. Se a playlist não puder ser lida, a TV a abre sozinha.
- Ao trocar de TV durante a reprodução, o vídeo continua na nova, do mesmo ponto.

### Proteção contra bloqueios
- Pausa que cresce a cada bloqueio repetido (15 min, 45 min, 2 h, 6 h) e **continua valendo depois de reabrir o programa**; "Tocar agora" não a apaga mais.
- Reconhece também erro 429 e 403 (antes só o pedido de "confirme que não é um robô"); aviso de idade não conta como bloqueio.
- Pausas entre os pedidos, no máximo 30 downloads adiantados por hora, e a fila para depois de 5 falhas seguidas ou sem rede, em vez de pedir todos os itens ao site.

## 3.2.0 — 2026-11-18

### Novidades
- **Aba Arquivados** (antes “Baixados”): lista o que já está no computador, com busca, ordenação (recentes, nome, tamanho), tocar sem internet, juntar à fila, **renomear**, excluir um ou vários, **excluir todos** (só o que o programa baixou) e abrir a pasta. A ordenação e o item marcado ficam guardados.
- **Nomes legíveis nos downloads:** `Título do vídeo [código].ext`. O código no fim mantém o reconhecimento do que já foi baixado; arquivos antigos (`código.ext`) continuam funcionando.
- **Atalhos de teclado em todo o programa** (F1 mostra a lista): espaço, setas, Shift+setas, Ctrl+setas, N/P/M/S, Ctrl+1–4, Ctrl+Tab, Ctrl+L/F6, Ctrl+F, Ctrl+O, Ctrl+S, Ctrl+N, F5, F11, Ctrl+Q; nas listas Enter, Delete, F2 e Ctrl+A. Os atalhos não disparam enquanto se digita num campo.
- **Delete na fila** tira o item (exceto o que está tocando).
- **Backup** de playlists e ajustes (exportar/importar).
- **Janelas de pergunta no visual do programa**, no lugar das caixas padrão do Windows.
- **Botão “Salvar fila”** na aba Reproduzir; **legendas**, **volume uniforme** e **H.265** opcionais; **barra de título própria**; Ajustes numa coluna só; avisos de espaço em 50/75/90/100 %; reconhecimento de vídeos já baixados sem baixar de novo.
- **Novo código de acesso** para o controle pelo celular, a qualquer momento.

### Segurança
- Porta exclusiva no Windows; tempo limite em conexões paradas; leitura do corpo das requisições sempre limitada.
- Textos das páginas do celular e do PC escapados contra caracteres que quebrariam a página.
- Configuração e backups validados ao abrir (valores inválidos são descartados, sem travar o programa).
- Pastas sensíveis recusadas como pasta de vídeos; a pasta só é aberta se for pasta.
- Imagens de capa limitadas em tamanho e pixels.
- Uma instância por vez.

### Estabilidade e desempenho
- Contagem “X de N no computador” em segundo plano e sem consultas repetidas (antes podia congelar a janela com filas grandes de arquivos do PC).
- Codec de cada arquivo lido uma vez só; lista da pasta relida só quando a pasta muda.
- O limite de espaço nunca apaga o que está na fila; arquivos de controle sem vídeo são removidos junto.
- Registro de erros limitado a ~1 MB.
- Fechamento imediato: a janela some na hora e a busca de TVs tem no máximo 2 s para parar.
- Removida a tela “Aurora” (gerava vídeos grandes e lentos); ficou a Capa.

### Documentação
- `docs/INSTALAR.md` (passo a passo de instalação, atualização, desinstalação e problemas comuns), `criar-atalho.bat` (atalhos na Área de Trabalho e no Menu Iniciar) e `iniciar.bat` mais esperto (confere a versão do Python e o Tkinter e reinstala as bibliotecas quando o programa é atualizado).
- `docs/COMO-FUNCIONA.md`, este histórico, aviso sobre **versões modificadas** (responsabilidade de quem modifica) e regras de **nome e ícone** para forks.

## 3.1.0 e anteriores

- Reprodução na TV (Chromecast) e no computador (janela própria do Edge/Chrome), fila, repetir, aleatório, timer, retomar sessão.
- Cache local com limite de espaço e limpeza segura; arquivos do PC com conversão quando necessário.
- Playlists; controle pelo celular por QR code; tutorial; português e inglês; tema claro e escuro; três tamanhos de interface.
- Avisos legais, termos, política de privacidade e avisos de terceiros.
- O projeto teve outro nome antes de se chamar Livingplay (por isso o programa ainda reconhece a pasta de vídeos da versão antiga).
