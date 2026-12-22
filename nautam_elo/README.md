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
- **Parte da informação sobrevive quando a mensagem integral se perde.** Isso
  vale para as duas grades. O tom de valor dura 200 ms e cada tom de dados dura
  40 ms: ele leva cinco vezes mais energia, e isso pode explicar parte ou toda a
  diferença. Falta repetir o ensaio com energia igual.
- Nenhum quadro errado foi aceito nesses ensaios.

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
