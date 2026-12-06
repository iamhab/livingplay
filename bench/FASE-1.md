# Fase 1: cache e fila

## Antes e depois (Linux, 2026-12-05)

Mesma máquina (contêiner Linux, 2 núcleos, Python 3.12), mesmos dados sintéticos, medições uma depois da outra.
Antes = código do 3.5.1; depois = fim da Fase 1. Medianas. Os números do Windows estão na seção seguinte.

| Métrica (pasta com 3000 vídeos) | Antes | Depois | Meta |
|---|---|---|---|
| 200 buscas de vídeos ausentes | 2829 ms | 1,1 ms (7,9 ms com o índice por montar) | < 50 ms |
| contar fila de 2000, 0% baixada | 27,4 s | 21 ms | < 500 ms |
| contar fila de 2000, 50% baixada | 13,8 s | 46 ms | < 500 ms |
| contar fila de 2000, 100% baixada | 1753 ms | 71 ms | < 500 ms |
| inventário da pasta (da 2a leitura em diante) | 216 ms | 32 ms | < 100 ms |
| inventário, 1a leitura no processo (arquivos já no cache do sistema) | não medido | 79 ms | medir à parte |
| limpeza sem nada a apagar | 225 ms | 39 ms | |
| limpeza apagando 10% | 475 ms | 137 ms | |
| lista de “Arquivados” (leitura) | 91 ms | 40 ms | |
| tocar: tempo com a trava de reprodução presa | 238 ms | 1 ms | |
| abertura: ferramentas prontas | 2,96 s | 1,03 s | |
| “Baixar a fila toda”: CPU (download simulado) | 94% de um núcleo | 0,6% (p95 4,3%) | < 5% |
| “Baixar a fila toda”: memória (antes do ajuste de memória) | 74 MB | 94 MB | |

Pioras: a memória no cenário “Baixar a fila toda” subiu cerca de 20 MB. O índice e os controles guardados
respondem por cerca de 6,5 MB com 3000 vídeos (tracemalloc); o resto não foi atribuído. Recontar uma fila já
toda em memória variou de 0,3–3,8 ms para 0,9–5,5 ms. Janela visível e importação do programa não mudaram
além do ruído (importação medida à parte: 47,7 ms antes, 48,1 ms depois, 25 rodadas).

## Windows (i7-9700, Windows 10, Python 3.15.2, 2026-12-05)

Testes: todos passam, menos os que já falhavam na linha de base (`files20` Ctrl+Shift+Tab; `pc10`, `remote12` e
`stress13` dependem de Linux). Os 541 arquivos reais do Livingplay não mudaram. Medianas; "antes" é
`LINHA-DE-BASE.md`.

| Métrica (3000 vídeos) | Antes | Depois | Meta |
|---|---|---|---|
| 200 buscas de ausentes | 2713 ms | 9,7 ms | < 50 ms |
| contar fila de 2000: 0 / 50 / 100% baixada | 21,1 s / 11,8 s / 2,1 s | 112 / 281 / 443 ms | < 500 ms |
| limpeza sem nada a apagar (um inventário) | 1703 ms | 66 ms | < 100 ms |
| lista de “Arquivados” (leitura) | 526 ms | 347 ms | |
| tocar: trava de reprodução presa | 1878 ms | 1,2 ms | |
| abertura: ferramentas prontas | 4,04 s | 0,84 s e 0,94 s (duas rodadas) | |
| “Baixar a fila toda”: CPU | 96% de um núcleo | 0,6% (p95 6,2%) | < 5% |
| “Baixar a fila toda”: memória | 77 MB | 145 MB antes do ajuste abaixo | |

Sem melhora:

- **Primeira leitura de arquivos recém-criados** continua lenta (p95: inventário 23,7 s, antes 25,9 s; contagem de
  2000 até 8,3 s, antes 7,6 s). A causa não foi investigada; antivírus é uma hipótese.
- **Limpeza apagando 10% de 3000** (usa arquivos recém-criados, 5 repetições): 14,9 s antes, 16,9 s depois. Agora
  roda em segundo plano.
- Importar o programa e abrir a janela variaram entre duas rodadas do mesmo código (importar: 209 e 289 ms;
  janela: 1,03 e 1,18 s). A primeira rodada, incompleta, repete a linha de base (206 ms e 1,03 s).

### Memória

Os 145 MB vinham de várias leituras do inventário ao mesmo tempo. Agora há uma leitura por vez, que solta o que
já usou. No Linux com o mesmo Python 3.15.2, três rodadas: ao fim de 60 s de lote, 80–81 MB no 3.5.1 e 86–88 MB
depois (o programa novo fez 5 vezes mais downloads simulados no mesmo tempo); antes do ajuste eram cerca de
101 MB. **Falta confirmar no Windows:** `bench\rodar-memoria.bat`.

## O que mudou

1. Consultar o cache não altera arquivos; vídeos soltos são registrados em lote.
2. Índice em memória por pasta, refeito quando a pasta muda, a cada 30 s ou quando o programa grava ou apaga.
3. Total em disco da fila guardado até a fila ou as pastas mudarem.
4. Inventário com uma listagem só (`os.scandir`) e controles relidos só quando mudam. Links e atalhos
   especiais do sistema de arquivos continuam passando pela conferência antiga (`islink` e `realpath`).
5. Limpeza fora de `play_lock`, pedidos juntados, protegidos conferidos na hora de apagar.
6. Abertura libera as ferramentas antes; atualização do yt-dlp nunca concorre com o uso.

## Provas

- `dif27`: compara com uma cópia congelada do 3.5.1 (`tests/_ref_cache.py`) em pastas aleatórias: consultas,
  inventário, registro, mudanças externas, limpeza e links apontando para fora.
- `lookup28`, `clean29`, `ytdlp30`, `stress31`: comportamento novo e concorrência.

## Medir no Windows

Feche o Livingplay e dê dois cliques em `bench\rodar-fase1.bat` (tudo) ou `bench\rodar-memoria.bat` (só a
memória do lote, poucos minutos).
