"""Testes da especificação pública Elo v2, vetores, códigos reservados e entradas malformadas."""

from __future__ import annotations

import importlib.util
import json
import unittest
from fractions import Fraction
from itertools import combinations, product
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


def _mensagem(campos: dict) -> fm.Mensagem:
    return fm.Mensagem(Fraction(campos["razao"]), campos["minuto_unix"], campos["passo"])


def _crc16_linear(bits: list[int]) -> int:
    """CRC-16 com início zero: a parte linear, que diz como um erro muda o CRC."""
    return v1.crc16(bits) ^ v1.crc16([0] * len(bits))


def _palavras_de_peso_3():
    """Todas as palavras-código RS(15, 13) com exatamente 3 símbolos não nulos."""
    for (i, j, k), ei in product(combinations(range(fm.N_SIMBOLOS), 3), range(1, 16)):
        ai, aj, ak = fm._EXP[i], fm._EXP[j], fm._EXP[k]
        ek = fm._vezes(fm._vezes(ai ^ aj, ei), fm._EXP[-fm._LOG[aj ^ ak] % 15])
        palavra = [0] * fm.N_SIMBOLOS
        palavra[i], palavra[j], palavra[k] = ei, ei ^ ek, ek
        yield palavra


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

    def _conferir_ida_e_volta(self, caso):
        msg = _mensagem(caso["entrada"])
        simbolos = fm.codificar(msg)
        self.assertEqual(simbolos, caso["esperado"]["simbolos"])
        self.assertEqual(fm.decodificar(simbolos), msg)

    def _conferir_codificar_recusado(self, caso):
        with self.assertRaises(ValueError):
            fm.codificar(_mensagem(caso["entrada"]))

    def _conferir_decodificar(self, caso):
        simbolos, esperado = caso["entrada"]["simbolos"], caso["esperado"]
        if esperado["valido"]:
            self.assertEqual(fm.decodificar(simbolos), _mensagem(esperado))
        else:
            with self.assertRaises(ValueError):
                fm.decodificar(simbolos)

    def test_todos_os_vetores_simbolicos_no_python(self):
        conferir = {"ida_e_volta": self._conferir_ida_e_volta, "decodificar": self._conferir_decodificar,
                    "codificar_recusado": self._conferir_codificar_recusado}
        for caso in self.dados["casos"]:
            with self.subTest(caso["id"]):
                conferir[caso["operacao"]](caso)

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
        colisoes = 0
        palavras = list(_palavras_de_peso_3())
        for palavra in palavras:
            bits = [b for s in palavra[:fm.N_DADOS] for b in fm._bits(s, 4)]
            colisoes += _crc16_linear(bits[:36]) == fm._inteiro(bits[36:])
        self.assertEqual(len(palavras), 6825)
        self.assertEqual(colisoes, 0)


class EntradaMalformada(unittest.TestCase):
    def test_quantidade_de_simbolos_diferente_de_15(self):
        # Paridade [0, 0]: sem a conferência do tamanho, a lista cortada passaria.
        simbolos = fm.codificar(fm.Mensagem(Fraction(1, 16), 29934760, 0))
        self.assertEqual(simbolos[13:], [0, 0])
        for ruim in ([], simbolos[:13], simbolos[:14], simbolos + [0], simbolos * 2):
            with self.assertRaisesRegex(ValueError, "15 símbolos inteiros"):
                fm.decodificar(ruim)

    def test_simbolo_fora_da_faixa(self):
        simbolos = fm.codificar(fm.Mensagem(Fraction(9, 11), 29965560, 48))
        for posicao in range(fm.N_SIMBOLOS):
            for ruim in (-1, 16, 1.5, 0.0, 7.0, True, False, None, "7"):
                with self.assertRaisesRegex(ValueError, "0 a 15"):
                    fm.decodificar([*simbolos[:posicao], ruim, *simbolos[posicao + 1:]])


    def test_mensagem_exige_inteiros_estritos_e_endereco_do_h16(self):
        minuto = 29965560
        for razao, quando, passo in ((Fraction(1), minuto, True), (Fraction(1), minuto, 1.0), (Fraction(1), minuto, None),
                                     (Fraction(1), float(minuto), 1), (Fraction(1), True, 1), (True, minuto, 1),
                                     (1.0, minuto, 1), ("1/1", minuto, 1), (Fraction(17, 16), minuto, 1)):
            with self.assertRaises(ValueError, msg=(razao, quando, passo)):
                fm.codificar(fm.Mensagem(razao, quando, passo))
        for dados in ([0] * 12, [0] * 14, [True] * 13, [1.0] * 13):
            with self.assertRaises(ValueError):
                fm.proteger(dados)

    def test_razao_do_tom_de_valor(self):
        msg = fm.Mensagem(Fraction(9, 11), 29965560, 48)
        for ruim in (None, 0, -1.0, 10, 11.0, float("inf"), float("nan"), True, "1"):
            with self.assertRaisesRegex(ValueError, "tom de valor", msg=ruim):
                modem.modular(msg, ruim, fm.Perfil(com_tom=True))
            self.assertEqual(len(modem.modular(msg, ruim, fm.Perfil())), 57600)     # sem tom, é ignorada
        for boa in (0.001, 9.999, Fraction(9, 11)):
            self.assertEqual(len(modem.modular(msg, boa, fm.Perfil(com_tom=True))), 57600)


if __name__ == "__main__":
    unittest.main()
