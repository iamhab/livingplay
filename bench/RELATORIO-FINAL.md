<!-- SPDX-License-Identifier: MIT -->
<!-- Copyright (c) 2026 André Habib - Livingplay (https://github.com/iamhab/livingplay) -->
# Relatório final da otimização (Fases 0 a 4)

Base: Livingplay 3.5.1 (`b8a8689`). Publicado na `main` pelo pull request #1 (dezembro de 2026).
Classificação: **CONFIRMADO** = medido; **PROVÁVEL** = lido no código; **HIPÓTESE** = não medido.
Máquina de referência: Windows 10 22H2, i7-9700, 32 GB, SSD SATA. Dados sintéticos e TV simulada.

## 1. Comparação antes e depois

### Cache e fila (Fase 1) — CONFIRMADO no Windows, mediana, 3000 vídeos no cache

| Métrica | Antes | Depois |
|---|---|---|
| 200 buscas de vídeos ausentes | 2713 ms | 9,7 ms |
| Contar a fila de 2000 (0 / 50 / 100% baixada) | 21,1 s / 11,8 s / 2,1 s | 112 / 281 / 443 ms |
| Limpeza sem nada a apagar | 1703 ms | 66 ms |
| Trava de reprodução presa ao tocar | 1878 ms | 1,2 ms |
| Ferramentas prontas na abertura | 4,04 s | 0,84–0,94 s |
| "Baixar a fila toda": CPU | 96% de um núcleo | 0,6% |
| "Baixar a fila toda": memória | 77 MB | 81 MB |

### Tocar mais cedo (Fase 2) — CONFIRMADO em simulação, não na TV real

| Item | Antes | Depois |
|---|---|---|
| Pedido em primeiro plano com um download adiantado em andamento (yt-dlp real, servidor local lento) | espera 4,4 s | espera 1,0 s; adiantado continua de onde parou; +2 pedidos ao servidor por interrupção |
| Trava de reprodução durante a preparação do item | presa até o fim do download/conversão | livre (0 ms) |
| Reabrir o programa com a TV conhecida ligada (simulado) | espera a busca (até 6 s) | conecta em menos de 1 ms |
| Vídeo local convertido: leituras do arquivo | 2 | 1 |

## 2. Commits (um por mudança; reverter com `git revert <commit>`)

Fase 1: leitura do cache sem alterar arquivos, índice por pasta, contagem da fila, inventário numa passada, limpeza fora da trava e em segundo plano, abertura com ferramentas primeiro, yt-dlp sem concorrência, inventário uma leitura por vez (memória).
Fase 2: prioridade do primeiro plano (G), preparar fora do `play_lock` com número de geração (H), reconexão rápida (K), conversão local com uma leitura por arquivo (M), documentação e resultados.
Fases 3 e 4: nenhuma mudança de código (`bench/FASE-3-4.md`).

## 3. Descartado, e por quê

- **Codificador de placa (`hw_encode`)**: CONFIRMADO neste PC que não ganha. libx264 4,31 s e 19,05 MB; Intel QSV 5,66 s e 27,86 MB (qualidade igual, SSIM 0,98); NVENC (GTX 1050) falhou com "Invalid argument" e a causa não foi esclarecida (HIPÓTESE: driver antigo). Fica desligado.
- **I, intervalo de 8 s entre pedidos**: mantido, por ser regra do projeto (seção 3).
- **P, Q, R, S, gravação da configuração, imports**: medidos e abaixo do que se percebe (`bench/FASE-3-4.md`).
- **O, telas Conectado/Desconectado**: não atrasam a conexão (2 s a frio, em segundo plano). Sem mudança.
- **Download em paralelo e experimentos da seção 11**: não feitos (proibido ou sem sua aprovação).

## 4. Não publicados

O codificador de placa (`hw_encode`) e a capa com menos quadros (`cover_fps`) foram removidos da publicação: o primeiro não ganhou no Windows e o segundo não foi validado numa TV real (a 1 fps a capa de 4 min leva 3,1 s contra 23,5 s, medido no Linux; fica como ideia para testar na TV).

## 5. Riscos

- **Preparar fora da trava (H)**: o ganho é concorrência; o risco é um pedido antigo tocar depois de um novo. Coberto por `tests/play33.py` (cliques rápidos, parar, desconectar, trocar de TV, fechar, 120 operações aleatórias), mas só com TV simulada.
- **Interromper o adiantado (G)**: custa até 2 pedidos a mais ao site por interrupção. Isso conta contra o limite por hora de pré-downloads (nunca o aumenta). Se o YouTube reagir a esse padrão, a reversão é o commit "Prioridade do primeiro plano".
- **Reconexão rápida (K)**: nova chave `last_host` na configuração (só IP da rede local, validada). Se o IP mudar, o programa cai na busca de antes.
- **Primeira leitura de arquivos recém-criados** continua lenta no Windows (p95 ~24 s); a causa não foi investigada (HIPÓTESE: antivírus). Não foi piorada.

## 6. Não testado

- **Chromecast real**: nada da Fase 2 foi verificado na TV. Checklist em `bench/FASE-2.md`.
- **Rede real do YouTube**: extração, transferência, união e loudnorm (item N) não medidos; precisam de links reais autorizados por você.
- **Memória em 2 horas seguidas**: não medida (só 60 s de lote).
- Fase 5 (pytest, ruff, CI): não feita; exige dependências novas de desenvolvimento e a sua aprovação.

## 7. Verificação

Suíte completa com 28 roteiros passando e 2 sem resumo (`func2`, `stress13`, igual ao 3.5.1), incluindo `security21` (34/34). Os testes novos: `dif27`, `lookup28`, `clean29`, `ytdlp30`, `stress31`, `prio32`, `play33`, `reco34`, `leitura35`. Revisão do diff contra a seção 3: nenhuma alteração em código de acesso, cabeçalhos, limites, ritmo, limpeza de arquivos ou rede local.

`docs/GUIA-TECNICO.md` foi atualizado com estes resultados (seções 9.1 e 12).
