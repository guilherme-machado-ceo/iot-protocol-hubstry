"""nautam_kit: plano de endereços, recusas, trilha de auditoria, reprodutibilidade e saída SenML."""

import contextlib
import copy
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from nautam_kit import ErroPlano, Loja, MeioMemoria, Quadro, carregar_plano, identificar, montar, plano_para  # noqa: E402
from nautam_kit import rodar_cenario, trilha  # noqa: E402
from nautam_kit.__main__ import principal  # noqa: E402
from nautam_kit.ataques import demonstrar  # noqa: E402
from nautam_kit.loja import AVISO, cabecalho  # noqa: E402
from nautam_kit.medida import _resumir, capacidade, medir  # noqa: E402
from nautam_kit.senml import UNIDADES, para_senml  # noqa: E402
from security import Dispositivo, ErroAutenticacao, Hub  # noqa: E402

CENARIO = json.loads((RAIZ / "nautam_kit" / "cenario.json").read_text(encoding="utf-8"))
PLANO = json.loads((RAIZ / "nautam_kit" / "plano.json").read_text(encoding="utf-8"))
LEITURA = {"medidas": [{"nome": "hidratacao", "unidade": "/", "valor": 0.41}]}


def comando(*args):
    """Roda `python3 -m nautam_kit` em outro processo, como um usuário faria."""
    return subprocess.run([sys.executable, "-m", "nautam_kit", *args], cwd=RAIZ, capture_output=True, text=True)


def saida(*args):
    """Roda a linha de comando neste processo e devolve (código de saída, texto)."""
    texto = io.StringIO()
    with contextlib.redirect_stdout(texto), contextlib.redirect_stderr(texto):
        codigo = principal(list(args))
    return codigo, texto.getvalue()


# --- Leitor SenML independente ---------------------------------------------------------
# Conhece só a RFC 8428. Usa apenas `json` e `re` e não toca em nada de nautam_kit.

RFC_NOME = re.compile(r"[A-Za-z0-9][A-Za-z0-9\-:./_]*")                      # seção 4.5.1
RFC_UNIDADES = set(                                                          # seção 12.1, tabela 6
    "m kg g s A K cd mol Hz rad sr N Pa J W C V F Ohm S Wb T H Cel lm lx Bq Gy Sv kat m2 m3 l m/s m/s2 m3/s "
    "l/s W/m2 cd/m2 bit bit/s lat lon pH dB dBW Bspl count / % %RH %EL EL 1/s 1/min beat/min beats S/m".split())
RFC_NAO_RECOMENDADAS = {"g", "l", "l/s", "Bspl", "%", "1/min", "beat/min", "beats"}   # marcadas com asterisco
RFC_CAMPOS = {"bn", "bt", "bu", "bv", "bs", "bver", "n", "u", "v", "vs", "vb", "vd", "s", "t", "ut"}  # tabela 1


def ler_senml(texto):
    """Resolve um pacote SenML em JSON (seções 4 e 4.6): devolve nome, unidade, valor e instante de cada registro."""
    pacote = json.loads(texto)
    if not isinstance(pacote, list) or not all(isinstance(r, dict) for r in pacote):
        raise ValueError("um pacote SenML é uma lista de objetos")
    base = {"bn": "", "bt": 0, "bu": None, "bv": 0, "bver": 10}
    resolvidos = []
    for registro in pacote:
        for campo in registro:
            if campo not in RFC_CAMPOS and campo.endswith("_"):
                raise ValueError(f"campo obrigatório desconhecido: {campo}")       # seção 4.4
        base.update({c: registro[c] for c in base if c in registro})              # campos base valem daqui em diante
        if base["bver"] > 10:
            raise ValueError("versão do SenML acima da conhecida")
        nome = base["bn"] + registro.get("n", "")
        if not RFC_NOME.fullmatch(nome):
            raise ValueError(f"nome inválido: {nome!r}")
        valores = [c for c in ("v", "vs", "vb", "vd") if c in registro]
        if len(valores) != 1 and not (not valores and "s" in registro):
            raise ValueError("cada registro tem exatamente um valor")             # seção 4.2
        valor = None if not valores else registro["v"] + base["bv"] if valores == ["v"] else registro[valores[0]]
        unidade = registro.get("u", base["bu"])
        if unidade is not None and unidade not in RFC_UNIDADES:
            raise ValueError(f"unidade fora do registro: {unidade}")
        instante = base["bt"] + registro.get("t", 0)
        resolvidos.append({"nome": nome, "unidade": unidade, "valor": valor, "instante": instante,
                           "absoluto": instante >= 2 ** 28})                      # seção 4.5.3
    return resolvidos


