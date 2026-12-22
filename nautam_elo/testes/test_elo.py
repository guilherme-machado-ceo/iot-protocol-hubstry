"""Testes do enlace. Leituras reais gravadas; o canal é emulado e declarado."""

import ast
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path

import numpy as np

from hpg_core.omnigrid import compute_hn
from nautam_elo import arvore, comparar, metar, modem
from nautam_elo import formato as fm
from nautam_elo.conferir import diferencas
from nautam_elo.receber import receber
from nautam_elo.transmitir import montar

RAIZ = Path(__file__).resolve().parents[2]
GRAVADO = json.loads(comparar.AMOSTRA.read_text(encoding="utf-8"))
AGORA = datetime.fromisoformat(GRAVADO["lido_em"]).timestamp()
SENSORES = fm.carregar_plano()
ESTACOES = sorted({s.estacao for s in SENSORES})


def essenciais(saida):
    return {(x["estacao"], x["grandeza"]): (x["valor"], x["observado_em"])
            for x in saida["leituras"]}


def esperado(boas):
    return {(e, g): (v[g], datetime.fromtimestamp(v["minuto_unix"] * 60, timezone.utc)
                      .strftime("%Y-%m-%dT%H:%MZ"))
        for e, v in boas.items() for g in ("temperatura", "vento")}


class Arvore(unittest.TestCase):
    def test_mesmas_159_razoes_do_nucleo(self):
        self.assertEqual(set(arvore.NOS), compute_hn(16))
        self.assertEqual(len({c for c, _, _ in arvore.NOS.values()}), 159)

    def test_galho_e_faixa_continua(self):
        ordem = sorted(arvore.NOS)
        for r in ordem:
            pos = [i for i, x in enumerate(ordem) if arvore.descende(x, r)]
            self.assertEqual(pos, list(range(pos[0], pos[-1] + 1)))

    def test_plano_fora_da_hierarquia_e_recusado(self):
        plano = json.loads((RAIZ / "nautam_elo/portos.json").read_text(encoding="utf-8"))
        plano["paises"][0]["portos"][0]["razao"] = "5/4"  # galho do Peru
        with tempfile.TemporaryDirectory() as d:
            arq = Path(d) / "p.json"
            arq.write_text(json.dumps(plano), encoding="utf-8")
            with self.assertRaises(ValueError):
                fm.carregar_plano(arq)


class Quadro(unittest.TestCase):
    def test_crc_conhecido(self):
        bits = [(b >> i) & 1 for b in b"123456789" for i in range(7, -1, -1)]
        self.assertEqual(fm.crc16(bits), 0x29B1)

    def test_qualquer_simbolo_trocado_e_detectado(self):
        certo = fm.codificar(Fraction(9, 11), 29965560, -7)
        self.assertEqual(fm.decodificar(certo)["valor"], -7)
        for i in range(len(certo)):
            for novo in range(16):
                if novo != certo[i]:
                    with self.assertRaises(ValueError):
                        fm.decodificar(certo[:i] + [novo] + certo[i + 1:])

    def test_valor_fora_da_faixa_nao_e_cortado(self):
        with self.assertRaises(ValueError):
            fm.valor_para_razao(SENSORES[0], 61)


class TomDeValor(unittest.TestCase):
    def test_tom_e_continuo_dentro_do_galho_e_nao_uma_das_159_razoes(self):
        boas, _ = metar.validar(GRAVADO["registros"], ESTACOES, AGORA)
        razoes = np.array([float(r) for r in arvore.NOS])
        for s in (s for s in SENSORES if s.estacao in boas):
            r = fm.valor_para_razao(s, boas[s.estacao][s.grandeza.nome])
            self.assertTrue(s.faixa[0] < r < s.faixa[1])
            self.assertGreater(np.abs(razoes - r).min(), 1e-6)


