# Medições

Tudo roda com dados sintéticos em pasta temporária e TV simulada. Nada usa o YouTube.

- **Windows:** feche o Livingplay e dê dois cliques em `bench\rodar-fase0.bat` (cerca de 1 hora).
- **Só o que a Fase 1 mudou:** `bench\rodar-fase1.bat` (todos os testes e menos medições). Resultados no Linux em `FASE-1.md`.
- **Linux:** `xvfb-run -a python bench/fase0.py`
- Conferência rápida do próprio roteiro (números sem valor): `python bench/fase0.py --rapido`
- Só alguns grupos, sem a base de testes: `python bench/fase0.py --sem-testes --so micro,fila`

O relatório fica em `bench/resultados/<data>/relatorio.md` (fora do Git).

## Segurança

`tests/_isolate.py` é importado antes do programa: redireciona a pasta do usuário e recusa, dentro do
processo, qualquer acesso aos dados reais do Livingplay e qualquer `pip install`. `tests/iso26.py` prova isso
e roda primeiro; se falhar, nada mais roda. Além disso, `fase0.py` compara tamanho e data dos arquivos reais
antes e depois. O gancho não alcança programas externos (ffmpeg, navegador): para eles vale o redirecionamento,
a conferência da linha de comando e a comparação final.

## O que não é medido aqui

Chromecast real (conectar, tocar, pausa entre faixas na TV, memória após 2 h) e download pela rede
(tocar sem cache, espera atrás de um download adiantado). Esses precisam de teste manual.

- "Tocar agora" usa uma TV que responde na hora: mede só o tempo do programa.
- "Baixar a fila toda" usa um download simulado de 1 s.
- Valores marcados como CALCULADO ou EXTRAPOLADO não são uma hora medida.
- O gancho de isolamento fica ligado durante as medições e soma um custo pequeno a cada abertura de arquivo.

## Dependências só de desenvolvimento

`py-spy` e `playwright` (com o Chromium) são opcionais e não são usadas pelo programa.
