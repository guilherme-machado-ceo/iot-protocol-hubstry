# Especificação pública do quadro Nautam Elo v2

Versão do documento: 1.0 (baseada no formato Elo v2 do Nautam).

## 1. Escopo, maturidade e limites

Esta especificação define o formato do quadro **Elo v2** do Nautam, incluindo o codificador e decodificador de símbolos, a modulação de áudio, o perfil opcional com tom de valor e os parâmetros de recepção. O objetivo é permitir uma implementação independente sem leitura do código de referência.

- **Maturidade:** TRL 3 (Technology Readiness Level, nível de maturidade tecnológica 3 — prova de conceito experimental em ambiente controlado).
- **Canal de ensaio:** todos os testes realizados até o momento usam canal emulado em software (ruído branco gaussiano e variação controlada de relógio). Não houve ensaio pelo ar com alto-falante e microfone, com eco nem transmissão irradiada por rádio.
- **Limites de afirmação:** este documento não afirma alcance físico, economia de energia, segurança criptográfica nem vantagem da grade harmônica sobre uma grade uniforme.
- **Integridade sem autenticação:** o CRC (Cyclic Redundancy Check, verificação cíclica de redundância) presente no quadro detecta erros acidentais de transmissão, mas **não autentica a mensagem** e não protege contra falsificação ou adulteração intencional. O Elo v2 não inclui criptografia nem assinatura.
- **Separação da versão 1:** o Elo v2 usa uma varredura de início descendente de 200 ms (milissegundos), enquanto o Elo v1 usa uma varredura ascendente de 100 ms. Receptores das duas versões não confundem os quadros entre si.

---

## 2. Parâmetros de áudio e tempos do quadro

O quadro Elo v2 é um sinal de áudio monofônico amostrado em PCM (Pulse-Code Modulation, modulação por código de pulso) de 16 bits com sinal, armazenado em arquivos WAV (Waveform Audio File Format, formato de arquivo de áudio sem compressão) em ordem *little-endian* (byte menos significativo primeiro).

| Parâmetro | Símbolo | Valor exato | Observação |
| --- | --- | --- | --- |
| Taxa de amostragem | $f_s$ | 48.000 Hz (hertz) | 48 kHz (quilohertz), 1 canal (mono) |
| Frequência fundamental (piloto) | $f_0$ | 2.400,0 Hz | Referência relativa de todas as razões |
| Duração total do quadro | $T_{\text{quadro}}$ | 1,200 s (segundos) | Exatamente 57.600 amostras nos dois perfis |
| Silêncio entre quadros | $T_{\text{entre}}$ | 0,060 s | 2.880 amostras antes do primeiro quadro e após cada quadro |
| Amplitude nominal | $A$ | 0,5 | Aplicada a todas as amostras do quadro |
| Rampa de suavização | $T_{\text{rampa}}$ | 0,003 s | Exatamente 144 amostras no início e no fim de cada tom e da varredura |

A quantização para arquivo WAV de 16 bits satura cada amostra $x$ no intervalo $[-1;\; +1]$, multiplica por `32767`, arredonda para o inteiro mais próximo (arredondamento ao par em empates) e grava como inteiro de 16 bits com sinal (`<i2`). Na leitura de um arquivo WAV, cada amostra inteira é dividida por `32768,0` (fazendo a média dos canais caso o arquivo tenha mais de um canal).

### 2.1 Estrutura temporal do quadro

O quadro tem sempre a sequência fixa abaixo. O tom de valor só está presente quando o perfil opcional com tom de valor (`com_tom = verdadeiro`) está ativo.

```text
| varredura (200 ms) | pausa (20 ms) | piloto f0 (100 ms) | [tom de valor (200 ms)] | 15 símbolos |
```

| Segmento | Perfil padrão (`com_tom = falso`) | Perfil com tom (`com_tom = verdadeiro`) | Frequência nominal |
| --- | --- | --- | --- |
| Varredura descendente | 0,200 s (9.600 amostras) | 0,200 s (9.600 amostras) | 5.000,0 Hz → 1.000,0 Hz (linear) |
| Pausa (silêncio) | 0,020 s (960 amostras) | 0,020 s (960 amostras) | 0 Hz (amostras iguais a 0,0) |
| Piloto | 0,100 s (4.800 amostras) | 0,100 s (4.800 amostras) | $f_0 = 2.400,0$ Hz |
| Tom de valor (opcional) | ausente (0 amostras) | 0,200 s (9.600 amostras) | $f_0 \cdot r_{\text{valor}}$ (contínua no galho) |
| 15 símbolos (13 dados + 2 paridade) | $15 \times \frac{0,880}{15}$ s ($15 \times 2.816 = 42.240$ amostras) | $15 \times \frac{0,680}{15}$ s ($15 \times 2.176 = 32.640$ amostras) | $f_0 \cdot \text{ALFABETO}[c_k]$ |
| **Total do quadro** | **1,200 s (57.600 amostras)** | **1,200 s (57.600 amostras)** | — |

Em ambos os perfis, a duração de cada símbolo é definida por:

$$T_{\text{simbolo}} = \frac{1{,}200 - (0{,}200 + 0{,}020 + 0{,}100 + T_{\text{tom}})}{15}$$

com $T_{\text{tom}} = 0$ no perfil padrão ($T_{\text{simbolo}} \approx 58{,}667$ ms, exatamente 2.816 amostras) e $T_{\text{tom}} = 0{,}200$ s no perfil com tom ($T_{\text{simbolo}} \approx 45{,}333$ ms, exatamente 2.176 amostras).

---

## 3. Conjunto harmônico $H_{16}$ e endereçamento

Os endereços de sensores pertencem ao conjunto harmônico $H_{16}$ (conjunto harmônico de ordem 16), definido pela forma retangular:

$$H_{16} = \left\{ \frac{a}{b} \;\middle|\; a, b \in \mathbb{Z},\; 1 \le a \le 16,\; 1 \le b \le 16,\; \operatorname{mdc}(a, b) = 1 \right\}$$

onde $\operatorname{mdc}(a, b)$ é o máximo divisor comum entre $a$ e $b$. O conjunto $H_{16}$ possui exatamente **159 razões** distintas.

