"""Transmissor: lê observações reais e grava um arquivo de áudio (WAV).

    python3 -m nautam_elo.transmitir sinal.wav                      # ao vivo
    python3 -m nautam_elo.transmitir sinal.wav --amostra arquivo    # gravadas
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import wave
from datetime import datetime
from pathlib import Path
from typing import Dict, List

import numpy as np

from nautam_elo import formato as fm
from nautam_elo import metar, modem


def montar(boas: Dict[str, dict], sensores: List[fm.Sensor]) -> np.ndarray:
    silencio = np.zeros(int(fm.DUR_ENTRE_QUADROS * fm.TAXA))
    grade = modem.Grade(sensores, fm.ALFABETO)
    partes = [silencio]
    for s in sensores:
        if s.estacao not in boas:
            continue
        leitura = boas[s.estacao]
        valor = leitura[s.grandeza.nome]
        simbolos = fm.codificar(s.razao, leitura["minuto_unix"], valor)
        partes += [modem.modular(fm.valor_para_razao(s, valor), simbolos, grade),
                   silencio]
    return np.concatenate(partes)


def gravar_wav(caminho: str, audio: np.ndarray) -> None:
    with wave.open(caminho, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(fm.TAXA)
        w.writeframes((np.clip(audio, -1, 1) * 32767).round().astype("<i2").tobytes())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("saida")
    ap.add_argument("--amostra", type=Path, help="observações reais já gravadas")
    args = ap.parse_args()
    sensores = fm.carregar_plano()
    estacoes = sorted({s.estacao for s in sensores})
    try:
        if args.amostra:
            gravado = json.loads(args.amostra.read_text(encoding="utf-8"))
            registros = gravado["registros"]
            agora = datetime.fromisoformat(gravado["lido_em"]).timestamp()
        else:
            registros, agora = metar.baixar(estacoes), time.time()
        boas, recusas = metar.validar(registros, estacoes, agora)
        if not boas:
            raise metar.FonteIndisponivel("nenhuma observação recente e válida")
    except metar.FonteIndisponivel as erro:
        print(f"nada transmitido: {erro}", file=sys.stderr)
        return 3
    audio = montar(boas, sensores)
    gravar_wav(args.saida, audio)
    print(json.dumps({"origem": "gravada" if args.amostra else "ao vivo",
                      "segundos": round(len(audio) / fm.TAXA, 1),
                      "transmitidas": boas, "nao_transmitidas": recusas},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
