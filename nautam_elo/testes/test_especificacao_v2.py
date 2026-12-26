"""Testes da especificação pública Elo v2, vetores, códigos reservados e defeitos provados."""

from __future__ import annotations

import importlib.util
import json
import unittest
from fractions import Fraction
from itertools import combinations
from pathlib import Path

from nautam_elo import formato as v1
from nautam_elo.v2 import formato as fm
from nautam_elo.v2 import modem

RAIZ = Path(__file__).resolve().parents[2]
ARQUIVO_VETORES = RAIZ / "spec/vetores/elo-v2.json"
SCRIPT_GERADOR = RAIZ / "spec/vetores/gerar_vetores.py"


def _carregar_gerador():
    spec = importlib.util.spec_from_file_location("gerar_vetores_elo_v2", SCRIPT_GERADOR)
    assert spec and spec.loader
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def _montar_com_codigo14(codigo14: int, delta22: int = 30840) -> list[int]:
    corpo = fm._bits(codigo14, 14) + fm._bits(delta22, fm.BITS_MINUTO)
    todos = corpo + fm._bits(v1.crc16(corpo), 16)
    dados = [fm._inteiro(todos[i:i + 4]) for i in range(0, len(todos), 4)]
    return fm.proteger(dados)


class VetoresEspecificacaoV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texto_atual = ARQUIVO_VETORES.read_text(encoding="utf-8")
        cls.dados = json.loads(cls.texto_atual)

    def test_arquivo_de_vetores_nao_diverge_do_gerador(self):
        gerador = _carregar_gerador()
        esperado = gerador.serializar(gerador.construir_vetores())
        self.assertEqual(
            self.texto_atual,
            esperado,
            "spec/vetores/elo-v2.json divergiu do gerado por spec/vetores/gerar_vetores.py",
        )

    def test_cobertura_minima_e_categorias_obrigatorias(self):
        self.assertGreaterEqual(self.dados["total_casos_simbolicos"], 60)
        self.assertEqual(len(self.dados["casos"]), self.dados["total_casos_simbolicos"])
        categorias = {c["categoria"] for c in self.dados["casos"]}
        self.assertTrue(
            {
                "valido",
                "extremo",
                "minuto_limite",
                "um_erro_corrigivel",
                "dois_erros_recusados",
                "crc_invalido",
                "codigo_reservado",
            }.issubset(categorias)
        )

    def test_todos_os_vetores_simbolicos_no_python(self):
        for caso in self.dados["casos"]:
            op = caso["operacao"]
            ent = caso["entrada"]
            esp = caso["esperado"]
            if op == "ida_e_volta":
                msg = fm.Mensagem(Fraction(ent["razao"]), ent["minuto_unix"], ent["passo"])
                simbolos = fm.codificar(msg)
                self.assertEqual(simbolos, esp["simbolos"], caso["id"])
                self.assertEqual(fm.decodificar(simbolos), msg, caso["id"])
            elif op == "codificar_recusado":
                msg = fm.Mensagem(Fraction(ent["razao"]), ent["minuto_unix"], ent["passo"])
                with self.assertRaises(ValueError, msg=caso["id"]):
                    fm.codificar(msg)
            elif op == "decodificar":
                if esp["valido"]:
                    esperada = fm.Mensagem(Fraction(esp["razao"]), esp["minuto_unix"], esp["passo"])
                    self.assertEqual(fm.decodificar(ent["simbolos"]), esperada, caso["id"])
                else:
                    with self.assertRaises(ValueError, msg=caso["id"]):
                        fm.decodificar(ent["simbolos"])
            else:
                self.fail(f"operação desconhecida: {op}")

    def test_audio_pontos_de_controle_com_tolerancia(self):
        for perfil_info in self.dados["audio"]["perfis"]:
            ent = perfil_info["entrada"]
            msg = fm.Mensagem(Fraction(ent["razao"]), ent["minuto_unix"], ent["passo"])
            perfil = fm.Perfil(com_tom=perfil_info["perfil"]["com_tom"])
            onda = modem.modular(msg, ent["razao_valor"], perfil)
            self.assertEqual(len(onda), perfil_info["total_amostras"], perfil_info["id"])
            tol = perfil_info["tolerancia_amostra"]
            for pt in perfil_info["pontos_de_controle"]:
                self.assertAlmostEqual(
                    float(onda[pt["indice"]]),
                    pt["valor"],
                    delta=tol,
                    msg=f"{perfil_info['id']} ponto {pt['segmento']} ({pt['indice']})",
                )
            energia = sum(float(x) * float(x) for x in onda)
            self.assertAlmostEqual(
                energia,
                perfil_info["energia_soma_quadrados"],
                delta=perfil_info["tolerancia_energia"],
                msg=perfil_info["id"],
            )