Para indexação no Elo v2, a lista `RAZOES` contém as 159 frações irredutíveis de $H_{16}$ em ordem estritamente crescente de valor numérico ($a_1/b_1 < a_2/b_2 \iff a_1 b_2 < a_2 b_1$):

- índice `0`: `1/16` (0,0625);
- índice `79`: `1/1` (1,0);
- índice `158`: `16/1` (16,0).

A tabela completa dos 159 índices consta no **Apêndice A**.

### 3.1 Galhos na árvore de Stern-Brocot (para o perfil com tom de valor)

As mesmas 159 razões correspondem aos nós da árvore de Stern-Brocot com $\max(a, b) \le 16$:

1. Comece na raiz com limite esquerdo $(e_a, e_b) = (0, 1)$ e limite direito $(d_a, d_b) = (1, 0)$.
2. Calcule o mediador $(m_a, m_b) = (e_a + d_a,\; e_b + d_b)$. Se $\max(m_a, m_b) > 16$, pare esse ramo.
3. O nó $m_a / m_b$ ocupa o **galho** (intervalo aberto) $(e_a / e_b,\; d_a / d_b)$, sem limite superior quando $d_b = 0$.
4. O filho esquerdo (`E`) herda os limites $(e_a, e_b)$ e $(m_a, m_b)$; o filho direito (`D`) herda $(m_a, m_b)$ e $(d_a, d_b)$.

As 16 razões inteiras de $H_{16}$ (`1/1`, `2/1`, ..., `16/1`) têm $d_b = 0$ (sem limite superior finito). Elas são endereços válidos no bloco simbólico de 14 bits, mas **não podem ser usadas como sensores no perfil com tom de valor** (o carregador de plano recusa qualquer sensor cujo galho não tenha limite superior finito). No plano público de sensores, cada porto tem dois filhos com galhos limitados: o filho esquerdo (`E`) representa temperatura ($-20$ a $+60\,^\circ\text{C}$) e o filho direito (`D`) representa vento ($0$ a $80$ nós).

---

## 4. Alfabeto de 16 razões

Cada um dos 15 símbolos do quadro é um inteiro $s \in \{0, 1, \dots, 15\}$ (4 bits, com o MSB — *Most Significant Bit*, bit mais significativo — primeiro). O modulador mapeia $s$ para uma das 16 razões de $H_{16}$ entre $1/2$ e $5/2$, escolhidas com afastamento mínimo de $1/8$ (300 Hz em $f_0 = 2.400$ Hz):

| Símbolo $s$ | 4 bits (MSB primeiro) | Razão $a/b$ | Valor decimal | Frequência em $f_0 = 2.400$ Hz |
| ---: | :---: | :---: | ---: | ---: |
| 0 | `0000` | `1/2` | 0,500000 | 1.200,000 Hz |
| 1 | `0001` | `5/8` | 0,625000 | 1.500,000 Hz |
| 2 | `0010` | `3/4` | 0,750000 | 1.800,000 Hz |
| 3 | `0011` | `7/8` | 0,875000 | 2.100,000 Hz |
| 4 | `0100` | `1/1` | 1,000000 | 2.400,000 Hz |
| 5 | `0101` | `9/8` | 1,125000 | 2.700,000 Hz |
| 6 | `0110` | `5/4` | 1,250000 | 3.000,000 Hz |
| 7 | `0111` | `11/8` | 1,375000 | 3.300,000 Hz |
| 8 | `1000` | `3/2` | 1,500000 | 3.600,000 Hz |
| 9 | `1001` | `13/8` | 1,625000 | 3.900,000 Hz |
| 10 | `1010` | `7/4` | 1,750000 | 4.200,000 Hz |
| 11 | `1011` | `15/8` | 1,875000 | 4.500,000 Hz |
| 12 | `1100` | `2/1` | 2,000000 | 4.800,000 Hz |
| 13 | `1101` | `15/7` | 2,142857 | 5.142,857 Hz |
| 14 | `1110` | `16/7` | 2,285714 | 5.485,714 Hz |
| 15 | `1111` | `5/2` | 2,500000 | 6.000,000 Hz |

---

## 5. Estrutura binária da mensagem (52 bits = 13 símbolos)

Uma mensagem Elo v2 carrega três informações, com validação estrita de tipo (valores booleanos não são aceitos como inteiros em linguagens onde `bool` deriva de `int`):

- `razao`: uma das 159 frações racionais irredutíveis de $H_{16}$ (índice `indice` de `0` a `158`);
- `passo`: valor inteiro deslocado (`valor - minimo`), de `0` a `80` (total de `VALORES = 81` níveis, de 1 em 1; a leitura de entrada no transmissor deve ser inteira);
- `minuto_unix`: instante da observação em minutos inteiros desde `1970-01-01T00:00Z` em UTC (Coordinated Universal Time, tempo universal coordenado).

### 5.1 Ordem dos bits

Todos os inteiros são convertidos em bits na ordem **MSB** (Most Significant Bit, bit mais significativo) primeiro (*big-endian*). Para um inteiro não negativo $v$ em $n$ bits, o bit na posição $j$ ($0 \le j < n$) é:

$$b_j = \left\lfloor \frac{v}{2^{n - 1 - j}} \right\rfloor \bmod 2$$

A operação inversa reconstrói $v = \sum_{j=0}^{n-1} b_j \cdot 2^{n - 1 - j}$.

### 5.2 Campos do bloco de 52 bits

| Posição dos bits | Largura | Campo | Definição | Faixa válida no Elo v2 |
| --- | ---: | --- | --- | --- |
| `0..13` | 14 bits | Endereço e valor (`codigo`) | `codigo = indice * 81 + passo` | `0` a `12.878` |
| `14..35` | 22 bits | Minuto relativo (`delta_minuto`) | `delta_minuto = minuto_unix - 29.934.720` | `0` a `4.194.303` |
| `36..51` | 16 bits | Verificação (`crc16`) | CRC-16/CCITT-FALSE sobre os bits `0..35` | `0x0000` a `0xFFFF` |

