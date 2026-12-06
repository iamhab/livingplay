# Fase 2 — tocar mais cedo e sem esperar

Classificação: **CONFIRMADO** = medido; **PROVÁVEL** = lido no código; **HIPÓTESE** = ainda não medido.

| Item | O que mudou | Evidência |
|---|---|---|
| G | O pedido de agora interrompe o download adiantado (o `.part` fica) e este continua depois. | CONFIRMADO (`tests/prio32.py`, yt-dlp real contra servidor local lento): espera do pedido 4,4 s → 1,0 s; uma transferência por vez; +2 pedidos ao servidor por interrupção (4 → 6); arquivos idênticos byte a byte. Rede real do YouTube: **não medido**. |
| H | `play_index` prepara fora do `play_lock`; número de geração invalida pedidos antigos. | CONFIRMADO (`tests/play33.py`, TV simulada): trava livre durante a preparação; cliques rápidos tocam só o último; parar, desconectar, trocar de TV e fechar não tocam; estresse de 120 operações sem thread presa. TV real: **não testado**. |
| K | Reconexão rápida à última TV pelo endereço guardado, com checagem do nome. | CONFIRMADO em simulação (`tests/reco34.py`): conecta em <1 ms contra 6 s de espera pela busca; nome diferente, aparelho mudo ou IP de fora da rede local seguem a busca normal. TV real: **não testado**. |
| M | Uma leitura por arquivo; codificador da placa opcional (`hw_encode`, desligado). | CONFIRMADO: 2 leituras → 1 (`tests/hw35.py`); teste real do codificador e volta ao libx264 funcionam. Ganho da placa: **não medido** (a máquina de teste não tem placa) — rode `bench\rodar-hw.bat`. |
| O | Telas "Conectado/Desconectado" não atrasam a primeira conexão. | CONFIRMADO: 2,1 s e 1,6 s a frio, 0 com cache, em segundo plano. Sem mudança no código. |
| L | `cover_fps` configurável (padrão 10). | CONFIRMADO (música de 4 min, Linux): 23,5 s a 10 fps, 5,3 s a 2 fps, 3,1 s a 1 fps. Aceitação pela TV: **não testado**. |
| N | Perfil do download real (extração/Deno/transferência/união/loudnorm). | **Não feito**: precisa de links reais do YouTube, que ainda não foram autorizados. |

## O que você precisa testar numa Chromecast real
1. Tocar um vídeo; com um download adiantado em andamento, clicar em outro item: toca logo e o anterior continua depois.
2. Clicar várias vezes rápido em itens diferentes, parar, desconectar e trocar de TV no meio de uma preparação: nada deve tocar sozinho depois.
3. Fechar e abrir o programa com a TV ligada: deve conectar sem esperar a busca; com a TV desligada, deve achar o erro e buscar como antes.
4. Opcional: ligar `"hw_encode": true` na configuração e tocar um vídeo H.265/MKV; comparar com o resultado de `bench\rodar-hw.bat`.
5. Opcional: `"cover_fps": 2` e tocar uma música com capa até o fim, avançando e voltando a barra; se algo falhar, apague a chave.

## Como voltar atrás
Cada item é um commit; `git revert <commit>`. As chaves novas (`last_host`, `hw_encode`, `cover_fps`) podem ser apagadas do arquivo de configuração sem efeito colateral.
