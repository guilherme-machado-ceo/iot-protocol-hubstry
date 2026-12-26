"""Autenticação e mensagens: caminho feliz e, sobretudo, o que precisa ser recusado."""

import unittest

from security import Dispositivo, ErroAutenticacao, Hub, IntrusionDetector, chave_da_epoca, chave_do_dispositivo, hkdf
from security import hsl_auth
from security.key_rotation import juntar

MESTRA = bytes(range(32))


class Relogio:
    def __init__(self):
        self.agora = 100.0

    def __call__(self):
        return self.agora


class Base(unittest.TestCase):
    def setUp(self):
        self.relogio = Relogio()
        self.hub = Hub(MESTRA, "loja-01", self.relogio)
        self.sensor = self.novo("sensor-pele")

    def novo(self, nome):
        return Dispositivo(nome, self.hub.cadastrar(nome), "loja-01", self.relogio)

    def abrir(self, dispositivo=None):
        d = dispositivo or self.sensor
        confirmacao, no_hub = self.hub.conferir(d.nome, d.responder(self.hub.desafiar(d.nome)))
        return no_hub, d.concluir(confirmacao)

    def recusa(self, trecho, f, *args):
        with self.assertRaisesRegex(ErroAutenticacao, trecho):
            f(*args)


class Chaves(unittest.TestCase):
    def test_hkdf_confere_com_os_vetores_da_rfc_5869(self):
        # Casos 1, 2 e 3 do apêndice A.
        self.assertEqual(hkdf(b"\x0b" * 22, sal=bytes(range(13)), contexto=bytes(range(0xF0, 0xFA)), tamanho=42).hex(),
                         "3cb25f25faacd57a90434f64d0362f2a2d2d0a90cf1a5a4c5db02d56ecc4c5bf34007208d5b887185865")
        self.assertEqual(hkdf(bytes(range(0x50)), sal=bytes(range(0x60, 0xB0)), contexto=bytes(range(0xB0, 0x100)), tamanho=82).hex(),
                         "b11e398dc80327a1c8e7f78c596a49344f012eda2d4efad8a050cc4c19afa97c"
                         "59045a99cac7827271cb41c65e590e09da3275600c2f09b8367793a9aca3db71"
                         "cc30c58179ec3e87c14c01d5c1f3434f1d87")
        self.assertEqual(hkdf(b"\x0b" * 22, tamanho=42).hex(),
                         "8da4e775a563c18f715f802a063c5a31b8a11f5c5ee1879ec3454e5f3c738d2d9d201395faa4b61a96c8")

    def test_contextos_separados(self):
        a, b = chave_do_dispositivo(MESTRA, "a"), chave_do_dispositivo(MESTRA, "b")
        chaves = {a, b, *(chave_da_epoca(x, uso, e) for x in (a, b) for uso in ("autenticacao", "sessao") for e in (1, 2))}
        self.assertEqual(len(chaves), 10)

    def test_campos_nao_se_confundem(self):
        self.assertNotEqual(juntar(b"ab", b"c"), juntar(b"a", b"bc"))

    def test_chave_curta_e_recusada(self):
        for ruim in (b"", b"curta", "x" * 32):
            with self.assertRaises(ValueError):
                Hub(ruim)
            with self.assertRaises(ValueError):
                Dispositivo("d", ruim)