Os 36 primeiros bits (`bits[0..35]`) formam o **corpo** da mensagem. Os 16 bits do CRC são anexados logo após o corpo, formando `todos` com exatamente 52 bits (`bits[0..51]`).

### 5.3 Campo de 14 bits e códigos reservados

Com `159` endereços em $H_{16}$ e `81` passos possíveis (`0..80`):

- O maior código válido é `158 * 81 + 80 = 12.878`.
- Na decodificação, recuperam-se `indice = codigo // 81` (divisão inteira) e `passo = codigo % 81` (resto).
- **Códigos reservados (`12.879` a `16.383`):** os 3.505 valores livres do campo de 14 bits (`12.879 <= codigo <= 16.383`, equivalentes a `indice >= 159`) são **declarados reservados para tipo de quadro e versão futuros**. Um codificador Elo v2 nunca emite esses valores. Um decodificador Elo v2 **deve recusar** qualquer quadro com `codigo >= 12.879`, mesmo quando a correção de erro e o CRC-16 passarem.

### 5.4 Campo de 22 bits de minuto

- **Época (`EPOCA`):** `29.934.720` minutos Unix, equivalente a `2026-12-01T00:00Z` (`1.796.083.200` segundos Unix).
- **Limite inferior:** `delta_minuto = 0` (`minuto_unix = 29.934.720`, `2026-12-01T00:00Z`).
- **Limite superior:** `delta_minuto = 4.194.303` ($2^{22} - 1$; `minuto_unix = 34.129.023`, `2034-11-21T17:03Z`).
- Qualquer `minuto_unix` fora do intervalo fechado `[29.934.720, 34.129.023]` deve ser recusado na codificação.

### 5.5 Agrupamento em 13 símbolos de dados

Os 52 bits (`todos[0..51]`) são divididos em 13 grupos consecutivos de 4 bits. Cada símbolo $d_k$ ($0 \le k \le 12$) é lido MSB primeiro:

$$d_k = 8 \cdot \text{todos}[4k] + 4 \cdot \text{todos}[4k+1] + 2 \cdot \text{todos}[4k+2] + \text{todos}[4k+3]$$

Mapa de alinhamento dos símbolos:

- `d_0`, `d_1`, `d_2`: 12 bits mais significativos de `codigo` (bits `0..11`).
- `d_3`: 2 bits menos significativos de `codigo` (bits `12..13`) nos 2 bits altos, seguidos pelos 2 bits mais significativos de `delta_minuto` (bits `14..15`) nos 2 bits baixos.
- `d_4..d_8`: 20 bits menos significativos de `delta_minuto` (bits `16..35`).
- `d_9..d_12`: 16 bits do CRC-16 (bits `36..51`), do quarteto mais significativo para o menos significativo.

---

## 6. CRC-16

O Elo v2 usa o algoritmo **CRC-16/CCITT-FALSE** (CCITT: *Comité Consultatif International Téléphonique et Télégraphique*, comitê internacional de telegrafia e telefonia), calculado **bit a bit** sobre os **36 bits** do corpo.

| Parâmetro | Valor |
| --- | --- |
| Largura | 16 bits |
| Polinômio | `0x1021` ($x^{16} + x^{12} + x^5 + 1$) |
| Valor inicial | `0xFFFF` |
| Reflexão da entrada | Não (MSB primeiro, na ordem `bits[0]` até `bits[35]`) |
| Reflexão da saída | Não |
| XOR (Exclusive OR, ou-exclusivo) final | `0x0000` |
| Valor de conferência | `0x29B1` para os 72 bits da cadeia ASCII (American Standard Code for Information Interchange, código padrão americano para intercâmbio de informações) `"123456789"`, MSB primeiro por byte |

> **Atenção:** o corpo tem 36 bits, que **não** é múltiplo de 8 bits. Não use bibliotecas de CRC orientadas a bytes preenchendo zeros antes ou depois, pois isso altera o resultado.

Algoritmo normativo:

```text
crc <- 0xFFFF
para cada bit em corpo (36 bits, do índice 0 ao 35):
    topo <- (crc >> 15) & 1
    crc  <- (crc << 1) & 0xFFFF
    se (topo XOR bit) == 1:
        crc <- crc XOR 0x1021
retorne crc
```

**Aviso:** o CRC detecta erros acidentais de transmissão, mas **não autentica a mensagem**. Qualquer parte capaz de montar um quadro pode recalcular um CRC válido para uma mensagem forjada.

---

## 7. Correção de erros Reed-Solomon (15, 13) em $GF(16)$

Aos 13 símbolos de dados $(d_0, \dots, d_{12})$ são anexados 2 símbolos de paridade $(p, q)$ de um código RS (Reed-Solomon, código corretor de erros Reed-Solomon) sistemático $(15, 13)$ sobre o corpo finito $GF(16)$ (Galois Field, corpo finito de Galois com 16 elementos).

### 7.1 Aritmética em $GF(16)$

- Os 16 elementos são representados pelos inteiros `0` a `15`.
- **Adição e subtração:** operação XOR bit a bit (`a ^ b`).
- **Polinômio primitivo:** $p(x) = x^4 + x + 1$, representado em binário por `0b10011` (`0x13` = `19`).
- **Elemento primitivo (gerador):** $\alpha = 2$ (`0b0010`).
- **Potências $\text{EXP}[i] = \alpha^i$ ($0 \le i \le 14$):** comece com $\text{EXP}[0] = 1$; para cada passo seguinte, desloque 1 bit à esquerda (`d = anterior << 1`) e, se `d & 16` for não nulo, aplique `d ^ 0b10011`.

| $i$ | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| $\text{EXP}[i] = \alpha^i$ | 1 | 2 | 4 | 8 | 3 | 6 | 12 | 11 | 5 | 10 | 7 | 14 | 15 | 13 | 9 |

Tabela inversa $\text{LOG}[x] = i$ tal que $\alpha^i = x$ (definida para $1 \le x \le 15$):

| $x$ | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| $\text{LOG}[x]$ | 0 | 1 | 4 | 2 | 8 | 5 | 10 | 3 | 14 | 9 | 7 | 6 | 13 | 11 | 12 |

**Multiplicação em $GF(16)$:**

