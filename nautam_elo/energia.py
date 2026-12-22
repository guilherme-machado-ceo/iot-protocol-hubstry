"""O tom de valor sobrevive mais ao ruído por mérito próprio ou por ter mais energia?

    python3 -m nautam_elo.energia resultado-energia.json

Três confrontos com energia igual, no mesmo receptor e com o mesmo ruído:

1. mesma informação: endereço e valor pelo tom (um tom de 200 ms) contra
   endereço e valor pelos dados (5 tons de 40 ms, também 200 ms);
2. código compacto: 24 sensores x 81 valores cabem em 3 tons. Eles ocupam os
   mesmos 200 ms do tom de valor, no mesmo lugar do quadro;
3. mesmo tom: o tom de valor reduzido a 40 ms, a duração de um tom de dados.

No tom, "valor" aceita erro de até 1 °C ou 1 nó; nos dados, o valor é exato.
Aqui a DURAÇÃO é igual, mas as rampas de cada tom fazem o tom único levar cerca
de 8% mais energia que cinco tons curtos. experimentos.py refaz o confronto com a
energia medida e igualada; este arquivo fica como registro do primeiro ensaio.

Leituras reais; canal emulado em software. Nenhum dos lados tem verificação de
erro aqui: conta-se o que chegou certo, conferindo com o que foi enviado.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict, List

import numpy as np

from nautam_elo import formato as fm
from nautam_elo import modem
from nautam_elo.comparar import (NIVEIS, PELOS_DADOS, REPETICOES, Canal, com_ruido, ensaio,
                                 grades, leituras_reais, onda_do_quadro)

SNRS_DB = [-14, -16, -18, -20, -22]
DURACOES = {"tom_de_200_ms": fm.DUR_VALOR, "tom_de_40_ms": fm.DUR_SIMBOLO}


VALORES = 81          # -20 a 60 °C ou 0 a 80 nós, de 1 em 1
TONS_COMPACTOS = 3    # 24 x 81 = 1.944 mensagens < 16 ** 3
INICIO_DO_TOM = fm.DUR_VARREDURA + fm.DUR_PAUSA + fm.DUR_PILOTO
MARGEM = 960          # silêncio que onda_do_quadro põe antes do quadro


def codigo_compacto(indice: int, sensor: fm.Sensor, valor: int) -> List[int]:
    n = indice * VALORES + int(valor - sensor.grandeza.minimo)
    return [n // 256, n // 16 % 16, n % 16]


def _trecho(k: int, piloto: float) -> tuple:
    """Começo e fim do k-ésimo tom compacto, em amostras contadas do quadro."""
    dur, escala = fm.DUR_VALOR / TONS_COMPACTOS, fm.F0 / piloto
    ini = INICIO_DO_TOM * escala + (k * dur + 0.003) * escala
    return int(ini * fm.TAXA), int((ini + (dur - 0.006) * escala) * fm.TAXA)


def onda_compacta(onda: np.ndarray, codigo: List[int], grade: modem.Grade) -> np.ndarray:
    """Troca o tom de valor pelos três tons, sem mexer no resto do quadro."""
    tons = np.concatenate([modem.tom(fm.F0 * grade.alfabeto[c], fm.DUR_VALOR / TONS_COMPACTOS)
                           for c in codigo])
    ini = MARGEM + round(INICIO_DO_TOM * fm.TAXA)
    onda = onda.copy()
    onda[ini:ini + len(tons)] = modem.AMPLITUDE * tons
    return onda


def ler_compacto(sinal: np.ndarray, grade: modem.Grade) -> List[int]:
    inicios = modem.localizar(sinal)
    if not inicios:
        return []
    try:
        piloto = modem.demodular(sinal, inicios[0], grade)["piloto_hz"]
    except ValueError:
        return []
    freqs = np.array(grade.alfabeto) * piloto
    trechos = [_trecho(k, piloto) for k in range(TONS_COMPACTOS)]
    return [modem.ler_simbolo(sinal[inicios[0] + a:inicios[0] + b], freqs) for a, b in trechos]


def ensaio_compacto(grade: modem.Grade, boas: Dict[str, dict], repeticoes: int,
                    snr_db: float | None) -> float:
    certos: List[bool] = []
    ativos = [(i, s) for i, s in enumerate(grade.sensores) if s.estacao in boas]
    for i, s in ativos:
        leitura = boas[s.estacao]
        codigo = codigo_compacto(i, s, leitura[s.grandeza.nome])
        onda = onda_compacta(onda_do_quadro(s, leitura, grade, 1.0), codigo, grade)
        certos += [ler_compacto(com_ruido(onda, snr_db, [i, rep]), grade) == codigo
                   for rep in range(repeticoes)]
    return round(100 * sum(certos) / len(certos), 1)


def medir(repeticoes: int = REPETICOES) -> dict:
    boas = leituras_reais()
    canais = {f"{db} dB": Canal(snr_db=db, niveis=NIVEIS + PELOS_DADOS) for db in SNRS_DB}
    return {"canal": "emulado em software", "leituras": "reais (NOAA, METAR)",
            **{nome: {g: {db: ensaio(grade, boas, repeticoes, canal)
                          for db, canal in canais.items()}
                      for g, grade in grades(dur).items()}
               for nome, dur in DURACOES.items()},
            "codigo_compacto_200_ms_pct": {
                g: {f"{db} dB": ensaio_compacto(grade, boas, repeticoes, db) for db in SNRS_DB}
                for g, grade in grades().items()}}


if __name__ == "__main__":
    texto = json.dumps(medir(), ensure_ascii=False, indent=2)
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(texto + "\n", encoding="utf-8")
    print(texto)
