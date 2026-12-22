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

## Limites

O sinal é digital e processado em software. A página não mede rádio, alcance,
consumo de energia, interferência ou segurança.

## Executar

Requer Node.js 20.9 ou superior e acesso à internet:

```bash
npm ci
npm run dev
```

A página fica em <http://localhost:3000>. Para validar: `npm run lint` e
`npm run build`.