$$a \otimes b = \begin{cases} 0 & \text{se } a = 0 \text{ ou } b = 0 \\ \text{EXP}\big[(\text{LOG}[a] + \text{LOG}[b]) \bmod 15\big] & \text{caso contrário} \end{cases}$$

### 7.2 Posições, síndromes e geração da paridade (`proteger`)

A palavra-código tem 15 símbolos $c = (c_0, c_1, \dots, c_{14})$:

- $c_0, \dots, c_{12}$ são os 13 símbolos de dados, na mesma ordem da Seção 5.5;
- $c_{13} = p$ e $c_{14} = q$ são os 2 símbolos de paridade, **no final** da palavra-código.

Cada posição $i \in \{0, 1, \dots, 14\}$ usa o localizador $\alpha^i = \text{EXP}[i]$ em **ordem crescente de índice** ($i = 0$ tem peso $\alpha^0 = 1$; $i = 14$ tem peso $\alpha^{14} = 9$). As duas síndromes de qualquer sequência $(x_0, \dots, x_{m-1})$ são:

$$S_0 = \bigoplus_{i=0}^{m-1} x_i, \qquad S_1 = \bigoplus_{i=0}^{m-1} \left( x_i \otimes \text{EXP}[i] \right)$$

Toda palavra-código válida de 15 símbolos satisfaz $S_0(c) = 0$ e $S_1(c) = 0$.

Para codificar os 13 símbolos de dados $(d_0, \dots, d_{12})$:

1. Calcule as síndromes parciais $S_0^{(d)}$ e $S_1^{(d)}$ para $i = 0 \dots 12$.
2. Resolva o sistema linear $p \oplus q = S_0^{(d)}$ e $(a \otimes p) \oplus (b \otimes q) = S_1^{(d)}$, onde $a = \text{EXP}[13] = 13$ e $b = \text{EXP}[14] = 9$:
   - Note que $a \oplus b = 13 \oplus 9 = 4 = \alpha^2$, cujo inverso multiplicativo em $GF(16)$ é $\text{EXP}[(-2) \bmod 15] = \text{EXP}[13] = 13$.
   - Portanto:
     $$q = \left( S_1^{(d)} \oplus (13 \otimes S_0^{(d)}) \right) \otimes 13$$
     $$p = S_0^{(d)} \oplus q$$
3. Retorne a palavra-código de 15 símbolos $[d_0, \dots, d_{12}, p, q]$.

### 7.3 Regra de correção e verificação (`corrigir` + CRC-16)

Ao receber uma sequência $r = (r_0, \dots, r_{14})$:

1. **Validação de entrada:** recuse se o comprimento de $r$ for diferente de 15 ou se algum símbolo não for inteiro em $[0, 15]$.
2. **Cálculo de síndromes:** calcule $S_0$ e $S_1$ sobre os 15 símbolos $r_0, \dots, r_{14}$.
3. **Sem erro:** se $S_0 = 0$ e $S_1 = 0$, extraia os 13 símbolos de dados $c_0 \dots c_{12} = r_0 \dots r_{12}$.
4. **Erro múltiplo evidente:** se exatamente uma das síndromes for zero ($(S_0 = 0) \ne (S_1 = 0)$), um único símbolo errado não pode produzir esse estado; **recuse imediatamente**.
5. **Tentativa de correção de 1 símbolo:** se $S_0 \ne 0$ e $S_1 \ne 0$:
   - Calcule a posição $\text{onde} = (\text{LOG}[S_1] - \text{LOG}[S_0]) \bmod 15$ (sempre em `0..14`; em linguagens onde `%` preserva sinal negativo, use `(LOG[S1] - LOG[S0] + 15) % 15`).
   - Corrija o símbolo nessa posição: $r'_{\text{onde}} = r_{\text{onde}} \oplus S_0$ (se `onde` for 13 ou 14, o erro estava na paridade e os 13 símbolos de dados não mudam).
   - Extraia os 13 primeiros símbolos $c_0 \dots c_{12} = r'_0 \dots r'_{12}$.
6. **Verificação pelo CRC-16:** converta $c_0 \dots c_{12}$ em 52 bits (MSB primeiro), separe os 36 bits de `corpo` e os 16 bits de `crc_lido`, e calcule `crc16(corpo)`. Se `crc16(corpo) != crc_lido`, **recuse**.
7. **Verificação do campo de 14 bits:** calcule `codigo = inteiro(corpo[0..13])`, `indice = codigo // 81` e `passo = codigo % 81`. Se `indice >= 159` (isto é, `codigo >= 12.879`), **recuse** (código reservado).
8. **Saída:** retorne `razao = RAZOES[indice]`, `minuto_unix = inteiro(corpo[14..35]) + 29.934.720` e `passo`.

### 7.4 Garantias e limites da proteção RS + CRC

- **1 símbolo errado:** qualquer erro em 1 único símbolo (entre os 15, dados ou paridade) é sempre corrigido e validado pelo CRC-16.
- **2 símbolos errados:** sempre recusados. Como o código RS(15, 13) tem distância mínima 3, dois erros podem ser rejeitados já pelas síndromes ou sofrer correção incorreta para uma palavra-código RS à distância de Hamming 3 da original. A verificação exaustiva de todas as 6.825 palavras-código RS(15, 13) não nulas de peso 3, combinada à linearidade de RS e CRC-16 sobre $GF(2)$, demonstra que nenhuma delas preserva o CRC-16/CCITT-FALSE.
- **3 ou mais símbolos errados:** não há garantia determinística; a rejeição depende das síndromes e dos 16 bits do CRC.

---

## 8. Modulação de áudio

Todos os cálculos de geração de onda usam ponto flutuante IEEE 754 (Institute of Electrical and Electronics Engineers, Instituto de Engenheiros Eletricistas e Eletrônicos) de precisão dupla (`float64`). Cada segmento de onda começa em fase zero (não há continuidade de fase entre segmentos). Pequenas diferenças de arredondamento em funções trigonométricas (ordem de $10^{-15}$ a $10^{-13}$ em `float64`) são esperadas entre bibliotecas matemáticas; por isso, os vetores de teste de áudio usam pontos de controle com tolerância declarada ($10^{-6}$ em `float64`), e não hash de bytes das amostras.

