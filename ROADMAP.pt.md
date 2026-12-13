# Roadmap do Nautam

**PT** | [![Idioma: EN](https://img.shields.io/badge/lang-EN-blue.svg)](ROADMAP.md)

Este roadmap registra a base verificada e os próximos critérios de evidência do
Nautam. Ele não descreve um protocolo físico pronto para produção.

## Visão e escopo

O Nautam investiga a organização harmônica da comunicação digital para Internet
das Coisas (IoT). O desenvolvimento é lean, orientado a software e limitado a um
incremento mensurável por vez.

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
- O [simulador web interativo](https://hubstry-harmonic-protocol.vercel.app/)
  permanece um artefato de demonstração separado.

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
  candidata obteve resultado PASS. Um reteste no GitHub Codespaces alcançou o
  CEMADEN e o INMET, mas ambos permanecem em HOLD técnico e jurídico; não há
  adaptador climático nem integração com o Nautam Live.

### Backlog

- **Smart Water:** backlog; nenhuma implementação é alegada.
- **Smart Coast:** backlog; nenhuma implementação é alegada.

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
6. Considerar Smart Water e Smart Coast somente depois que a vertical ativa
   atingir seu critério de evidência.

### Validação física

A validação física permanece prevista como condição externa futura. Ela depende
de equipamento fornecido por receita, parceiro, edital ou cliente. Até a
conclusão de um ensaio físico, o projeto continuará identificando o canal como
emulado e não inferirá desempenho de rádio, energia ou interferência em campo.

## Protótipos de software

### SDK Raspberry Pi

O SDK Raspberry Pi é um protótipo de software incompleto. Os arquivos do
repositório não comprovam execução em hardware, integração completa com
GPIO/I2C/SPI ou uma versão suportada. Ele não constitui evidência de uma
implementação de hardware validada.

### Outros caminhos de código

Os caminhos em C++, Python, TypeScript, painel e demonstração web são componentes
de pesquisa ou aplicação em diferentes níveis de completude. Sua existência não
eleva a tecnologia de comunicação acima de TRL 3.

## Restrições e não alegações

### Restrições operacionais

- O projeto é bootstrap e operado por um fundador.
- O trabalho permanece digital e lean. O roadmap não assume compra de hardware,
  contratação de equipe ou programas paralelos de longa duração.
- O trabalho físico depende de equipamento e capacidade fornecidos externamente.

### Alegações não feitas

Este roadmap não promete disponibilidade em produção, 10.000 canais, economia
espectral, entrega de hardware, certificação, aprovação regulatória ou
cronograma fixo de longo prazo. Essas alegações exigem evidência direta e, quando
aplicável, validação independente ou regulatória.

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
- **Contato:** [guilherme.ceo@hubstry.com](mailto:guilherme.ceo@hubstry.com)
- **Licença do repositório:** [Business Source License 1.1](LICENSE), conforme os
  parâmetros descritos no arquivo de licença
- **Copyright:** 2024-2026 Guilherme Gonçalves Machado
