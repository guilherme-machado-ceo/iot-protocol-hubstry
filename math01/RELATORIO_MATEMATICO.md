# RELATÓRIO MATEMÁTICO — Nautam (NAUTAM-MATH-01)

Investigação matemática e computacional independente do Nautam IoT Protocol
(NIP). Data: 13/12/2026. Branch: `research/nautam-math01`.

Código-fonte desta investigação: `math01/src/` (isolado; não importa nem
modifica `hale_core`, `hpg_core` ou `server/`). Evidências em máquina:
`math01/results/*.json`. Testes: `math01/tests/` (67 testes, `pytest`).

## Classificação das conclusões

Cada afirmação carrega uma das três tags:

- **[D]emonstração** — prova matemática elementar, verificável no texto;
- **[E]vidência computacional** — medida reproduzível por script nomeado;
- **[H]ipótese** — conjectura ainda não comprovada; lista consolidada em
  `HIPOTESES_E_LIMITES.md`.

As condições reais da Hubstry (`.kiro/steering/hubstry-condicoes-reais.md`)
valem: nada aqui depende de hardware, bancada ou dado de produção. Simulação
é simulação e está declarada como tal em todo lugar.

---

## 1. Escopo e método

Tarefas M01–M06: fundamentos do H16 (Harmonic-16), ortogonalidade do perfil
digital HPM-D48 (High-Power Modulation — perfil digital), expansão do número
de canais, escalabilidade, reconstrução de sinais escalares e especificação
de benchmark em GPU (Graphics Processing Unit).

Método:

1. Espelhar as constantes do protocolo em `math01/src/constants.py`, com
   origem de cada valor (arquivo-fonte do núcleo), para que a investigação
   não dependa de estado mutável;
2. Derivar cada resultado por frações exatas (`Fraction`) onde possível;
3. Medir o restante em `float64` com sementes fixas;
4. Gravar a evidência em JSON com caminho reprodutível;
5. Testar tudo em `pytest` (67 testes passando).

Comando de reprodução local (leve, < 2 min, sem GPU):

```
python -m math01.src.m01_fundamentos
python -m math01.src.m02_ortogonalidade
python -m math01.src.m03_expansao
python -m math01.src.m04_escalabilidade
python -m math01.src.m05_reconstrucao
python -m pytest math01/tests -q
```

O M06 (GPU) roda exclusivamente remoto; ver
`ESPECIFICACAO_BENCHMARK_GPU.md`.

---

## 2. M01 — Fundamentos do H16

Definição (decisão D2, congelada): `H_N = {a/b : 1 <= a, b <= N,
mdc(a, b) = 1}`, em frações reduzidas, com `N = 16`.

### 2.1 Cardinalidade — |H16| = 159 [D] + [E]