class Enderecos(unittest.TestCase):
    def test_o_endereco_sozinho_diz_papel_e_estacao(self):
        esperado = {"1/1": ("hub", None), "1/3": ("estacao", "1/3"), "3/5": ("sensor_pele", "1/3"),
                    "3/4": ("balanca", "1/3"), "4/3": ("dispenser", "1/3"), "5/3": ("misturador", "1/3"),
                    "1/4": ("estacao", "1/4"), "4/7": ("sensor_pele", "1/4"), "5/7": ("balanca", "1/4"),
                    "5/4": ("dispenser", "1/4"), "8/5": ("misturador", "1/4"), "13/9": ("dispenser", "4/9")}
        for endereco, resposta in esperado.items():
            self.assertEqual(identificar(endereco), resposta, endereco)

    def test_enderecos_recusados(self):
        casos = {"17/3": "fora do H16", "1/17": "fora do H16", "0/1": "forma a/b", "abc": "forma a/b",
                 "3": "forma a/b", " 3/5": "forma a/b", "-1/2": "forma a/b", "2/4": "termos mínimos",
                 "2/1": "fora dos intervalos", "1/2": "fora dos intervalos", "13/16": "não tem estação"}
        for endereco, trecho in casos.items():
            with self.assertRaisesRegex(ErroPlano, trecho, msg=endereco):
                identificar(endereco)
        with self.assertRaisesRegex(ErroPlano, "forma a/b"):
            identificar(None)

    def plano_com(self, **troca):
        dados = copy.deepcopy(PLANO)
        dados.update(troca)
        return dados

    def test_plano_padrao_e_aceito(self):
        plano = carregar_plano()
        self.assertEqual(len(plano.dispositivos), 10)
        self.assertEqual(len({i.endereco for i in plano.dispositivos}), 10)

    def test_planos_recusados(self):
        d = PLANO["dispositivos"]
        casos = [
            ("endereço repetido", self.plano_com(dispositivos=d + [{"papel": "balanca", "endereco": "3/4"}])),
            ("fora do intervalo do papel", self.plano_com(dispositivos=d + [{"papel": "balanca", "endereco": "7/5"}])),
            ("fora do H16", self.plano_com(dispositivos=d + [{"papel": "balanca", "endereco": "17/20"}])),
            ("fora dos intervalos", self.plano_com(dispositivos=d + [{"papel": "balanca", "endereco": "2/1"}])),
            ("papel desconhecido", self.plano_com(dispositivos=d + [{"papel": "caixa", "endereco": "4/5"}])),
            ("não está no plano", self.plano_com(dispositivos=d + [{"papel": "balanca", "endereco": "4/5"}])),
            ("fundamental 1/1", self.plano_com(hub="1/2")),
            ("se sobrepõe", self.plano_com(papeis={**PLANO["papeis"], "balanca": "4/7"})),
            ("se sobrepõe", self.plano_com(papeis={**PLANO["papeis"], "balanca": "1/1"})),
            ("fora do H16", self.plano_com(papeis={**PLANO["papeis"], "balanca": "3/17"})),
        ]
        for trecho, dados in casos:
            with self.assertRaisesRegex(ErroPlano, trecho):
                montar(dados)

    def test_capacidade_matematica_por_enumeracao(self):
        c = capacidade()
        self.assertEqual(c["por_papel"], {"estacao": 39, "sensor_pele": 12, "balanca": 18, "dispenser": 26,
                                          "misturador": 12})
        self.assertEqual((c["total"], c["estacoes_completas"]), (107, 9))
        plano = carregar_plano()
        todos = [e for papel in plano.papeis for e in plano.enderecos(papel)]
        self.assertEqual(len(set(todos)), 107)                     # nenhum endereço serve a dois papéis
        for papel in plano.papeis:
            for endereco in plano.enderecos(papel):
                self.assertEqual(plano.identificar(endereco)[0], papel)

    def test_n_dispositivos_sem_repetir_endereco(self):
        for n in (1, 7, 45, 107):
            enderecos = [i.endereco for i in plano_para(n).dispositivos]
            self.assertEqual((len(enderecos), len(set(enderecos))), (n, n))
            montar({"hub": "1/1", "papeis": PLANO["papeis"],
                    "dispositivos": [{"papel": i.papel, "endereco": i.endereco} for i in plano_para(n).dispositivos]})
        with self.assertRaisesRegex(ErroPlano, "não cabem"):
            plano_para(108)

    def test_acima_da_capacidade_informa_e_para(self):
        codigo, texto = saida("--dispositivos", "108")
        self.assertEqual(codigo, 2)
        self.assertIn("108 dispositivos não cabem", texto)
        self.assertNotIn("mediana", texto)
        with self.assertRaises(ErroPlano):
            medir(1000)

    def test_medida_separada_da_capacidade(self):
        codigo, texto = saida("--dispositivos", "12")
        self.assertEqual(codigo, 0)
        matematica, medida = texto.split("(b) CAPACIDADE OPERACIONAL")
        self.assertIn("(a) CAPACIDADE MATEMÁTICA", matematica)
        self.assertNotIn("µs", matematica)
        self.assertNotIn("endereços utilizáveis", medida)
        for trecho in ("mediana", "percentil 95", "núcleos", "transporte em memória", "Não indica desempenho em campo"):
            self.assertIn(trecho, medida)
        m = medir(5, rodadas=3)
        self.assertEqual((m["autenticacao"]["amostras"], m["mensagem"]["amostras"]), (5, 15))

    def test_mediana_e_percentil_95_de_uma_serie_conhecida(self):
        # 1 a 100 microssegundos: mediana 50,5; percentil 95 pelo posto mais próximo é o 95º valor.
        serie = [n * 1000 for n in range(100, 0, -1)]
        self.assertEqual(_resumir(serie), {"amostras": 100, "mediana_us": 50.5, "p95_us": 95.0})
        self.assertEqual(_resumir([7000]), {"amostras": 1, "mediana_us": 7.0, "p95_us": 7.0})
        self.assertEqual(_resumir([1000] * 19 + [9000])["p95_us"], 1.0)      # um valor extremo em 20 não é o percentil 95