class Autenticacao(Base):
    def test_troca_completa_nos_dois_sentidos(self):
        hub, sensor = self.abrir()
        self.assertEqual(hub.abrir(sensor.selar(b"hidratacao=41")), b"hidratacao=41")
        self.assertEqual(sensor.abrir(hub.selar(b"dose=2ml")), b"dose=2ml")

    def test_troca_cabe_em_200_bytes(self):
        d = self.hub.desafiar("sensor-pele")
        r = self.sensor.responder(d)
        c, _ = self.hub.conferir("sensor-pele", r)
        self.assertEqual((len(d), len(r), len(c)), (37, 81, 32))

    def test_resposta_repetida(self):
        r = self.sensor.responder(self.hub.desafiar("sensor-pele"))
        self.hub.conferir("sensor-pele", r)
        self.recusa("já usado", self.hub.conferir, "sensor-pele", r)

    def test_resposta_forjada_nao_estraga_a_verdadeira(self):
        r = self.sensor.responder(self.hub.desafiar("sensor-pele"))
        self.recusa("prova", self.hub.conferir, "sensor-pele", r[:-1] + bytes([r[-1] ^ 1]))
        self.hub.conferir("sensor-pele", r)

    def test_resposta_aceita_nao_repete_nem_na_beira_do_prazo(self):
        r = self.sensor.responder(self.hub.desafiar("sensor-pele"))
        self.relogio.agora += hsl_auth.VALIDADE_DESAFIO_S - 0.01
        self.hub.conferir("sensor-pele", r)
        self.novo("outro")
        self.abrir(self.novo("mais-um"))     # limpa a lista de usados
        self.recusa("já usado", self.hub.conferir, "sensor-pele", r)

    def test_desafio_vencido(self):
        r = self.sensor.responder(self.hub.desafiar("sensor-pele"))
        self.relogio.agora += hsl_auth.VALIDADE_DESAFIO_S
        self.recusa("vencido", self.hub.conferir, "sensor-pele", r)

    def test_qualquer_byte_alterado_na_resposta(self):
        for i in range(81):
            r = bytearray(self.sensor.responder(self.hub.desafiar("sensor-pele")))
            r[i] ^= 1
            with self.subTest(byte=i), self.assertRaises(ErroAutenticacao):
                self.hub.conferir("sensor-pele", bytes(r))

    def test_chave_errada(self):
        falso = Dispositivo("sensor-pele", b"\x01" * 32, "loja-01", self.relogio)
        self.recusa("prova", self.hub.conferir, "sensor-pele", falso.responder(self.hub.desafiar("sensor-pele")))

    def test_um_dispositivo_nao_passa_por_outro(self):
        balanca = self.novo("balanca")
        self.recusa("desconhecido", self.hub.conferir, "sensor-pele", balanca.responder(self.hub.desafiar("balanca")))
        self.recusa("prova", self.hub.conferir, "sensor-pele", balanca.responder(self.hub.desafiar("sensor-pele")))

    def test_dispositivo_nao_autorizado(self):
        self.recusa("não autorizado", self.hub.desafiar, "intruso")

    def test_hub_falso(self):
        falso = Hub(b"\x02" * 32, "loja-01", self.relogio)
        falso.cadastrar("sensor-pele")
        self.sensor.responder(falso.desafiar("sensor-pele"))
        self.recusa("hub não reconhecido", self.sensor.concluir, bytes(32))
        self.relogio.agora += hsl_auth.VALIDADE_DESAFIO_S
        self.recusa("nenhuma", self.sensor.concluir, bytes(32))

    def test_resposta_devolvida_como_confirmacao(self):
        r = self.sensor.responder(self.hub.desafiar("sensor-pele"))
        self.recusa("hub não reconhecido", self.sensor.concluir, r[-32:])

    def test_outro_hub_com_a_mesma_mestra(self):
        outro = Hub(MESTRA, "loja-02", self.relogio)
        outro.cadastrar("sensor-pele")
        self.recusa("prova", outro.conferir, "sensor-pele", self.sensor.responder(outro.desafiar("sensor-pele")))

    def test_formatos_invalidos(self):
        for ruim in (b"", b"\x01", bytes(81), b"\x02" + bytes(80), bytes(82)):
            with self.subTest(tamanho=len(ruim)):
                self.recusa("formato", self.hub.conferir, "sensor-pele", ruim)
                self.recusa("formato", self.sensor.responder, ruim)

    def test_pedidos_em_excesso_nao_ocupam_memoria_nem_bloqueiam_outros(self):
        for _ in range(5000):
            self.hub.desafiar("sensor-pele")
        self.assertEqual(len(self.hub._usados), 0)
        self.abrir(self.novo("balanca"))
        self.abrir()

    def test_desafio_falso_nao_apaga_a_troca_verdadeira(self):
        c, no_hub = self.hub.conferir("sensor-pele", self.sensor.responder(self.hub.desafiar("sensor-pele")))
        self.sensor.responder(b"\x01\x00\x00\x00\x01" + bytes(32))
        self.recusa("hub não reconhecido", self.sensor.concluir, bytes(32))
        self.assertEqual(no_hub.abrir(self.sensor.concluir(c).selar(b"ok")), b"ok")

    def test_desafio_repetido_nao_apaga_a_troca_verdadeira(self):
        desafio = self.hub.desafiar("sensor-pele")
        resposta = self.sensor.responder(desafio)
        for _ in range(100):
            self.assertEqual(self.sensor.responder(desafio), resposta)
        c, no_hub = self.hub.conferir("sensor-pele", resposta)
        self.assertEqual(no_hub.abrir(self.sensor.concluir(c).selar(b"ok")), b"ok")

    def test_quatro_desafios_diferentes_interrompem_a_troca_mas_nao_a_sessao(self):
        # Limite conhecido, declarado no README: é preciso autenticar de novo.
        hub, sensor = self.abrir()
        c, _ = self.hub.conferir("sensor-pele", self.sensor.responder(self.hub.desafiar("sensor-pele")))
        for i in range(hsl_auth.MAX_EM_CURSO):
            self.sensor.responder(b"\x01\x00\x00\x00\x01" + bytes([i]) * 32)
        self.recusa("hub não reconhecido", self.sensor.concluir, c)
        self.assertEqual(hub.abrir(sensor.selar(b"ok")), b"ok")
        self.abrir()

    def test_tipo_errado_e_recusado_como_erro_de_autenticacao(self):
        hub, sensor = self.abrir()
        self.sensor.responder(self.hub.desafiar("sensor-pele"))
        for ruim in (None, "texto", 7, bytearray(81)):
            with self.subTest(ruim=ruim):
                for f in (hub.abrir, self.sensor.responder, self.sensor.concluir):
                    self.recusa("bytes", f, ruim)
                self.recusa("bytes", self.hub.conferir, "sensor-pele", ruim)