Contagem exata: as frações reduzidas de H_N com 0 < a/b <= 1 têm a <= b, e
para cada denominador b em [1, N] há phi(b) numeradores válidos (a em
[1, b], mdc = 1) — a soma dos totientes de Euler (Euler's totient) conta
exatamente as frações em (0, 1]. As frações maiores que 1 são a biunção
espelhada r -> 1/r, e 1/1 não se conta duas vezes:

    |H_N| = 2 * sum(phi(k) for k in 1..N) - 1   (sequência de Farey)

Para N = 16:

    sum(phi(1..16)) = 80   =>   |H16| = 2*80 - 1 = 159   [E]

A enumeração direta concorda (159). A função de cardinalidade do núcleo que
devolve 80 é a soma dos totientes, não a cardinalidade — decisão registrada
no steering ("a função que devolve 80 é que está errada"). [D]

Omnigrid: O_N = H_N x {-1, +1} (polaridade do tom). |O16| = 2*159 = 318
enderecos únicos, verificado por injeção (unicidade dos rótulos) e simetria
r <-> 1/r (o único ponto fixo é 1/1). [D] + [E]

### 2.2 Estrutura ordenada: cadeia de Farey completa [E]

Ordenando as 159 razões, TODOS os 158 pares de vizinhos r = a/b < c/d
satisfazem `bc - ad = 1` (verificado por computação; distribuição k = {1:
158}). Pelo espelhamento r <-> 1/r, o conjunto retangular ordenado é a
sequência de Farey de ordem 16 completa (frações em (0, infinidade)), e o
resultado vale para todo N. [D]

Consequência imediata: o espaçamento mínimo entre razões vizinhas é
`1/(N*(N-1)) = 1/240`, atingido exatamente pelos pares (1/16, 1/15) e
(14/15, 15/16). [D] + [E]

### 2.3 Partição por denominador [E]

#{a/b em H16 : denominador exato = b} = #{a em [1,16] : mdc(a, b) = 1}:

    b:  1  2  3  4  5  6  7  8  9 10 11 12 13 14 15 16
    n: 16  8 11  8 13  5 14  8 11  6 15  5 15  7  9  8   (soma 159)

Atenção: sob a definição retangular isso NÃO é phi(b) (phi(b) conta a em
[1, b]); o caso b = N coincide com phi(16) = 8. [D]

### 2.4 Prioridade P(a/b) = 1/(a+b) [E]

Maior prioridade 1/2 (só 1/1); menor 1/31 (15/16 e 16/15). Na tabela HPM 1.0
(Harmonic Protocol Modulation), a ordem decrescente é:
1/1, 2/1, 3/1, 3/2, 4/3, 5/2, 5/3, 5/4, 7/3, 7/4, 7/5, 8/5 — com um empate:
4/3 e 5/2, ambas com a+b = 7 (prioridade 1/7). [E]

### 2.5 Período de ressincronização T_sync = lcm(b_i)/f0 [D]

Para canais (a_i/b_i) com f0 fundamental, o menor T > 0 tal que
(a_i/b_i)·f0·T é inteiro para todo canal é T = lcm(b_i)/f0: a condição
equivale a f0·T/b_i inteiro, e mdc(a_i, b_i) = 1 elimina o numerador.
[D]

- Tabela HPM 1.0: b_i em {1, 2, 3, 4, 5}, lcm = 60.
  - f0 = 16384 Hz: T = 60/16384 = 3,662 ms [E]
  - f0 = 6000 Hz:  T = 60/6000 = 10,000 ms [E]
- H16 completo: lcm(1..16) = 720720.
  - f0 = 16384 Hz: T = 43,989 s; f0 = 6000 Hz: T = 120,12 s [E]

Resultado estrutural: para o perfil HPM-D48 (f0 = 6000 Hz), T_sync é
EXATAMENTE a duração do quadro (480/48000 = 0,01 s): todo quadro é um
período de ressincronização perfeito, sem overhead. [D] + [E]

---

## 3. M02 — Ortogonalidade do perfil HPM-D48

Perfil (igual a `server/src/live/protocolo.ts`): f0 = 6000 Hz, Fs = 48000
Hz, N = 480 amostras (10 ms), Δf = Fs/N = 100 Hz, PCM (Pulse-Code
Modulation) 16 bits, escala `10**(-1/20)/12`, fases de Schroeder
phi_i = -pi·i(i+1)/12.

### 3.1 Bins inteiros por construção [D] + [E]

O bin da razão a/b é `k = f0·a/(b·Δf) = K·a/b` com K = f0·N/Fs = 60
inteiro. Como mdc(a, b) = 1, k é inteiro se e somente se b | 60. Os 12
canais HPM têm b em {1, 2, 3, 4, 5}, todos divisores de 60. Bins:

    CH  1  2  3  4  5  6  7  8  9 10 11 12
    a/b 1/1 2/1 3/2 4/3 5/4 3/1 5/3 7/4 7/5 8/5 5/2 7/3
    k  60 120  90  80  75 180 100 105  84  96 150 140   [E]

Todos distintos, todos em [1, N/2) = [1, 240). Maior frequência 18000 Hz
(CH6), margem de 6000 Hz até Nyquist (24000 Hz). [E]

### 3.2 Teorema de ortogonalidade e medidas [D] + [E]

[D] Bins inteiros distintos k_i em [1, N/2) implicam tons
`sin(2 pi k_i n/N + phi_i)` ortogonais exatos para quaisquer fases:
o produto interno é a soma de dois tons de frequência 2(k_i - k_j) e
k_i + k_j; a primeira é múltipla inteira de ciclos (zero) e a segunda só
anula se k_i + k_j = N — impossível pois k_i + k_j < N.

[E] Matriz de Gram normalizada (12x12), medidas:

- float64, sem quantização: máximo extra-diagonal = 6,31e-15 (limite
  numérico do float64; a ortogonalidade é exata em ponto flutuante);
- PCM 16, sem ruído: 1,27e-4 (o piso da quantização domina);
- com AWGN (Additive White Gaussian Noise) (soma de 12 tons de amplitude 1):
  30 dB: 1,93e-2; 20 dB: 5,58e-2; 10 dB: 1,08e-1; 0 dB: 1,48e-1.

A alegação do painel "correlação cruzada < 1e-10" vale para a síntese em
ponto flutuante sem quantização (a condição do teste unitário do servidor);
com PCM 16 o valor decai para a faixa medida (1,27e-4). [E]

### 3.3 Clipping e fator de crista [E]

Soma dos 12 tons com amplitude máxima 1 e fases de Schroeder: pico medido
0,5919 em y (escala /12 aplicada), ou seja, -4,55 dBFS; fator de crista
3,254; clipping = 0. A garantia por construção vem da desigualdade
triangular: |s[n]| <= 12 => |y[n]| <= 12·10^(-1/20)/12 = 0,891 < 1. [D]

### 3.4 Limites do perfil [E]

- Nyquist: 24000 Hz; todo canal abaixo (condição a/b < Fs/(2·f0) = 4);
- Resolução espectral: Δf = 100 Hz; menor separação entre canais 4 bins
  (400 Hz): pares CH4xCH9 e CH7xCH10;
- Com bins inteiros, a resolução só limita um decodificador cego
  (granularidade de 100 Hz) e tons incoerentes (vazamento); o receptor
  Goertzel (bins conhecidos) é exato.

### 3.5 Revisita ao quadro incoerente antigo (auditoria de 03/11/2026) [E]

Quadro Live anterior (N = 2048, Fs = 131072 Hz, f0 = 16384 Hz, K = 256):
5 canais fora de bin (CH4, CH7, CH9, CH10, CH12). Reproduzimos exatamente a
medição da auditoria: com fases zero, a correlação cruzada normalizada
máxima é 0,0065092544 no par CH7xCH8 (tolerância 1e-9). Achado novo: com as
fases de Schroeder no MESMO quadro antigo, o pior par PIORA para 0,012684
(CH4xCH5) — as fases de Schroeder foram projetadas para o D48, não para o
quadro incoerente; em quadro incoerente elas realocam o pico de crista, sem
removê-lo.

---

## 4. M03 — Expansão: quantos canais cabem e por quê

### 4.1 Teorema (condições necessárias e suficientes) [D]

Num perfil com K = f0·N/Fs inteiro, a razão a/b (reduzida) é um canal
recuperável por Goertzel se e somente se:

- C1 (coerência): b | K  (bin inteiro k = K·a/b);
- C2 (Nyquist): K·a/b < N/2 (estrito).

Necessidade: sem C1 o tom é incoerente (vazamento permanente); sem C2 o tom
dobra sobre seu espelho (alias) ou degenera em Nyquist. Suficiência: bins
inteiros distintos em (0, N/2) são ortogonais por 3.2, e a distintividade é
automática (razões distintas dão bins distintos, pois k = K·r é injetiva em
r). O receptor Goertzel lê exatamente nesses bins, então a recuperação é
exata em ponto flutuante. [D]

### 4.2 Classificação das 159 razões no HPM-D48 (K = 60) [E]

    classe                  quantidade   exemplo
    UTILIZAVEL (C1 e C2)     61          1/15, 1/12, 1/10, ..., 15/4
    ALIAS (C1, viola C2)     16          5/1 -> 3/1, 9/1 -> 1/1, ...
    ALIAS_DC (dobra em 0)     2          8/1, 16/1
    NYQUIST_DEG (bin = N/2)   2          4/1, 12/1
    INCOERENTE (sem C1)      78          1/7, 2/7, 3/7, ...
    soma                    159

- Os 12 canais HPM estão contidos nos 61 utilizáveis. [E]
- Os 16 alias dobram cada um sobre UM canal utilizável distinto (lista em
  `results/m03_expansao.json::colissoes_de_alias`): 13/3->11/3, 9/2->7/2,
  14/3->10/3, 5/1->3/1, 16/3->8/3, 11/2->5/2, 6/1->2/1, 13/2->3/2,
  7/1->1/1, 15/2->1/2, 9/1->1/1, 10/1->2/1, 11/1->3/1, 13/1->3/1,
  14/1->2/1, 15/1->1/1. Consequência: nenhum tom "fantasma" aparece fora da
  tabela — ou é canal, ou cai sobre um canal já existente. [E]
- Corretivo importante: estimativas anteriores de "36 canais utilizáveis"
  subcontavam os denominadores que dividem 60; o valor correto é 61. [E]

### 4.3 Varredura de parâmetro K = 60·m (Fs = 48 kHz, f0 = 6 kHz, N = 480m) [E]

    m      K      N      duração    canais coerentes e admissíveis
    1      60     480    10 ms      61
    2     120     960    20 ms      69
    3     180    1440    30 ms      72
    4     240    1920    40 ms      77
    5     300    2400    50 ms      61
    6     360    2880    60 ms      80
    8     480    3840    80 ms      77
    10    600    4800   100 ms      69
    12    720    5760   120 ms      88
    20   1200    9600   200 ms      77
    30   1800   14400   300 ms      80
    60   3600   28800   600 ms      88
    12012 720720 5765760 120,12 s   139

Leitura: o ganho de canais vem dos denominadores que passam a dividir K
(6, 8, 9, 16 entram conforme m cresce), e C2 corta os a/b >= 4. O máximo
alcançável é 139, nunca 159: as 20 razões com a/b >= 4 violam C2 para
qualquer m (a condição é K·a/b < 240·m, i.e. a/b < 4, independente de m).
[D] + [E]

Alternativa: baixar f0 aumenta o teto a/b < Fs/(2·f0): f0 = 3000 Hz => 150
razões abaixo de Nyquist; f0 = 1500 Hz => 158 (sobra só 16/1). Custo:
resolução espectral piora (Δf cresce com N) e T_sync sobe. [E]

### 4.4 Escala e perda de resolução na expansão [D] + [E]

A escala sem clipping por construção é `10^(-1/20)/m` (m tons de amplitude
máxima 1). De 12 para 61 canais: 20·log10(61/12) = 14,12 dB a menos de
escala => ~1/16 dos passos de amplitude na faixa útil (2190 níveis caem
para ~137; ver M05). Ganho de capacidade custa resolução de amplitude. [D]

---

## 5. M04 — Escalabilidade

### 5.1 Endereçamento [E]

Identidade estável = (f0, a/b, polaridade) => 318 identidades por banda
fundamental. Para M dispositivos: bandas = ceil(M/318) (ou ceil(M/12) com a
tabela atual de 12 canais). Colisão de hash com 48 bits (paradoxo do
aniversário, Birthday Paradox): P(159) = C(159,2)/2^48 = 4,46e-11;
P(318) = 1,79e-10. Negligível até milhões de endereços. [D]

### 5.2 Multiplexação e throughput (61 canais, quadro 10 ms) [E]

Cada dispositivo ocupa um par (canal, slot) por superquadro T =
ceil(M/61) slots; refresh por dispositivo = 1/(T·10 ms). Quadratura (I/Q)
dobra a capacidade por slot.

    M       T     superquadro   refresh/dispositivo   quota (valores/s)
    12      1        10 ms           100,000 Hz            508,3
    100     2        20 ms            50,000 Hz             61,0
    1000   17       170 ms             5,882 Hz              6,1
    10000 164     1640 ms               0,610 Hz             0,61
    100000 1640  16400 ms               0,061 Hz             0,061

Throughput total fixo em 6100 valores/s (12200 com I/Q), independente de M:
a plataforma escala em número de dispositivos pagando latência de refresh,
não throughput. [E]

Com a expansão em K (M03), m canais por slot crescem até 139 e o quadro
cresce com m: o trade-off é channels x duração de quadro. [E]

### 5.3 Colisões estruturais [E]

- No conjunto de 61 utilizáveis há 10 pares de bins separados por 1 bin
  (100 Hz). O receptor Goertzel (bins conhecidos) é imune; um
  decodificador cego (varredura de pico) pode perder o tom de menor
  amplitude num par colado.
- Tabela HPM12: menor separação 4 bins (400 Hz) — folga confortável.

### 5.4 Sincronização e tolerância a CFO [E]

- Ressincronização: o bin k=60 (CH1, 1/1) é o relógio mestre; como
  T_sync = duração do quadro (M01 §2.5), todo quadro ressincroniza, e o
  custo NÃO depende da população M, só do número de quadros T. [E]
- Tolerância a desvio de frequência (CFO, Carrier Frequency Offset):
  com sinc(delta_k), o limiar de presença (0,05) sobre a amplitude mínima
  (0,1) exige sinc(delta_k) >= 0.5 => delta_k* = 0,60335 bin =
   60,34 Hz no D48. Ou seja: o relógio local pode andar ~1% errado e o
   canal 1/1 ainda é detectável; acima disso, a detecção degrada
   gradualmente (critério formal em
   `m04_escalabilidade.py::analise_sincronizacao`). [E]

---

## 6. M05 — Reconstrução de valores escalares

### 6.1 Piso de quantização: 16 bits viram ~11,1 bits [D] + [E]

Com 12 tons e escala /12, o passo em y é 1/32767 = 3,05e-5; no domínio da
amplitude recuperada (passo/escala), a faixa útil de 0,1 a 1,0 (largura
0,9) tem 0,9/(passo_amp) = 2190 níveis distintos => log2(2190) = 11,10 bits
efetivos. SQNR (Signal-to-Noise Ratio, relação sinal-ruído) de quantização
para tom de amplitude 1: 75,51 dB. [D]

### 6.2 Reconstrução: erro esperado e Monte Carlo [E]

Erro de amplitude por ruído branco de variância sigma² no bin:
std(dA) = sqrt(2)·sigma/(escala·sqrt(N)); MAE (Mean Absolute Error, erro
absoluto médio) = std·sqrt(2/pi).

Somente quantização (SNR infinito), 200 iterações Monte Carlo, 12 canais
com amplitudes aleatórias entre 0,1 e 1,0:

    MAE média   6,61e-6   (analítico: 6,11e-6)
    MAE máxima  1,24e-5
    max erro    3,76e-5

Com AWGN (12 canais presentes):

    SNR 30 dB: MAE média 2,38e-3
    SNR 20 dB: MAE média 7,63e-3
    SNR 10 dB: MAE média 2,39e-2
    SNR  0 dB: MAE média 7,55e-2   (pior canal: 0,37)

No SNR operacional (20 dB, o da simulação Live), o ruído do canal domina a
quantização para toda amplitude do piso ao teto; a quantização só dominaria
acima de ~55 dB no canal de menor amplitude (0,1). [E] + [D]

### 6.3 Clipping na expansão [D] + [E]

Sem clipping por construção para m = 12 (escala /12) e m = 61 (escala
10^(-1/20)/61): pico medido 0,6815 (12) e 0,5446 (61), ambos < 0,891.
Cenário contraprova: 61 tons com a ESCALA FIXA de 12 satura (pico 2,77) —
a re-escala com m é obrigatória ao expandir. [E]

### 6.4 Resolução de parâmetros escalares (faixas declaradas) [E]

Mínimo passo de valor por parâmetro, piso de quantização + amplitude
mínima 0,1 (faixa útil 0,9):

    parâmetro            unidade    passo mínimo
    pm25                 µg/m³         0,114
    pm10                 µg/m³         0,196
    o3                   ppm          9,13e-5
    no2                  ppm          1,83e-4
    carga                MWmed         50,2
    geracao_hidraulica   MWmed         36,5
    geracao_eolica       MWmed         13,7
    geracao_solar        MWmed         13,7

Leitura: a resolução de carga (50 MW por passo) e de PM2,5 (0,11 µg/m³) é o
limite físico do plano digital com 12 canais e amplitude mínima 0,1.
Ampliar o regime (M03) ou subir a amplitude mínima muda esses números. [E]

### 6.5 FFT vs Goertzel em N = 480, K = 12 [E]

- Flops teóricos: Goertzel 12·(3N+3) = 17.316; FFT real c·N·log2(N),
  c em [1,25, 5] => 5.344 a 21.377; crossover em K* = c·log2(N)/3 =
  3,71 a 14,84 bins. K = 12 ESTÁ DENTRO da faixa: custos comparáveis.
- Tempo de parede (numa máquina comum): rfft 9,34 µs vs Goertzel escalar
  (loop, espelho do código TS) 817,6 µs — razão 0,0114. Medição honesta:
  rfft em C otimizado vs Goertzel em loop interpretado; a comparação limpa
  é a de flops, e a vantagem de memória O(1) do Goertzel decide em N
  grandes ou K muito menor que log2(N).

Conclusão prática: manter Goertzel no receptor atual (K = 12, N = 480);
reavaliar para a expansão (K até 139) onde a FFT ganha em flops, e o
benchmark M06 medirá a alternativa em GPU. [E] + [H] (ver HIPÓTESES)

---

## 7. M06 — Benchmark NumPy vs CuPy em GPU L4

Especificação completa, ambiente, procedimento e critérios em
`ESPECIFICACAO_BENCHMARK_GPU.md`. Resumo: o benchmark NÃO roda neste
notebook (guarda por variável de ambiente + import de cupy); roda em
instância remota com GPU L4, coberta pelos créditos AWS já existentes.
Operações medidas: síntese, PCM 16, rfft, extração de K bins (Goertzel em
forma paralela) e pipeline completo, para N em {480, 4,8e3, 4,8e4, 4,8e5,
4,8e6} x K em {12, 61, 241}, semente fixa, 5 aquecimentos, 11 repetições,
tolerância 5e-3 relativa vs referência float64 em CPU. A especificação é
evidência reproduzível (o script existe e a guarda foi testada); qualquer
número de desempenho é [H]ipótese até a execução remota.

---

## 8. Síntese executiva

1. O H16 tem 159 razões e o Omnigrid 318 endereços; a contagem 80 era a
   soma dos totientes. O conjunto ordenado é uma cadeia de Farey completa
   (espaçamento mínimo 1/240). [D]
2. O perfil HPM-D48 é coerente por construção: os 12 bins são inteiros,
   ortogonais exatos (float64: 6,3e-15) e sem clipping (pico 0,59,
   -4,55 dBFS). A alegação "< 1e-10" vale sem quantização; com PCM 16 o
   piso é 1,27e-4. [D] + [E]
3. A expansão do D48 dá 61 canais utilizáveis (não 36), 16 alias que
   dobram sobre canais existentes, 2 alias em DC e 2 degenerados em
   Nyquist; o teto teórico é 139 (a/b < 4), inalcançável o resto sem
   trocar f0. [D] + [E]
4. Endereçamento 318/f0 + hash de 48 bits (P < 2e-10 para 318) cobre
   centenas de milhares de dispositivos; o refresh cai com a população
   (100 Hz para 12; 0,061 Hz para 100.000) e o custo de sincronização é
   por quadro, não por dispositivo. Tolerância a CFO: 60,34 Hz. [E]
5. O piso de quantização é 11,1 bits efetivos (não 16): MAE ~6,6e-6 sem
   ruído; no SNR operacional (20 dB) o canal domina. Resolução de carga:
   50,2 MW por passo; PM2,5: 0,11 µg/m³. [D] + [E]
6. Revisita ao quadro antigo (2048): reproducimos a correlação cruzada da
   auditoria (0,0065092544, CH7xCH8) e mostramos que as fases de
   Schroeder PIORAM o pior par naquele quadro incoerente (0,0127,
   CH4xCH5) — confirma que o D48 (não o quadro antigo) é o regime das
   fases Schroeder. [E]
7. O benchmark GPU (M06) está especificado e guardado para execução
   remota; nenhum número de GPU é alegado sem a medição. [H]

## 9. Discrepâncias encontradas (registro)

- EV-DOC-01: glossário de `docs/specs/nautam-live/requirements.md` escreve
  "16.384 Hz" para o f0 do HPM 1.0; o código (Python e TypeScript) usa
  16384,0 Hz. Não corrigido aqui (fora do escopo "não modificar núcleo");
  registrado na matriz de evidências.
- EV-COD-01: a função de cardinalidade do núcleo que devolve 80 é a soma
  dos totientes (decisão D2 confirma: 159 é o correto).
- EV-RES-01: estimativas prévias de "36 canais utilizáveis" no D48 foram
  substituídas por 61 (subcontagem de denominadores divisores de 60).
