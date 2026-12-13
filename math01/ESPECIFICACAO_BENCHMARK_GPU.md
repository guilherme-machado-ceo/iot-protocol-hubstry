# ESPECIFICAÇÃO — BENCHMARK NUMPY (CPU) vs CUPY (GPU L4)

Tarefa M06 do NAUTAM-MATH-01. Status: **especificado e guardado; não
executado** (sem GPU no notebook). Nenhuma alegação de desempenho de GPU
existe até o run remoto (HIPÓTESES E LIMITES, H4).

Implementação: `math01/src/m06_benchmark.py` (guardado por variável de
ambiente + import de cupy; `--dry-run` imprime o plano sem carregar nada).

## 1. Objetivo

Medir, na mesma máquina e nos mesmos bytes, o custo das operações do
receptor Nautam em NumPy (CPU) e CuPy (GPU NVIDIA L4), para fundamentar a
decisão Goertzel vs FFT no regime expandido (M03: K até 139) e validar que
a expansão cabe em uma L4 (24 GB).

## 2. Por que remoto (e por que L4)

- Notebook Windows 8 GB, sem CUDA: condição real da Hubstry — trabalho
  pesado roda na nuvem.
- Créditos AWS existentes (Activate ~US$ 1.000 + ACATE US$ 4.000, válidos
  até 2027) cobrem a instância. Região principal `sa-east-1`.
- Custo estimado (one-shot, não infra recorrente): g6e.xlarge ≈
  US$ 1,2–1,5/hora on-demand; run esperado de 20–40 min => **< US$ 2,00**.
  Não afeta o orçamento mensal do Nautam Live (< US$ 10/mês): a instância
  é encerrada no fim do run.

### 2.1 Disponibilidade da L4 (verificar antes de ligar)

```
aws ec2 describe-instance-types --instance-types g6e.xlarge --region sa-east-1
```

- Se `Gpus` apareceu: usar `sa-east-1`.
- Se a instância não existir na região: usar `us-east-1` (g6e ofertado)
  ou fallback `g5.xlarge` (NVIDIA A10G, 24 GB) em `sa-east-1`. O
  benchmark não depende do modelo exato — o manifest grava GPU, driver e
  clocks (ver §6) para que o resultado seja auditável.

## 3. Ambiente

| Item | Valor |
|------|-------|
| Instância | `g6e.xlarge` (4 vCPU, 16 GB RAM, L4 24 GB) ou fallback §2.1 |
| SO | Ubuntu 22.04 (AMI padrão da família g — driver NVIDIA já incluso) |
| Verificação | `nvidia-smi` lista a GPU |
| Python | 3.12 (`python3 -m venv .venv`) |
| Pacotes | `numpy`, `cupy-cuda12x` (corresponde ao driver CUDA 12.x da família g) |
| Custo de rede | clone do repositório GitHub (público) — nenhuma credencial necessária |

## 4. Protocolo de medição (fixo; não ajustar para melhorar resultado)

- **Semente:** 20261213 (constante do módulo); dados 100% determinísticos
  (mesma entrada => mesmos bytes).
- **Volumes N:** 480, 4 800, 48 000, 480 000, 4 800 000 (`--tudo` adiciona
  48 000 000).
- **K bins:** 12 (design atual), 61 (expansão D48), 241 (estresse, H4).
- **Operações:** `synth` (soma de K tons), `pcm` (quantização 16 bits),
  `rfft` (FFT real completa, magnitude), `goertzel` (extração dos K bins —
  forma paralela da mesma quantidade que a recorrência Goertzel do M05),
  `pipeline` (synth -> pcm -> ruído pré-computado -> K bins).
- **CPU:** float32 e float64. **GPU:** float32 (float64 em GPU tem taxa
  ~1/64 na L4 e não é o regime de trabalho).
- **Referência (oracle):** as mesmas funções em float64/CPU.
- **Aquecimento:** 5 iterações descartadas (cache/planos FFT).
- **Repetições:** 11 por célula; estatísticas mediana/média/p95/mín/CV.
- **Tolerância:** saída float32 vs oracle float64: max|dif| <= 5e-3 ·
  max|ref| por célula (gravada na coluna `tolerancia_ok`).