class SoPeloAudio(unittest.TestCase):
    """O critério principal: outro processo recebe apenas o WAV."""

    def test_receptor_isolado_recupera_tudo(self):
        boas, _ = metar.validar(GRAVADO["registros"], ESTACOES, AGORA)
        with tempfile.TemporaryDirectory() as d:
            env = {**os.environ, "PYTHONPATH": str(RAIZ)}
            subprocess.run([sys.executable, "-m", "nautam_elo.transmitir", "s.wav",
                            "--amostra", str(comparar.AMOSTRA)],
                           cwd=d, env=env, check=True, capture_output=True)
            self.assertEqual(os.listdir(d), ["s.wav"])
            r = subprocess.run([sys.executable, "-m", "nautam_elo.receber", "s.wav"],
                               cwd=d, env=env, check=True, capture_output=True, text=True)
        saida = json.loads(r.stdout)
        self.assertEqual(essenciais(saida), esperado(boas))
        self.assertEqual(len(saida["leituras"]), 18)
        self.assertEqual(saida["rejeitados"], [])
        enviado = {"transmitidas": boas}
        self.assertEqual(diferencas(enviado, saida), [])
        saida["leituras"][0]["valor"] += 1
        self.assertNotEqual(diferencas(enviado, saida), [])

    def test_receptor_nao_importa_transmissor_nem_fonte(self):
        codigo = ("import sys, nautam_elo.receber; "
                  "print([m for m in sys.modules if m in "
                  "('nautam_elo.transmitir', 'nautam_elo.metar', 'urllib.request')])")
        r = subprocess.run([sys.executable, "-c", codigo], cwd=RAIZ, check=True,
                           capture_output=True, text=True)
        self.assertEqual(ast.literal_eval(r.stdout), [])

    def test_valor_muda_no_audio_muda_na_recepcao(self):
        boas = {"SBRJ": {"minuto_unix": 29965560, "temperatura": 28, "vento": 2}}
        um = receber(montar(boas, SENSORES))["leituras"][0]["valor"]
        boas["SBRJ"]["temperatura"] = 29
        dois = receber(montar(boas, SENSORES))["leituras"][0]["valor"]
        self.assertEqual((um, dois), (28, 29))


class Defeitos(unittest.TestCase):
    def setUp(self):
        self.boas = {"SBRJ": {"minuto_unix": 29965560, "temperatura": 28, "vento": 2}}
        self.audio = montar(self.boas, SENSORES)

    def test_silencio_e_ruido_puro_nao_viram_leitura(self):
        ruido = np.random.default_rng(1).standard_normal(10 * fm.TAXA) * 0.1
        for audio in (np.zeros(fm.TAXA), np.zeros(10), ruido):
            self.assertEqual(receber(audio)["leituras"], [])

    def test_dados_apagados_sao_rejeitados(self):
        a = self.audio.copy()
        ini = int((fm.DUR_ENTRE_QUADROS + 0.75) * fm.TAXA)
        a[ini:ini + int(0.2 * fm.TAXA)] = 0
        saida = receber(a)
        self.assertEqual(len(saida["leituras"]), 1)
        self.assertEqual(len(saida["rejeitados"]), 1)

    def test_audio_cortado_e_rejeitado(self):
        saida = receber(self.audio[:int(0.9 * fm.TAXA)])
        self.assertEqual(saida["leituras"], [])
        self.assertEqual(len(saida["rejeitados"]), 1)

    def test_tom_em_galho_errado_e_rejeitado(self):
        rio = next(s for s in SENSORES if s.estacao == "SBRJ")
        lima = next(s for s in SENSORES if s.estacao == "SPJC")
        onda = modem.modular(fm.valor_para_razao(lima, 28),
                             fm.codificar(rio.razao, 29965560, 28), fm.ALFABETO)
        saida = receber(np.concatenate([np.zeros(500), onda, np.zeros(500)]))
        self.assertEqual(saida["leituras"], [])
        self.assertIn("fora do galho", saida["rejeitados"][0]["motivo"])

    def test_relogio_diferente_ate_um_por_cento(self):
        for fator in comparar.RELOGIOS:
            saida = receber(comparar.esticar(self.audio, fator))
            self.assertEqual(essenciais(saida), esperado(self.boas), fator)

    def test_ruido_moderado(self):
        r = comparar.ensaio(comparar.grades()["harmonica"], self.boas, 5,
                            comparar.Canal(snr_db=-6))
        self.assertEqual((r["recuperado_pct"]["mensagem_integral"], r["aceitos_errados"]),
                         (100.0, 0))
        self.assertEqual(set(r["erro_mediano_do_tom"]), {"temperatura_c", "vento_nos"})


