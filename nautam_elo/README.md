# Nautam Elo

Dois programas separados. O **transmissor** lê o clima real perto de portos da
América Latina e grava um áudio. O **receptor** recebe só o áudio e devolve país,
porto, sensor, valor e hora, com verificação de erro.

```bash
pip install numpy
python3 -m nautam_elo.transmitir sinal.wav
python3 -m nautam_elo.receber sinal.wav
```

## Como a informação ocupa a árvore harmônica

- A fundamental é 2.400 Hz. As 159 razões do H16 formam uma árvore
  (Stern-Brocot, matemática do século XIX).
- **A árvore organiza o endereçamento em intervalos hierárquicos.** País, porto
  e sensor são intervalos dentro de intervalos, delimitados por razões
  harmônicas.
- **O tom de valor é contínuo.** O intervalo em que ele cai indica o sensor, e a
  posição dentro do intervalo indica o valor. A frequência transmitida
  normalmente **não** é uma das 159 razões.
- **Os 17 tons do bloco de dados, sim, são razões do H16** (um alfabeto de 16).
  Eles repetem endereço, valor e hora com CRC-16 (verificação de erro). Se os
  dois não concordam, a leitura é rejeitada.

## O que foi medido

Leituras reais; canal emulado em software com ruído branco gaussiano; 900
quadros por linha. Números completos em `resultado-comparacao.json`, refeitos com
`python3 -m nautam_elo.comparar` (cerca de 5 minutos).

Mensagem integral recuperada, com CRC conferido:

| Sinal/ruído | Harmônica | Uniforme |
|---|---|---|
| −14 dB | 99,9% | 100,0% |
| −18 dB | 92,4% | 92,2% |
| −20 dB | 41,2% | 42,7% |

Cada nível em separado, a −20 dB (sem verificação de erro, exceto o último):

| Nível | De onde vem | Harmônica | Uniforme |
|---|---|---|---|
| País | tom de valor | 94,9% | 94,9% |
| Porto | tom de valor | 94,9% | 94,9% |
| Sensor | tom de valor | 94,9% | 94,9% |
| Valor (erro de até 1 °C ou 1 nó) | tom de valor | 90,7% | 94,3% |
| Horário | bloco de dados | 66,6% | 67,3% |
| Mensagem integral | os dois, com CRC | 41,2% | 42,7% |

Erro mediano do tom de valor, a −20 dB:

| Grandeza | Harmônica | Uniforme |
|---|---|---|
| Temperatura | 0,19 °C | 0,13 °C |
| Vento | 0,20 nó | 0,13 nó |

- **Desempenho semelhante na recuperação da mensagem sob ruído gaussiano
  emulado, e pior na precisão do valor.** Não há vantagem demonstrada da série
  harmônica neste ensaio. O ensaio não mede distância de transmissão.
- Nenhum quadro errado foi aceito nesses ensaios.

### De onde vem a resistência do tom de valor

O tom de valor leva 5,42 vezes a energia de um símbolo de dados, medida nas
amostras. Os experimentos E0 a E3 separam energia, duração, quantidade de bits e
grade, com a potência do ruído fixa. Grade harmônica a −20 dB, com intervalo de
confiança de 95%:

| Condição | Sensor pelo tom | Valor pelo tom (até 1 °C ou 1 nó) | Endereço e valor nos dados (exato) |
|---|---|---|---|
| E0, original | 94,9% (93,2–96,1) | 90,7% (88,6–92,4) | 77,3% (74,5–79,9) |
| E1a, energia de um símbolo, 200 ms | 29,8% (26,9–32,8) | 24,7% (22,0–27,6) | 77,3% (74,5–79,9) |
| E1b, energia de um símbolo, 40 ms | 28,6% (25,7–31,6) | 6,2% (4,8–8,0) | 73,4% (70,5–76,2) |
| E2, energia igual por campo | 94,8% (93,1–96,1) | 89,6% (87,4–91,4) | 93,0% (91,1–94,5) |
| E3a, mesma informação, 5 símbolos | 94,9% (93,2–96,1) | 90,7% (88,6–92,4) | 82,0% (79,4–84,4) |
| E3b, mesma informação, 3 tons compactos | não se aplica | não se aplica | 94,3% (92,6–95,7) |

- **Não há vantagem consistente da grade harmônica.** Em 230 comparações, a
  uniforme venceu em 44 e a harmônica em 3, com intervalo de 95% fora do zero. As
  3 são o endereço nos dados a −18 dB, por até 1,0 ponto, em quadros quase iguais;
  não se repetem nos outros níveis de ruído e podem ser acaso. No valor pelo tom,
  em E0 a −20 dB, a harmônica perde por 3,7 pontos (2,4 a 5,0).
- **O tom com significado vence o formato atual de dados, mas não um código
  compacto.** Com a mesma energia a −20 dB, na grade harmônica: 8,7 pontos acima
  de 5 símbolos e 3,7 abaixo de 3 tons. Na uniforme, empata com os 3 tons a
  −20 dB e fica 2,8 pontos acima a −22 dB, com a folga de 1 °C ou 1 nó.
- **A energia sustenta a identificação do sensor; a duração, a precisão do
  valor.** É a diferença entre E1a e E1b.

Quando a mensagem integral falha (E0, −20 dB), o que ainda chega, sem garantia:

| Informação | Harmônica (529 falhas) | Uniforme (516 falhas) |
|---|---|---|
| Sensor | 91,3% (88,6–93,4) | 91,1% (88,3–93,2) |
| Valor | 84,1% (80,8–87,0) | 90,1% (87,2–92,4) |
| Horário | 43,1% (38,9–47,4) | 43,0% (38,8–47,3) |

Os intervalos cobrem a variação do ruído para estas 18 leituras, não outros
portos ou canais. São muitas comparações, sem correção para isso. Resultados por
grandeza, energias medidas e demais níveis de ruído estão em
`resultado-experimentos.json`, refeito com `python3 -m nautam_elo.experimentos`
(cerca de 13 minutos em 2 núcleos). `resultado-energia.json` guarda o primeiro
ensaio, que igualou a duração mas deixou o tom com 8% mais energia.

## Limites

- Uma fundamental comporta 8 países neste plano. A América Latina inteira exige
  mais de uma fundamental.
- Um quadro por vez: não há transmissão simultânea.
- Não foi testado pelo ar (alto-falante e microfone), com eco nem por rádio.
- Não há criptografia, autenticação, retransmissão nem correção de erro.
- A estação é um aeroporto na região do porto, não um sensor dentro dele.
- Leitura com mais de 2 horas não é transmitida, e a lacuna aparece como lacuna.
- O boletim original só traz dia e hora, sem mês. Estação e horário são conferidos
  contra os metadados da fonte.

Fonte: METAR (boletim meteorológico de aeroporto), NOAA, `aviationweather.gov`.
