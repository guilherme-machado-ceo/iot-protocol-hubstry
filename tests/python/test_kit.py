"""nautam_kit: plano de endereços, recusas, interferência e reprodutibilidade."""

import copy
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
from nautam_kit.ataques import demonstrar  # noqa: E402
from nautam_kit.loja import AVISO, cabecalho  # noqa: E402
from nautam_kit.medida import _resumir, capacidade, medir  # noqa: E402
from security import Dispositivo, ErroAutenticacao, Hub  # noqa: E402
from tests.python.kit_apoio import comando, saida  # noqa: E402

CENARIO = json.loads((RAIZ / "nautam_kit" / "cenario.json").read_text(encoding="utf-8"))
PLANO = json.loads((RAIZ / "nautam_kit" / "plano.json").read_text(encoding="utf-8"))
LEITURA = {"medidas": [{"nome": "hidratacao", "unidade": "/", "valor": 0.41}]}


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
