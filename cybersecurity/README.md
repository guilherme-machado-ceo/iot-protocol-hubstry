# Cybersecurity in Nautam

Working notes on security for the Nautam IoT Protocol. The policy and the list of
implemented protections are in [`SECURITY.md`](../SECURITY.md).

| Topic | Path | Status |
| --- | --- | --- |
| Device authentication (HSL) | [`hsl/`](./hsl/) | Implemented in [`security/`](../security/), experimental (TRL 3) |
| Post-quantum cryptography | [`post-quantum/`](./post-quantum/) | Reference study; not implemented |
| Attack vectors | [`attack-vectors/`](./attack-vectors/) | Planning checklist |
| Compliance | [`compliance/`](./compliance/) | Reference mapping, without certification |

## Where the harmonic structure fits

The harmonic address space (159 ratios in H16, 318 addresses in the Omnigrid)
identifies devices: the position in the series can carry role and proximity. It
is an addressing scheme, not a secret. Security comes from standard cryptography
applied to those addresses: HMAC-SHA-256 for authenticity and HKDF for separate
keys per device, use, and epoch.

## License

Source available under the [Business Source License 1.1](../LICENSE).
