# Nautam Elo, versão 2 (experimental)

Mesma informação, mesma duração (1,2 s) e mesma energia da versão 1, com outro
uso do quadro. A versão 1 continua intacta e é a que a página usa.

```bash
python3 -m nautam_elo.transmitir sinal.wav > enviado.json
python3 -m nautam_elo.v2.transmitir enviado.json sinal-v2.wav
python3 -m nautam_elo.v2.receber sinal-v2.wav
```

- **Início mais forte:** varredura de 200 ms, reconhecida com relógio até 1%
  diferente.
- **Dados compactos:** 13 símbolos no lugar de 17. O endereço continua sendo uma
  das 159 razões do H16.
- **Correção de erro:** 2 símbolos de paridade (Reed-Solomon) corrigem 1 símbolo
  errado, e o CRC-16 confere o resultado.
- **Tom de valor opcional** (`--com-tom`): informa se confirma a leitura, sem
  vetar a mensagem que o CRC aprovou.

## Resultado

Mensagem completa recuperada, com intervalo de confiança de 95%. Cada célula tem
900 quadros; leituras reais, canal emulado em software com ruído gaussiano.

| Sinal/ruído | Versão 1 | Versão 2 | Versão 2 com tom de valor |
|---|---|---|---|
| −18 dB | 92,4% (90,5–94,0) | 100,0% (99,6–100,0) | 100,0% (99,6–100,0) |
| −20 dB | 41,2% (38,1–44,5) | 98,8% (97,8–99,3) | 94,0% (92,3–95,4) |
| −22 dB | 2,7% (1,8–3,9) | 75,1% (72,2–77,8) | 35,4% (32,4–38,6) |
| −24 dB | 0,0% (0,0–0,4) | 12,3% (10,3–14,6) | 2,1% (1,4–3,3) |
| −20 dB, relógio +0,3% | 32,4% (29,5–35,6) | 99,6% (98,9–99,8) | 93,4% (91,6–94,9) |
| −20 dB, relógio +1% | 1,7% (1,0–2,7) | 99,2% (98,4–99,6) | 93,0% (91,1–94,5) |

- Nenhuma mensagem errada foi aceita nos 29.700 quadros ensaiados. Num quadro
  muito corrompido, a proteção é o CRC-16: por cálculo, cerca de 1 em 94 mil
  sequências totalmente aleatórias passaria.
- A relação sinal/ruído é medida na banda inteira, de 24 kHz.
- O ganho vem da sincronização, da compactação e da correção de erro. O ensaio
  não compara grades e nada diz sobre vantagem da série harmônica.
- Na versão 1, a mensagem só conta se o tom de valor concordar com os dados.
- Não foi testado pelo ar, com eco nem por rádio.
- O minuto da leitura cabe no formato até novembro de 2034.

Números em `resultado-v2.json`, refeitos com `python3 -m nautam_elo.v2.comparar`
(cerca de 9 minutos em 2 núcleos).

O formato completo, com vetores de teste, está em
[`spec/elo-v2.md`](../../spec/elo-v2.md).

O receptor suave (`receber_suave.py`) lê o mesmo quadro com mais ruído ou eco,
quando quem recebe sabe a hora. Medidas e limites em
[`../canais/README.md`](../canais/README.md).
