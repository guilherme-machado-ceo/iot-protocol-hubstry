# Nautam Elo: escada de canais e receptor suave (experimental)

Mede em que condições as versões 1 e 2 do enlace falham, com as leituras reais
de `nautam_elo/amostras`, e compara o receptor atual da versão 2 com o receptor
suave (`nautam_elo/v2/receber_suave.py`), que lê **o mesmo quadro**.

Tudo aqui é canal emulado em software: não é teste em campo, não passou por
alto-falante, microfone nem rádio. Maturidade: TRL 3 (nível de maturidade
tecnológica 3, prova de conceito em laboratório).

```bash
python3 -m nautam_elo.canais.bancos                               # baixa só os arquivos usados
python3 -m nautam_elo.canais.escada resultado-canais.json         # 900 quadros por célula
python3 -m nautam_elo.canais.escada resultado-ensaio.json --ensaio
python3 -m nautam_elo.canais.ajuste resultado-ajuste.json         # escolha dos parâmetros
python3 -m nautam_elo.canais.aceite resultado-aceite.json         # 10 milhões de sequências por ensaio
python3 -m nautam_elo.v2.receber_suave sinal-v2.wav --agora 2026-12-22T10:30Z
```

O primeiro argumento é o arquivo de saída; os resultados versionados ficam em
`nautam_elo/canais/`. Tempos em 2 núcleos, com um fio de cálculo por processo
(`OPENBLAS_NUM_THREADS=1`): escada 48 min, ensaio 4 min, ajuste 2 min, aceite 10 min.
Os testes novos (`nautam_elo/testes/test_canais.py`) não usam rede nem os bancos.

## Canais

| Canal | O que muda |
|---|---|
| C0 | ruído branco gaussiano: a conta dos números já publicados da versão 2 |
| C1 | C0 com o relógio de quem recebe 0,3% e 1% mais rápido |
| C2 | eco sintético: caminho direto mais cauda de ruído com a mesma energia, que cai 60 dB em 0,3, 0,6 e 1,2 s |
| C3 | 8 respostas de sala medidas, do banco SLR28 |
| C4 | 12 ruídos gravados, do corpus MUSAN, no lugar do gaussiano |
| C5 | codec de voz Opus a 8, 16 e 32 kbit/s, depois do ruído gaussiano |
| C6 | C1 (0,3% e 1%, alternados), C3 e C4 juntos |

Ordem da cadeia, em todos: quadro, sala, relógio, soma do ruído, codec, receptor.

**Relação sinal-ruído (SNR)**, definição única: energia de tudo o que sai da
sala, dividida pelas 59.520 amostras do quadro de referência (1,2 s mais 20 ms
de silêncio de cada lado), sobre a potência média do ruído em toda a banda de 0
a 24 kHz, sem ponderação. É medida no ponto da soma: entrada do receptor, depois
da sala e antes do codec. É a mesma conta de `v2/comparar.py`.

Cada célula tem 900 quadros (18 leituras, 50 repetições), com intervalo de
Wilson de 95% e contagem de mensagens certas, perdidas e erradas aceitas.
Sementes: `[sensor, repetição]` no ruído gaussiano (as dos números publicados),
`[número do canal, repetição]` no eco e `[número do canal, sensor, repetição]`
no trecho de ruído gravado. A sala é a de número `repetição mod 8`; o ruído
gravado, o de número `(sensor + repetição) mod 12`.

## Resultado

Nível de ruído em que 90% das mensagens ainda chegam (quanto mais negativo,
melhor), vindo do sinal forte, por interpolação entre níveis medidos:

