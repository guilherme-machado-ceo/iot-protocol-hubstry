# Demo web do Nautam

Página Next.js que lê dados públicos reais e os representa no perfil digital
HPM-D48. Cada leitura vira a amplitude de um canal; os canais são somados num
sinal de 10 ms, e o receptor recupera cada valor.

## Fontes

| Fonte | Dado | Atualização na página |
| --- | --- | --- |
| ONS, CC BY 4.0 | Carga e geração do SIN | Até 15 minutos |
| SMTR, CC BY 4.0 | Velocidade dos ônibus da linha 483 | Até 1 minuto |

As leituras são feitas no servidor e não exigem chave. Coordenadas dos ônibus não
são usadas. Se uma fonte falhar ou só tiver dado antigo, a página avisa e **não
exibe valor substituto**.

## Nautam LATAM (`/latam`, `/latam/es`, `/latam/en`)

Clima real perto de 12 portos de 8 países. A página transforma a leitura escolhida
num arquivo WAV, e um receptor que recebe só esse arquivo recupera a mensagem, no
próprio navegador. Fonte: METAR da NOAA, em domínio público, consultado no
servidor a cada 5 minutos no máximo.

- O código em `src/lib/elo/` é o porte de `nautam_elo/`. `npm test` confere os dois
  lados: Python transmite e o navegador recebe, e o contrário.
- A tela separa mensagem integral (CRC conferido e tom de acordo) de informação
  parcial (lida só do tom, sem confirmação).
- O ruído é emulado em software. Porto sem leitura recente aparece como ausente.

## Limites

O sinal é digital e processado em software. A página não mede rádio, alcance,
consumo de energia, interferência ou segurança.

## Executar

Requer Node.js 20.9 ou superior e acesso à internet:

```bash
npm ci
npm run dev
```

A página fica em <http://localhost:3000>. Para validar: `npm run lint`,
`npm test` (requer Python com NumPy) e `npm run build`.
