"""nautam_kit: o que a trilha de auditoria acusa e o que não acusa."""

import copy
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from nautam_kit import rodar_cenario, trilha  # noqa: E402
from tests.python.kit_apoio import comando, saida  # noqa: E402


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

    def test_nenhum_campo_do_compromisso_muda_sem_acusar(self):
        original = self.compromisso
        trocas = [{"eventos": v} for v in (18.0, 18.9, "18", True, -1, None)] + [
            {"versao": v} for v in (99, 2, 1.0, True, "1", None)] + [
            {"dados": v} for v in ("reais", "", None)] + [
            {"resumo_final": v} for v in (original["resumo_final"].upper() + " ", "zz", None)] + [
            {"autenticacao": v} for v in ("", "é", "\ud800", None)] + [{"campo_a_mais": 1}]
        for troca in trocas:
            with self.subTest(troca):
                self.acusa(self.copia(), "compromisso não confere", compromisso={**original, **troca})
        for campo in original:
            with self.subTest(falta=campo):
                self.acusa(self.copia(), "compromisso não confere",
                           compromisso={c: v for c, v in original.items() if c != campo})
        self.acusa(self.copia(), "compromisso não confere", compromisso=["lista"])

    def test_outra_versao_autenticada_e_recusada(self):
        campos = {**self.compromisso, "versao": 2}
        del campos["autenticacao"]
        futuro = {**campos, "autenticacao": trilha._etiqueta(self.chave, campos)}
        self.acusa(self.copia(), "compromisso não confere", compromisso=futuro)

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
            repetido = Path(c).read_text(encoding="utf-8").replace("{", '{"dados": "reais",', 1)
            (pasta / "compromisso-repetido.json").write_text(repetido, encoding="utf-8")
            codigo, texto = saida("verificar", t, str(pasta / "compromisso-repetido.json"), "--chave", k)
            self.assertEqual((codigo, "campo repetido" in texto), (1, True))
            processo = comando("verificar", t, c, "--chave", k)
            self.assertEqual((processo.returncode, "Verificação completa" in processo.stdout), (0, True))


if __name__ == "__main__":
    unittest.main()