class MeioSerializado:
    """Outro meio com as mesmas duas operações: cada quadro vira uma linha de texto e volta."""

    def __init__(self):
        self.linhas = {}

    def enviar(self, quadro):
        linha = json.dumps([quadro.origem, quadro.destino, quadro.tipo, quadro.dados.hex()])
        self.linhas.setdefault(quadro.destino, []).append(linha)

    def receber(self, destino):
        origem, destino, tipo, dados = json.loads(self.linhas[destino].pop(0))
        return Quadro(origem, destino, tipo, bytes.fromhex(dados))


class MeioQueAltera(MeioMemoria):
    """Meio hostil: troca um bit de cada mensagem depois de ligado."""

    ligado = False

    def enviar(self, quadro):
        if self.ligado and quadro.tipo == "mensagem":
            dados = bytearray(quadro.dados)
            dados[len(dados) // 2] ^= 1
            quadro = quadro._replace(dados=bytes(dados))
        super().enviar(quadro)


class MeioQuePerde(MeioMemoria):
    """Meio que some com um tipo de quadro depois de ligado."""

    ligado = False

    def __init__(self, tipo):
        super().__init__()
        self.tipo = tipo

    def enviar(self, quadro):
        if not (self.ligado and quadro.tipo == self.tipo):
            super().enviar(quadro)


class Cenario(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = rodar_cenario()

    def test_eventos_na_ordem_e_nos_instantes_do_arquivo(self):
        self.assertEqual([(e["t"], e["evento"], e["endereco"]) for e in self.r.eventos],
                         [(e["t"], e["evento"], e.get("de") or e["para"]) for e in CENARIO["eventos"]])
        self.assertEqual([e["evento"] for e in self.r.eventos],
                         ["leitura_pele", "recomendacao", "pesagem", "comando_dose", "dose", "pesagem",
                          "comando_mistura", "mistura"])
        self.assertEqual(self.r.eventos[1]["origem"], "externa")
        self.assertEqual(self.r.eventos[0]["instante"], "2026-12-26T12:00:05Z")

    def test_toda_mensagem_passa_selada_pelo_meio(self):
        mensagens = [q for q in self.r.loja.meio.historico if q.tipo == "mensagem"]
        self.assertEqual(len(mensagens), len(CENARIO["eventos"]))
        registros = [x for x in self.r.loja.trilha.registros if x["evento"] != "autenticacao"]
        for quadro, registro in zip(mensagens, registros):
            sessao, contador, etiqueta = cabecalho(quadro.dados)
            self.assertEqual((sessao, contador, etiqueta), (registro["sessao"], registro["contador"], registro["etiqueta"]))
        # A balança fala duas vezes na mesma sessão, depois do "pronto": o contador cresce.
        self.assertEqual([x["contador"] for x in registros if x["endereco"] == "3/4"], [2, 3])

    def test_trilha_tem_um_registro_por_evento(self):
        registros = self.r.loja.trilha.registros
        self.assertEqual(len(registros), 10 + len(CENARIO["eventos"]))
        for x in registros:
            self.assertEqual(identificar(x["endereco"]), (x["papel"], x["estacao"]))
            self.assertTrue({"instante", "contador", "anterior", "resumo"} <= x.keys())
        self.assertTrue(trilha.verificar(registros, self.r.compromisso, self.r.chave_compromisso).integra)

    def test_duas_execucoes_mesma_parte_deterministica_e_segredos_diferentes(self):
        a, b = self.r, rodar_cenario()
        self.assertEqual(a.deterministico(), b.deterministico())
        self.assertEqual(json.dumps(a.senml), json.dumps(b.senml))
        self.assertNotEqual(a.loja.mestra, b.loja.mestra)
        self.assertNotEqual(a.chave_compromisso, b.chave_compromisso)
        for endereco in a.loja.dispositivos:
            self.assertNotEqual(a.loja.hub.cadastrar(endereco), b.loja.hub.cadastrar(endereco))
        ra, rb = a.aleatorio(), b.aleatorio()
        self.assertNotEqual(ra["pseudonimo"], rb["pseudonimo"])
        self.assertNotEqual(ra["resumo_final"], rb["resumo_final"])
        self.assertNotEqual(ra["autenticacao"], rb["autenticacao"])
        for campo, quantos in (("desafios", 10), ("sessoes", 10), ("etiquetas", 8)):
            self.assertEqual(len(set(ra[campo])), quantos, campo)
            self.assertFalse(set(ra[campo]) & set(rb[campo]), campo)

    def test_nenhuma_chave_aparece_em_saida(self):
        with tempfile.TemporaryDirectory() as pasta:
            _, texto = saida("--saida", pasta)
            arquivos = {p.name: p.read_text(encoding="utf-8") for p in Path(pasta).iterdir()}
            if os.name == "posix":
                self.assertEqual(os.stat(Path(pasta) / "chave-do-compromisso.txt").st_mode & 0o077, 0)
        chave = arquivos.pop("chave-do-compromisso.txt").strip()
        self.assertEqual(len(bytes.fromhex(chave)), 32)
        publico = texto + "".join(arquivos.values())
        self.assertNotIn(chave, publico)
        r = self.r
        publico = json.dumps([r.eventos, r.senml, r.compromisso, r.loja.trilha.registros, r.aleatorio()])
        segredos = [r.loja.mestra, r.chave_compromisso, *(r.loja.hub.cadastrar(e) for e in r.loja.dispositivos)]
        for segredo in segredos:
            self.assertNotIn(segredo.hex(), publico)

    def test_sem_dado_pessoal_e_com_aviso_de_valores_virtuais(self):
        self.assertRegex(self.r.loja.pseudonimo, r"^perfil-[0-9a-f]{12}$")
        self.assertTrue(AVISO.startswith("VALORES VIRTUAIS"))
        for args in ((), ("--ataques",), ("--dispositivos", "3"), ("--dispositivos", "108")):
            self.assertIn(AVISO, saida(*args)[1], args)
        self.assertTrue(all(x["dados"] == "virtuais" for x in self.r.loja.trilha.registros))
        self.assertEqual(self.r.compromisso["dados"], "virtuais")
        self.assertIn("/virtual/", self.r.senml[0]["bn"])
        processo = comando("--senml")
        self.assertIn("VALORES VIRTUAIS", processo.stderr)
        loja = Loja()
        loja.autenticar("3/5")
        self.assertEqual(loja.do_dispositivo("3/5", "leitura_pele", LEITURA)["virtual"], True)

    def test_o_meio_pode_ser_trocado(self):
        r = rodar_cenario(meio=MeioSerializado())
        self.assertEqual(r.deterministico(), self.r.deterministico())

    def test_exemplo_do_readme_roda_e_cabe_em_20_linhas(self):
        leiame = (RAIZ / "nautam_kit" / "README.md").read_text(encoding="utf-8")
        exemplo = re.search(r"```python\n(.*?)```", leiame, re.S).group(1)
        self.assertLessEqual(len(exemplo.strip().splitlines()), 20)
        processo = subprocess.run([sys.executable, "-c", exemplo], cwd=RAIZ, capture_output=True, text=True)
        self.assertEqual(processo.returncode, 0, processo.stderr)
        self.assertIn("('balanca', '1/4')", processo.stdout)
        self.assertIn("Verificação completa", processo.stdout)

    def test_relogio_virtual_nao_volta(self):
        with self.assertRaises(ValueError):
            self.r.loja.relogio.ir_para(0)


class Recusas(unittest.TestCase):
    def setUp(self):
        self.loja = Loja()
        for item in self.loja.plano.dispositivos:
            self.loja.autenticar(item.endereco)

    def recusa(self, trecho, f, *args):
        with self.assertRaisesRegex(ErroAutenticacao, trecho):
            f(*args)

    def ultimo(self):
        return self.loja.trilha.registros[-1]

    def test_os_seis_ataques_sao_recusados(self):
        ataques = demonstrar()
        self.assertEqual([a.nome for a in ataques],
                         ["mensagem repetida", "mensagem alterada", "dispositivo clonado com chave errada",
                          "dispositivo revogado", "hub falso", "sessão antiga depois de nova autenticação"])
        motivos = ["repetida", "alterada", "prova inválida", "sessão encerrada; dispositivo não autorizado",
                   "prova inválida; confirmação inválida", "outra sessão ou sentido; sessão encerrada"]
        for ataque, motivo in zip(ataques, motivos):
            self.assertTrue(ataque.recusado, ataque)
            self.assertIn(motivo, ataque.motivo)
        codigo, texto = saida("--ataques")
        self.assertEqual((codigo, texto.count("RECUSADO")), (0, 6))
        self.assertIn("6 de 6 ataques recusados", texto)
        self.assertNotIn("ACEITO", texto)

    def test_mensagem_repetida(self):
        self.loja.do_dispositivo("3/5", "leitura_pele", LEITURA)
        capturada = self.loja.meio.historico[-1]
        self.loja.meio.enviar(capturada)
        self.recusa("repetida", self.loja.receber, "1/1")
        self.assertEqual(self.ultimo()["resultado"], "recusado: mensagem repetida ou fora de ordem")

    def test_qualquer_byte_alterado_e_recusado(self):
        selada = self.loja._no_dispositivo["3/5"].selar(b'{"evento":"leitura_pele"}')
        antes = len(self.loja.trilha.registros)
        for posicao in range(len(selada)):
            alterada = bytearray(selada)
            alterada[posicao] ^= 0x80
            self.loja.meio.enviar(Quadro("3/5", "1/1", "mensagem", bytes(alterada)))
            self.recusa("alterada|outra sessão|formato", self.loja.receber, "1/1")
        self.assertEqual(len(self.loja.trilha.registros), antes + len(selada))      # cada recusa fica na trilha
        self.loja.meio.enviar(Quadro("3/5", "1/1", "mensagem", selada))             # a original ainda vale
        self.assertEqual(self.loja.receber("1/1")["evento"], "leitura_pele")

    def test_meio_hostil(self):
        loja = Loja(meio=MeioQueAltera())
        loja.autenticar("3/5")
        loja.meio.ligado = True
        self.recusa("alterada", loja.do_dispositivo, "3/5", "leitura_pele", LEITURA)
        self.recusa("alterada", loja.do_hub, "3/5", "comando", LEITURA)
        self.assertEqual([x["resultado"].split(":")[0] for x in loja.trilha.registros], ["aceito", "recusado", "recusado"])

    def test_mensagem_truncada_ou_de_outro_tipo(self):
        selada = self.loja._no_dispositivo["3/5"].selar(b"{}")
        for dados in (b"", selada[:10], selada[:-1]):
            self.loja.meio.enviar(Quadro("3/5", "1/1", "mensagem", dados))
            self.recusa("tamanho|alterada", self.loja.receber, "1/1")
        self.loja.meio.enviar(Quadro("3/5", "1/1", "resposta", selada))
        self.recusa("esperava mensagem", self.loja.receber, "1/1")

    def test_mensagem_em_nome_de_outro_dispositivo(self):
        selada = self.loja._no_dispositivo["3/5"].selar(b'{"evento":"pesagem"}')
        self.loja.meio.enviar(Quadro("3/4", "1/1", "mensagem", selada))        # o sensor se diz balança
        self.recusa("outra sessão", self.loja.receber, "1/1")
        self.loja.meio.enviar(Quadro("7/5", "1/1", "mensagem", selada))        # endereço sem sessão
        self.recusa("sem sessão", self.loja.receber, "1/1")

    def test_mensagem_devolvida_ao_autor(self):
        self.loja.do_hub("4/3", "comando_dose", LEITURA)
        do_hub = self.loja.meio.historico[-1]
        self.loja.meio.enviar(Quadro("4/3", "1/1", "mensagem", do_hub.dados))
        self.recusa("outra sessão ou sentido", self.loja.receber, "1/1")

    def test_clone_com_chave_errada(self):
        clone = Dispositivo("3/5", bytes(32), "1/1", self.loja.relogio)
        self.recusa("prova inválida", self.loja.autenticar, "3/5", clone)
        self.assertEqual(self.ultimo()["resultado"], "recusado: prova inválida")
        self.loja.do_dispositivo("3/5", "leitura_pele", LEITURA)               # o verdadeiro segue com a sessão dele

    def test_clone_com_a_chave_de_outro_endereco(self):
        clone = Dispositivo("3/5", self.loja.hub.cadastrar("3/4"), "1/1", self.loja.relogio)
        self.recusa("prova inválida", self.loja.autenticar, "3/5", clone)

    def test_dispositivo_fora_do_plano(self):
        self.recusa("fora do plano", self.loja.autenticar, "7/5")
        self.recusa("sem sessão", self.loja.do_dispositivo, "7/5", "pesagem", LEITURA)
        self.assertEqual(self.ultimo()["resultado"], "recusado: dispositivo fora do plano")

    def test_dispositivo_revogado(self):
        self.loja.revogar("5/3")
        self.recusa("sessão encerrada", self.loja.do_dispositivo, "5/3", "mistura", LEITURA)
        self.recusa("sessão encerrada", self.loja.do_hub, "5/3", "comando_mistura", LEITURA)
        self.recusa("não autorizado", self.loja.autenticar, "5/3")
        self.assertEqual([(x["evento"], x["resultado"].split(":")[0]) for x in self.loja.trilha.registros[-4:]],
                         [("revogacao", "aceito"), ("mensagem", "recusado"), ("mensagem", "recusado"),
                          ("autenticacao", "recusado")])
        self.loja.do_dispositivo("3/5", "leitura_pele", LEITURA)               # os outros não são afetados

    def test_hub_falso(self):
        falso = Hub(bytes(range(32)), "1/1", self.loja.relogio)
        sombra = Dispositivo("3/5", falso.cadastrar("3/5"), "1/1", self.loja.relogio)
        verdadeiro = self.loja.dispositivos["3/5"]
        self.recusa("prova inválida", falso.conferir, "3/5", verdadeiro.responder(falso.desafiar("3/5")))
        desafio = falso.desafiar("3/5")
        verdadeiro.responder(desafio)
        confirmacao, _ = falso.conferir("3/5", sombra.responder(desafio))
        self.recusa("hub não reconhecido", verdadeiro.concluir, confirmacao)
        self.loja.do_dispositivo("3/5", "leitura_pele", LEITURA)               # a sessão verdadeira não caiu

    def test_sessao_antiga_depois_de_nova_autenticacao(self):
        antiga_d, antiga_h = self.loja._no_dispositivo["3/4"], self.loja._no_hub["3/4"]
        guardada = antiga_d.selar(b'{"evento":"pesagem"}')
        do_hub = antiga_h.selar(b'{"evento":"comando"}')
        self.loja.autenticar("3/4")
        self.loja.meio.enviar(Quadro("3/4", "1/1", "mensagem", guardada))
        self.recusa("outra sessão", self.loja.receber, "1/1")
        self.loja.meio.enviar(Quadro("1/1", "3/4", "mensagem", do_hub))
        self.recusa("outra sessão", self.loja.receber, "3/4")
        for f, dado in ((antiga_h.abrir, guardada), (antiga_d.abrir, do_hub), (antiga_d.selar, b"x"), (antiga_h.selar, b"x")):
            self.recusa("sessão encerrada", f, dado)
        self.assertEqual(self.loja.do_dispositivo("3/4", "pesagem", LEITURA)["evento"], "pesagem")

    def test_sessao_vencida_e_desafio_vencido(self):
        self.loja.relogio.ir_para(3600)
        self.recusa("sessão encerrada", self.loja.do_dispositivo, "3/5", "leitura_pele", LEITURA)
        desafio = self.loja.hub.desafiar("3/5")
        self.loja.relogio.ir_para(3631)
        self.recusa("vencido", self.loja.hub.conferir, "3/5", self.loja.dispositivos["3/5"].responder(desafio))

    def test_a_trilha_mostra_mensagem_perdida(self):
        # A lacuna aparece no contador da trilha e na contagem da sessão.
        sessao = self.loja._no_dispositivo["3/5"]
        primeira, _perdida, terceira = (sessao.selar(json.dumps({"evento": "leitura_pele"}).encode()) for _ in range(3))
        for selada in (primeira, terceira):
            self.loja.meio.enviar(Quadro("3/5", "1/1", "mensagem", selada))
            self.loja.receber("1/1")
        self.assertEqual([x["contador"] for x in self.loja.trilha.registros[-2:]], [2, 4])
        self.assertEqual(self.loja._no_hub["3/5"].perdidas, 1)


class Trilha(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = rodar_cenario()
        cls.registros, cls.compromisso, cls.chave = cls.r.loja.trilha.registros, cls.r.compromisso, cls.r.chave_compromisso

    def copia(self):
        return copy.deepcopy(self.registros)

    def laudo(self, registros, compromisso="o da execução", chave="a da execução"):
        return trilha.verificar(registros, self.compromisso if compromisso == "o da execução" else compromisso,
                                self.chave if chave == "a da execução" else chave)

    def acusa(self, registros, trecho, **mais):
        laudo = self.laudo(registros, **mais)
        self.assertFalse(laudo.integra)
        self.assertRegex(" | ".join(laudo.problemas), trecho)
        self.assertIn("ADULTERADA", laudo.texto())
        return laudo

    @staticmethod
    def refazer_corrente(registros):
        """O que um adulterador sem a chave consegue: recalcular todos os resumos."""
        anterior = trilha.GENESE
        for posicao, x in enumerate(registros, 1):
            x.update(seq=posicao, anterior=anterior)
            x["resumo"] = anterior = trilha.resumo(x)
        return registros

    def test_trilha_integra(self):
        laudo = self.laudo(self.copia())
        self.assertEqual((laudo.integra, laudo.completa, laudo.problemas), (True, True, []))
        self.assertIn("Verificação completa", laudo.texto())

    def test_registro_alterado(self):
        for campo, valor in (("instante", "2026-12-26T12:00:06Z"), ("endereco", "4/7"), ("papel", "balanca"),
                             ("contador", 7), ("resultado", "aceito "), ("etiqueta", "00" * 16), ("evento", "dose")):
            registros = self.copia()
            registros[11][campo] = valor
            self.acusa(registros, "posição 12: conteúdo não confere")
        registros = self.copia()
        registros[11]["resumo"] = "0" * 64
        self.acusa(registros, "posição 12.*posição 13: não se liga")

    def test_registro_removido_no_comeco(self):
        self.acusa(self.copia()[1:], "posição 1: traz o número 2, e o esperado era 1 \\(começo removido\\)")
        self.acusa(self.copia()[3:], "começo removido", compromisso=None)       # a corrente basta para este caso

    def test_registro_removido_no_meio(self):
        registros = self.copia()
        del registros[8]
        self.acusa(registros, "posição 9: traz o número 10, e o esperado era 9.*não se liga")
        self.acusa(registros, "posição 9", compromisso=None)

    def test_registro_removido_no_fim_so_o_compromisso_acusa(self):
        for quantos in (1, 2, 17, 18):
            cortada = self.copia()[:-quantos]
            self.acusa(cortada, f"tem {18 - quantos} registros e o compromisso espera 18 \\(registros removidos\\)")
            parcial = self.laudo(cortada, compromisso=None)
            self.assertEqual((parcial.integra, parcial.completa), (True, False))     # limite conhecido da corrente
            self.assertIn("VERIFICAÇÃO PARCIAL", parcial.texto())

    def test_registro_acrescentado(self):
        registros = self.copia()
        extra = {**registros[-1], "seq": 19, "evento": "dose", "anterior": registros[-1]["resumo"]}
        extra["resumo"] = trilha.resumo(extra)
        registros.append(extra)
        self.acusa(registros, "tem 19 registros e o compromisso espera 18 \\(registros acrescentados\\)")
        self.assertTrue(self.laudo(registros, compromisso=None).integra)            # sem compromisso, passa
        no_meio = self.copia()
        no_meio.insert(5, copy.deepcopy(no_meio[5]))
        self.acusa(no_meio, "posição 7: traz o número 6, e o esperado era 7.*posição 7: não se liga", compromisso=None)

    def test_registros_trocados_de_ordem(self):
        registros = self.copia()
        registros[4], registros[5] = registros[5], registros[4]
        self.acusa(registros, "posição 5: traz o número 6, e o esperado era 5.*posição 6: traz o número 5, e o esperado era 7")
        self.acusa(registros, "fora de ordem", compromisso=None)

    def test_trilha_refeita_por_inteiro_so_o_compromisso_acusa(self):
        registros = self.copia()
        registros[11]["resultado"] = "aceito (adulterado)"
        del registros[3]
        self.refazer_corrente(registros)
        parcial = self.laudo(registros, compromisso=None)
        self.assertEqual((parcial.integra, parcial.completa), (True, False))         # limite conhecido da corrente
        self.acusa(registros, "compromisso espera 18.*último registro não é o que o compromisso fixou")
        mesma_quantidade = self.refazer_corrente([{**x, "papel": "balanca"} for x in self.copia()])
        self.acusa(mesma_quantidade, "último registro não é o que o compromisso fixou")

    def test_compromisso_alterado_ou_chave_errada(self):
        cortada = self.copia()[:16]
        forjado = {**self.compromisso, "eventos": 16, "resumo_final": cortada[-1]["resumo"]}
        self.acusa(cortada, "compromisso não confere com a chave", compromisso=forjado)
        self.acusa(self.copia(), "compromisso não confere", compromisso={**self.compromisso, "eventos": 19})
        self.acusa(self.copia(), "compromisso não confere", chave=bytes(32))
        self.acusa(self.copia(), "compromisso não confere", compromisso={"eventos": "x"})
        self.acusa(self.copia(), "compromisso não confere", compromisso={})
        outra = rodar_cenario()
        self.acusa(self.copia(), "compromisso não confere", compromisso=outra.compromisso)
        self.acusa(self.copia(), "último registro", compromisso=outra.compromisso, chave=outra.chave_compromisso)

    def test_sem_compromisso_a_verificacao_e_parcial(self):
        for compromisso, chave in ((None, None), (self.compromisso, None), (None, self.chave)):
            laudo = self.laudo(self.copia(), compromisso=compromisso, chave=chave)
            self.assertEqual((laudo.integra, laudo.completa), (True, False))
            self.assertIn("VERIFICAÇÃO PARCIAL", laudo.texto())
            self.assertIn("retirados do fim", laudo.texto())

    def test_registro_malformado_e_trilha_vazia(self):
        self.acusa([{"seq": 1}], "sem os campos da corrente", compromisso=None)
        self.acusa(["texto"], "sem os campos da corrente", compromisso=None)
        for estranho in ("x", None, 1.5, [1]):                    # número de ordem que não é inteiro: laudo, e não erro
            registros = self.copia()
            registros[0]["seq"] = estranho
            self.acusa(registros, "posição 1: registro sem os campos da corrente")
        registros = self.copia()
        registros[0]["evento"] = "\ud800"                          # texto que não cabe em UTF-8: laudo, e não erro
        self.acusa(registros, "posição 1: conteúdo não confere")
        uma_so = self.laudo(self.copia()[:8] + self.copia()[9:], compromisso=None)
        self.assertEqual(len(uma_so.problemas), 2)                 # uma retirada no meio: número e ligação, uma vez só
        self.acusa([], "tem 0 registros e o compromisso espera 18")
        vazio = trilha.verificar([], trilha.compromisso([], self.chave), self.chave)
        self.assertEqual((vazio.integra, vazio.completa), (True, True))
        with self.assertRaises(ValueError):
            trilha.compromisso(self.copia(), b"curta")

    def test_comando_verificar(self):
        with tempfile.TemporaryDirectory() as pasta:
            pasta = Path(pasta)
            self.assertEqual(saida("--saida", str(pasta))[0], 0)
            t, c, k = (str(pasta / n) for n in ("trilha.jsonl", "compromisso.json", "chave-do-compromisso.txt"))
            codigo, texto = saida("verificar", t, c, "--chave", k)
            self.assertEqual(codigo, 0, texto)
            self.assertIn("Verificação completa", texto)
            codigo, texto = saida("verificar", t)
            self.assertEqual(codigo, 2)
            self.assertIn("VERIFICAÇÃO PARCIAL", texto)
            codigo, texto = saida("verificar", t, c)
            self.assertEqual(codigo, 2)
            self.assertIn("Compromisso sem chave", texto)
            linhas = (pasta / "trilha.jsonl").read_text(encoding="utf-8").splitlines(keepends=True)
            adulteradas = {
                "fim": linhas[:-1], "comeco": linhas[1:], "meio": linhas[:7] + linhas[8:],
                "ordem": linhas[:2] + [linhas[3], linhas[2]] + linhas[4:], "a_mais": linhas + linhas[-1:],
                "alterado": linhas[:9] + [linhas[9].replace('"aceito"', '"recusado"')] + linhas[10:]}
            for nome, conteudo in adulteradas.items():
                arquivo = pasta / f"{nome}.jsonl"
                arquivo.write_text("".join(conteudo), encoding="utf-8")
                codigo, texto = saida("verificar", str(arquivo), c, "--chave", k)
                self.assertEqual(codigo, 1, nome)
                self.assertIn("TRILHA ADULTERADA", texto, nome)
            self.assertEqual(saida("verificar", str(pasta / "fim.jsonl"))[0], 2)        # parcial: não vê o fim cortado
            self.assertEqual(saida("verificar", str(pasta / "nao-existe.jsonl"))[0], 1)
            # Campo repetido: quem lê o arquivo vê um valor, e o programa ficaria com o outro.
            (pasta / "repetido.jsonl").write_text("".join(['{"evento": "falso", ' + linhas[0][1:]] + linhas[1:]), "utf-8")
            codigo, texto = saida("verificar", str(pasta / "repetido.jsonl"), c, "--chave", k)
            self.assertEqual((codigo, "campo repetido" in texto), (1, True))
            processo = comando("verificar", t, c, "--chave", k)
            self.assertEqual((processo.returncode, "Verificação completa" in processo.stdout), (0, True))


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

    def test_o_leitor_nao_usa_nada_do_kit(self):
        usados = set(ler_senml.__code__.co_names)
        self.assertTrue(usados <= {"json", "loads", "isinstance", "list", "all", "ValueError", "RFC_CAMPOS", "endswith",
                                   "update", "RFC_NOME", "fullmatch", "get", "len", "RFC_UNIDADES", "append", "dict"},
                        usados)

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


class Interferencia(unittest.TestCase):
    """O que alguém sem a chave tenta pelo meio não pode desfazer o que já valia."""

    def setUp(self):
        self.loja = Loja()
        self.loja.autenticar("3/5")

    def recusa(self, trecho, f, *args):
        with self.assertRaisesRegex(ErroAutenticacao, trecho):
            f(*args)

    def test_autenticacao_que_nao_termina_deixa_a_sessao_em_uso(self):
        for tipo in ("desafio", "resposta", "confirmacao", "pronto"):
            with self.subTest(perdido=tipo):
                loja = Loja(meio=MeioQuePerde(tipo))
                loja.autenticar("3/5")
                loja.meio.ligado = True
                self.recusa(f"nada chegou quando se esperava {tipo}", loja.autenticar, "3/5")
                self.assertIn("nada chegou", loja.trilha.registros[-1]["resultado"])
                loja.meio.ligado = False
                if tipo == "pronto":                 # o dispositivo já trocou: falta só autenticar de novo
                    self.recusa("outra sessão", loja.do_dispositivo, "3/5", "leitura_pele", LEITURA)
                    loja.autenticar("3/5")
                self.assertEqual(loja.do_dispositivo("3/5", "leitura_pele", LEITURA)["evento"], "leitura_pele")
                self.assertEqual(loja.do_hub("3/5", "comando", LEITURA)["evento"], "comando")

    def test_resposta_retransmitida_nao_derruba_a_sessao(self):
        hub, sensor = self.loja.hub, self.loja.dispositivos["3/5"]
        hub.conferir("3/5", sensor.responder(hub.desafiar("3/5")))
        self.loja.do_dispositivo("3/5", "leitura_pele", LEITURA)
        self.loja.do_hub("3/5", "comando", LEITURA)

    def test_resposta_forjada_desafio_falso_e_excesso_de_pedidos(self):
        hub, sensor = self.loja.hub, self.loja.dispositivos["3/5"]
        resposta = sensor.responder(hub.desafiar("3/5"))
        self.recusa("prova inválida", hub.conferir, "3/5", resposta[:-32] + bytes(32))
        for _ in range(3000):
            hub.desafiar("3/5")
        sensor.responder(bytes([1]) + (1).to_bytes(4, "big") + bytes(32))
        confirmacao, _ = hub.conferir("3/5", resposta)
        sensor.concluir(confirmacao)
        self.loja.autenticar("3/4")


if __name__ == "__main__":
    unittest.main()
