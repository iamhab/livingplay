# Fase 1: cache e fila

## Antes e depois (Linux, 2026-12-05)

Mesma máquina (contêiner Linux, 2 núcleos, Python 3.12), mesmos dados sintéticos, medições uma depois da outra.
Antes = código do 3.5.1; depois = fim da Fase 1. Medianas. **O Windows ainda não foi medido depois das mudanças.**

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
| “Baixar a fila toda”: memória | 74 MB | 94 MB | |

Pioras: a memória no cenário “Baixar a fila toda” subiu cerca de 20 MB. O índice e os controles guardados
respondem por cerca de 6,5 MB com 3000 vídeos (tracemalloc); o resto não foi atribuído. Recontar uma fila já
toda em memória variou de 0,3–3,8 ms para 0,9–5,5 ms. Janela visível e importação do programa não mudaram
além do ruído (importação medida à parte: 47,7 ms antes, 48,1 ms depois, 25 rodadas).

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

Feche o Livingplay e dê dois cliques em `bench\rodar-fase1.bat`.