### 8.1 Envelope de cosseno elevado

Para um segmento com $N \ge 288$ amostras (condição satisfeita por todos os segmentos do quadro) e rampa fixa $R = \lfloor 0{,}003 \cdot 48.000 \rfloor = 144$ amostras:

$$\text{env}[i] = \begin{cases}
0{,}5 - 0{,}5 \cdot \cos\!\left(\dfrac{\pi \cdot i}{144}\right) & 0 \le i < 144 \\[6pt]
1{,}0 & 144 \le i < N - 144 \\[6pt]
\text{env}[N - 1 - i] & N - 144 \le i < N
\end{cases}$$

Observe que $\text{env}[0] = 0$ e $\text{env}[N - 1] = 0$.

### 8.2 Varredura descendente (`varredura`)

A varredura linear desce de $f_1 = 5.000{,}0$ Hz até $f_2 = 1.000{,}0$ Hz em $T = 0{,}200$ s. Para um fator de escala `escala` (igual a `1,0` na transmissão):

- Número de amostras: $N = \text{round}(0{,}200 \cdot \text{escala} \cdot 48.000)$ com arredondamento ao par em metades (exatamente `9.600` amostras na transmissão).
- Instante normalizado da amostra $i \in \{0, \dots, N-1\}$: $t_i = \dfrac{i}{48.000 \cdot \text{escala}}$.
- Fase instantânea:
  $$\phi_i = 2\pi \left( f_1 t_i + \frac{f_2 - f_1}{2 T} t_i^2 \right)$$
- Amostra: $w[i] = \sin(\phi_i) \cdot \text{env}[i]$.

### 8.3 Gerador de tom (`tom`)

Para frequência $f$ (em Hz) e contagem exata de amostras $N$ (equivalente a $\text{round}(d \cdot 48.000)$ com arredondamento ao par — nunca truncamento, pois `(0,880 / 15) * 48.000` em `float64` resulta em `2815,9999999999995`):

- Amostra $i \in \{0, \dots, N-1\}$:
  $$y[i] = \sin\!\left(\frac{2\pi \cdot f \cdot i}{48.000}\right) \cdot \text{env}[i]$$

### 8.4 Montagem do quadro

Dado `Mensagem(razao, minuto_unix, passo)`, a razão do tom de valor `razao_valor` e o perfil (`com_tom`):

1. Gere `simbolos = codificar(mensagem)` (15 inteiros em `0..15`).
2. Se `com_tom = verdadeiro`, valide que `razao_valor` foi fornecido, é finito, estritamente positivo e abaixo do limite de Nyquist ($0 < r_{\text{valor}} < f_s / (2 f_0) = 10{,}0$). Se `com_tom = falso`, `razao_valor` é ignorado.
3. Concatene na ordem as contagens normativas de amostras:
   - `varredura(1.0)`: `9.600` amostras;
   - pausa: `960` zeros (`0,0`);
   - piloto: `tom(2400.0, N=4800)` (`4.800` amostras);
   - se `com_tom = verdadeiro`: `tom(2400.0 * razao_valor, N=9600)` (`9.600` amostras);
   - para $k = 0 \dots 14$: `tom(2400.0 * ALFABETO[simbolos[k]], N_sim)`, com `N_sim = 2816` (`com_tom = falso`) ou `N_sim = 2176` (`com_tom = verdadeiro`).
4. Multiplique todas as `57.600` amostras pela amplitude global `0,5`.

Quando vários quadros são gravados em um único arquivo de áudio, insere-se `2.880` amostras de silêncio (`0,060` s) antes do primeiro quadro e após cada quadro.

---

## 9. Perfil opcional com tom de valor (`com_tom`)

O perfil `com_tom = verdadeiro` inclui um tom contínuo de 200 ms entre o piloto e os 15 símbolos, reduzindo cada símbolo de 2.816 para 2.176 amostras para manter o quadro em 1,200 s.

### 9.1 Mapeamento valor ↔ razão

Seja $(lo, hi)$ o galho aberto e limitado ($hi < \infty$) do sensor na árvore de Stern-Brocot, $[\text{minimo}, \text{maximo}]$ a faixa da grandeza e `GUARDA = 0,10` (10% livres em cada extremidade do galho).

- **Transmissor** (recusa se `valor < minimo` ou `valor > maximo`; o bloco de dados exige `valor` inteiro para formar `passo = valor - minimo`; no código de referência `nautam_elo/v2/transmitir.py`, valores fracionários são rejeitados antes pela validação da fonte, e chamadas diretas truncam `passo` com `int(valor - minimo)`):
  $$\text{pos} = 0{,}10 + 0{,}80 \cdot \frac{\text{valor} - \text{minimo}}{\text{maximo} - \text{minimo}}$$
  $$r_{\text{valor}} = lo + (hi - lo) \cdot \text{pos}$$
- **Receptor** (inverso):
  $$\text{pos} = \frac{(r_{\text{medida}} - lo)/(hi - lo) - 0{,}10}{0{,}80}$$
  $$\text{valor}_{\text{tom}} = \text{minimo} + \text{pos} \cdot (\text{maximo} - \text{minimo})$$

### 9.2 Papel informativo (sem veto) e acordo fora de banda

Diferentemente do Elo v1, no Elo v2 o tom de valor **não veta** uma mensagem aprovada pelo CRC-16. O receptor calcula o indicador booleano `tom_confirma`, que é verdadeiro se e somente se:

1. a razão medida $r_{\text{medida}}$ cair estritamente dentro do galho $(lo, hi)$ do mesmo sensor indicado nos dados; e
2. $|\text{valor}_{\text{tom}} - \text{valor}_{\text{dados}}| \le 1{,}0$ (na unidade da grandeza, °C ou nó).

Não existe sinalização dentro do quadro indicando qual perfil foi usado. Transmissor e receptor devem concordar fora de banda se o quadro usa `com_tom = falso` ou `com_tom = verdadeiro`. Um receptor configurado com o perfil oposto não alinha corretamente os símbolos e recusa o quadro.

---

## 10. Demodulação e tolerância de relógio