| Canal | v1 | v2 atual | v2 suave | Ganho do suave | Ganho mínimo | Sem ruído: v1 / v2 atual / v2 suave (%) |
|---|---|---|---|---|---|---|
| C0 ruído gaussiano | −18,09 dB | −21,18 dB | −22,41 dB | 1,23 dB | 1,03 dB | — |
| C1 relógio +0,3% | −18,08 dB | −21,28 dB | −22,27 dB | 0,99 dB | 0,81 dB | — |
| C1 relógio +1% | −14,66 dB | −21,04 dB | −21,60 dB | 0,56 dB | 0,34 dB | — |
| C2 eco 0,3 s | não atinge 90% | não atinge 90% | −14,64 dB | — | — | 26,4 / 73,3 / 97,7 |
| C2 eco 0,6 s | não atinge 90% | não atinge 90% | −13,23 dB | — | — | 37,1 / 63,8 / 98,0 |
| C2 eco 1,2 s | não atinge 90% | não atinge 90% | −14,12 dB | — | — | 39,8 / 69,7 / 97,9 |
| C3 salas medidas | não atinge 90% | não atinge 90% | não atinge 90% | — | — | 39,3 / 67,1 / 82,0 |
| C4 ruído gravado | 0,24 dB | −12,20 dB | −14,42 dB | 2,22 dB | 1,34 dB | — |
| C5 Opus 8 kbit/s | não atinge 90% | não atinge 90% | não atinge 90% | — | — | 0,0 / 16,7 / 27,8 |
| C5 Opus 16 kbit/s | −10,72 dB | −15,02 dB | −16,43 dB | 1,41 dB | 1,13 dB | 100,0 / 100,0 / 100,0 |
| C5 Opus 32 kbit/s | −13,32 dB | −17,83 dB | −19,50 dB | 1,67 dB | 1,31 dB | 100,0 / 100,0 / 100,0 |
| C6 relógio, sala e ruído gravado | não atinge 90% | não atinge 90% | não atinge 90% | — | — | 39,3 / 69,1 / 82,0 |

- "Ganho mínimo" usa o limite superior do intervalo do receptor atual e o
  inferior do suave.
- "Não atinge 90%": a taxa fica abaixo de 90% mesmo no sinal mais forte medido.
- O receptor suave ganha 1 dB ou mais em C0, C4 e C5 (16 e 32 kbit/s), e menos
  de 1 dB com relógio diferente. Nunca perdeu um quadro que o receptor atual lê.
- Nenhuma mensagem errada foi aceita em 107.100 quadros (38.700 da versão 1 e
  68.400 da versão 2).
- **O eco derruba a versão 2 mesmo com sinal forte.** Sem ruído, o receptor
  atual lê de 64% a 73% no eco sintético e 67% nas salas medidas; o suave, 98% e
  82%. Em duas das oito salas de avaliação nem o receptor suave resolve: a
  mudança necessária é no quadro (símbolos vizinhos em tons diferentes, mais
  paridade, símbolos conhecidos para medir o eco).
- A 8 kbit/s o codec entrega só até 4 kHz, e 6 dos 16 tons ficam acima disso.
- Com ruído, quebra primeiro a correção de erro (dois símbolos errados, e o
  código conserta um); com relógio 1% diferente, o início; com eco, os símbolos.
- Nas células sem ruído há quadros repetidos: 144 distintos em C3 e C6 e 18 em
  C5. Nelas o intervalo, calculado com 900, é estreito demais.

Sem ruído, por sala medida (mensagens certas; 126 ou 108 quadros por sala):

| Sala (arquivo do SLR28) | Quadros | v1 | v2 atual | v2 suave |
|---|---|---|---|---|
| `RVB2014_type1_rir_smallroom2_far_angla` | 126 | 126 | 126 | 126 |
| `RVB2014_type1_rir_mediumroom2_far_angla` | 126 | 0 | 70 | 126 |
| `RVB2014_type1_rir_largeroom2_far_angla` | 108 | 0 | 0 | 54 |
| `air_type1_air_binaural_meeting_1_5` | 108 | 30 | 102 | 108 |
| `air_type1_air_binaural_aula_carolina_1_7_90_3` | 108 | 0 | 0 | 0 |
| `air_type1_air_binaural_booth_1_3` | 108 | 84 | 108 | 108 |
| `air_type1_air_phone_corridor_hfrp` | 108 | 6 | 90 | 108 |
| `RWCP_type1_rir_cirline_e2a_imp090` | 108 | 108 | 108 | 108 |

Números em `resultado-canais.json`; ensaio de 54 quadros por célula em
`resultado-ensaio.json`.

## Receptor suave

