"""Escada de canais e receptor suave da versão 2. Canal emulado; sem rede e sem os bancos de áudio."""

import ctypes.util
import hashlib
import io
import json
import random
import subprocess
import sys
import tarfile
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from unittest import mock

import numpy as np

from nautam_elo import formato as v1
from nautam_elo.canais import aceite, ajuste, bancos, canal, escada
from nautam_elo.energia import MARGEM
from nautam_elo.experimentos import alvos
from nautam_elo.v2 import comparar, modem
from nautam_elo.v2 import formato as fm
from nautam_elo.v2 import receber_suave as rs
from nautam_elo.v2.receber import receber

PASTA = Path(escada.__file__).parent
SENSORES = v1.carregar_plano()
VALIDOS = rs.enderecos_validos(SENSORES)
ALVOS = alvos()
MSG = fm.Mensagem(Fraction(9, 11), 29965560, 48)
AGORA = MSG.minuto_unix + 30
TEM_OPUS = ctypes.util.find_library("opus") is not None


def _esperada(alvo) -> fm.Mensagem:
    s = SENSORES[alvo.indice]
    return fm.Mensagem(s.razao, alvo.leitura["minuto_unix"], int(alvo.leitura[s.grandeza.nome] - s.grandeza.minimo))


def _no_plano(palavra: list) -> bool:
    """O que o receptor atual aceita: Reed-Solomon, CRC e endereço do plano."""
    try:
        return any(s.razao == fm.decodificar(palavra).razao for s in SENSORES)
    except ValueError:
        return False


def _estragada(sorteio: random.Random) -> list:
    """Quadro de um sensor do plano, com 0 a 3 símbolos trocados."""
    s = sorteio.choice(SENSORES)
    p = fm.codificar(fm.Mensagem(s.razao, fm.EPOCA + sorteio.randrange(1 << 22), sorteio.randrange(81)))
    for i in sorteio.sample(range(15), sorteio.randint(0, 3)):
        p[i] ^= sorteio.randint(1, 15)
    return p


class Decisao(unittest.TestCase):
    def test_conta_em_tabela_igual_a_do_formato(self):
        sorteio = random.Random(3)
        palavras = [_estragada(sorteio) for _ in range(1500)]
        palavras += [fm.codificar(MSG._replace(razao=r)) for r in fm.RAZOES]      # endereços fora do plano
        lidas, resolvidas = rs.corrigir(np.array(palavras))
        aceitas = resolvidas & rs.conferir(lidas, VALIDOS, None)
        self.assertEqual(aceitas.tolist(), [_no_plano(p) for p in palavras])
        self.assertTrue(40 < aceitas.sum() < len(palavras))
        for i in np.flatnonzero(aceitas):
            self.assertEqual(fm.codificar(fm.decodificar(palavras[i])), lidas[i].tolist())

    def test_apagar_refaz_quaisquer_dois_simbolos(self):
        certo = np.array(fm.codificar(MSG))
        pares = [(a, b) for a in range(15) for b in range(15) if a != b]
        ruins = np.tile(certo, (len(pares), 1))
        a, b = np.array(pares).T
        ruins[np.arange(len(pares)), a] ^= 7
        ruins[np.arange(len(pares)), b] ^= 9
        self.assertTrue((rs.apagar(ruins, a, b) == certo).all())

    def _dois_erros(self, onde=(2, 11), segunda_certa=True):
        certo = np.array(fm.codificar(MSG))
        primeira, segunda = certo.copy(), certo ^ 5
        for i in onde:
            primeira[i] ^= 3
            segunda[i] = certo[i] if segunda_certa else certo[i] ^ 6
        ordem = np.array(list(onde) + [i for i in range(15) if i not in onde])
        return certo, rs.Opcoes(primeira[None], segunda[None], ordem[None])

    def test_dois_erros_voltam_pela_segunda_opcao_ou_pelo_apagamento(self):
        for segunda_certa in (True, False):
            certo, opcoes = self._dois_erros(segunda_certa=segunda_certa)
            self.assertFalse(_no_plano([int(x) for x in opcoes.primeira[0]]))
            palavras, tentativa = rs.decidir(opcoes, VALIDOS, AGORA)
            self.assertTrue((palavras[0] == certo).all())
            self.assertEqual(tentativa[0] > len(rs._TROCAS), not segunda_certa)   # sem segunda certa: só apagando

    def test_tentativas_sao_poucas_e_fixas(self):
        self.assertEqual(rs.TENTATIVAS, 19)
        self.assertEqual(len(set(rs._TROCAS)), 16)
        self.assertEqual(rs._TROCAS[0], ())
        _, opcoes = self._dois_erros(onde=(0, 5, 9, 13, 14), segunda_certa=False)   # erros demais
        self.assertEqual(rs.decidir(opcoes, VALIDOS, AGORA)[1][0], 0)

    def test_tentativa_extra_exige_minuto_plausivel(self):
        _, opcoes = self._dois_erros()
        for minutos, vale in ((0, True), (10, True), (180, True), (-11, False), (181, False), (60 * 24 * 365, False)):
            aceita = rs.decidir(opcoes, VALIDOS, MSG.minuto_unix + minutos)[1][0]
            self.assertEqual(bool(aceita), vale, minutos)

    def test_tentativa_extra_exige_a_hora(self):
        _, opcoes = self._dois_erros()
        for ruim in (None, True, 29965590.0, "29965590"):
            with self.assertRaisesRegex(TypeError, "hora de quem recebe"):
                rs.decidir(opcoes, VALIDOS, ruim)
        with self.assertRaisesRegex(TypeError, "hora de quem recebe"):
            rs.receber(np.zeros(48000), agora="2026-12-22T10:30Z")

    def test_tentativa_extra_exige_endereco_do_plano(self):
        _, opcoes = self._dois_erros()
        self.assertFalse(rs.decidir(opcoes, np.zeros(1 << 14, dtype=bool), AGORA)[1][0])


