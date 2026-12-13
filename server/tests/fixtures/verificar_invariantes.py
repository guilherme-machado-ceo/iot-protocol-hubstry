#!/usr/bin/env python3
"""Invariantes do núcleo HALE + HPG verificados no próprio Python (NAUTAM-DT-02).

H16 = 159 razões; Omnigrid = 318 endereços distintos; HPM = 12 canais.
Roda no CI (api-ci.yml) depois de instalar requirements.txt. Não altera nada.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))
from hpg_core.omnigrid import compute_hn, cardinality_hn, omnigrid_2d  # noqa: E402
from hpg_core.hpm_config import get_channel_table  # noqa: E402

hn = compute_hn(16)
grade = omnigrid_2d(16)
canais = get_channel_table()
falhas = []
if len(hn) != 159: falhas.append(f'|H16| = {len(hn)}, esperado 159')
if cardinality_hn(16) != 159: falhas.append(f'cardinality_hn(16) = {cardinality_hn(16)}, esperado 159')
if len(grade) != 318: falhas.append(f'|Omnigrid| = {len(grade)}, esperado 318')
if len({g["address_id"] for g in grade}) != 318: falhas.append('endereços do Omnigrid repetidos')
if len(canais) != 12: falhas.append(f'HPM tem {len(canais)} canais, esperado 12')
if falhas:
    sys.exit('FALHA: ' + '; '.join(falhas))
print('OK: |H16| = 159, |Omnigrid| = 318 (endereços distintos), HPM = 12 canais')