Esta seção documenta o receptor de referência do Elo v2 para garantir interoperabilidade sob desvio de taxa de amostragem. Na leitura de arquivos WAV, o receptor exige `48.000` Hz e `16` bits por amostra; caso o arquivo possua mais de um canal, faz a média aritmética dos canais antes da demodulação.

- **Tolerância nominal de relógio:** até **$\pm 1\%$** de diferença entre os relógios de transmissor e receptor (fator de escala `escala` no intervalo $[0{,}99;\; 1{,}01]$, onde `escala > 1` indica sinal recebido esticado no tempo e deslocado para frequências mais baixas).
- **Localização da varredura:**
  - Áudios com menos de $\lfloor 1{,}200 \cdot 0{,}985 \cdot 48.000 \rfloor = 56.736$ amostras são ignorados (nenhum quadro detectado).
  - O receptor testa um banco de 7 escalas: `(1.0, 0.996, 1.004, 0.992, 1.008, 0.988, 1.012)`.
  - Seja `maior = round(0,200 * 1,012 * 48.000) + 1 = 9.716` e `util = len(audio) - maior + 1`. Para cada escala, normaliza-se o gabarito `g = varredura(escala)` pela norma euclidiana (`g / ||g||_2`, sem remoção de componente contínua) e calcula-se a correlação cruzada válida nos índices $0 \le i < \text{util}$ (onde $i$ é o índice da primeira amostra do quadro):
    $$\text{nota}[i] = \frac{\left|\sum_{m=0}^{|g|-1} \text{audio}[i + m] \cdot g[m]\right|}{\sqrt{\max\!\left(\sum_{m=0}^{|g|-1} \text{audio}[i + m]^2,\; 10^{-9}\right)}}$$
    Retém-se em cada posição $i$ a maior pontuação entre as 7 escalas e a escala correspondente.
  - O limiar de detecção é `LIMIAR = 0,055` (cerca de 5,4 desvios-padrão no ruído branco puro em 9.600 amostras).
  - A seleção de quadros é iterativa: encontra-se o máximo global `i = argmax(nota)`; se `nota[i] < 0,055`, encerra-se; caso contrário, registra-se `(i, escala_vencedora)` e zera-se o intervalo semiaberto `[max(0, i - 57.600), i + 57.600)`. Por isso, em transmissões contínuas com desvios de até $-1\%$, recomenda-se manter o silêncio entre quadros de 60 ms (`(1,200 + 0,060) * 0,99 = 1,2474 s > 1,200 s`).
- **Recorte de janelas de tempo:** para um deslocamento $t$ e duração $d$ em segundos a partir de `inicio`, o receptor extrai a fatia `audio[max(0, ini) : ini + int(d * 48.000)]`, onde `ini = inicio + int(t * 48.000)` (truncamento para inteiro).
- **Estimativa fina do piloto:**
  - Com o início `inicio` e a escala grosseira `escala_0` do localizador, toma-se a janela do piloto em `t = (0,200 + 0,020) * escala_0 + 0,004` s, com duração fixa `d = 0,100 - 0,008 = 0,092` s (intencionalmente sem multiplicar `0,100` por `escala_0`, mantendo margem de 4 ms que absorve desvios até $\pm 1{,}2\%$).
  - Multiplica-se o trecho pela janela de Hann simétrica ($w[n] = 0{,}5 - 0{,}5 \cos(2\pi n / (L - 1))$) e calcula-se a FFT (Fast Fourier Transform, transformada rápida de Fourier) real de $N_{\text{FFT}} = 2^{18} = 262.144$ pontos.
  - Procura-se o índice de pico $i$ no intervalo de índices `[max(1, int(lo * N_FFT / 48.000)), ceil(hi * N_FFT / 48.000)]` para `[lo, hi] = [0,994 * f_c, 1,006 * f_c]`, com $f_c = 2.400 / \text{escala}_0$.
  - Refina-se a frequência por interpolação parabólica logarítmica sobre os três pontos $(a, b, c) = \ln(\text{esp}[i-1 : i+2] + 10^{-30})$: $\delta = 0{,}5 (a - c) / (a - 2b + c)$ (ou $0$ se o denominador for zero), resultando em $f_{\text{piloto}} = (i + \delta) \cdot 48.000 / 2^{18}$.
  - A escala fina passa a ser $\text{escala} = 2.400 / f_{\text{piloto}}$.
- **Leitura do tom de valor (se `com_tom = verdadeiro`):**
  - Janela em `t = (0,200 + 0,020 + 0,100) * escala + 0,004` s, com duração `d = 0,200 * escala - 0,008` s.
  - Busca o pico espectral (mesma janela de Hann, FFT de $2^{18}$ pontos e interpolação parabólica) na faixa global dos sensores do plano ativo multiplicada por $f_{\text{piloto}}$, definida por `faixa_global = (min(lo), max(hi))` sobre todos os sensores do plano (no plano público de 24 sensores, `(0,0; 5,0)`, isto é, `0` a `5 * f_piloto`), e divide a frequência de pico por $f_{\text{piloto}}$.
- **Decisão dos 15 símbolos:**
  - A região de símbolos começa em $t_{\text{sim}} = (0{,}320 + T_{\text{tom}}) \cdot \text{escala}$, com duração de símbolo $d_{\text{eff}} = T_{\text{simbolo}} \cdot \text{escala}$.
  - Para cada símbolo $k \in \{0, \dots, 14\}$, extrai-se o trecho a partir de $t_{\text{sim}} + k \cdot d_{\text{eff}} + 0{,}003$ s, com duração $d_{\text{eff}} - 0{,}006$ s (descartando a rampa de 3 ms de cada lado).
  - Se o trecho tiver menos que $0{,}75 \cdot T_{\text{simbolo}} \cdot 48.000$ amostras, o quadro é recusado como cortado.
  - Sem janela adicional (janela retangular), calcula-se a DFT (Discrete Fourier Transform, transformada discreta de Fourier) em ponto único para cada uma das 16 frequências $f_s = \text{ALFABETO}[s] \cdot f_{\text{piloto}}$:
    $$E(s) = \left| \sum_{n=0}^{L-1} \text{trecho}[n] \cdot e^{-j 2\pi f_s n / 48.000} \right|$$
    e escolhe-se o índice $s \in \{0, \dots, 15\}$ de maior magnitude $E(s)$.