class Receptor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.alvo = ALVOS[0]
        cls.limpo = comparar.quadro("v2", cls.alvo)
        cls.agora = cls.alvo.leitura["minuto_unix"] + 30
        ruido = np.random.default_rng([cls.alvo.indice, 1000]).standard_normal(len(cls.limpo))
        cls.ruidoso = cls.limpo + ruido * np.sqrt(np.mean(cls.limpo ** 2) / 10 ** (-23 / 10))

    def test_quadro_limpo_sai_na_leitura_do_receptor_atual(self):
        saida = rs.receber(self.limpo, agora=self.agora)
        self.assertEqual([x["tentativa"] for x in saida["leituras"]], [0])
        self.assertEqual({k: v for k, v in saida["leituras"][0].items() if k != "tentativa"},
                         receber(self.limpo)["leituras"][0])

    def test_sem_relogio_e_igual_ao_receptor_atual(self):
        for audio in (self.limpo, self.ruidoso):
            suave, atual = rs.receber(audio), receber(audio)
            self.assertEqual([{k: v for k, v in x.items() if k != "tentativa"} for x in suave["leituras"]],
                             atual["leituras"])
            self.assertEqual(len(suave["rejeitados"]), len(atual["rejeitados"]))

    def test_recupera_quadro_que_o_atual_perde(self):
        self.assertEqual(receber(self.ruidoso)["leituras"], [])
        saida = rs.receber(self.ruidoso, agora=self.agora)
        self.assertEqual(len(saida["leituras"]), 1)
        self.assertGreater(saida["leituras"][0]["tentativa"], 0)
        s = SENSORES[self.alvo.indice]
        self.assertEqual(saida["leituras"][0]["valor"], self.alvo.leitura[s.grandeza.nome])
        self.assertEqual(rs.receber(self.ruidoso, agora=self.agora + 60 * 24)["leituras"], [])   # relógio de outro dia

    def test_relogio_medido_no_quadro_inteiro(self):
        esticado = canal.esticar(self.limpo, 1.01)
        achado = min(modem.localizar(esticado), key=lambda a: abs(a.inicio - MARGEM * 1.01))
        self.assertAlmostEqual(rs.relogio(esticado, achado, fm.Perfil()), 1.01, delta=3e-4)

    def test_eco_sem_ruido_suave_le_mais_e_nao_inventa(self):
        eco = escada.Canal(4, "eco", {}, rt60=0.6)
        atual = suave = 0
        for alvo in ALVOS:
            chegada = escada.preparar(eco, "v2", escada.Quadro(alvo, 1000, "ajuste"))
            nota = escada.receber_v2(chegada.sinal, alvo, chegada)
            self.assertFalse(nota["errada"] or nota["suave_errada"])
            atual, suave = atual + nota["mensagem"], suave + nota["suave"]
        self.assertLess(atual, 17)                                                 # nesta máquina: 15 e 18
        self.assertGreaterEqual(suave, 17)