class Mensagens(Base):
    def test_qualquer_byte_alterado(self):
        hub, sensor = self.abrir()
        m = sensor.selar(b"dose=2ml")
        for i in range(len(m)):
            ruim = bytearray(m)
            ruim[i] ^= 1
            with self.subTest(byte=i), self.assertRaises(ErroAutenticacao):
                hub.abrir(bytes(ruim))
        self.assertEqual(hub.abrir(m), b"dose=2ml")   # as tentativas não gastaram o contador

    def test_repetida_e_fora_de_ordem(self):
        hub, sensor = self.abrir()
        primeira, segunda = sensor.selar(b"1"), sensor.selar(b"2")
        self.assertEqual(hub.abrir(segunda), b"2")
        self.recusa("repetida", hub.abrir, segunda)
        self.recusa("repetida", hub.abrir, primeira)

    def test_refletida(self):
        hub, sensor = self.abrir()
        self.recusa("sentido", sensor.abrir, sensor.selar(b"x"))
        self.recusa("sentido", hub.abrir, hub.selar(b"x"))

    def test_de_outra_sessao(self):
        _, antiga = self.abrir()
        guardada = antiga.selar(b"dose=2ml")
        nova, _ = self.abrir()
        self.recusa("outra sessão", nova.abrir, guardada)

    def test_retransmitir_autenticacao_nao_derruba_a_sessao_em_uso(self):
        # Um terceiro sem chave leva desafio e resposta de um lado a outro e some com a confirmação.
        hub, sensor = self.abrir()
        self.hub.conferir("sensor-pele", self.sensor.responder(self.hub.desafiar("sensor-pele")))
        self.assertEqual(hub.abrir(sensor.selar(b"ok")), b"ok")
        self.assertEqual(sensor.abrir(hub.selar(b"ok")), b"ok")

    def test_sessao_antiga_acaba_no_hub_quando_a_nova_e_usada(self):
        antiga_hub, antiga = self.abrir()
        guardada = antiga.selar(b"dose=2ml")
        hub, sensor = self.abrir()
        hub.abrir(sensor.selar(b"ok"))
        self.recusa("encerrada", antiga_hub.abrir, guardada)
        self.recusa("encerrada", antiga_hub.selar, b"x")

    def test_mensagem_perdida_e_contada(self):
        hub, sensor = self.abrir()
        hub.abrir(sensor.selar(b"1"))
        self.assertEqual(hub.perdidas, 0)
        sensor.selar(b"2"), sensor.selar(b"3")
        hub.abrir(sensor.selar(b"4"))
        self.assertEqual(hub.perdidas, 2)

    def test_truncada_ou_vazia(self):
        hub, sensor = self.abrir()
        m = sensor.selar(b"")
        for ruim in (b"", m[:10], m[:-1]):
            with self.assertRaises(ErroAutenticacao):
                hub.abrir(ruim)
        self.assertEqual(hub.abrir(m), b"")