---

## 11. Regras de recusa (resumo)

Um implementador conforme deve recusar o quadro ou a entrada (lançando erro ou retornando falha explícita, conforme o idioma da biblioteca; em Python, `ValueError`) em todas as condições abaixo:

| Etapa | Condição de recusa |
| --- | --- |
| Codificação | `razao` não pertence às 159 frações irredutíveis de $H_{16}$ |
| Codificação | `passo` não é inteiro estrito no intervalo `[0, 80]` |
| Codificação | `minuto_unix` não é inteiro estrito no intervalo `[29.934.720, 34.129.023]` |
| Modulação (com tom) | `valor` fora da faixa `[minimo, maximo]` da grandeza, sensor com galho sem limite superior ($d_b = 0$), ou `razao_valor` ausente, não finito, $\le 0$ ou $\ge 10{,}0$ |
| Decodificação de símbolos | Quantidade de símbolos diferente de 15 |
| Decodificação de símbolos | Algum símbolo não é inteiro estrito no intervalo `[0, 15]` |
| Decodificação de símbolos | Apenas uma entre $S_0$ e $S_1$ é nula (erro múltiplo evidente) |
| Decodificação de símbolos | CRC-16 do corpo de 36 bits (após eventual correção RS) diverge dos 16 bits lidos |
| Decodificação de símbolos | Campo de 14 bits `codigo >= 12.879` (códigos `12.879..16.383`, reservados para tipo e versão futuros) |
| Recepção de áudio | Arquivo WAV com taxa diferente de 48.000 Hz ou largura diferente de 16 bits |
| Recepção de áudio | Áudio menor que `56.736` amostras ou correlação máxima abaixo de `0,055` |
| Recepção de áudio | Trecho de símbolo menor que `0,75 * dur_simbolo * 48.000` amostras (quadro cortado) |
| Camada de aplicação | Endereço `razao` válido em $H_{16}$, mas ausente do plano de sensores ativo |

> **Nota sobre a implementação de referência em Python (`nautam_elo/v2/formato.py`):** o receptor de referência já recusa corretamente todos os códigos reservados (`12.879..16.383`), síndromes inválidas e CRC incorreto. Contudo, na versão analisada, `decodificar()` e `corrigir()` não validam explicitamente `len(simbolos) == 15` nem `0 <= s <= 15` antes de calcular as síndromes (o que pode aceitar listas truncadas quando a paridade é `[0, 0]` ou lançar `IndexError`/`KeyError` em vez de `ValueError`). Esse comportamento é registrado como defeito conhecido; implementações novas devem aplicar rigorosamente todas as validações da tabela acima.

---

## 12. Exemplo resolvido passo a passo

Considere uma leitura real de temperatura do porto do Rio de Janeiro (`SBRJ`, Brasil):

- Endereço: `razao = 9/11` (filho esquerdo de `5/6`, galho aberto `(4/5, 5/6)`).
- Grandeza: temperatura (`minimo = -20 °C`, `maximo = 60 °C`).
- Valor medido: `28 °C` → `passo = 28 - (-20) = 48`.
- Horário: `2026-12-22T10:00Z` → `minuto_unix = 29.965.560`.

### Passo 1 — Campo de 14 bits (endereço e valor)

1. Na lista ordenada `RAZOES` (Apêndice A), `9/11` está no índice `65`.
2. `codigo = 65 * 81 + 48 = 5.265 + 48 = 5.313` (`0x14C1`).
3. Em 14 bits (MSB primeiro): `01010011000001`.

### Passo 2 — Campo de 22 bits (minuto relativo)

1. `delta_minuto = 29.965.560 - 29.934.720 = 30.840` (`0x007878`).
2. Em 22 bits (MSB primeiro): `0000000111100001111000`.

### Passo 3 — Corpo de 36 bits e CRC-16

1. Concatenando os dois campos:
   `corpo = 010100110000010000000111100001111000` (36 bits).
2. Aplicando CRC-16/CCITT-FALSE bit a bit sobre esses 36 bits:
   `crc = 41.332` (`0xA174`), em 16 bits: `1010000101110100`.
3. Concatenando `corpo + crc` (52 bits):
   `todos = 0101 0011 0000 0100 0000 0111 1000 0111 1000 1010 0001 0111 0100`.

### Passo 4 — 13 símbolos de dados

Convertendo cada bloco de 4 bits (MSB primeiro):

```text
dados = [5, 3, 0, 4, 0, 7, 8, 7, 8, 10, 1, 7, 4]
```

### Passo 5 — Paridade Reed-Solomon (15, 13) em $GF(16)$

1. Síndrome $S_0^{(d)}$ (XOR dos 13 símbolos):
   `5 ^ 3 ^ 0 ^ 4 ^ 0 ^ 7 ^ 8 ^ 7 ^ 8 ^ 10 ^ 1 ^ 7 ^ 4 = 10`.
2. Síndrome $S_1^{(d)}$ (XOR de $d_i \otimes \text{EXP}[i]$ para $i = 0 \dots 12$):
   - $5\otimes 1 = 5$, $3\otimes 2 = 6$, $0\otimes 4 = 0$, $4\otimes 8 = 6$, $0\otimes 3 = 0$, $7\otimes 6 = 1$, $8\otimes 12 = 15$, $7\otimes 11 = 15$, $8\otimes 5 = 14$, $10\otimes 10 = 9$, $1\otimes 7 = 7$, $7\otimes 14 = 12$, $4\otimes 15 = 11$.
   - XOR total: `5 ^ 6 ^ 0 ^ 6 ^ 0 ^ 1 ^ 15 ^ 15 ^ 14 ^ 9 ^ 7 ^ 12 ^ 11 = 14`.
3. Paridade com $a = \text{EXP}[13] = 13$ e $(a \oplus b)^{-1} = 13$:
   - $13 \otimes S_0^{(d)} = 13 \otimes 10 = \text{EXP}[(13 + 9) \bmod 15] = \text{EXP}[7] = 11$.
   - $S_1^{(d)} \oplus 11 = 14 \oplus 11 = 5$.
   - $q = 5 \otimes 13 = \text{EXP}[(8 + 13) \bmod 15] = \text{EXP}[6] = 12$.
   - $p = S_0^{(d)} \oplus q = 10 \oplus 12 = 6$.