class LinhaDeComando(unittest.TestCase):
    def test_entrada_invalida_explica_o_uso(self):
        for args in ([], ["--agora"], ["--agora", "ontem", "x.wav"], ["--agora", "2026-13-01T00:00Z", "x.wav"]):
            r = subprocess.run([sys.executable, "-m", "nautam_elo.v2.receber_suave", *args], capture_output=True, text=True,
                               cwd=PASTA.parents[1])
            self.assertEqual(r.returncode, 2, args)
            self.assertIn("usage:", r.stderr)
            self.assertNotIn("Traceback", r.stderr)


class Canais(unittest.TestCase):
    def test_relacao_sinal_ruido_e_a_dos_numeros_publicados(self):
        alvo = ALVOS[3]
        ref = comparar.quadro("v1", alvo)
        self.assertEqual(len(ref), 59520)
        for versao in ("v1", "v2"):
            sinal, ruido, potencia, onde, relogio = escada.preparar(
                escada.CANAIS[0], versao, escada.Quadro(alvo, 7, "avaliacao"))
            self.assertAlmostEqual(potencia, float(np.mean(ref ** 2)), places=12)   # mesma energia, mesmo N
            publicado = np.random.default_rng([alvo.indice, 7]).standard_normal(len(ref) + 960)[:len(sinal)]
            self.assertTrue(np.array_equal(ruido, publicado))
            self.assertEqual((onde, relogio), (MARGEM, 1.0))

    def test_escada_repete_a_conta_publicada_no_canal_c0(self):
        c0 = escada.Canal(0, "C0", {})
        _, notas, _ = escada.rodar((c0, "v2", range(1), "avaliacao", (-22.0,)))
        _, publicadas = comparar.rodar(("v2", (-22, 1.0), 1))
        self.assertEqual([x["mensagem"] for x in notas[-22.0]], [x["mensagem"] for x in publicadas])
        self.assertEqual([x["inicio"] for x in notas[-22.0]], [x["inicio"] for x in publicadas])
        self.assertTrue(all(x["suave"] or not x["mensagem"] for x in notas[-22.0]))

    def test_eco_sintetico_cai_60_db_no_tempo_pedido(self):
        h = canal.eco_sintetico(0.6, [4, 0])
        self.assertEqual((len(h), canal.atraso(h)), (28800, 0))
        self.assertAlmostEqual(float(np.sum(h[1:] ** 2)), 1.0, places=9)           # cauda com a energia do direto
        ini, fim = np.sum(h[96:2496] ** 2), np.sum(h[-2400:] ** 2)                 # 50 ms no começo e no fim
        self.assertAlmostEqual(10 * np.log10(ini / fim), 60 * (28800 - 2400 - 96) / 28800, delta=1.5)
        self.assertTrue(np.array_equal(h, canal.eco_sintetico(0.6, [4, 0])))

    def test_sala_medida_vai_a_48_khz_com_o_pico_no_lugar(self):
        h16 = np.zeros(16000)
        h16[500], h16[900] = 1.0, 0.5
        h = canal.sala_medida(h16, 16000)
        self.assertEqual(canal.atraso(h), 96)                                      # 2 ms antes do pico
        self.assertAlmostEqual(float(h[96 + 1200]), 0.5, places=2)
        espectro = np.abs(np.fft.rfft(h)) ** 2
        hz = np.fft.rfftfreq(len(h), 1 / 48000)
        self.assertLess(espectro[hz > 8500].sum() / espectro.sum(), 1e-3)          # o banco só mede até 8 kHz

    def test_inicio_esperado_e_a_primeira_chegada_e_nao_a_reflexao_mais_forte(self):
        h = np.zeros(4800)
        h[100], h[110], h[900] = 0.6, -0.7, 1.0
        self.assertEqual(canal.atraso(h), 110)
        h[900] = 1.5                                                               # direto abaixo de metade do pico
        self.assertEqual(canal.atraso(h), 900)

    def test_reamostrar_e_esticar_guardam_o_tom(self):
        t = np.arange(16000) / 16000
        x = canal.reamostrar(np.sin(2 * np.pi * 1000 * t), 16000, 48000)
        self.assertEqual(len(x), 48000)
        self.assertEqual(int(np.argmax(np.abs(np.fft.rfft(x)))), 1000)
        y = canal.esticar(x, 1.01)
        self.assertEqual(int(np.argmax(np.abs(np.fft.rfft(y[:48000])))), 990)

    def test_trecho_de_ruido_e_repetivel_e_nao_e_silencio(self):
        gravacao = np.concatenate([np.zeros(160000), np.random.default_rng(1).standard_normal(16000)])
        a = canal.trecho_de_ruido(gravacao, 16000, 60000, [7, 0, 0])
        self.assertEqual(len(a), 60000)
        self.assertGreater(np.mean(a ** 2), 0.01 * np.mean(gravacao ** 2))
        self.assertTrue(np.array_equal(a, canal.trecho_de_ruido(gravacao, 16000, 60000, [7, 0, 0])))

    @unittest.skipUnless(TEM_OPUS, "libopus não instalada")
    def test_opus_devolve_o_quadro_alinhado(self):
        limpo = comparar.quadro("v2", ALVOS[0])
        for kbps in (32, 16):
            volta = canal.opus(limpo, kbps)
            self.assertEqual(len(volta), len(limpo))
            achados = modem.localizar(volta)
            self.assertTrue(achados and abs(achados[0].inicio - MARGEM) <= escada.FOLGA_INICIO)
            self.assertEqual(len(receber(volta)["leituras"]), 1)
        banda = np.abs(np.fft.rfft(canal.opus(limpo, 8))) ** 2                      # a 8 kbit/s o codec corta em 4 kHz
        hz = np.fft.rfftfreq(len(limpo), 1 / 48000)
        self.assertLess(banda[hz > 4500].sum() / banda.sum(), 0.01)


