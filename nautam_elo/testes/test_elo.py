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
from nautam_elo import arvore, comparar, energia, experimentos, metar, modem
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
                             fm.codificar(rio.razao, 29965560, 28),
                             modem.Grade(SENSORES, fm.ALFABETO))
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


class Energia(unittest.TestCase):
    def test_endereco_e_valor_custam_a_mesma_energia_no_tom_e_nos_dados(self):
        partes = (comparar.SIMBOLOS_ENDERECO, comparar.SIMBOLOS_VALOR)
        tons = sum(p.stop - p.start for p in partes)
        self.assertAlmostEqual(tons * fm.DUR_SIMBOLO, fm.DUR_VALOR)
        # Os trechos medidos são mesmo os do endereço e os do valor.
        base = fm.codificar(Fraction(9, 11), 29965560, 28)
        for outro, parte in ((fm.codificar(Fraction(6, 7), 29965560, 28), partes[0]),
                             (fm.codificar(Fraction(9, 11), 29965560, 2047), partes[1])):
            mudou = [i for i in range(13) if base[i] != outro[i]]
            self.assertTrue(mudou and all(parte.start <= i < parte.stop for i in mudou))

    def test_codigo_compacto_e_unico_e_volta_inteiro(self):
        codigos = {tuple(energia.codigo_compacto(i, s, s.grandeza.minimo + v))
                   for i, s in enumerate(SENSORES) for v in range(energia.VALORES)}
        self.assertEqual(len(codigos), len(SENSORES) * energia.VALORES)
        self.assertLess(max(map(max, codigos)), len(fm.ALFABETO))
        boas, _ = metar.validar(GRAVADO["registros"], ESTACOES, AGORA)
        for nome, grade in comparar.grades().items():
            self.assertEqual(energia.ensaio_compacto(grade, boas, 1, None), 100.0, nome)

    def test_tom_curto_funciona_sem_ruido(self):
        boas, _ = metar.validar(GRAVADO["registros"], ESTACOES, AGORA)
        for nome, grade in comparar.grades(fm.DUR_SIMBOLO).items():
            r = comparar.ensaio(grade, boas, 1, comparar.Canal())["recuperado_pct"]
            self.assertEqual((r["sensor"], r["valor"]), (100.0, 100.0), nome)


class Experimentos(unittest.TestCase):
    def test_energias_medidas_cumprem_cada_criterio(self):
        e = {n: v["harmonica"] for n, v in experimentos.energias().items()}
        campos = ("tom_de_valor", "endereco", "horario", "valor")
        self.assertAlmostEqual(e["E0_original"]["tom_de_valor"], 5.416, delta=0.01)
        for nome in ("E1a_por_simbolo_200_ms", "E1b_por_simbolo_40_ms"):
            self.assertAlmostEqual(e[nome]["tom_de_valor"], e[nome]["simbolo_medio"], places=2)
        por_campo = [e["E2_por_campo"][c] for c in campos]
        self.assertAlmostEqual(max(por_campo), min(por_campo), places=2)
        self.assertAlmostEqual(e["E2_por_campo"]["quadro_inteiro"],
                               e["E0_original"]["quadro_inteiro"], places=2)
        cinco = e["E3a_mesma_informacao_5_tons"]
        self.assertAlmostEqual(cinco["endereco"] + cinco["valor"], cinco["tom_de_valor"], places=1)
        self.assertAlmostEqual(e["E3b_mesma_informacao_3_tons"]["tom_de_valor"],
                               e["E0_original"]["tom_de_valor"], places=2)

    def test_E0_reproduz_o_ensaio_publicado(self):
        boas = comparar.leituras_reais()
        for nome, grade in comparar.grades().items():
            antes = comparar.ensaio(grade, boas, 3, comparar.Canal(snr_db=-20))
            _, notas = experimentos.rodar(("E0_original", nome, -20, 3))
            agora = experimentos.resumir(notas)["todas"]
            self.assertEqual({n: agora[n]["pct"] for n in comparar.NIVEIS},
                             antes["recuperado_pct"])

    def test_intervalos_de_confianca(self):
        self.assertEqual(experimentos.wilson(50, 100)["ic95"], [40.4, 59.6])
        self.assertEqual(experimentos.wilson(0, 0)["pct"], None)
        x = [{"sensor_id": 0, "v": True}] * 4
        self.assertEqual(experimentos.diferenca_pareada(x, x, "v"), {"pontos": 0.0, "ic95": [0.0, 0.0]})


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

    def test_vento_fracionario_nao_e_truncado(self):
        boas, recusas = self.validar(lambda r: r[0].update(wspd=2.9))
        self.assertEqual(boas, {})
        self.assertIn("não batem", recusas["SBRJ"])

    def test_registro_malformado_nao_derruba_as_outras_estacoes(self):
        bons = [r for r in GRAVADO["registros"] if r["icaoId"] != "SBRJ"]
        rio = next(r for r in GRAVADO["registros"] if r["icaoId"] == "SBRJ")
        ruins = [{"obsTime": x} for x in ("xx", str(rio["obsTime"]), [1], None, True, 1e20, -1e20,
                                          10 ** 400, float("nan"))]
        ruins += [{"icaoId": ["SBRJ"]}, {"icaoId": None}, {"temp": "28"}, {"wspd": {}}]
        for ruim in ruins:
            boas, recusas = metar.validar([{**rio, **ruim}, *bons], ESTACOES, AGORA)
            self.assertEqual((len(boas), "SBRJ" in recusas), (8, True), ruim)

    def test_sem_horario_nao_substitui_registro_valido(self):
        for ordem in (0, 1):
            boas, _ = self.validar(lambda r: r.insert(ordem, {**r[0], "obsTime": "xx"}))
            self.assertIn("SBRJ", boas)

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
