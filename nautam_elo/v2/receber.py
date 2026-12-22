"""Receptor da versão 2: recebe SÓ um arquivo de áudio.

    python3 -m nautam_elo.v2.receber sinal.wav [--com-tom]
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from typing import Dict, List

import numpy as np

from nautam_elo import formato as v1
from nautam_elo.receber import TOLERANCIA, ler_wav, sensor_pelo_tom
from nautam_elo.v2 import formato as fm
from nautam_elo.v2 import modem


def _tom_confirma(razao: float, sensor: v1.Sensor, valor: int, sensores: List[v1.Sensor]) -> bool:
    """Informa, mas não veta: quem garante a mensagem é o CRC."""
    return bool(sensor_pelo_tom(razao, sensores) is sensor
                and abs(v1.razao_para_valor(sensor, razao) - valor) <= TOLERANCIA)


def interpretar(medida: dict, sensores: List[v1.Sensor]) -> Dict[str, object]:
    m = fm.decodificar(medida["simbolos"])
    sensor = next((s for s in sensores if s.razao == m.razao), None)
    if sensor is None:
        raise ValueError(f"endereço {m.razao} não está no plano")
    valor = int(m.passo + sensor.grandeza.minimo)
    hora = datetime.fromtimestamp(m.minuto_unix * 60, timezone.utc)
    saida = {"pais": sensor.pais, "porto": sensor.porto, "estacao": sensor.estacao,
             "grandeza": sensor.grandeza.nome, "unidade": sensor.grandeza.unidade,
             "endereco": str(sensor.razao), "valor": valor,
             "observado_em": hora.strftime("%Y-%m-%dT%H:%MZ")}
    if medida["razao_valor"] is not None:
        saida["tom_confirma"] = _tom_confirma(medida["razao_valor"], sensor, valor, sensores)
    return saida


def receber(audio: np.ndarray, perfil: fm.Perfil = fm.Perfil()) -> Dict[str, list]:
    sensores = v1.carregar_plano()
    faixa = sensores[0].faixa[0], sensores[-1].faixa[1]
    leituras, rejeitados = [], []
    for achado in modem.localizar(audio):
        try:
            leituras.append(interpretar(modem.demodular(audio, achado, perfil, faixa), sensores))
        except ValueError as erro:
            rejeitados.append({"segundo": round(achado.inicio / v1.TAXA, 3), "motivo": str(erro)})
    return {"leituras": leituras, "rejeitados": rejeitados}


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--com-tom"]
    if len(args) != 1:
        raise SystemExit("uso: python3 -m nautam_elo.v2.receber sinal.wav [--com-tom]")
    saida = receber(ler_wav(args[0]), fm.Perfil("--com-tom" in sys.argv))
    print(json.dumps(saida, ensure_ascii=False, indent=2))
    raise SystemExit(0 if saida["leituras"] and not saida["rejeitados"] else 1)