class Medicao(unittest.TestCase):
    def test_doze_canais_com_os_niveis_pedidos(self):
        self.assertEqual([c.numero for c in escada.CANAIS], list(range(12)))
        self.assertEqual(escada.REPETICOES * len(ALVOS), 900)
        self.assertEqual({c.relogios for c in escada.CANAIS[1:3]}, {(1.003,), (1.01,)})
        self.assertEqual([c.rt60 for c in escada.CANAIS[3:6]], [0.3, 0.6, 1.2])
        self.assertEqual([c.kbps for c in escada.CANAIS[8:11]], [8, 16, 32])
        c6 = escada.CANAIS[11]
        self.assertTrue(c6.sala and c6.ruido_gravado and c6.relogios == (1.003, 1.01))

    def test_nivel_de_90_por_cento(self):
        def celulas(pcts):
            return {db: {"atual": {"certas": {"pct": p}}} for db, p in pcts.items()}
        self.assertEqual(escada.nivel_de_90(celulas({"-20": 100.0, "-21": 95.0, "-22": 85.0, "-23": 40.0}), "atual"), -21.5)
        self.assertEqual(escada.nivel_de_90(celulas({"sem ruido": 100.0, "-10": 89.0, "-14": 95.0}), "atual"), None)
        self.assertEqual(escada.nivel_de_90(celulas({"-10": 99.0, "-14": 95.0}), "atual"), None)

    def test_resumo_conta_certas_perdidas_e_erradas(self):
        notas = [{"mensagem": True, "errada": False}] * 7 + [{"mensagem": False, "errada": True}] + \
                [{"mensagem": False, "errada": False}] * 2
        r = escada.resumir(notas)
        self.assertEqual((r["certas"]["certos"], r["erradas_aceitas"], r["perdidas"]), (7, 1, 2))
        self.assertEqual(r["certas"]["ic95"], [39.7, 89.2])                        # Wilson, 7 em 10

    def _conferir_contagem(self, x):
        self.assertEqual(x["certas"]["n"], 900)
        self.assertLessEqual(x["certas"]["certos"] + x["erradas_aceitas"] + x["perdidas"] - 900, x["erradas_aceitas"])

    def _conferir_v2(self, cel):
        self._conferir_contagem(cel["suave"])
        self.assertEqual(cel["suave"]["certas"]["certos"] - cel["atual"]["certas"]["certos"],
                         cel["suave_ganha"] - cel["suave_perde"])

    def _conferir_salas(self, cel):
        self.assertEqual(len(cel["por_sala"]), 8)
        self.assertEqual([sum(s[i] for s in cel["por_sala"].values()) for i in (0, 1)],
                         [900, cel["atual"]["certas"]["certos"]])

    @staticmethod
    def _medidos():
        """(canal, versão, células) de tudo o que está em resultado-canais.json."""
        r = json.loads((PASTA / "resultado-canais.json").read_text(encoding="utf-8"))["canais"]
        return [(c, versao, r[c.nome][versao]) for c in escada.CANAIS for versao in c.snrs]

    def test_resultados_versionados_cobrem_os_niveis_pedidos(self):
        r = json.loads((PASTA / "resultado-canais.json").read_text(encoding="utf-8"))
        self.assertEqual((r["quadros_por_celula"], r["conjunto"]), (900, "avaliacao"))
        self.assertEqual(list(r["canais"]), [c.nome for c in escada.CANAIS])
        self.assertEqual(sum(len(cs) for _, _, cs in self._medidos()), 119)
        for c, versao, celulas in self._medidos():
            self.assertEqual(list(celulas), [escada._nome(db) for db in c.snrs[versao]])

    def _celulas(self, serve):
        return [cel for c, versao, celulas in self._medidos() if serve(c, versao) for cel in celulas.values()]

    def test_contagens_versionadas_fecham(self):
        for cel in self._celulas(lambda c, versao: True):
            self._conferir_contagem(cel["atual"])

    def test_receptor_suave_versionado_fecha(self):
        for cel in self._celulas(lambda c, versao: versao == "v2"):
            self._conferir_v2(cel)

    def test_contagem_por_sala_fecha(self):
        for cel in self._celulas(lambda c, versao: c.sala):
            self._conferir_salas(cel)

    def test_readme_repete_os_niveis_de_90_por_cento_do_json(self):
        r = json.loads((PASTA / "resultado-canais.json").read_text(encoding="utf-8"))
        linhas = (PASTA / "README.md").read_text(encoding="utf-8").splitlines()
        for nome, canal_ in r["canais"].items():
            linha = next(x for x in linhas if x.startswith(f"| {nome} |"))
            for valor in canal_["snr_de_90_pct"].values():
                texto = "—" if valor is None else f"{valor:.2f} dB".replace(".", ",").replace("-", "−")
                self.assertIn(texto if valor is not None else "", linha, nome)

    def test_aceite_indevido_medido_fica_abaixo_do_limite(self):
        r = json.loads((PASTA / "resultado-aceite.json").read_text(encoding="utf-8"))
        self.assertEqual(r["tentativas_extras_por_quadro"], rs.TENTATIVAS)
        self.assertEqual(r["janela_do_minuto"], list(rs.JANELA_MIN))
        self.assertEqual(list(r["ensaios"]), list("ABCDE"))
        for ensaio in r["ensaios"].values():           # as taxas são refeitas a partir das contagens
            n, atual = ensaio["sequencias"], ensaio["erradas_aceitas_pelo_receptor_atual"]
            suave = atual + ensaio["erradas_aceitas_a_mais_pelas_tentativas_extras"]
            self.assertGreaterEqual(n, 10_000_000)
            self.assertAlmostEqual(ensaio["taxa_do_atual"], atual / n, places=12)
            self.assertAlmostEqual(ensaio["taxa_do_suave"], suave / n, places=12)
            self.assertAlmostEqual(ensaio["limite_superior_95_do_suave"], aceite.limite_superior(suave, n), places=12)
            self.assertLess(aceite.limite_superior(suave, n), 1e-4)
        self.assertEqual(r["ensaios"]["E"]["erradas_aceitas_pelo_receptor_atual"], 0)

    def test_readme_repete_as_contagens_do_aceite(self):
        r = json.loads((PASTA / "resultado-aceite.json").read_text(encoding="utf-8"))["ensaios"]
        linhas = (PASTA / "README.md").read_text(encoding="utf-8").splitlines()
        for nome, e in r.items():
            linha = next(x for x in linhas if x.startswith(f"| {nome}: "))
            atual, extra = e["erradas_aceitas_pelo_receptor_atual"], e["erradas_aceitas_a_mais_pelas_tentativas_extras"]
            self.assertIn(f"| {atual} | {extra} |", linha)
            for taxa in (e["taxa_do_atual"], e["taxa_do_suave"], e["limite_superior_95_do_suave"]):
                self.assertIn(f"{taxa * 1e6:.2f} por milhão".replace(".", ","), linha)

    def test_ajuste_nao_usa_quadro_de_avaliacao(self):
        r = json.loads((PASTA / "resultado-ajuste.json").read_text(encoding="utf-8"))
        self.assertEqual((r["conjunto"], r["escolhida"]), ("ajuste", ajuste.ESCOLHIDA))
        self.assertEqual(r["tentativas_extras"][ajuste.ESCOLHIDA], rs.TENTATIVAS)
        self.assertEqual(ajuste.VARIANTES[ajuste.ESCOLHIDA], (rs.TROCAS, rs.APAGAVEIS, rs.ECO_MAXIMO, True))
        for _, repeticoes in ajuste.CONDICOES:
            self.assertGreaterEqual(repeticoes.start, 1000)                        # a avaliação usa de 0 a 49
        self.assertGreater(r["total"][ajuste.ESCOLHIDA][0], r["total"]["atual"])
        self.assertEqual(sum(x[1] for x in r["total"].values() if isinstance(x, list)), 0)

    def test_aceite_em_lote_pequeno_e_repetivel(self):
        antes = aceite.LOTE
        aceite.LOTE = 20_000
        try:
            a, b = aceite.medir(1), aceite.medir(1)
        finally:
            aceite.LOTE = antes
        self.assertEqual(a, b)
        self.assertEqual(a["ensaios"]["A"]["certas_recuperadas_pelas_extras"], 0)
        self.assertGreater(a["ensaios"]["C"]["certas_recuperadas_pelas_extras"], 5000)


