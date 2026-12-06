# Fase 2 — tocar mais cedo e sem esperar

Classificação: **CONFIRMADO** = medido; **PROVÁVEL** = lido no código; **HIPÓTESE** = ainda não medido.

| Item | O que mudou | Evidência |
|---|---|---|
| G | O pedido de agora interrompe o download adiantado (o `.part` fica) e este continua depois. | CONFIRMADO (`tests/prio32.py`, yt-dlp real contra servidor local lento): espera do pedido 4,4 s → 1,0 s; uma transferência por vez; +2 pedidos ao servidor por interrupção (4 → 6); arquivos idênticos byte a byte. Rede real do YouTube: **não medido**. |
| H | `play_index` prepara fora do `play_lock`; número de geração invalida pedidos antigos. | CONFIRMADO (`tests/play33.py`, TV simulada): trava livre durante a preparação; cliques rápidos tocam só o último; parar, desconectar, trocar de TV e fechar não tocam; estresse de 120 operações sem thread presa. TV real: **não testado**. |
| K | Reconexão rápida à última TV pelo endereço guardado, com checagem do nome. | CONFIRMADO em simulação (`tests/reco34.py`): conecta em <1 ms contra 6 s de espera pela busca; nome diferente, aparelho mudo ou IP de fora da rede local seguem a busca normal. TV real: **não testado**. |
| M | Uma leitura por arquivo na conversão local. | CONFIRMADO: 2 leituras → 1 (`tests/leitura35.py`). O codificador de placa foi testado no Windows (QSV 5,66 s e 27,9 MB contra libx264 4,31 s e 19,1 MB, mesma qualidade) e **não entrou**: sem ganho. |
| O | Telas "Conectado/Desconectado" não atrasam a primeira conexão. | CONFIRMADO: 2,1 s e 1,6 s a frio, 0 com cache, em segundo plano. Sem mudança no código. |
| L | Capa a menos de 10 fps: 23,5 s → 3,1 s a 1 fps (Linux), mas sem teste na TV. | **Não entrou** (não validado numa TV real). |
| N | Perfil do download real (extração/Deno/transferência/união/loudnorm). | **Não feito**: precisa de links reais do YouTube, que ainda não foram autorizados. |

## O que você precisa testar numa Chromecast real
1. Tocar um vídeo; com um download adiantado em andamento, clicar em outro item: toca logo e o anterior continua depois.
2. Clicar várias vezes rápido em itens diferentes, parar, desconectar e trocar de TV no meio de uma preparação: nada deve tocar sozinho depois.
3. Fechar e abrir o programa com a TV ligada: deve conectar sem esperar a busca; com a TV desligada, deve achar o erro e buscar como antes.

## Como voltar atrás
Cada item é um commit; `git revert <commit>`. As chaves novas (`last_host`) podem ser apagadas do arquivo de configuração sem efeito colateral.