Lê primeiro como o receptor atual. Se a mensagem não passa e quem recebe informa
a hora (`--agora`), faz até 19 tentativas extras: relógio medido no quadro
inteiro, desconto do eco do símbolo anterior, troca dos 4 símbolos menos
confiáveis pela segunda opção e apagamento, dois a dois, dos 3 menos confiáveis.
Uma tentativa extra só vale com CRC-16 (código de verificação de erro) certo,
endereço do plano e minuto entre 180 minutos antes e 10 depois da hora
informada. Sem `--agora` ele lê o mesmo que o receptor atual; a saída só tem a
mais o campo `tentativa`, sempre 0.

Os parâmetros foram escolhidos em `ajuste.py`, com 8 salas, 12 ruídos e
sementes que não entram na avaliação (`resultado-ajuste.json`).

**Aceite indevido** (`resultado-aceite.json`, 10 milhões de sequências por
ensaio, só a etapa de decisão):

| Ensaio | Sequências | Erradas aceitas pelo receptor atual | A mais pelas tentativas extras | Taxa do atual | Taxa do suave | Limite superior de 95% do suave |
|---|---|---|---|---|---|---|
| A: sequências aleatórias | 10 milhões | 12 | 0 | 1,20 por milhão | 1,20 por milhão | 2,10 por milhão |
| B: quadro real com 2 a 4 símbolos trocados, confiança sem informação | 10 milhões | 87 | 85 | 8,70 por milhão | 17,20 por milhão | 19,97 por milhão |
| C: como B, com os trocados entre os menos confiáveis | 10 milhões | 76 | 48 | 7,60 por milhão | 12,40 por milhão | 14,78 por milhão |
| D: como B, com exatamente 3 símbolos trocados | 10 milhões | 187 | 84 | 18,70 por milhão | 27,10 por milhão | 30,52 por milhão |
| E: como B, com exatamente 2 símbolos trocados | 10 milhões | 0 | 109 | 0,00 por milhão | 10,90 por milhão | 13,15 por milhão |

A maior taxa observada entre os cenários ensaiados é a do D. Isso não prova que
seja o pior caso possível: os ensaios sorteiam símbolos, sem passar por áudio, e
um canal real pode errar de outro jeito. O E mostra o custo das tentativas
extras: com 2 símbolos trocados, só elas aceitam mensagem errada.

## Bancos de áudio

Não estão no repositório. `bancos.json` registra endereço, versão, licença,
atribuição e o resumo SHA-256 de cada arquivo usado; `bancos.py` baixa só esses
arquivos para `~/.cache/nautam_elo` (ou a pasta em `NAUTAM_BANCOS`) e recusa
arquivo diferente do registrado.

| Banco | Página oficial | Licença | Uso |
|---|---|---|---|
| Room Impulse Response and Noise Database (SLR28) | https://www.openslr.org/28/ | Apache 2.0 | 16 respostas de sala medidas: 8 de ajuste, 8 de avaliação |
| MUSAN (SLR17) | https://www.openslr.org/17/ | CC BY 4.0 | 24 ruídos de `noise/free-sound`: 12 de ajuste, 12 de avaliação |

Atribuição: SLR28 reúne respostas da RWCP Sound Scene Database, do REVERB
Challenge 2014 e da Aachen Impulse Response Database; MUSAN é de David Snyder,
Guoguo Chen e Daniel Povey (2015, arXiv:1510.08484).

O código do produto usa só NumPy. Para gerar o canal C5 usa-se a biblioteca
libopus (licença BSD de 3 cláusulas), chamada por `ctypes`; sem ela, só o C5
fica indisponível. Nada sob GPL.

## Limites

- Os dois bancos estão a 16 kHz: as salas não têm resposta medida acima de
  8 kHz e o ruído gravado não tem energia acima de 8 kHz. O quadro ocupa de 1 a
  6 kHz. Só o primeiro canal de cada arquivo é usado, e cada resposta é cortada
  em 1,2 s.
- O eco sintético é ruído com queda exponencial, sem primeiras reflexões
  próprias de uma sala.
- O codec foi usado em modo de voz, a 48 kHz, um canal, blocos de 20 ms, sem
  perda de pacotes.
- O aceite indevido foi medido na etapa de decisão, com sequências sorteadas;
  não com áudio.
- O receptor suave depende de um relógio certo em quem recebe. Leitura com mais
  de 3 horas não ganha tentativa extra.
