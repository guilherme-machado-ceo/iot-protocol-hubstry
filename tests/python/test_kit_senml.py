"""nautam_kit: saída SenML conferida por um leitor independente."""

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from nautam_kit import ErroPlano, identificar  # noqa: E402
from nautam_kit.senml import UNIDADES, para_senml  # noqa: E402
from tests.python.kit_apoio import comando  # noqa: E402

CENARIO = json.loads((RAIZ / "nautam_kit" / "cenario.json").read_text(encoding="utf-8"))

# --- Leitor SenML independente ---------------------------------------------------------
# Conhece só a RFC 8428. Usa apenas `json` e `re` e não toca em nada de nautam_kit.

RFC_NOME = re.compile(r"[A-Za-z0-9][A-Za-z0-9\-:./_]*")                      # seção 4.5.1
RFC_UNIDADES = set(                                                          # seção 12.1, tabela 6
    "m kg g s A K cd mol Hz rad sr N Pa J W C V F Ohm S Wb T H Cel lm lx Bq Gy Sv kat m2 m3 l m/s m/s2 m3/s "
    "l/s W/m2 cd/m2 bit bit/s lat lon pH dB dBW Bspl count / % %RH %EL EL 1/s 1/min beat/min beats S/m".split())
RFC_NAO_RECOMENDADAS = {"g", "l", "l/s", "Bspl", "%", "1/min", "beat/min", "beats"}   # marcadas com asterisco
RFC_CAMPOS = {"bn", "bt", "bu", "bv", "bs", "bver", "n", "u", "v", "vs", "vb", "vd", "s", "t", "ut"}  # tabela 1


def _valor(registro, base):
    valores = [c for c in ("v", "vs", "vb", "vd") if c in registro]
    if len(valores) != 1:                                                         # seção 4.2; a soma "s" não é usada
        raise ValueError("cada registro tem exatamente um valor")
    valor = registro[valores[0]]
    return valor + base["bv"] if "v" in registro else valor


def _conferir_campos(registro, base):
    if any(campo not in RFC_CAMPOS and campo.endswith("_") for campo in registro):
        raise ValueError("campo obrigatório desconhecido")                        # seção 4.4
    if base["bver"] > 10:
        raise ValueError("versão do SenML acima da conhecida")


def _resolver(registro, base):
    base.update({c: registro[c] for c in base if c in registro})                  # campos base valem daqui em diante
    _conferir_campos(registro, base)
    nome, unidade = base["bn"] + registro.get("n", ""), registro.get("u", base["bu"])
    if not RFC_NOME.fullmatch(nome):
        raise ValueError(f"nome inválido: {nome!r}")
    if unidade not in RFC_UNIDADES | {None}:
        raise ValueError(f"unidade fora do registro: {unidade}")
    instante = base["bt"] + registro.get("t", 0)
    return {"nome": nome, "unidade": unidade, "valor": _valor(registro, base), "instante": instante,
            "absoluto": instante >= 2 ** 28}                                      # seção 4.5.3


def ler_senml(texto):
    """Resolve um pacote SenML em JSON (seções 4 e 4.6): devolve nome, unidade, valor e instante de cada registro."""
    pacote = json.loads(texto)
    if not isinstance(pacote, list) or not all(isinstance(r, dict) for r in pacote):
        raise ValueError("um pacote SenML é uma lista de objetos")
    base = {"bn": "", "bt": 0, "bu": None, "bv": 0, "bver": 10}
    return [_resolver(registro, base) for registro in pacote]


