# HSL: device authentication

HSL (Harmonic Security Layer) authenticates a device and its hub to each other
and protects the messages that follow. Code: [`security/`](../../security/).
Tests: [`tests/python/test_seguranca.py`](../../tests/python/test_seguranca.py).

Status: experimental (TRL 3), Python standard library only, no independent
security review yet.

## Exchange

```text
hub                                             device
 1. challenge     epoch, hub random       ───▶  21 bytes
 2. response      device random, proof    ◀───  65 bytes
 3. confirmation  hub proof               ───▶  32 bytes
```

Each proof is an HMAC-SHA-256 over the whole exchange: both names, the epoch, and
both random numbers. The three messages add up to 118 bytes, transport excluded.

## Keys

```text
master key (hub only)
└── device key              one per device, stored in it
    └── epoch key           one per use (authentication, session) and epoch
        └── message keys    one per direction, new in every session
```

All derivations use HKDF-SHA-256 (RFC 5869) with a distinct context.

## What is refused

| Case | Defense |
| --- | --- |
| Repeated response | Each challenge is valid once, for 30 seconds |
| Repeated or reordered message | Counter that only increases |
| Altered message or response | HMAC, compared in constant time |
| Wrong key, or one device posing as another | Key and name bound to the proof |
| False hub | Device checks the hub's confirmation |
| Message sent back to its author | One key per direction |
| Previous epoch | Rotation ends sessions and pending challenges |
| Revoked device | The hub refuses it at once; the name is not reused |
| Previous session | Each side accepts only the latest session |

## Scope

- Content is authenticated, not encrypted.
- State is kept in memory: a hub restart ends sessions, and devices authenticate
  again.
- Rotation and revocation take effect in the hub immediately, but the device is
  not notified. Until it authenticates again, its session expires (one hour), or
  the application calls `encerrar()`, it can still seal messages, which the hub
  refuses, and open messages the hub had sealed before.
- Rotation limits the use of an exposed epoch key. An exposed device key requires
  revoking that device; there is no forward secrecy.
- Post-quantum mechanisms are not implemented.

## Example

```python
import secrets

from security import Dispositivo, Hub

hub = Hub(secrets.token_bytes(32), "loja-01")
sensor = Dispositivo("sensor-pele", hub.cadastrar("sensor-pele"), "loja-01")

resposta = sensor.responder(hub.desafiar("sensor-pele"))
confirmacao, no_hub = hub.conferir("sensor-pele", resposta)
no_sensor = sensor.concluir(confirmacao)

print(no_hub.abrir(no_sensor.selar(b"hidratacao=41")))
```