class Rotacao(Base):
    def test_epoca_nova_encerra_a_anterior(self):
        hub, sensor = self.abrir()
        guardada = sensor.selar(b"x")
        self.assertEqual(self.hub.rotacionar("sensor-pele"), 2)
        self.recusa("encerrada", hub.abrir, guardada)
        self.recusa("encerrada", hub.selar, b"x")
        hub2, sensor2 = self.abrir()
        self.assertNotEqual(hub.identificador, hub2.identificador)
        self.assertEqual(hub2.abrir(sensor2.selar(b"y")), b"y")

    def test_desafio_pendente_nao_atravessa_a_rotacao(self):
        r = self.sensor.responder(self.hub.desafiar("sensor-pele"))
        self.hub.rotacionar("sensor-pele")
        self.recusa("desconhecido", self.hub.conferir, "sensor-pele", r)

    def test_dispositivo_recusa_voltar_de_epoca(self):
        antigo = self.hub.desafiar("sensor-pele")
        self.hub.rotacionar("sensor-pele")
        self.abrir()
        self.recusa("época", self.sensor.responder, antigo)

    def test_rotacao_de_um_nao_afeta_outro(self):
        balanca = self.novo("balanca")
        hub_b, disp_b = self.abrir(balanca)
        self.hub.rotacionar("sensor-pele")
        self.assertEqual(hub_b.abrir(disp_b.selar(b"ok")), b"ok")

    def test_autenticacao_nova_encerra_a_sessao_antiga_no_dispositivo(self):
        hub, antiga = self.abrir()
        pendente = hub.selar(b"dose=2ml")
        self.hub.rotacionar("sensor-pele")
        hub2, nova = self.abrir()
        self.recusa("encerrada", antiga.abrir, pendente)
        self.recusa("encerrada", antiga.selar, b"x")
        self.assertEqual(nova.abrir(hub2.selar(b"ok")), b"ok")

    def test_tentativa_falsa_nao_derruba_a_sessao_em_uso(self):
        hub, sensor = self.abrir()
        self.sensor.responder(self.hub.desafiar("sensor-pele"))
        self.recusa("hub não reconhecido", self.sensor.concluir, bytes(32))
        self.assertEqual(sensor.abrir(hub.selar(b"ok")), b"ok")
        self.assertEqual(hub.abrir(sensor.selar(b"ok")), b"ok")

    def test_encerrar_no_dispositivo(self):
        hub, sensor = self.abrir()
        r = self.hub.conferir("sensor-pele", self.sensor.responder(self.hub.desafiar("sensor-pele")))[0]
        self.sensor.encerrar()
        self.recusa("encerrada", sensor.selar, b"x")
        self.recusa("nenhuma", self.sensor.concluir, r)

    def test_revogado_sem_aviso_sela_mas_o_hub_recusa(self):
        # Limite conhecido: a revogação não chega sozinha ao dispositivo.
        hub, sensor = self.abrir()
        self.hub.revogar("sensor-pele")
        self.recusa("encerrada", hub.abrir, sensor.selar(b"x"))
        self.relogio.agora += hsl_auth.VALIDADE_SESSAO_S
        self.recusa("encerrada", sensor.selar, b"x")

    def test_sessao_vence(self):
        hub, sensor = self.abrir()
        self.relogio.agora += hsl_auth.VALIDADE_SESSAO_S
        self.recusa("encerrada", sensor.selar, b"x")
        self.recusa("encerrada", hub.selar, b"x")

    def test_revogado(self):
        hub, sensor = self.abrir()
        r = self.sensor.responder(self.hub.desafiar("sensor-pele"))
        self.hub.revogar("sensor-pele")
        self.recusa("encerrada", hub.abrir, sensor.selar(b"x"))
        self.recusa("não autorizado", self.hub.conferir, "sensor-pele", r)
        self.recusa("não autorizado", self.hub.desafiar, "sensor-pele")
        with self.assertRaisesRegex(ValueError, "revogado"):
            self.hub.cadastrar("sensor-pele")


