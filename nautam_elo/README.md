# Nautam Elo

Dois programas separados. O **transmissor** lê o clima real perto de portos da
América Latina e grava um áudio. O **receptor** recebe só o áudio e devolve país,
porto, sensor, valor e hora, com verificação de erro.

```bash
pip install numpy
python3 -m nautam_elo.transmitir sinal.wav
python3 -m nautam_elo.receber sinal.wav
```

## Como a informação ocupa a série harmônica

- Toda frequência de endereço e de dados é a fundamental (2.400 Hz) vezes uma
  das 159 razões do H16.
- As razões formam uma árvore (Stern-Brocot, matemática do século XIX). País,
  porto e sensor são galhos dentro de galhos.
- **Um único tom diz quem fala e quanto mede:** o galho em que ele cai indica o
  sensor, e a posição dentro do galho indica o valor.
- Um bloco de 17 tons repete endereço, valor e hora com CRC-16 (verificação de
  erro). Se os dois não concordam, a leitura é rejeitada.

## O que foi medido

Leituras reais; canal emulado em software; 900 quadros por linha. Números
completos em `resultado-comparacao.json` (erro em graus ou nós), refeitos com
`python3 -m nautam_elo.comparar` (cerca de 5 minutos).

| Ruído (sinal/ruído) | Quadros completos, harmônica | Quadros completos, uniforme | Erro mediano do tom, harmônica | Erro mediano do tom, uniforme |
|---|---|---|---|---|
| −14 dB | 99,9% | 100,0% | 0,09 | 0,07 |
| −18 dB | 92,4% | 92,2% | 0,15 | 0,11 |
| −20 dB | 41,2% | 42,7% | 0,19 | 0,13 |

- **A grade harmônica empata com a uniforme em alcance e perde em precisão do
  valor.** Não há vantagem demonstrada da série harmônica neste ensaio.
- **O tom com significado funciona:** a −20 dB, os dados completos chegam em 41%
  dos quadros, e o tom sozinho ainda aponta o sensor certo em 95%. Isso vale para
  as duas grades, e o tom sozinho não tem verificação de erro.
- Nenhum quadro errado foi aceito nesses ensaios.

## Limites

- Uma fundamental comporta 8 países neste plano. A América Latina inteira exige
  mais de uma fundamental.
- Um quadro por vez: não há transmissão simultânea.
- Não foi testado pelo ar (alto-falante e microfone), com eco nem por rádio.
- Não há criptografia, autenticação, retransmissão nem correção de erro.
- A estação é um aeroporto na região do porto, não um sensor dentro dele.
- Leitura com mais de 2 horas não é transmitida, e a lacuna aparece como lacuna.

Fonte: METAR (boletim meteorológico de aeroporto), NOAA, `aviationweather.gov`.
