# Protocolo IoT Harmônico - Casos de Teste

**PT** |
[![Language: EN](https://img.shields.io/badge/lang-EN-blue.svg)](../en/Tests.md)

Este documento descreve os casos de teste para o Protocolo IoT Harmônico baseado
no Documento de Requisitos do Produto (PRD) aprovado.

## 1. Casos de Teste Funcionais

- **ID do Caso de Teste:** TC-FR-001
  - **ID do Requisito:** RF1
  - **Cenário de Teste:** Verificar Sincronização da Frequência Fundamental (f₀)
  - **Passos do Teste:** 1. Designar um nó como Mestre. 2. Configurar o Mestre
    para transmitir f₀ = 1 kHz. 3. Ligar três nós Escravos. 4. Consultar a
    frequência sincronizada de cada nó Escravo.
  - **Resultado Esperado:** Todos os três nós Escravos reportam uma frequência
    sincronizada de 1 kHz dentro de uma tolerância de +/- 0,1%.
- **ID do Caso de Teste:** TC-FR-002
  - **ID do Requisito:** RF2
  - **Cenário de Teste:** Verificar Mapeamento de Canal Harmônico para Função
  - **Passos do Teste:** 1. Configurar a rede com f₀ = 1kHz. 2. Mapear H2 (2kHz)
    para "read_temperature" no Dispositivo A. 3. Mapear H3 (3kHz) para
    "toggle_led" no Dispositivo B. 4. Enviar um comando genérico "read" em
    H3. 5. Enviar um comando "toggle" em H2.
  - **Resultado Esperado:** Dispositivo B (LED) não responde. Dispositivo A
    (temp) não responde. O sistema isola corretamente as funções para suas
    harmônicas mapeadas.
- **ID do Caso de Teste:** TC-FR-003
  - **ID do Requisito:** RF3 & RF4
  - **Cenário de Teste:** Testar Codificação e Decodificação Harmônica Fim-a-Fim
  - **Passos do Teste:** 1. Configurar rede com f₀ = 1kHz. 2. Atribuir
    Dispositivo A para H4 (4kHz). 3. Instruir Dispositivo A a transmitir o valor
    "123". 4. Um nó Gateway escuta todo o tráfego harmônico.
  - **Resultado Esperado:** O Gateway isola corretamente o sinal em H4 e
    decodifica o payload como "123". Nenhum dado é detectado em outras
    harmônicas do Dispositivo A.
- **ID do Caso de Teste:** TC-FR-004
  - **ID do Requisito:** RF5
  - **Cenário de Teste:** Verificar Roteamento Omnicanal
  - **Passos do Teste:** 1. Um sensor LoRa (Dispositivo L) está em H5. Um
    atuador Wi-Fi (Dispositivo W) está em H10. 2. Dispositivo L transmite dados
    do sensor em H5. 3. Configurar o Gateway para rotear qualquer dado de H5
    para H10.
  - **Resultado Esperado:** O Gateway recebe a transmissão LoRa em H5,
    decodifica, recodifica e transmite para o Dispositivo W via Wi-Fi em H10.
- **ID do Caso de Teste:** TC-FR-005
  - **ID do Requisito:** RF6
  - **Cenário de Teste:** Testar Autenticação por Assinatura Harmônica
  - **Passos do Teste:** 1. Definir a assinatura do Dispositivo A como uma
    transmissão simultânea em H2 e H7. 2. Dispositivo A transmite um payload
    válido em H2 e H7. 3. Um Dispositivo B malicioso tenta transmitir apenas em
    H2.
  - **Resultado Esperado:** O Gateway aceita a transmissão do Dispositivo A. O
    Gateway rejeita ou sinaliza a transmissão do Dispositivo B como "não
    autenticada".
- **ID do Caso de Teste:** TC-FR-006
  - **ID do Requisito:** RF7
  - **Cenário de Teste:** Testar Detecção de Intrusão Espectral
  - **Passos do Teste:** 1. Estabelecer uma rede válida usando H2, H3 e H4. 2.
    Introduzir um transmissor malicioso transmitindo um sinal forte em H5 (um
    canal não atribuído).
  - **Resultado Esperado:** O sistema de monitoramento do Gateway imediatamente
    sinaliza um "Evento Espectral Não Autorizado" na frequência 5 * f₀.

## 2. Casos de Teste Não-Funcionais

- **ID do Caso de Teste:** TC-NFR-001
  - **ID do Requisito:** RNF1
  - **Cenário de Teste:** Testar Robustez Contra Interferência
  - **Passos do Teste:** 1. Configurar um link de comunicação em H3 (3kHz). 2.
    Introduzir um sinal RF interferente conhecido em 3,1 kHz. 3. Transmitir
    10.000 pacotes.
  - **Resultado Esperado:** A Taxa de Erro de Bit (BER) permanece abaixo do
    limiar aceitável especificado (ex: < 10^-5), demonstrando a capacidade do
    protocolo de rejeitar ruído de frequência adjacente.
- **ID do Caso de Teste:** TC-NFR-002
  - **ID do Requisito:** RNF2
  - **Cenário de Teste:** Testar Escalabilidade de Canais Harmônicos
  - **Passos do Teste:** 1. Configurar uma rede e simular a adição de
    dispositivos em 1.000 canais harmônicos diferentes. 2. Comandar uma
    transmissão de um dispositivo em H999.
  - **Resultado Esperado:** O sistema processa com sucesso a transmissão em H999
    sem aumento significativo na latência ou carga de processamento no gateway.
- **ID do Caso de Teste:** TC-NFR-003
  - **ID do Requisito:** RNF3
  - **Cenário de Teste:** Medir Latência em Tempo Real
  - **Passos do Teste:** 1. Disparar um evento de sensor no Dispositivo A. 2.
    Medir o tempo do disparo até a recepção e decodificação bem-sucedida dos
    dados no Gateway.
  - **Resultado Esperado:** A latência total fim-a-fim é menor que 50ms.

## 3. Casos de Teste de Implementação

- **ID do Caso de Teste:** TC-IMP-001
  - **ID do Requisito:** ED1
  - **Cenário de Teste:** Verificar Compilação do Protótipo C++
  - **Passos do Teste:** 1. Navegar para o diretório `src/`. 2. Executar o
    comando de build (ex: `make` ou `g++`).
  - **Resultado Esperado:** O código do protótipo C++ compila com sucesso sem
    erros ou avisos.
