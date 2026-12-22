"""Leitura das fontes públicas do dashboard, sobre observações reais já gravadas (sem rede)."""
import copy
import json
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path.insert(0, RAIZ)
import dados_reais as d  # noqa: E402

with open(os.path.join(RAIZ, "server/tests/fixtures/smtr/smtr-483-20261213T143600Z.json"), encoding="utf-8") as f:
    SMTR = json.load(f)
SMTR_AGORA = datetime(2026, 12, 13, 14, 38, 58, tzinfo=timezone.utc)
# Linhas reais do ONS (31/10/2026, 23h de Brasília), as mesmas de server/tests/unit/live.test.ts.
ONS = """.0;11371.368;11567.56
SE ;SUDESTE/CENTRO-OESTE;2026-10-31 23:00:00;31617.295999999995;7036.925;201.886;0.0;41333.505;-2477.398
SIN;SISTEMA INTERLIGADO NACIONAL;2026-10-31 23:00:00;51080.512;11371.368;11567.566000000004;0.0;74019.45;0.0
"""
ONS_AGORA = datetime(2026, 11, 2, 12, tzinfo=timezone.utc)


class Ons(unittest.TestCase):
    def test_valores_e_instante(self):
        ls = d.interpretar_ons(ONS, ONS_AGORA)
        self.assertEqual([l.valor for l in ls], [74019.45, 51080.512, 11567.566000000004, 0.0])
        self.assertEqual(ls[0].observado_em, datetime(2026, 11, 1, 2, tzinfo=timezone.utc))

    def test_data_futura_e_recusada(self):
        d.interpretar_ons(ONS, datetime(2026, 11, 1, 2, tzinfo=timezone.utc))  # no próprio instante, aceita
        with self.assertRaisesRegex(d.FonteIndisponivel, "futura"):
            d.interpretar_ons(ONS, datetime(2026, 11, 1, 1, 59, 59, tzinfo=timezone.utc))

    def test_saturacao_e_sinalizada(self):
        l = d.Leitura("x", 120.0, "km/h", 100.0, ONS_AGORA)
        self.assertTrue(d.saturada(l))
        self.assertEqual(d.valor_de(d.amplitude(l), l), 100.0)
        self.assertFalse(d.saturada(d.Leitura("x", 100.0, "km/h", 100.0, ONS_AGORA)))

    def test_antiga_ou_vazia_falha_sem_substituto(self):
        with self.assertRaises(d.FonteIndisponivel):
            d.interpretar_ons(ONS, ONS_AGORA + timedelta(days=10))
        with self.assertRaises(d.FonteIndisponivel):
            d.interpretar_ons("", ONS_AGORA)


class Smtr(unittest.TestCase):
    def test_um_por_veiculo_sem_coordenadas(self):
        ls = d.interpretar_smtr(SMTR, SMTR_AGORA)
        self.assertEqual(len(ls), 12)
        self.assertEqual(len({l.nome for l in ls}), 12)
        self.assertNotIn("latitude", repr(ls))

    def test_ordem_de_chegada_nao_muda_o_resultado(self):
        inv = copy.deepcopy(SMTR)
        inv["data"].reverse()
        self.assertEqual(d.interpretar_smtr(inv, SMTR_AGORA), d.interpretar_smtr(SMTR, SMTR_AGORA))

    def test_antiga_incompleta_ou_invalida_falha_sem_substituto(self):
        for env, agora in ((SMTR, SMTR_AGORA + timedelta(hours=1)), ({**SMTR, "next_cursor": "x"}, SMTR_AGORA),
                           ({"data": None}, SMTR_AGORA), ({"data": [{}]}, SMTR_AGORA)):
            with self.assertRaises(d.FonteIndisponivel):
                d.interpretar_smtr(env, agora)

    def test_amplitude_ida_e_volta(self):
        for l in d.interpretar_smtr(SMTR, SMTR_AGORA):
            self.assertAlmostEqual(d.valor_de(d.amplitude(l), l), min(l.valor, l.maximo), places=9)


if __name__ == "__main__":
    unittest.main()