class Reinicio(Base):
    def setUp(self):
        super().setUp()
        self.guardados = []
        self.hub = Hub(MESTRA, "loja-01", self.relogio, guardar=self.guardados.append)
        self.sensor = self.novo("sensor-pele")

    def reiniciar(self, estado=None):
        self.hub = Hub(MESTRA, "loja-01", self.relogio, estado or self.guardados[-1], self.guardados.append)

    def test_revogacao_sobrevive(self):
        self.hub.revogar("sensor-pele")
        self.reiniciar()
        self.recusa("não autorizado", self.hub.desafiar, "sensor-pele")
        with self.assertRaisesRegex(ValueError, "revogado"):
            self.hub.cadastrar("sensor-pele")

    def test_rotacao_sobrevive_e_o_dispositivo_volta(self):
        self.hub.rotacionar("sensor-pele")
        self.abrir()
        self.reiniciar()
        hub, sensor = self.abrir()
        self.assertEqual(hub.abrir(sensor.selar(b"ok")), b"ok")

    def test_desafio_e_sessao_nao_sobrevivem(self):
        _, sensor = self.abrir()
        r = self.sensor.responder(self.hub.desafiar("sensor-pele"))
        self.reiniciar()
        self.recusa("desconhecido", self.hub.conferir, "sensor-pele", r)
        nova, _ = self.abrir()
        self.recusa("encerrada", sensor.selar, b"x")

    def test_estado_alterado_ou_de_outro_hub(self):
        estado = self.guardados[-1]
        for i in range(0, len(estado), 7):
            with self.subTest(byte=i):
                self.recusa("estado", self.reiniciar, estado[:i] + bytes([estado[i] ^ 1]) + estado[i + 1:])
        self.recusa("estado", Hub, MESTRA, "loja-02", self.relogio, estado)
        self.recusa("estado", Hub, b"\x02" * 32, "loja-01", self.relogio, estado)
        self.assertNotIn(MESTRA, estado)

    def test_se_nao_consegue_guardar_a_mudanca_nao_vale(self):
        def falhar(_):
            raise OSError("disco cheio")
        hub, sensor = self.abrir()
        self.hub._guardar = falhar
        for f, a in ((self.hub.revogar, "sensor-pele"), (self.hub.rotacionar, "sensor-pele"), (self.hub.cadastrar, "novo")):
            with self.assertRaises(OSError):
                f(a)
        self.assertEqual(hub.abrir(sensor.selar(b"ok")), b"ok")
        self.recusa("não autorizado", self.hub.desafiar, "novo")

    def test_cadastrar_de_novo_nao_volta_a_epoca(self):
        self.hub.rotacionar("sensor-pele")
        self.reiniciar()
        self.hub.cadastrar("sensor-pele")
        self.assertEqual(self.hub.rotacionar("sensor-pele"), 3)


class Fase(unittest.TestCase):
    def test_desvio_ausencia_e_volta_completa(self):
        d = IntrusionDetector(threshold_rad=0.1)
        for canal in ("CH1", "CH2", "CH3"):
            d.register_channel(canal, 0.0)
        r = d.check_phases({"CH1": 6.2831853, "CH2": -0.5})
        self.assertEqual([a["channel_id"] for a in r.alerts], ["CH2", "CH3"])
        self.assertFalse(r.passed)


if __name__ == "__main__":
    unittest.main()
