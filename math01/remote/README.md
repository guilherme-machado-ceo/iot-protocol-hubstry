# remote/ — runbook do M06 (GPU)

O M06 **não roda no notebook** (sem CUDA; condição real da Hubstry).
Tudo aqui é para a instância remota.

- Especificação completa e critérios de aceitação:
  `math01/ESPECIFICACAO_BENCHMARK_GPU.md`;
- Script único do run: `remote/run_m06.sh` (verificações, dry-run, run
  completo, artefatos);
- Decisões pendentes antes de ligar a instância (D-M06-1/2): confirmar
  orçamento one-shot (~US$ 2, coberto por créditos AWS até 2027) e região
  (sa-east-1 se a família g6e existir lá; senão us-east-1; fallback
  g5.xlarge/A10G);
- Depois do run: trazer `results/m06_benchmark.csv` +
  `results/m06_manifest.json` para o repositório e encerrar a instância
  (nada fica rodando de pé).
