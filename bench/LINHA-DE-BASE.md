# Linha de base (Fase 0)

Medida em 2026-12-05 sobre o código 3.5.1 (`b8a8689`, programa sem nenhuma mudança).
Windows 10 build 19045, Python 3.15.2, i7-9700 (8 núcleos), SSD SATA. Dados sintéticos, TV simulada, sem rede.
Os 541 arquivos reais do Livingplay conferidos antes e depois não mudaram.

## Os 10 maiores custos

| # | Custo (medianas) | Medido | Origem provável no código |
|---|---|---|---|
| 1 | "Baixar a fila toda" (fila 2000, cache 3000, download simulado) | 96% de um núcleo, contínuo | A, D |
| 2 | Contar a fila de 2000 (`update_dl`): 0% / 50% baixada | 21,1 s / 10,6 s | A |
| 3 | `over_limit`, fila de 2000: 0% / 50% | 23,0 s / 10,5 s | A, D |
| 4 | Gerar a Capa: faixa de 60 min / 4 min | 212 s e 151 MB / 14,9 s e 10 MB | L |
| 5 | `prune` apagando 10% de 3000 (arquivos recém-criados) | 14,9 s | E, F |
| 6 | Ferramentas prontas: sem cache / com 3000 vídeos | 0,77 s / 4,04 s | J, E |
| 7 | 200 buscas de ausentes, 3000 vídeos | 2,71 s | A |
| 8 | Trava de reprodução presa depois de mandar tocar (cache 3000) | 1,88 s | F |
| 9 | `cache_inventory` e `prune` sem apagar, 3000 | 1,72 s e 1,70 s | E |
| 10 | Janela visível / trocar tema / abrir Arquivados (3000) | 1,03 s / 0,67 s / 0,56 s | inclui 220 ms de espera proposital na abertura |

## O que os perfis mostram (cProfile)

- `over_limit` (CONFIRMADO): o tempo está no laço de `_cached` sobre todos os nomes da pasta para cada item ausente.
  Com 1000 ausentes e 6000 nomes: 6 milhões de `re.fullmatch`, 12 milhões de `re.escape`, 6 milhões de `os.path.join`.
- `cache_inventory` com 3000 (CONFIRMADO, 1,99 s sob o profiler): `realpath` 33%; `stat`, `islink` e `isfile` 22%;
  abrir e ler os .json 15%; corpo da função 18% (a busca em lista é a causa PROVÁVEL).
- Primeira leitura de arquivos recém-criados (CONFIRMADO o efeito, causa não investigada): `cache_inventory` chegou a
  2,1 s (200), 10,4 s (1000) e 31,9 s (3000). Antivírus é uma HIPÓTESE. `prune` apagando 10% usa arquivos novos.

## Outros números

- Configuração grande (1,4 MB) regravada tocando: 287 MB/h. Pequena (12 KB): 2,9 MB/h. Extrapolado de 5 janelas de 60 s.
- CPU parado 0,0% e tocando 0,3% de um núcleo (TV simulada; não inclui PyChromecast real, modo Computador nem celular).
- Barra deslizante: 1,7 ms por quadro novo, 0,44 ms repetido. Preencher a fila com 2000: 50 ms.

## Não medido

Chromecast real (conectar, tocar, pausa entre faixas), download pela rede (tocar sem cache, espera atrás de um
download adiantado) e memória após 2 h. py-spy rodou só em escala reduzida; os perfis acima são do cProfile.
Os testes de navegador de `pc10` e `remote12`, o `test_cache` e o `stress13` não rodam no Windows como estão.

## Base de testes (Windows, Python 3.15.2)

