# Roadmap do Nautam

**PT** | [![Idioma: EN](https://img.shields.io/badge/lang-EN-blue.svg)](ROADMAP.md)

Este roadmap registra a base verificada e os próximos critérios de evidência do
Nautam. Ele organiza a evolução da prova de conceito digital até a validação em
canal físico e aplicações verticais qualificadas.

## Visão e escopo

O Nautam investiga a organização harmônica da comunicação digital para Internet
das Coisas (IoT). O desenvolvimento é lean e orientado a software, com no
máximo uma vertical em implementação ativa por vez. Qualificações independentes
de fontes podem avançar em paralelo dentro da capacidade disponível dos agentes
e dos limites de isolamento.

O resultado atual é uma prova de conceito digital experimental no Technology
Readiness Level (TRL, nível de maturidade tecnológica) 3. A tecnologia de
comunicação não foi validada em um meio físico de transmissão.

## Base atual

### Maturidade

- **TRL 3:** prova de conceito experimental com evidência digital reproduzível.
- **Canal:** emulado em software. Transmissão física, consumo de energia em campo
  e interferência em campo não foram medidos.
- **Dados:** as entradas das aplicações vêm de fontes públicas identificadas.
  Fonte, licença, data e elegibilidade permanecem em cada critério de
  qualificação.

### Base matemática e de sinal

- **H16:** 159 razões irredutíveis na definição retangular
  `1 <= a, b <= 16`.
- **Omnigrid:** 318 endereços distintos.
- **HPM-D48:** perfil digital de 12 canais a 48 kHz, com 480 amostras por quadro,
  Pulse-Code Modulation (PCM, modulação por código de pulso) de 16 bits,
  frequência fundamental de 6 kHz e receptor Goertzel.
- A integração contínua verifica as cardinalidades de H16, Omnigrid e HPM.

### Demonstrações disponíveis

- O Nautam Live processa observações públicas elegíveis pelo caminho digital de
  sinal e por um canal emulado.
- O [Nautam LATAM](https://iot-protocol-hubstry.vercel.app/latam) transforma em
  áudio o clima real da região de 12 portos latino-americanos e recupera a
  mensagem no navegador.
- A [demo web](https://iot-protocol-hubstry.vercel.app/) lê dados públicos
  reais do ONS e da SMTR.

## Estado das aplicações

### Verticais integradas

- **Smart Air:** usa observações elegíveis de qualidade do ar da OpenAQ.
- **Smart Energy:** usa dados públicos do Operador Nacional do Sistema Elétrico
  (ONS).
- **Smart Mobility:** a implementação experimental está mergeada e desativada
  por padrão. A ativação é opt-in por `LIVE_MOBILIDADE=1`, usa dados da
  Secretaria Municipal de Transportes (SMTR) do Rio de Janeiro e roda em um
  quadro lógico HPM-D48 separado pelo canal emulado.
- **Qualificação SMTR:** o qualificador somente leitura e o workflow estão
  implementados. A homologação operacional e a aprovação do mapa estão
  pendentes; o mapa de mobilidade não está homologado.

### Verticais em qualificação

- **Smart Climate:** a qualificação de fonte está em andamento. Nenhuma fonte
  candidata obteve resultado PASS. No reteste em GitHub Codespaces, o CEMADEN
  informou parâmetro de token vazio; o INMET expôs o inventário de estações, mas
  não retornou observações sem token. Essas são observações operacionais, não a
  confirmação de contratos oficiais de autenticação. Ambos permanecem em HOLD
  técnico e jurídico, e não há adaptador climático nem integração com o Nautam
  Live.

### Verticais candidatas

- **Smart Water:** candidata a uma futura qualificação delimitada. Não há data ou
  compromisso de implementação.
- **Smart Coast:** NOAA CO-OPS é uma fonte candidata à qualificação na
  NAUTAM-DT-06. A qualificação não pré-aprova implementação nem data de entrega.

### Paralelismo controlado

- No máximo uma vertical pode permanecer em implementação ativa por vez.
- Qualificações de fonte podem avançar em paralelo quando a capacidade dos
  agentes, as dependências, o isolamento de arquivos e os gates científicos
  permitirem.
- Uma vertical em HOLD por dependência externa não ocupa a vaga de implementação
  ativa.
- Smart Climate, portanto, não bloqueia a qualificação de Smart Coast.

## Roadmap de validação

### Critérios digitais ordenados

1. Manter H16 = 159, Omnigrid = 318 e o perfil HPM-D48 de 12 canais cobertos por
   verificações automatizadas de invariantes.
2. Completar e testar enquadramento binário, sincronização, verificação de
   integridade e medição de taxa de erro de bits antes de alterar a alegação de
   maturidade.
3. Publicar artefatos digitais verificáveis e sua proveniência quando eles
   cumprirem a política de evidências do repositório.
4. Concluir a qualificação SMTR antes de homologar um mapa de mobilidade.
5. Integrar Smart Climate somente depois que uma fonte documentada passar nas
   verificações técnicas, de licença, proveniência e dados ausentes.
6. Avançar qualificações independentes de Smart Water e Smart Coast segundo a
   política de paralelismo controlado, sem atribuir datas nem aprovar
   implementação antecipadamente.

### Validação física

A validação física permanece prevista como condição externa futura. Ela depende
de equipamento fornecido por receita, parceiro, edital ou cliente. Até a
conclusão de um ensaio físico, o projeto continuará identificando o canal como
emulado e não inferirá desempenho de rádio, energia ou interferência em campo.

## Protótipos de software

### Kit de dispositivos virtuais

`nautam_kit` demonstra endereçamento, autenticação e auditoria por software. Ele
substitui o SDK Raspberry Pi, que estava incompleto. Suporte a hardware dependeria
de equipamento de parceiro e não está previsto na fase atual.

### Outros caminhos de código

Os caminhos em Python, TypeScript, painel e demonstração web são componentes
de pesquisa ou aplicação em diferentes níveis de completude. Sua existência não
eleva a tecnologia de comunicação acima de TRL 3.

## Disciplina de desenvolvimento

### Modelo operacional

- O projeto é bootstrap e operado por um fundador.
- O trabalho permanece digital e lean, com uma vertical em implementação ativa e
  qualificações delimitadas permitidas em paralelo.
- O trabalho paralelo deve respeitar capacidade dos agentes, dependências,
  isolamento de arquivos e gates científicos.
- O trabalho físico depende de equipamento e capacidade fornecidos externamente.

### Política de evidências

Metas de disponibilidade, escala de canais, uso espectral, hardware,
certificação ou aprovação regulatória tornam-se alegações públicas somente após
medição direta e, quando aplicável, validação independente ou regulatória. O
roadmap não atribui datas fixas às verticais candidatas.

## Atualizações e contribuições

### Política de atualização

Este documento muda quando código mergeado, testes, artefatos de qualificação ou
medições físicas alteram a base de evidências. Trabalho planejado permanece
separado de trabalho implementado e qualificado.

### Como contribuir

Use as [Issues do GitHub](https://github.com/guilherme-machado-ceo/iot-protocol-hubstry/issues)
para propostas delimitadas, defeitos ou lacunas de evidência. As contribuições
devem preservar a equivalência dos roadmaps em inglês e português.

## Autoria, licença e contato

- **Líder do projeto:** Guilherme Gonçalves Machado
- **Organização:** Hubstry Deep Tech
- **Contato:** [guilhermemachado.ceo@hubstry.dev](mailto:guilhermemachado.ceo@hubstry.dev)
- **Licença do repositório:** [Business Source License 1.1](LICENSE), conforme os
  parâmetros descritos no arquivo de licença
- **Copyright:** 2024-2026 Guilherme Gonçalves Machado