class CodigosReservadosEPropriedadesV2(unittest.TestCase):
    def test_receptor_atual_recusa_todos_os_codigos_reservados_12879_a_16383(self):
        # Maior código válido (12.878) é aceito.
        ultimo_valido = _montar_com_codigo14(12878)
        self.assertEqual(fm.decodificar(ultimo_valido), fm.Mensagem(Fraction(16, 1), 29965560, 80))

        # Todos os 3.505 códigos reservados (12.879 até 16.383) são recusados mesmo com CRC e RS válidos.
        for codigo in range(12879, 16384):
            simbolos = _montar_com_codigo14(codigo)
            with self.assertRaises(ValueError, msg=f"código reservado {codigo} deveria ser recusado"):
                fm.decodificar(simbolos)

    def test_prova_exaustiva_nenhum_erro_duplo_passa_no_crc16(self):
        # Qualquer erro de 2 símbolos que passe pelas síndromes gera erro efetivo de peso 3 em RS(15, 13).
        # Como RS e CRC-16 são lineares em GF(2), basta testar as 6.825 palavras-código RS de peso 3.
        def crc16_init_zero(bits: list[int]) -> int:
            crc = 0
            for bit in bits:
                topo = (crc >> 15) & 1
                crc = (crc << 1) & 0xFFFF
                if topo ^ bit:
                    crc ^= 0x1021
            return crc

        colisoes = 0
        total = 0
        for i, j, k in combinations(range(fm.N_SIMBOLOS), 3):
            ai, aj, ak = fm._EXP[i], fm._EXP[j], fm._EXP[k]
            inv_jk = fm._EXP[-fm._LOG[aj ^ ak] % 15]
            for ei in range(1, 16):
                ek = fm._vezes(fm._vezes(ai ^ aj, ei), inv_jk)
                ej = ei ^ ek
                total += 1
                cw = [0] * fm.N_SIMBOLOS
                cw[i], cw[j], cw[k] = ei, ej, ek
                bits = [b for s in cw[:fm.N_DADOS] for b in fm._bits(s, 4)]
                if crc16_init_zero(bits[:36]) == fm._inteiro(bits[36:]):
                    colisoes += 1
        self.assertEqual(total, 6825)
        self.assertEqual(colisoes, 0)


class DefeitosConhecidosPythonV2(unittest.TestCase):
    """Provas executáveis de defeitos no código v2 atual em Python (sem alterar nautam_elo/v2/)."""

    def test_defeito_decodificar_aceita_lista_truncada_quando_paridade_e_zero(self):
        msg = fm.Mensagem(Fraction(1, 16), 29934760, 0)
        simbolos = fm.codificar(msg)
        self.assertEqual(simbolos[13:], [0, 0])
        # Defeito: decodificar() não exige len(simbolos) == 15 e aceita 13 ou 14 símbolos.
        self.assertEqual(fm.decodificar(simbolos[:13]), msg)
        self.assertEqual(fm.decodificar(simbolos[:14]), msg)

    def test_defeito_decodificar_lanca_index_error_em_vez_de_value_error_com_16_simbolos(self):
        simbolos = fm.codificar(fm.Mensagem(Fraction(9, 11), 29965560, 48))
        # Defeito: _EXP[15] estoura IndexError em vez de ValueError.
        with self.assertRaises(IndexError):
            fm.decodificar(simbolos + [0])

    def test_defeito_decodificar_lanca_key_error_em_vez_de_value_error_para_simbolo_fora_da_faixa(self):
        simbolos = fm.codificar(fm.Mensagem(Fraction(9, 11), 29965560, 48))
        simbolos[0] = 16
        # Defeito: _LOG[16] estoura KeyError em vez de ValueError.
        with self.assertRaises(KeyError):
            fm.decodificar(simbolos)


if __name__ == "__main__":
    unittest.main()
