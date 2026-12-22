"""Receptor: recebe SÓ um arquivo de áudio e devolve as leituras em JSON.

    python3 -m nautam_elo.receber sinal.wav

Conhece de antemão apenas o formato do quadro e o plano público de endereços.
Não acessa a rede e não importa o transmissor nem o leitor da fonte.
"""

from __future__ import annotations

import json
import sys
import wave
from datetime import datetime, timezone
from fractions import Fraction
from typing import Dict, List

import numpy as np

from nautam_elo import formato as fm
from nautam_elo import modem

# Diferença aceita entre o tom de valor e os dados, em graus ou nós.
TOLERANCIA = 1.0


def ler_wav(caminho: str) -> np.ndarray:
    with wave.open(caminho, "rb") as w:
        if (w.getframerate(), w.getsampwidth()) != (fm.TAXA, 2):
            raise ValueError("o áudio precisa ter 48 kHz e 16 bits")
        bruto = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
        return bruto.reshape(-1, w.getnchannels()).mean(axis=1) / 32768.0


def sensor_pelo_tom(razao: float, sensores: List[fm.Sensor]) -> fm.Sensor | None:
    """O galho em que o tom caiu diz qual é o sensor."""
    return next((s for s in sensores if s.faixa[0] < razao < s.faixa[1]), None)


def _sensor_confirmado(razao_tom: float, endereco: Fraction,
                       sensores: List[fm.Sensor]) -> fm.Sensor:
    pelos_dados = next((s for s in sensores if s.razao == endereco), None)
    if pelos_dados is None:
        raise ValueError(f"endereço {endereco} não está no plano")
    if sensor_pelo_tom(razao_tom, sensores) is not pelos_dados:
        raise ValueError("o tom de valor caiu fora do galho indicado nos dados")
    return pelos_dados


def interpretar(medida: Dict[str, object], sensores: List[fm.Sensor]) -> Dict[str, object]:
    """Confronta o que o tom de valor diz com o que os dados dizem."""
    dados = fm.decodificar(medida["simbolos"])
    sensor = _sensor_confirmado(medida["razao_valor"], dados["razao"], sensores)
    valor_tom = fm.razao_para_valor(sensor, medida["razao_valor"])
    if abs(valor_tom - dados["valor"]) > TOLERANCIA:
        raise ValueError("o tom de valor não confirma o valor dos dados")
    hora = datetime.fromtimestamp(dados["minuto_unix"] * 60, timezone.utc)
    return {"pais": sensor.pais, "porto": sensor.porto,
            "estacao": sensor.estacao, "grandeza": sensor.grandeza.nome,
            "unidade": sensor.grandeza.unidade, "endereco": str(sensor.razao),
            "valor": dados["valor"], "valor_pelo_tom": round(valor_tom, 2),
            "observado_em": hora.strftime("%Y-%m-%dT%H:%MZ")}


def receber(audio: np.ndarray, sensores: List[fm.Sensor] | None = None) -> Dict[str, list]:
    sensores = sensores or fm.carregar_plano()
    leituras, rejeitados = [], []
    for inicio in modem.localizar(audio):
        try:
            medida = modem.demodular(audio, inicio, modem.Grade(sensores, fm.ALFABETO))
            leituras.append(interpretar(medida, sensores))
        except ValueError as erro:
            rejeitados.append({"segundo": round(inicio / fm.TAXA, 3), "motivo": str(erro)})
    return {"leituras": leituras, "rejeitados": rejeitados}


def main() -> int:
    if len(sys.argv) != 2:
        print("uso: python3 -m nautam_elo.receber sinal.wav", file=sys.stderr)
        return 2
    saida = receber(ler_wav(sys.argv[1]))
    print(json.dumps(saida, ensure_ascii=False, indent=2))
    return 0 if saida["leituras"] and not saida["rejeitados"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