4. Palavra-código final de 15 símbolos:

```text
simbolos = [5, 3, 0, 4, 0, 7, 8, 7, 8, 10, 1, 7, 4, 6, 12]
```

Conferência: $S_0(\text{simbolos}) = 10 \oplus 6 \oplus 12 = 0$ e $S_1(\text{simbolos}) = 14 \oplus (6 \otimes 13) \oplus (12 \otimes 9) = 14 \oplus 4 \oplus 10 = 0$.

### Passo 6 — Frequências dos tons no modulador ($f_0 = 2.400$ Hz)

- Varredura: `5.000 Hz → 1.000 Hz` (200 ms, 9.600 amostras).
- Pausa: silêncio (20 ms, 960 amostras).
- Piloto: `2.400,0 Hz` (100 ms, 4.800 amostras).
- Tom de valor (somente se `com_tom = verdadeiro`):
  - `pos = 0,10 + 0,80 * (48 / 80) = 0,58`;
  - `razao_valor = 4/5 + (5/6 - 4/5) * 0,58 = 0,8 + (1/30) * 0,58 = 0,8193333333...`;
  - Frequência: `2.400 * 0,8193333333... = 1.966,400 Hz` (200 ms, 9.600 amostras).
- 15 tons de símbolos (2.816 amostras cada no perfil padrão; 2.176 no perfil com tom):
  `[2700, 2100, 1200, 2400, 1200, 3300, 3600, 3300, 3600, 4200, 1500, 3300, 2400, 3000, 4800]` Hz
  (razões `9/8, 7/8, 1/2, 1, 1/2, 11/8, 3/2, 11/8, 3/2, 7/4, 5/8, 11/8, 1, 5/4, 2`).

### Passo 7 — Decodificação com 1 símbolo corrompido

Suponha que o ruído altere o símbolo da posição `5` de `7` para `0` (erro `e = 7`), chegando ao receptor:

```text
recebido = [5, 3, 0, 4, 0, 0, 8, 7, 8, 10, 1, 7, 4, 6, 12]
```

1. Síndromes de `recebido`:
   - $S_0 = 7$ ($\text{LOG}[7] = 10$);
   - $S_1 = 7 \otimes \text{EXP}[5] = 7 \otimes 6 = \text{EXP}[(10 + 5) \bmod 15] = \text{EXP}[0] = 1$ ($\text{LOG}[1] = 0$).
2. Como $S_0 \ne 0$ e $S_1 \ne 0$:
   - $\text{onde} = (0 - 10) \bmod 15 = 5$.
   - Correção na posição `5`: `0 ^ 7 = 7`, restaurando `[5, 3, 0, 4, 0, 7, 8, 7, 8, 10, 1, 7, 4]`.
3. Conversão dos 13 símbolos em 52 bits e verificação do CRC-16:
   - `crc16(corpo) = 0xA174`, igual aos 16 bits finais `0xA174`.
4. Extração dos campos:
   - `codigo = 5.313` (< 12.879, válido) → `indice = 5313 // 81 = 65` (`RAZOES[65] = 9/11`), `passo = 5313 % 81 = 48` (`-20 + 48 = 28 °C`).
   - `delta_minuto = 30.840` → `minuto_unix = 29.934.720 + 30.840 = 29.965.560` (`2026-12-22T10:00Z`).

---

## Apêndice A — Lista ordenada das 159 razões de $H_{16}$ (`RAZOES`)

Índices `0` a `158` em ordem estritamente crescente (`indice:numerador/denominador`):

```text
  0:1/16    1:1/15    2:1/14    3:1/13    4:1/12    5:1/11    6:1/10    7:1/9    8:1/8    9:2/15
 10:1/7   11:2/13   12:1/6   13:2/11   14:3/16   15:1/5   16:3/14   17:2/9   18:3/13   19:1/4
 20:4/15   21:3/11   22:2/7   23:3/10   24:4/13   25:5/16   26:1/3   27:5/14   28:4/11   29:3/8
 30:5/13   31:2/5   32:5/12   33:3/7   34:7/16   35:4/9   36:5/11   37:6/13   38:7/15   39:1/2
 40:8/15   41:7/13   42:6/11   43:5/9   44:9/16   45:4/7   46:7/12   47:3/5   48:8/13   49:5/8
 50:7/11   51:9/14   52:2/3   53:11/16   54:9/13   55:7/10   56:5/7   57:8/11   58:11/15   59:3/4
 60:10/13   61:7/9   62:11/14   63:4/5   64:13/16   65:9/11   66:5/6   67:11/13   68:6/7   69:13/15
 70:7/8   71:8/9   72:9/10   73:10/11   74:11/12   75:12/13   76:13/14   77:14/15   78:15/16   79:1/1
 80:16/15   81:15/14   82:14/13   83:13/12   84:12/11   85:11/10   86:10/9   87:9/8   88:8/7   89:15/13
 90:7/6   91:13/11   92:6/5   93:11/9   94:16/13   95:5/4   96:14/11   97:9/7   98:13/10   99:4/3
100:15/11  101:11/8  102:7/5  103:10/7  104:13/9  105:16/11  106:3/2  107:14/9  108:11/7  109:8/5
110:13/8  111:5/3  112:12/7  113:7/4  114:16/9  115:9/5  116:11/6  117:13/7  118:15/8  119:2/1
120:15/7  121:13/6  122:11/5  123:9/4  124:16/7  125:7/3  126:12/5  127:5/2  128:13/5  129:8/3
130:11/4  131:14/5  132:3/1  133:16/5  134:13/4  135:10/3  136:7/2  137:11/3  138:15/4  139:4/1
140:13/3  141:9/2  142:14/3  143:5/1  144:16/3  145:11/2  146:6/1  147:13/2  148:7/1  149:15/2
150:8/1  151:9/1  152:10/1  153:11/1  154:12/1  155:13/1  156:14/1  157:15/1  158:16/1
```