| Roteiro | Estado | OK | Tempo (s) | Observação |
|---|---|---|---|---|
| iso26.py | PASSOU | 15/15 | 0.6 |  |
| cache16.py | PASSOU | 15/15 | 0.3 |  |
| dialogs19.py | PASSOU | 21/21 | 11.8 |  |
| files20.py | FALHOU | 62/63 | 21.5 | Ctrl+Shift+Tab no Windows |
| func1.py | PASSOU | 26/26 | 20.6 |  |
| func2.py | SEM RESUMO | 31/31 | 19.7 |  |
| legal25.py | PASSOU | 12/12 | 1.2 |  |
| media15.py | PASSOU | 18/18 | 5.1 |  |
| pc10.py | TEMPO | 1/1 | 420.1 | usa /usr/bin/python3, curl e Playwright |
| queue17.py | PASSOU | 7/7 | 3.9 |  |
| remote12.py | TEMPO | 25/25 | 420.2 | usa /usr/bin/python3 e Playwright |
| security21.py | PASSOU | 34/34 | 7.0 |  |
| smoke.py | PASSOU | 12/12 | 20.8 |  |
| space18.py | PASSOU | 13/13 | 10.9 |  |
| stress13.py | TEMPO | 0/0 | 420.1 | lê /proc (só Linux) |
| test_cache.py | ERRO | 0/0 | 0.4 | cria link simbólico (exige privilégio no Windows) |
| tut.py | PASSOU | 24/24 | 15.1 |  |
| tv23.py | PASSOU | 17/17 | 31.8 |  |
| ui24.py | PASSOU | 10/10 | 5.3 |  |
| ui9.py | PASSOU | 12/12 | 15.5 |  |
| vis14.py | PASSOU | 12/12 | 6.4 |  |
| yt22.py | PASSOU | 45/45 | 5.4 |  |

## Medições

