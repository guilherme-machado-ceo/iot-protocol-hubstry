# HIPÓTESES E LIMITES — NAUTAM-MATH-01

Tudo o que o `RELATORIO_MATEMATICO.md` NÃO prova, separado em hipóteses
(afirmações plausíveis ainda abertas) e limites (fronteiras do escopo).
Regra da casa: nada é alegado sem medição; o que é simulado é declarado
simulado.

## Hipóteses abertas

### H1 — Tolerância a CFO de 60,34 Hz é um critério simulado
A resolução de `sinc(delta_k) >= 0,5` (relógio local pode andar ~1% errado)
usa o modelo matemático do vazamento do bin, não um oscilador real. A
margem real depende do oscilador que existir quando houver hardware
(condição externa futura). Enquanto isso: **não há alegação de estabilidade
de frequência do protocolo em mundo físico.**

### H2 — Imunidade do Goertzel a alias vale no modelo digital
Bin inteiro + bins conhecidos => o receptor lê exatamente o bin, imune ao
dobrejamento dos 16 alias e aos 2 DC. Isso é verdade no modelo (demonstrado
por ortogonalidade, M02) e **não** uma garantia de RF: filtros, jitter e
distorção de um equipamento futuro podem adicionar componentes fora do
modelo.

### H3 — A resolução escalar (50,2 MW de carga; 0,114 µg/m³ de PM2,5)
pressupõe SNR >= 20 dB e amplitude mínima 0,1. Abaixo disso, o erro do
canal pode exceder meio passo e o "passo mínimo" deixa de ser lível. As
faixas declaradas (`constants.py::FAIXAS`, copiadas de `protocolo.ts`) são
meta de projeto, não medição.

### H4 — Escolha Goertzel vs FFT para K=12
Os custos são comparáveis (K=12 dentro do crossover 3,71–14,84 em flops);
o tempo de parede mediu rfft em C otimizado contra Goertzel em loop
interpretado (razão 0,0114) — comparação de implementação, não de
algoritmo. A decisão de manter Goertzel é justificada por O(KN) flops +
memória O(1), mas **ninguém mediu ainda o custo GPU** (M06 pendente):
qualquer número de desempenho de GPU é hipótese até o run remoto.

### H5 — O modelo de multiplexação assume sincronia perfeita
Refresh = 1/(T·10 ms) pressupõe que todo dispositivo acerta seu slot e que
o relógio do receptor está dentro do CFO de H1. Na prática haverá margem de
protocolo (guardas, duty cycle, perda de slot). Os números da M04 são o
caso ideal, não um compromisso de serviço.

### H6 — O paradoxo do aniversário (4,46e-11 / 1,79e-10) pressupõe hash
uniforme de 48 bits. O endereço atual do Nautam é ESTRUTURAL
(f0, a/b, polaridade [, slot]) — determinístico, sem hash. O número só se
aplica se um hash aleatório for introduzido no futuro; nesse caso, 48 bits
é folga para milhões de endereços.

### H7 — As fases de Schroeder não foram otimizadas
Usamos a fórmula padrão phi_i = -pi·i(i+1)/12 (idêntica à de
`protocolo.ts`). O pico resultante (0,5919; crista 3,254) é bom, mas
nenhuma busca sobre outras fases foi feita: pode existir conjunto com pico
menor. Achado relacionado (M02 §3.5): no quadro antigo incoerente, a mesma
fórmula PIORA o pior par — ela é do regime D48, não universal.

### H8 — AWGN é o modelo de canal de todas as simulações
Ruído branco gaussiano aditivo, declarado como emulação. Não modela
multi-caminho, atenuação, interferência nem doppler. Nada do relatório se
aplica a um canal físico real (que ainda não existe — condição externa
futura).

### H9 — A alegação "< 1e-10" do painel é condicional
Vale para síntese em ponto flutuante sem quantização (a condição do teste
unitário do servidor). Com PCM 16, o piso medido é 1,27e-4 (M02). Quem
citar o número deve citar a condição.

### H10 — O regime K=720720 (139 canais, quadro de 120,12 s) é fronteira
teórica
Todos os 159 denominadores coherem, mas a duração do quadro é
incompatível com qualquer refresh razoável; serve para provar o teto
teórico (139, por C2), não para uso.

## Limites do escopo

1. **Sem hardware, sem bancada, sem rádio irradiada ou conduzida** (steering).
   Toda forma de onda é sintetizada em software e declarada como tal.
2. **M06 não executado**: sem GPU nesta máquina (notebook 8 GB, sem CUDA).
   A especificação e a guarda existem; os números virão do run remoto
   (créditos AWS já existentes). Nenhum resultado de GPU é alegado aqui.
3. **Sem dados de produção**: as faixas de parâmetro são as declaradas no
   código (`FAIXAS`); não há estação real qualificada ainda (Brasil entra
   pela energia/ONS — decisão registrada).
4. **float64 e sementes fixas**: as provas são matemáticas; as medições
   reproduzem bit-a-bit apenas com a mesma versão de NumPy (arredondamento
   de biblioteca).
5. **K=241 no M06 é estresse**: excede o máximo real (139) para sondar a
   curva de custo; não é um regime do protocolo.
6. **Fora do escopo intencionalmente**: espectro/Anatel, potência,
   antenas, orçamento de energia de dispositivo, segurança, multi-f0
   simultâneo, I/Q real (tratado apenas como fator 2 no multiplex).
7. **Núcleo intacto**: nada em `hale_core/`, `hpg_core/`, `server/` foi
   modificado; discrepâncias (EV-DOC-01, EV-COD-01) apenas registradas.

## Condições externas futuras (não são próximos passos)

- GPU L4 (ou equivalente) em região com cobertura — para executar o M06;
- oscilador real — para validar H1;
- equipamento de rádio (parceiro, edital ou cliente) — para validar H2,
  H5 e H8.
