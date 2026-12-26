# Política de Segurança

**PT** | [![Language: EN](https://img.shields.io/badge/lang-EN-blue.svg)](SECURITY.md)

## Como relatar uma vulnerabilidade

Não abra uma issue pública. Use um destes canais privados:

1. [Aviso de segurança no GitHub](https://github.com/guilherme-machado-ceo/iot-protocol-hubstry/security/advisories/new)
2. E-mail: <guilhermemachado.ceo@hubstry.dev>, com o assunto iniciado por
   `[SEGURANÇA]`

Informe o componente afetado, os passos para reproduzir e o impacto esperado. O
Nautam é mantido por uma pessoa: a meta é confirmar o recebimento em até 72 horas
e combinar com você a data de divulgação. Pesquisa de boa-fé que siga esta
política, não cause danos e respeite os dados de usuários não será motivo de ação
judicial.

## Versão atendida

As correções entram no ramo `main`.

## O que está implementado

| Componente | Proteção |
| --- | --- |
| API (`server/`) | Chaves aleatórias de 256 bits, guardadas só como hash, com escopo, validade e revogação; limite de requisições; validação de entrada |
| Autenticação de dispositivos (`security/`) | Desafio-resposta nos dois sentidos com HMAC-SHA-256; chaves derivadas com HKDF (RFC 5869) por dispositivo, uso e época |
| Mensagens de dispositivos (`security/`) | Integridade e origem por HMAC, uma chave por sentido, contador crescente contra repetição |
| Rotação de chaves (`security/`) | Época nova encerra sessões e desafios anteriores; revogação por dispositivo; as duas só sobrevivem a um reinício se a aplicação guardar o estado do hub |
| Repositório | Análise estática (CodeQL), varredura de dependências e imagens (Trivy) e de segredos (TruffleHog) |

`security/` é experimental (Technology Readiness Level, nível de maturidade
tecnológica, 3) e ainda não está ligado à API pública.

## Escopo e próximos passos

- As mensagens são autenticadas, não cifradas. O sigilo vem do transporte, como o
  Transport Layer Security (TLS, segurança da camada de transporte).
- Desafios e sessões ficam na memória do hub.
- Uma análise de segurança independente está prevista antes do uso em piloto.
- Criptografia pós-quântica não está implementada. As normas FIPS 203, 204 e 205
  são acompanhadas como referência:
  [`cybersecurity/post-quantum/`](./cybersecurity/post-quantum/).

Referenciais usados como orientação, sem certificação:
[`cybersecurity/compliance/`](./cybersecurity/compliance/).
