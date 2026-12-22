"""Versão 2 do enlace. Leituras reais gravadas; canal emulado e declarado."""

import json
import os
import random
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

import numpy as np

from nautam_elo import comparar as comparar1
from nautam_elo import formato as v1
from nautam_elo import receber as receber1
from nautam_elo import transmitir as transmitir1
from nautam_elo.conferir import diferencas
from nautam_elo.v2 import comparar, transmitir
from nautam_elo.v2 import formato as fm
from nautam_elo.v2.receber import receber

RAIZ = Path(__file__).resolve().parents[2]
BOAS = comparar1.leituras_reais()
PERFIS = (fm.Perfil(), fm.Perfil(com_tom=True))
MSG = fm.Mensagem(Fraction(9, 11), 29965560, 48)


class Codigo(unittest.TestCase):
    def test_ida_e_volta_em_todos_os_enderecos(self):
        for razao in fm.RAZOES:
            for passo in (0, 40, 80):
                m = fm.Mensagem(razao, 29965560, passo)
                self.assertEqual(fm.decodificar(fm.codificar(m)), m)

    def test_corrige_qualquer_simbolo_errado(self):
        certo = fm.codificar(MSG)
        for i in range(fm.N_SIMBOLOS):
            for troca in range(1, 16):
                ruim = list(certo)
                ruim[i] ^= troca
                self.assertEqual(fm.decodificar(ruim), MSG)

    def test_dois_ou_mais_erros_nunca_viram_mensagem_errada_na_amostra(self):
        sorteio, certo = random.Random(7), fm.codificar(MSG)
        for _ in range(5000):
            ruim = list(certo)
            for i in sorteio.sample(range(fm.N_SIMBOLOS), sorteio.randint(2, 6)):
                ruim[i] ^= sorteio.randint(1, 15)
            with self.assertRaises(ValueError):
                fm.decodificar(ruim)

    def test_limites(self):
        for ruim in (MSG._replace(passo=81), MSG._replace(passo=-1),
                     MSG._replace(minuto_unix=fm.EPOCA - 1),
                     MSG._replace(minuto_unix=fm.EPOCA + (1 << fm.BITS_MINUTO))):
            with self.assertRaises(ValueError):
                fm.codificar(ruim)


class Enlace(unittest.TestCase):
    def test_so_pelo_audio_em_outro_processo(self):
        with tempfile.TemporaryDirectory() as d:
            env = {**os.environ, "PYTHONPATH": str(RAIZ)}
            enviado = Path(d) / "enviado.json"
            enviado.write_text(json.dumps({"transmitidas": BOAS}), encoding="utf-8")
            for extra in ([], ["--com-tom"]):
                subprocess.run([sys.executable, "-m", "nautam_elo.v2.transmitir", str(enviado),
                                "s.wav", *extra], cwd=d, env=env, check=True)
                r = subprocess.run([sys.executable, "-m", "nautam_elo.v2.receber", "s.wav", *extra],
                                   cwd=d, env=env, check=True, capture_output=True, text=True)
                saida = json.loads(r.stdout)
                self.assertEqual(diferencas({"transmitidas": BOAS}, saida), [])
                self.assertEqual((len(saida["leituras"]), saida["rejeitados"]), (18, []))
                self.assertEqual([x.get("tom_confirma") for x in saida["leituras"]],
                                 [True if extra else None] * 18)

    def test_relogio_diferente_ate_um_por_cento(self):
        audio = transmitir.montar({"SBRJ": BOAS["SBRJ"]})
        for fator in (0.99, 0.9935, 0.998, 1.002, 1.0065, 1.01):
            self.assertEqual(len(receber(comparar1.esticar(audio, fator))["leituras"]), 2, fator)

    def test_versoes_nao_se_confundem(self):
        antiga = transmitir1.montar(BOAS, v1.carregar_plano())
        for perfil in PERFIS:
            self.assertEqual(receber(antiga, perfil)["leituras"], [])
            self.assertEqual(receber1.receber(transmitir.montar(BOAS, perfil))["leituras"], [])
            outro = fm.Perfil(not perfil.com_tom)
            self.assertEqual(receber(transmitir.montar(BOAS, perfil), outro)["leituras"], [])

    def test_silencio_ruido_e_corte(self):
        ruido = np.random.default_rng(3).standard_normal(20 * v1.TAXA) * 0.1
        inteiro = transmitir.montar({"SBRJ": BOAS["SBRJ"]})
        for audio in (np.zeros(0), np.zeros(v1.TAXA * 2), ruido, inteiro[:int(1.0 * v1.TAXA)]):
            self.assertEqual(receber(audio)["leituras"], [])


class ComparacaoJusta(unittest.TestCase):
    def test_mesma_duracao_e_mesma_energia(self):
        for alvo in comparar.alvos():
            ref = comparar.quadro("v1", alvo)
            for versao in ("v2", "v2_com_tom"):
                q = comparar.quadro(versao, alvo)
                self.assertLessEqual(abs(len(q) - len(ref)), 15)
                self.assertAlmostEqual(np.sum(q ** 2) / np.sum(ref ** 2), 1.0, places=9)

    def test_sem_ruido_relevante_as_tres_chegam_inteiras(self):
        for versao in comparar.VERSOES:
            _, notas = comparar.rodar((versao, (0, 1.0), 1))
            self.assertTrue(all(x["inicio"] and x["mensagem"] for x in notas), versao)


if __name__ == "__main__":
    unittest.main()
