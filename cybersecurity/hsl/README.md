# HSL: device authentication

HSL (Harmonic Security Layer) authenticates a device and its hub to each other
and protects the messages that follow. Code: [`security/`](../../security/).
Tests: [`tests/python/test_seguranca.py`](../../tests/python/test_seguranca.py).

Status: experimental (TRL 3), Python standard library only, no independent
security review yet.

## Exchange

```text
hub                                             device
 1. challenge     epoch, hub number       ───▶  37 bytes
 2. response      device random, proof    ◀───  81 bytes
 3. confirmation  hub proof               ───▶  32 bytes
```

Each proof is an HMAC-SHA-256 over the whole exchange: both names, the epoch, and
both numbers. The three messages add up to 150 bytes, transport excluded.

The hub stores no open challenges. Its number carries the time, random bytes, and
a tag only that hub process can produce, so it recognizes its own challenges.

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
| Repeated response | Each challenge accepts one valid response, within 30 seconds |
| Repeated or reordered message | Counter that only increases |
| Altered message or response | HMAC, compared in constant time |
| Wrong key, or one device posing as another | Key and name bound to the proof |
| False hub | Device checks the hub's confirmation |
| Message sent back to its author | One key per direction |
| Previous epoch | Rotation ends sessions and pending challenges |
| Revoked device | The hub refuses it at once; the name is not reused |
| Previous session | Ends on the device at confirmation, and in the hub at the first message received in the new one |

## Interference by third parties

Someone who controls the medium can always block messages. Without the key, they
cannot forge messages or end the session in use, but they can interrupt an
authentication in progress. The device then authenticates again.

| Attempt | Result |
| --- | --- |
| Forged response to a real challenge | Refused; the real response still works |
| Flood of challenge requests | No memory used; other devices unaffected |
| Challenge replayed to the device | Same response; the exchange in progress continues |
| Up to three other challenges sent to the device | The exchange in progress continues |
| Four or more other challenges within 30 seconds | **The exchange in progress is lost**; the session in use continues |
| Relayed authentication whose confirmation is withheld | The session in use continues |

For the last case, the application keeps the current hub session until the new one
opens its first message.

## Hub restart

Challenges and sessions end with the process, and devices authenticate again.
Registrations, epochs, and revocations must survive, so the application stores
them:

```python
from pathlib import Path

from security import Hub

def abrir_hub(mestra: bytes, arquivo: Path) -> Hub:
    estado = arquivo.read_bytes() if arquivo.exists() else None
    return Hub(mestra, "loja-01", estado=estado, guardar=arquivo.write_bytes)
```

`guardar` runs before each change takes effect; if it fails, the change does not
happen. Real use needs an atomic write (temporary file, then rename). The state
is authenticated and holds no keys, but an older genuine copy, or a missing file,
is not detected: it would undo later revocations. Without `guardar`, a restart
forgets rotations and revocations.

## Scope

- Content is authenticated, not encrypted.
- `Sessao.perdidas` counts messages that never arrived. Loss after the last
  message received is not visible.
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