class SenML(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        processo = comando("--senml")
        assert processo.returncode == 0, processo.stderr
        cls.texto = processo.stdout
        cls.lidos = ler_senml(cls.texto)

    def test_leitor_independente_reconstroi_nome_unidade_valor_e_instante(self):
        inicio = 1798286400                                   # 2026-12-26T12:00:00Z, conferido abaixo
        esperado = [{"nome": f"https://hubstry.dev/nautam/virtual/h16/{e.get('de') or e['para']}/{m['nome']}",
                     "unidade": m.get("unidade"), "valor": m.get("valor", m.get("texto")),
                     "instante": inicio + e["t"], "absoluto": True}
                    for e in CENARIO["eventos"] for m in e["medidas"]]
        self.assertEqual(self.lidos, esperado)
        self.assertEqual(len(self.lidos), 15)
        from datetime import datetime, timezone
        self.assertEqual(datetime.fromtimestamp(inicio, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), CENARIO["inicio"])

    def test_nomes_unidades_e_campos_conforme_a_rfc_8428(self):
        pacote = json.loads(self.texto)
        self.assertEqual(set(pacote[0]) - {"n", "u", "v", "vs", "t"}, {"bn", "bt"})       # campos base só no primeiro
        for registro in pacote[1:]:
            self.assertTrue(set(registro) <= {"n", "u", "v", "vs", "t"}, registro)
        for lido in self.lidos:
            self.assertRegex(lido["nome"], r"^https://hubstry\.dev/nautam/virtual/h16/\d+/\d+/[a-z_]+$")
            self.assertNotIn("urn:", lido["nome"])
            if lido["unidade"] is not None:
                self.assertNotIn(lido["unidade"], RFC_NAO_RECOMENDADAS)
        self.assertEqual([x["instante"] for x in self.lidos], sorted(x["instante"] for x in self.lidos))
        self.assertTrue(UNIDADES <= RFC_UNIDADES - RFC_NAO_RECOMENDADAS)
        self.assertEqual(UNIDADES, RFC_UNIDADES - RFC_NAO_RECOMENDADAS)

    def test_o_endereco_no_nome_leva_de_volta_ao_papel(self):
        papeis = {identificar("/".join(x["nome"].split("/")[-3:-1]))[0] for x in self.lidos}
        self.assertEqual(papeis, {"sensor_pele", "estacao", "balanca", "dispenser", "misturador"})

    def test_saida_recusa_o_que_a_rfc_nao_aceita(self):
        def evento(**medida):
            return [{"t": 1, "endereco": "3/5", "medidas": [medida]}]
        for ruim in (evento(nome="massa", unidade="g", valor=1), evento(nome="x", unidade="ml", valor=1),
                     evento(nome="umidade", unidade="%", valor=1), evento(nome="com espaço", unidade="kg", valor=1),
                     evento(nome="ação", unidade="kg", valor=1), evento(nome="a#b", texto="x")):
            with self.assertRaises(ValueError, msg=ruim):
                para_senml(ruim, 1798286400)
        with self.assertRaises(ValueError):
            para_senml(evento(nome="massa", unidade="kg", valor=1), 1000)          # instante base relativo
        with self.assertRaises(ErroPlano):
            para_senml([{"t": 1, "endereco": "17/3", "medidas": []}], 1798286400)

    def test_o_leitor_recusa_pacote_fora_da_rfc(self):
        for ruim in ('{"n":"a"}', '[{"n":"a b","v":1}]', '[{"n":"-a","v":1}]', '[{"n":"a","v":1,"vs":"x"}]',
                     '[{"n":"a"}]', '[{"n":"a","v":1,"u":"ml"}]', '[{"bver":11,"n":"a","v":1}]',
                     '[{"n":"a","v":1,"novo_":1}]'):
            with self.assertRaises(ValueError, msg=ruim):
                ler_senml(ruim)
        relativo = ler_senml('[{"bn":"a/","bt":10,"bu":"kg","bv":1,"n":"b","v":2,"t":5},{"n":"c","v":3,"u":"s"}]')
        self.assertEqual([(x["nome"], x["unidade"], x["valor"], x["instante"], x["absoluto"]) for x in relativo],
                         [("a/b", "kg", 3, 15, False), ("a/c", "s", 4, 10, False)])


class SaidaPadrao(unittest.TestCase):
    def test_senml_continua_json_puro_ao_gravar_arquivos(self):
        with tempfile.TemporaryDirectory() as pasta:
            processo = comando("--senml", "--saida", pasta)
            self.assertEqual(len(ler_senml(processo.stdout)), 15)
            self.assertIn("Gravado em", processo.stderr)
            gravado = (Path(pasta) / "leituras.senml.json").read_text(encoding="utf-8")
            self.assertEqual(json.loads(gravado), json.loads(processo.stdout))


if __name__ == "__main__":
    unittest.main()
