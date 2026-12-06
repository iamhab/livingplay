# Fases 3 e 4 — decididas pelos dados

CONFIRMADO = medido; PROVÁVEL = lido no código.

| Item | Dado | Decisão |
|---|---|---|
| P Slider | 1,7 ms por quadro novo, 0,44 ms repetido (`LINHA-DE-BASE.md`) | Não mexer. |
| Q cache de imagens (`_IMG_CACHE`) | sem custo medido | Não mexer. |
| R fila e Arquivados em lotes | preencher a fila de 2000: 50 ms; abrir Arquivados com 3000: ~0,34 s (0,56 s incluindo 220 ms de espera proposital) | Não mexer: abaixo do que se percebe, e lotes trariam complexidade na interface. |
| S poll/drain | CPU em repouso sem custo medido | Não mexer. |
| Gravação da configuração | com sessão de 2000 itens e 50 listas de 200 (1,4 MB): 21 ms a cada 15 s, só tocando (~340 MB/h em disco, CALCULADO) | Não mexer: 0,14% de um núcleo; uma fila comum é centenas de vezes menor. |
| Memória | 81 MB com a fila toda baixando (Windows) | Sem crescimento visto; 2 h seguidas **não medidas**. |
| Imports | `import livingplay` ~144 ms; `visuals` (Pillow) ~87 ms | Adiar o Pillow ganharia <90 ms de uma abertura que já passou de 4 s para ~0,9 s para as ferramentas: não compensa. |

Fase 5 (pytest, ruff, CI) exige dependências de desenvolvimento novas e reorganização dos testes: só com sua aprovação.
