# Simulador visual harmônico

Esta aplicação Next.js apresenta uma visualização interativa dos conceitos do
Nautam. Ela anima canais, dispositivos e indicadores para facilitar a
exploração da proposta em navegador.

A aplicação é um simulador visual. Métricas, atividade, estado e registros são
gerados localmente com valores aleatórios e atualizados periodicamente. Ela não
recebe telemetria, não controla dispositivos e não transmite por interfaces de
rádio.

## O que esta demonstração representa

- Uma interface visual para relações harmônicas e dispositivos simulados.
- Estados e métricas sintéticos para apoiar apresentação e exploração.
- Uma aplicação independente, construída com Next.js 15 e React 19.

Ela não implementa nem valida:

- o conjunto matemático H16;
- o perfil de quadro digital HPM-D48;
- o painel **Nautam Live** e suas fontes externas de dados;
- comunicação física, drivers, rádios ou desempenho em campo.

Os nomes e rótulos mostrados na tela são elementos da visualização. Eles não
atestam suporte a protocolos, interoperabilidade ou conformidade.

## Matriz de interfaces simuladas

| Interface exibida | Representação visual | Integração física |
| --- | --- | --- |
| LoRa | Nós simulados e métricas aleatórias | Não |
| BLE | Sensor simulado e métricas aleatórias | Não |
| Wi-Fi | Gateway simulado e métricas aleatórias | Não |

A matriz descreve somente os modelos usados pela interface web. Ela não declara
compatibilidade com LoRaWAN, Bluetooth ou redes Wi-Fi reais.

## Executar localmente

Requer Node.js e npm. No diretório `demo-web/harmonic-demo`:

```bash
npm ci
npm run dev
```

A aplicação de desenvolvimento fica em <http://localhost:3000>.

## Validar e gerar a aplicação

```bash
npm run lint
npm run build
```

Para executar localmente o resultado da compilação:

```bash
npm run start
```

## Hospedagem

A Vercel é uma plataforma externa ao repositório e pode ser usada para publicar
esta aplicação. Este documento não registra uma URL pública para o simulador e
não confirma que exista um deploy ativo ou atualizado na Vercel.

## Limites e próximos passos

O simulador não mede latência, alcance, consumo de energia, interferência, taxa
de erro ou segurança em condições reais. A agenda do projeto prevê validação
física futura com hardware, transmissão em campo e medições reproduzíveis,
condicionada à disponibilidade de parceiros e infraestrutura de pesquisa.
