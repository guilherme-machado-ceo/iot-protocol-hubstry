# Security Policy

**EN** | [![Language: PT](https://img.shields.io/badge/lang-PT-green.svg)](SECURITY.pt.md)

## Reporting a vulnerability

Please do not open a public issue. Use one of these private channels:

1. [GitHub Security Advisory](https://github.com/guilherme-machado-ceo/iot-protocol-hubstry/security/advisories/new)
2. Email: <guilhermemachado.ceo@hubstry.dev>, subject starting with `[SECURITY]`

Include the affected component, the steps to reproduce it, and the impact you
expect. Nautam is maintained by one person: we aim to acknowledge reports within
72 hours and agree on a disclosure date with you. Good-faith research that
follows this policy, causes no harm, and respects user data will not lead to
legal action.

## Supported version

Fixes are applied to the `main` branch.

## What is implemented

| Component | Protection |
| --- | --- |
| API (`server/`) | Random 256-bit keys, stored only as a hash, with scopes, expiry, and revocation; request limits; input validation |
| Device authentication (`security/`) | Mutual challenge-response with HMAC-SHA-256; keys derived with HKDF (RFC 5869) per device, use, and epoch |
| Device messages (`security/`) | Integrity and origin by HMAC, one key per direction, increasing counter against replay |
| Key rotation (`security/`) | New epoch ends previous sessions and challenges; revocation per device; both survive a restart only if the application stores the hub state |
| Repository | Static analysis (CodeQL), dependency and image scanning (Trivy), secret scanning (TruffleHog) |

`security/` is experimental (Technology Readiness Level 3) and is not yet
connected to the public API.

## Scope and next steps

- Messages are authenticated, not encrypted. Confidentiality comes from the
  transport, such as Transport Layer Security (TLS).
- Challenge and session state lives in the hub's memory.
- An independent security review is planned before use in a pilot.
- Post-quantum cryptography is not implemented. FIPS 203, 204, and 205 are
  tracked as references: [`cybersecurity/post-quantum/`](./cybersecurity/post-quantum/).

Reference frameworks used as guidance, without certification:
[`cybersecurity/compliance/`](./cybersecurity/compliance/).