| Métrica | Mediana | p95 | Unidade | n | Observação |
|---|---|---|---|---|---|
| importar livingplay | 159.741 | 174.094 | ms | 5 | -X importtime, cumulativo |
| importar yt_dlp | 711.254 | 725.337 | ms | 5 | -X importtime, cumulativo |
| importar pychromecast | 557.539 | 576.433 | ms | 5 | -X importtime, cumulativo |
| importar visuals | 63.756 | 65.198 | ms | 5 | -X importtime, cumulativo |
| importar mutagen | 20.654 | 21.609 | ms | 5 | -X importtime, cumulativo |
| save_cfg pequena (sessão 100) | 0.536 | 0.702 | ms | 20 |  |
| load_cfg pequena (sessão 100) | 0.199 | 1.175 | ms | 20 |  |
| tamanho da configuração pequena (sessão 100) | 12.173 | 12.173 | KB | 1 |  |
| gravação da sessão por hora tocando pequena (sessão 100) | 2.853 | 2.853 | MB/h | 1 | CALCULADO: tamanho x 240 (uma gravação a cada 15 s) |
| save_cfg grande (sessão 2000 + 50 listas de 200) | 20.948 | 21.189 | ms | 20 |  |
| load_cfg grande (sessão 2000 + 50 listas de 200) | 36.498 | 40.92 | ms | 20 |  |
| tamanho da configuração grande (sessão 2000 + 50 listas de 200) | 1454.642 | 1454.642 | KB | 1 |  |
| gravação da sessão por hora tocando grande (sessão 2000 + 50 listas de 200) | 340.932 | 340.932 | MB/h | 1 | CALCULADO: tamanho x 240 (uma gravação a cada 15 s) |
| cache_inventory [200] | 94.504 | 1668.125 | ms | 5 |  |
| downloaded_files [200] | 36.315 | 36.657 | ms | 20 |  |
| prune sem apagar [200] | 94.686 | 95.536 | ms | 20 |  |
| 200 buscas de ausentes [200] | 176.886 | 178.575 | ms | 20 |  |
| 200 buscas de presentes [200] | 60.5 | 61.659 | ms | 20 |  |
| prune apagando 10% [200] | 467.572 | 1826.119 | ms | 5 |  |
| cache_inventory [1000] | 488.204 | 8437.486 | ms | 5 |  |
| downloaded_files [1000] | 176.585 | 177.313 | ms | 20 |  |
| prune sem apagar [1000] | 493.423 | 498.628 | ms | 20 |  |
| 200 buscas de ausentes [1000] | 873.475 | 937.711 | ms | 10 |  |
| 200 buscas de presentes [1000] | 111.904 | 118.468 | ms | 20 |  |
| prune apagando 10% [1000] | 4200.641 | 9547.458 | ms | 5 |  |
| cache_inventory [3000] | 1723.508 | 25850.462 | ms | 5 |  |
| downloaded_files [3000] | 526.075 | 538.284 | ms | 10 |  |
| prune sem apagar [3000] | 1702.746 | 1763.919 | ms | 10 |  |
| 200 buscas de ausentes [3000] | 2712.907 | 2807.446 | ms | 5 |  |
| 200 buscas de presentes [3000] | 335.489 | 372.476 | ms | 20 |  |
| prune apagando 10% [3000] | 14911.724 | 25486.189 | ms | 5 |  |
| update_dl 1ª vez [fila 100, 0% baixada, cache 3000] | 1057.852 | 1108.315 | ms | 10 |  |
| update_dl repetido [fila 100, 0% baixada, cache 3000] | 1048.22 | 1053.92 | ms | 10 |  |
| over_limit [fila 100, 0% baixada, cache 3000] | 1039.455 | 1056.706 | ms | 10 |  |
| update_dl 1ª vez [fila 100, 50% baixada, cache 3000] | 572.541 | 772.755 | ms | 10 |  |
| update_dl repetido [fila 100, 50% baixada, cache 3000] | 521.624 | 525.545 | ms | 10 |  |
| over_limit [fila 100, 50% baixada, cache 3000] | 519.989 | 524.043 | ms | 10 |  |
| update_dl 1ª vez [fila 100, 100% baixada, cache 3000] | 99.912 | 119.539 | ms | 20 |  |
| update_dl repetido [fila 100, 100% baixada, cache 3000] | 1.903 | 2.032 | ms | 20 |  |
| over_limit [fila 100, 100% baixada, cache 3000] | 5.027 | 5.152 | ms | 20 |  |
| update_dl 1ª vez [fila 500, 0% baixada, cache 3000] | 5231.191 | 5245.245 | ms | 5 |  |
| update_dl repetido [fila 500, 0% baixada, cache 3000] | 5224.913 | 5247.492 | ms | 5 |  |
| over_limit [fila 500, 0% baixada, cache 3000] | 5217.655 | 5225.679 | ms | 5 |  |
| update_dl 1ª vez [fila 500, 50% baixada, cache 3000] | 3017.848 | 3984.275 | ms | 5 |  |
| update_dl repetido [fila 500, 50% baixada, cache 3000] | 2625.808 | 2715.034 | ms | 5 |  |
| over_limit [fila 500, 50% baixada, cache 3000] | 2659.184 | 2660.585 | ms | 5 |  |
| update_dl 1ª vez [fila 500, 100% baixada, cache 3000] | 504.116 | 1893.806 | ms | 5 |  |
| update_dl repetido [fila 500, 100% baixada, cache 3000] | 8.434 | 9.172 | ms | 20 |  |
| over_limit [fila 500, 100% baixada, cache 3000] | 25.308 | 25.697 | ms | 20 |  |
| update_dl 1ª vez [fila 2000, 0% baixada, cache 3000] | 21121.039 | 21244.473 | ms | 5 |  |
| update_dl repetido [fila 2000, 0% baixada, cache 3000] | 21145.123 | 25333.964 | ms | 5 |  |
| over_limit [fila 2000, 0% baixada, cache 3000] | 22969.205 | 23972.351 | ms | 5 |  |
| update_dl 1ª vez [fila 2000, 50% baixada, cache 3000] | 11792.003 | 14902.163 | ms | 5 |  |
| update_dl repetido [fila 2000, 50% baixada, cache 3000] | 10585.826 | 10726.009 | ms | 5 |  |
| over_limit [fila 2000, 50% baixada, cache 3000] | 10493.823 | 10521.018 | ms | 5 |  |
| update_dl 1ª vez [fila 2000, 100% baixada, cache 3000] | 2068.141 | 7555.173 | ms | 5 |  |
| update_dl repetido [fila 2000, 100% baixada, cache 3000] | 35.689 | 48.148 | ms | 20 |  |
| over_limit [fila 2000, 100% baixada, cache 3000] | 104.529 | 105.487 | ms | 20 |  |
| abertura: até importar o programa [cache 0] | 206.061 | 214.964 | ms | 10 | desde a criação do processo |
| abertura: até a janela visível [cache 0] | 1030.843 | 1072.97 | ms | 10 | desde a criação do processo |
| abertura: até as ferramentas prontas [cache 0] | 774.737 | 813.394 | ms | 10 | desde a criação do processo |
| abertura: até importar o programa [cache 3000] | 210.566 | 217.366 | ms | 10 | desde a criação do processo |
| abertura: até a janela visível [cache 3000] | 1048.395 | 1076.487 | ms | 10 | desde a criação do processo |
| abertura: até as ferramentas prontas [cache 3000] | 4036.728 | 4074.617 | ms | 10 | desde a criação do processo |
| preencher a fila na tela [100] | 4.281 | 4.382 | ms | 10 |  |
| trocar tema [fila 100] | 672.55 | 797.725 | ms | 10 |  |
| trocar idioma [fila 100] | 664.839 | 717.42 | ms | 10 |  |
| preencher a fila na tela [500] | 11.285 | 12.15 | ms | 10 |  |
| trocar tema [fila 500] | 675.306 | 792.735 | ms | 10 |  |
| trocar idioma [fila 500] | 678.146 | 765.994 | ms | 10 |  |
| preencher a fila na tela [2000] | 49.709 | 53.18 | ms | 10 |  |
| trocar tema [fila 2000] | 755.327 | 868.406 | ms | 10 |  |
| trocar idioma [fila 2000] | 741.816 | 850.456 | ms | 10 |  |
| abrir Arquivados até a lista aparecer [cache 3000] | 556.52 | 647.722 | ms | 10 |  |
| barra deslizante: quadro com valor novo | 1.715 | 2.769 | ms | 200 |  |
| barra deslizante: quadro com o mesmo valor | 0.441 | 0.513 | ms | 200 |  |
| Tocar agora: pedido -> comando à TV [fila 100 baixada, cache 3000, TV simulada sem atraso] | 0.799 | 1.081 | ms | 20 |  |
| Tocar agora: pedido -> trava liberada [fila 100 baixada, cache 3000, TV simulada sem atraso] | 1878.135 | 2028.528 | ms | 20 | inclui prune dentro de play_lock |
| Tocar agora: pedido -> comando à TV [fila 2000 baixada, cache 3000, TV simulada sem atraso] | 0.738 | 1.02 | ms | 20 |  |
| Tocar agora: pedido -> trava liberada [fila 2000 baixada, cache 3000, TV simulada sem atraso] | 1893.362 | 2060.608 | ms | 20 | inclui prune dentro de play_lock |
| gerar a Capa [faixa de 240 s] | 14.85 | 15.055 | s | 5 |  |
| tamanho da Capa [faixa de 240 s] | 10.044 | 10.044 | MB | 5 |  |
| gerar a Capa [faixa de 3600 s] | 212.026 | 212.026 | s | 1 |  |
| tamanho da Capa [faixa de 3600 s] | 150.798 | 150.798 | MB | 1 |  |
| CPU parado, sem TV | 0.0 | 0.187 | % de 1 núcleo | 5 | janelas de 60 s |
| disco gravado parado, sem TV | 0.0 | 0.002 | MB/h | 5 | EXTRAPOLADO das janelas |
| memória parado, sem TV | 66.598 | 66.963 | MB | 5 |  |
| configuração regravada parado, sem TV | 0.0 | 0.0 | MB/h | 5 | EXTRAPOLADO das janelas |
| CPU tocando, configuração pequena | 0.286 | 0.354 | % de 1 núcleo | 5 | janelas de 60 s |
| disco gravado tocando, configuração pequena | 2.9 | 2.9 | MB/h | 5 | EXTRAPOLADO das janelas |
| memória tocando, configuração pequena | 67.773 | 68.166 | MB | 5 |  |
| configuração regravada tocando, configuração pequena | 2.9 | 2.9 | MB/h | 5 | EXTRAPOLADO das janelas |
| CPU tocando, configuração grande | 0.365 | 0.479 | % de 1 núcleo | 5 | janelas de 60 s |
| disco gravado tocando, configuração grande | 286.639 | 286.641 | MB/h | 5 | EXTRAPOLADO das janelas |
| memória tocando, configuração grande | 71.375 | 72.99 | MB | 5 |  |
| configuração regravada tocando, configuração grande | 286.639 | 286.641 | MB/h | 5 | EXTRAPOLADO das janelas |
| CPU Baixar a fila toda (download simulado) | 95.899 | 100.65 | % de 1 núcleo | 5 | janelas de 60 s |
| disco gravado Baixar a fila toda (download simulado) | 0.026 | 0.041 | MB/h | 5 | EXTRAPOLADO das janelas |
| memória Baixar a fila toda (download simulado) | 76.566 | 76.717 | MB | 5 |  |
| configuração regravada Baixar a fila toda (download simulado) | 0.0 | 0.0 | MB/h | 5 | EXTRAPOLADO das janelas |
| Baixar a fila toda: ainda ativo no fim da medição | 1 | 1.0 | 1=sim | 1 |  |