class Fonte(unittest.TestCase):
    def validar(self, muda):
        regs = copy.deepcopy([r for r in GRAVADO["registros"] if r["icaoId"] == "SBRJ"])
        muda(regs)
        return metar.validar(regs, ["SBRJ"], AGORA)

    def test_antigas_nao_sao_transmitidas(self):
        boas, recusas = metar.validar(GRAVADO["registros"], ESTACOES, AGORA)
        self.assertEqual(len(boas), 9)
        self.assertEqual(set(recusas), {"SBST", "MMZO", "MMVR"})

    def test_recusas(self):
        casos = {
            "futuro": lambda r: r[0].update(
                obsTime=1797939000, rawOb=r[0]["rawOb"].replace("221000Z", "221130Z")),
            "estação SPJC": lambda r: r[0].update(rawOb=r[0]["rawOb"].replace("SBRJ", "SPJC")),
            "horário do boletim": lambda r: r[0].update(
                rawOb=r[0]["rawOb"].replace("221000Z", "211000Z")),
            "fora da faixa": lambda r: r[0].update(
                wspd=95, rawOb=r[0]["rawOb"].replace("VRB02KT", "09095G120KT")),
            "sem estação": lambda r: r[0].update(rawOb="28/26 VRB02KT "),
            "boletim ausente": lambda r: r[0].update(rawOb=None),
            "não batem": lambda r: r[0].update(temp=12),
            "sem observação": lambda r: r.clear(),
            "wspd": lambda r: r[0].pop("wspd"),
            "boletim": lambda r: r[0].update(rawOb="METAR SBRJ 221000Z /////KT CAVOK 28/26"),
        }
        for motivo, muda in casos.items():
            boas, recusas = self.validar(muda)
            self.assertEqual(boas, {}, motivo)
            self.assertIn(motivo, recusas["SBRJ"])

    def test_duplicada_vale_a_mais_recente(self):
        def muda(r):
            r.insert(0, {**r[0], "obsTime": r[0]["obsTime"] + 1800, "temp": 27,
                         "rawOb": r[0]["rawOb"].replace("28/26", "27/26")
                         .replace("221000Z", "221030Z")})
        boas, _ = self.validar(muda)
        self.assertEqual(boas["SBRJ"]["temperatura"], 27)

    def test_virada_de_mes_e_de_ano(self):
        # 23:50 de 31/12/2026, lido aos 10 minutos de 01/01/2027.
        observado = datetime(2026, 12, 31, 23, 50, tzinfo=timezone.utc).timestamp()
        reg = {"icaoId": "SBRJ", "obsTime": observado, "temp": 28, "wspd": 2}
        for dia, aceito in (("312350", True), ("012350", False), ("302350", False)):
            bruto = {**reg, "rawOb": f"METAR SBRJ {dia}Z VRB02KT CAVOK 28/26 Q1011"}
            boas, _ = metar.validar([bruto], ["SBRJ"], observado + 1200)
            self.assertEqual("SBRJ" in boas, aceito, dia)

    def test_boletim_corrigido_e_especial(self):
        for inicio in ("METAR COR SBRJ", "SPECI SBRJ", "SBRJ"):
            boas, _ = self.validar(lambda r: r[0].update(
                rawOb=r[0]["rawOb"].replace("METAR SBRJ", inicio)))
            self.assertIn("SBRJ", boas, inicio)

    def test_temperatura_negativa_e_rajada(self):
        self.assertEqual(metar._do_boletim("METAR SAWH 221000Z 24025G40KT 9999 M03/M08 Q0990"),
                         (-3, 25))


if __name__ == "__main__":
    unittest.main()