class Bancos(unittest.TestCase):
    def test_manifesto_registra_origem_e_licenca(self):
        m = bancos.manifesto()
        self.assertEqual(set(m), {"slr28", "musan"})
        self.assertIn("Apache 2.0", m["slr28"]["licenca"])
        self.assertIn("CC BY 4.0", m["musan"]["licenca"])
        campos = ("pagina", "pacote", "bytes", "versao", "licenca", "atribuicao", "limitacoes")
        for b in m.values():
            self.assertTrue(all(b[campo] for campo in campos))
            self.assertTrue(b["pagina"].startswith("https://www.openslr.org/"))

    def test_ajuste_e_avaliacao_nao_dividem_arquivo(self):
        for banco, quantos in (("slr28", 8), ("musan", 12)):
            ajuste_, avaliacao = (bancos.arquivos(banco, c) for c in ("ajuste", "avaliacao"))
            self.assertEqual((len(ajuste_), len(avaliacao)), (quantos, quantos))
            self.assertEqual(set(ajuste_) & set(avaliacao), set())
            resumos = [*ajuste_.values(), *avaliacao.values()]
            self.assertEqual((len(set(resumos)), {len(h) for h in resumos}), (2 * quantos, {64}))

    def test_pacote_tar_guarda_so_o_registrado_e_recusa_o_alterado(self):
        dados = {"a/um.wav": b"um", "a/outro.wav": b"outro", "a/dois.wav": b"dois"}
        with tempfile.TemporaryDirectory() as pasta:
            pacote = Path(pasta) / "banco.tar.gz"
            with tarfile.open(pacote, "w:gz") as t:
                for nome, conteudo in dados.items():
                    membro = tarfile.TarInfo(nome)
                    membro.size = len(conteudo)
                    t.addfile(membro, io.BytesIO(conteudo))
            banco = {"pacote": pacote.as_uri()}
            certos = {n: hashlib.sha256(dados[n]).hexdigest() for n in ("a/um.wav", "a/dois.wav")}
            with mock.patch.object(bancos, "PASTA", Path(pasta) / "destino"), mock.patch("builtins.print"):
                bancos._baixar_do_tar(banco, dict(certos))
                self.assertEqual(sorted(p.name for p in bancos.PASTA.rglob("*.wav")), ["dois.wav", "um.wav"])
                with self.assertRaisesRegex(ValueError, "difere do registrado"):
                    bancos._baixar_do_tar(banco, {"a/um.wav": "0" * 64})
                with self.assertRaisesRegex(ValueError, "fora do pacote"):
                    bancos._baixar_do_tar(banco, {"a/nenhum.wav": "0" * 64})

    def test_bancos_nao_estao_no_repositorio(self):
        raiz = Path(v1.__file__).parent
        self.assertEqual([p.name for p in raiz.rglob("*.wav")], [])

    @unittest.skipUnless(bancos.disponiveis(), "bancos de áudio não baixados (ver canais/README.md)")
    def test_arquivos_baixados_sao_os_registrados(self):
        for banco in ("slr28", "musan"):
            for conjunto in bancos.CONJUNTOS:
                for arquivo, resumo in bancos.arquivos(banco, conjunto).items():
                    audio, taxa = bancos.ler(arquivo, resumo)
                    self.assertEqual(taxa, 16000)
                    self.assertGreater(len(audio), 1600)


if __name__ == "__main__":
    unittest.main()
