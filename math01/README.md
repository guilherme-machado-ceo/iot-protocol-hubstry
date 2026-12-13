# math01 — Investigação matemática do Nautam (NAUTAM-MATH-01)

Pacote de investigação isolado: **não importa nem modifica o núcleo**
(`hale_core/`, `hpg_core/`, `server/`). Constantes espelhadas em
`math01/src/constants.py` com origem de cada valor.

## Estrutura

```
math01/
  RELATORIO_MATEMATICO.md      resultado, com tags [D]/[E]/[H]
  MATRIZ_DE_EVIDENCIAS.md      cada afirmação -> código + JSON + teste
  HIPOTESES_E_LIMITES.md       o que NAO está provado
  ESPECIFICACAO_BENCHMARK_GPU.md  M06 (run remoto, L4)
  remote/                      runbook do M06 remoto
  src/
    constants.py               espelho das constantes do protocolo
    m01_fundamentos.py         H16, Omnigrid, Farey, prioridade, T_sync
    m02_ortogonalidade.py      Gram float64/PCM/AWGN, limites, quadro antigo
    m03_expansao.py            teorema C1/C2, 159 classificadas, varredura
    m04_escalabilidade.py      endereçamento, multiplex, colisões, CFO
    m05_reconstrucao.py        quantização, Monte Carlo, clipping, FFT/Goertzel
    m06_benchmark.py           benchmark CPU/GPU (guardado: só remoto)
  results/                     evidências em máquina (JSON/CSV)
  tests/                       67 testes pytest
```

## Como rodar (notebook, sem GPU, < 2 min)

```
python -m math01.src.m01_fundamentos
python -m math01.src.m02_ortogonalidade
python -m math01.src.m03_expansao
python -m math01.src.m04_escalabilidade
python -m math01.src.m05_reconstrucao
python -m pytest math01/tests -q
```

M06 não roda aqui: `python -m math01.src.m06_benchmark` sai com código 3 e
imprime o plano (guarda testada em pytest). A execução remota segue
`ESPECIFICACAO_BENCHMARK_GPU.md` e `remote/`.

## Status

- M01–M05: concluídos, evidências em `results/`, 67/67 testes passando;
- M06: especificado + guardado; aguarda decisão de execução (D-M06-1/2 em
  `ESPECIFICACAO_BENCHMARK_GPU.md`).

## Regras respeitadas

- Autoria/commits conforme `.kiro/steering/hubstry-condicoes-reais.md`;
- Sem hardware, sem dado de produção, simulação declarada;
- Nenhuma constante do núcleo foi alterada; discrepâncias registradas em
  `MATRIZ_DE_EVIDENCIAS.md` (EV-DOC-01, EV-COD-01, EV-RES-01).