- **Cronometragem:** GPU por CUDA events (stream); CPU por
  `time.perf_counter`.
- **Limites de segurança:**
  - `NAUTAM_GPU_BENCH=1` obrigatório (sem a env, o script sai com código 3
    e só imprime o plano — a guarda é testada em `pytest`);
  - timeout por repetição: 300 s (marcador, sem abortar);
  - limite total: 60 min (interrompe e grava o manifest com `interrompido`);
  - 3 OOM consecutivos na GPU => interrompe.

## 5. Procedimento passo a passo (executar no CloudShell ou no notebook)

```
# 1) suba a instância (região conforme §2.1; exemplo sa-east-1)
aws ec2 run-instances \
  --image-id <ami-ubuntu-2204-sa-east-1> \
  --instance-type g6e.xlarge \
  --key-name <chave-existente> \
  --region sa-east-1

# 2) conecte (user ubuntu) e prepare
git clone https://github.com/hubstry/iot-protocol-hubstry.git
cd iot-protocol-hubstry && git checkout research/nautam-math01
python3 -m venv .venv && .venv/bin/pip install numpy cupy-cuda12x

# 3) confira a GPU
nvidia-smi

# 4) dry-run (plano, sem carga)
NAUTAM_GPU_BENCH=1 .venv/bin/python -m math01.src.m06_benchmark --dry-run

# 5) run completo (20–40 min esperados)
NAUTAM_GPU_BENCH=1 .venv/bin/python -m math01.src.m06_benchmark

# 6) confira os artefatos
head math01/results/m06_benchmark.csv
cat math01/results/m06_manifest.json

# 7) traga os 2 arquivos para o repositório (s3, scp ou copy-paste do
#    conteúdo) e ENCERRAR a instância
aws ec2 terminate-instances --instance-ids <id> --region sa-east-1
```

Notas:

- O passo 6 produz exatamente 2 artefatos: `m06_benchmark.csv` (linhas de
  tempo) e `m06_manifest.json` (ambiente). Não há outro estado.
- O notebook nunca precisa carregar CSVs grandes para abrir no Explorer;
  o conteúdo chega por chat/arquivo único (regra de entrega).

## 6. Manifest (auditoria automática)

`m06_manifest.json` grava: timestamp UTC, versão do Python, versão do
NumPy e do CuPy, driver NVIDIA, nome da GPU, memória total e clock
máximo (via `nvidia-smi --query-gpu`), semente, aquecimentos, repetições,
tolerância, Ns e Ks usados, e o motivo de qualquer interrupção.

## 7. Critérios de aceitação

1. **Sem OOM** em N = 4 800 000 e K = 241 (float32);
2. **`tolerancia_ok` verdadeiro em todas as linhas GPU** (float32 vs
   oracle float64/CPU, 5e-3 relativa) — confirma que o CuPy calcula a
   mesma quantidade;
3. **Tempos medianos finitos** para todas as células (sem `timeout_markado`
   no volume padrão);
4. **Manifest completo** (GPU nomeada, driver, versões);
5. **Reprodutibilidade:** re-executar com a mesma semente reproduz os
   dados byte-a-byte (a carga de tempo pode variar, os números de
   tolerância, não).

## 8. Decisões pendentes (para o Guilherme)

- `D-M06-1`: confirmar orçamento de US$ 2 (one-shot, coberto por créditos)
  e a região (sa-east-1 se g6e existir lá; senão us-east-1);
- `D-M06-2`: rodar ou esperar — o benchmark não bloqueia nada: os
  resultados de M01–M05 já sustentam o relatório; o M06 apenas mede a
  performance GPU prometida na especificação.

## 9. O que este documento NÃO faz

- Não altera o núcleo (`server/`, `hale_core/`, `hpg_core/`);
- Não declara resultado algum antes do run (H4);
- Não compra nada: usa créditos existentes; a instância é encerrada no
  fim; nada fica rodando de pé.
