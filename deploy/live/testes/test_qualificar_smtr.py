"""Testes offline do protocolo temporal da qualificação SMTR (NAUTAM-DT-03).

Dados sintéticos, só para o CI (sem rede, sem coordenadas).
Rodar: python3 -I -m unittest discover -s deploy/live/testes
"""
import importlib.util
import argparse
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import timedelta
from unittest import mock

AQUI = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(AQUI, '..', 'qualificar_smtr.py')
spec = importlib.util.spec_from_file_location('q', SCRIPT)
q = importlib.util.module_from_spec(spec)
spec.loader.exec_module(q)

argparse_ns = argparse.Namespace
T0 = '2026-12-14T00:00:00Z'
t0 = q.ler(T0)


PADRAO = {'slot': None, 'evento': 'schedule', 'atraso_s': 120, 'tentativa': 1, 'veiculos': (), 'falha': None,
          'antigos': (), 'idade': 30.0, 'extra': None, 't0_txt': T0}


def veiculo(o, v):
    antigo = v in o['antigos']
    return {'antigo': antigo, 'idadeIngestaoS': 600.0 if antigo else o['idade'], 'latenciaFonteS': 5.0, 'fornecedor': 'x'}


def coleta_sintetica(o, inicio):
    c = {'minutoConsultado': q.iso(inicio - timedelta(minutes=2)), 'coletadoEm': q.iso(inicio), 'servico': '483'}
    if o['falha']:
        return {**c, 'erro': 'sintético', 'falha': o['falha']}
    return {**c, 'veiculos': {v: veiculo(o, v) for v in o['veiculos']}, **(o['extra'] or {})}


def gravar(pasta, nome, dado):
    with open(os.path.join(pasta, nome), 'w') as f:
        json.dump(dado, f)


def artefato(raiz, nome, **opcoes):
    """Pasta de artefato sintética: execucao.json + uma coleta (sem coordenadas)."""
    o = {**PADRAO, **opcoes}
    slot, atraso_s = o['slot'], o['atraso_s']
    pasta = os.path.join(raiz, nome)
    os.makedirs(pasta)
    inicio = (slot or t0) + timedelta(seconds=atraso_s)
    gravar(pasta, 'coleta-x.json', coleta_sintetica(o, inicio))
    gravar(pasta, 'execucao.json', {
        'versao': 2, 'evento': o['evento'], 'tentativa': o['tentativa'], 't0': o['t0_txt'], 'inicio': q.iso(inicio),
        'slotNominal': q.iso(slot) if slot else None, 'atrasoEstimadoS': atraso_s if slot else None})


FROTA_SEL = [f'A{i:02d}' for i in range(12)]
FROTA_VAL = [f'B{i:02d}' for i in range(12)]  # só na validação: não pode mudar a seleção
ANOMALIAS = {300: {'falha': 'indisponivel'}, 301: {'falha': 'resposta_invalida'},
             302: {'extra': {'paginacaoIncompleta': True}}, 303: {'veiculos': []},
             304: {'antigos': FROTA_SEL + FROTA_VAL}}


def montar(raiz, frota=FROTA_SEL, ate=q.TOTAL, opcoes_val=None):
    """7 dias sintéticos: 1 slot ausente a cada 50, um atrasado a cada 40 e as anomalias de qualidade."""
    for k, s in enumerate(q.slots(t0, t0 + ate)):
        if k % 50 == 7:
            continue
        sel = s < t0 + q.SELECAO
        o = {'veiculos': frota + ([] if sel else FROTA_VAL), 'atraso_s': 840 if k % 40 == 0 else 120,
             **ANOMALIAS.get(k, {}), **({} if sel else (opcoes_val or (lambda k: {}))(k))}
        artefato(raiz, f'r{k}', slot=s, **o)


class Slots(unittest.TestCase):
    def test_grade_do_cron(self):
        self.assertEqual(q.iso(q.slot_de(q.ler('2026-12-14T10:06:59Z'))), '2026-12-14T09:52:00Z')
        self.assertEqual(q.iso(q.slot_de(q.ler('2026-12-14T10:07:00Z'))), '2026-12-14T10:07:00Z')

    def test_contagens_nominais(self):
        self.assertEqual(len(q.slots(t0, t0 + timedelta(days=1))), 96)
        self.assertEqual(len(q.slots(t0, t0 + q.SELECAO)), 288)
        self.assertEqual(len(q.slots(t0 + q.SELECAO, t0 + q.TOTAL)), 384)
        self.assertEqual(len(q.slots(t0, t0 + q.TOTAL)), 672)


class Decisao(unittest.TestCase):
    def d(self, evento, inicio, t0_txt=T0):
        return q.decidir(evento, q.ler(inicio), t0_txt)

    def test_sem_t0_nao_coleta(self):
        self.assertEqual(self.d('schedule', '2026-12-14T00:09:00Z', '')['motivo'], 't0_nao_definido')
        self.assertEqual(self.d('schedule', '2026-12-14T00:09:00Z', '')['coletar'], 'false')

    def test_t0_invalido(self):
        self.assertEqual(self.d('schedule', '2026-12-14T00:09:00Z', '2026-12-14T00:30:00Z')['motivo'], 't0_invalido')
        self.assertEqual(self.d('schedule', '2026-12-14T00:09:00Z', 'amanha')['motivo'], 't0_invalido')

    def test_janelas(self):
        self.assertEqual(self.d('schedule', '2026-12-13T23:55:00Z')['motivo'], 'antes_de_t0')
        self.assertEqual(self.d('schedule', '2026-12-14T00:09:00Z')['janela'], 'selecao')
        self.assertEqual(self.d('schedule', '2026-12-16T23:53:00Z')['janela'], 'selecao')
        self.assertEqual(self.d('schedule', '2026-12-17T00:08:00Z')['janela'], 'validacao')

    def test_quatro_minutos_apos_cada_encerramento_nao_coleta(self):
        for inicio in ('2026-12-17T00:04:00Z', '2026-12-21T00:04:00Z'):
            d = self.d('schedule', inicio)
            self.assertEqual((d['coletar'], d['motivo']), ('false', 'fora_da_janela_do_slot'))

    def test_encerra_sem_coletar_apos_168h(self):
        d = self.d('schedule', '2026-12-21T00:08:00Z')
        self.assertEqual((d['coletar'], d['motivo']), ('false', 'qualificacao_encerrada'))
        self.assertEqual(self.d('schedule', '2027-03-01T12:08:00Z')['coletar'], 'false')

    def test_manual_coleta_fora_da_amostra(self):
        d = self.d('workflow_dispatch', '2027-03-01T12:00:00Z', '')
        self.assertEqual((d['coletar'], d['janela'], d['slot']), ('true', 'manual', ''))


class Integridade(unittest.TestCase):
    def test_envelope_invalido(self):
        for d in ([], {'data': None}, {'data': {}}, {'data': [], 'next_cursor': 5}):
            with self.assertRaises(q.RespostaInvalida):
                q.validar_envelope(d)
        q.validar_envelope({'data': [], 'next_cursor': None})

    def test_tipo_de_falha(self):
        self.assertEqual(q.tipo_de_falha(TimeoutError()), 'indisponivel')
        self.assertEqual(q.tipo_de_falha(q.RespostaInvalida('x')), 'resposta_invalida')
        self.assertEqual(q.tipo_de_falha(json.JSONDecodeError('x', '', 0)), 'resposta_invalida')

    def test_registro_legado_com_erro_conta_como_indisponivel(self):
        self.assertEqual(q.qualidade({'erro': 'URLError'}), 'indisponivel')


class Protocolo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = os.path.join(self.tmp.name, 'artefatos')
        os.makedirs(self.raiz)
        montar(self.raiz)
        artefato(self.raiz, 'manual', evento='workflow_dispatch', veiculos=['Z99'])
        artefato(self.raiz, 'duplicada', slot=t0 + timedelta(minutes=7), atraso_s=200, veiculos=['Z98'])
        artefato(self.raiz, 'retentativa', slot=t0 + timedelta(minutes=22), tentativa=2, veiculos=['Z97'])
        artefato(self.raiz, 'outro-t0', slot=t0 + timedelta(minutes=37), t0_txt='2026-12-01T00:00:00Z', veiculos=['Z96'])
        self.selecao = os.path.join(self.tmp.name, 'selecao.json')

    def tearDown(self):
        self.tmp.cleanup()

    def rodar(self, *args):
        return subprocess.run([sys.executable, '-I', SCRIPT, *args], capture_output=True, text=True)

    def selecionar(self, raiz=None):
        r = self.rodar('selecionar', '--entrada', raiz or self.raiz, '--t0', T0, '--saida', self.selecao,
                       '--agora', '2026-12-17T07:00:00Z')
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def validar(self, raiz=None, agora='2026-12-21T01:00:00Z'):
        r = self.rodar('validar', '--entrada', raiz or self.raiz, '--selecao', self.selecao, '--agora', agora)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def outra_raiz(self, **cfg):
        raiz = os.path.join(self.tmp.name, 'outra')
        os.makedirs(raiz)
        montar(raiz, **cfg)
        return raiz

    def test_selecao_recusa_janela_incompleta(self):
        r = self.rodar('selecionar', '--entrada', self.raiz, '--t0', T0, '--saida', self.selecao, '--agora', '2026-12-17T05:59:00Z')
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(os.path.exists(self.selecao))

    def test_selecao_congelada_e_validacao(self):
        r = self.rodar('selecionar', '--entrada', self.raiz, '--t0', T0, '--saida', self.selecao, '--agora', '2026-12-17T07:00:00Z')
        self.assertEqual(r.returncode, 0, r.stderr)
        sel = json.loads(r.stdout)
        self.assertEqual(sel['mapa'], [f'A{i:02d}' for i in range(12)])
        cob = sel['cobertura']
        self.assertEqual(cob['slotsNominais'], 288)
        self.assertEqual(cob['naoContam'], {'manuais': 1, 'novasTentativas': 1, 'duplicadas': 1, 'outroT0': 1})
        self.assertEqual(cob['ausentes'], sum(1 for k in range(288) if k % 50 == 7))
        # segunda seleção não sobrescreve a congelada
        r2 = self.rodar('selecionar', '--entrada', self.raiz, '--t0', T0, '--saida', self.selecao, '--agora', '2026-12-18T01:00:00Z')
        self.assertNotEqual(r2.returncode, 0)

        v = json.loads(self.rodar('validar', '--entrada', self.raiz, '--selecao', self.selecao, '--agora', '2026-12-21T01:00:00Z').stdout)
        self.assertEqual(v['mapa'], sel['mapa'])
        self.assertEqual(v['cobertura']['slotsNominais'], 384)
        self.assertGreater(v['cobertura']['atrasadasEstimadas'], 0)
        self.assertEqual(v['canaisPresentesEmOperacao']['mediana'], 12)
        self.assertEqual(v['resultado'], 'PASS', v['criterios'])
        parcial = json.loads(self.rodar('validar', '--entrada', self.raiz, '--selecao', self.selecao, '--agora', '2026-12-19T00:00:00Z').stdout)
        self.assertEqual(parcial['resultado'], 'PARCIAL')

    def test_qualidade_da_coleta_em_contagens_distintas(self):
        self.selecionar()
        cob = self.validar()['cobertura']
        esperado = {'ausentes': 8, 'indisponiveis': 1, 'respostasInvalidas': 1, 'paginacaoIncompleta': 1,
                    'semVeiculos': 1, 'semTelemetriaAtual': 1}
        self.assertEqual({k: cob[k] for k in esperado}, esperado)
        self.assertEqual(cob['slotsComDado'], 384 - 13)
        self.assertIn('estimada', cob['atribuicaoSlot'])

    def test_metrica_ausente_nao_aprova(self):
        raiz = self.outra_raiz(ate=q.SELECAO)  # nada na validação
        self.selecionar(raiz)
        v = self.validar(raiz)
        self.assertEqual(v['criterios']['idadeP95S']['motivo'], 'metrica_ausente')
        self.assertEqual(v['resultado'], 'INCONCLUSIVO')

    def test_frota_com_menos_de_12_identidades_reprova(self):
        raiz = self.outra_raiz(frota=FROTA_SEL[:11])
        sel = self.selecionar(raiz)
        self.assertFalse(sel['frotaHomologavel'])
        v = self.validar(raiz)
        self.assertFalse(v['criterios']['frota12Distintos']['ok'])
        self.assertEqual(v['resultado'], 'FAIL')

    def test_idade_p95_acima_de_240_reprova(self):
        velhos = lambda k: {'antigos': FROTA_SEL[:6]} if k % 10 == 0 else {}
        raiz = self.outra_raiz(opcoes_val=velhos)
        self.selecionar(raiz)
        crit = self.validar(raiz)['criterios']
        self.assertGreater(crit['idadeP95S']['valor'], 240)
        self.assertFalse(crit['idadeP95S']['ok'])
        self.assertTrue(crit['canaisEmOperacao']['ok'])

    def test_congelamento_tem_prazo(self):
        pode = lambda t0_txt, agora: self.rodar('pode-congelar', '--t0', t0_txt, '--agora', agora).stdout.strip()
        self.assertEqual([pode(T0, x) for x in ('2026-12-17T05:59:59Z', '2026-12-17T06:00:00Z', '2026-12-20T23:59:59Z', '2026-12-21T00:00:00Z')],
                         ['nao', 'sim', 'sim', 'nao'])
        self.assertEqual(pode('', '2026-12-18T00:00:00Z'), 'nao')

    def test_validacao_exige_frota_congelada_no_prazo_e_do_mesmo_t0(self):
        self.selecionar()
        r = self.rodar('validar', '--entrada', self.raiz, '--selecao', self.selecao, '--t0', '2026-12-15T00:00:00Z')
        self.assertIn('outro T0', r.stderr)
        with open(self.selecao) as f:
            sel = json.load(f)
        sel['congeladaEm'] = '2026-12-21T00:04:00Z'
        with open(self.selecao, 'w') as f:
            json.dump(sel, f)
        self.assertIn('fora do prazo', self.rodar('validar', '--entrada', self.raiz, '--selecao', self.selecao).stderr)

    def test_selecao_adulterada_e_recusada(self):
        self.rodar('selecionar', '--entrada', self.raiz, '--t0', T0, '--saida', self.selecao, '--agora', '2026-12-17T07:00:00Z')
        with open(self.selecao) as f:
            sel = json.load(f)
        sel['mapa'][0] = 'B00'
        with open(self.selecao, 'w') as f:
            json.dump(sel, f)
        r = self.rodar('validar', '--entrada', self.raiz, '--selecao', self.selecao)
        self.assertNotEqual(r.returncode, 0)


class Relogio:
    """Relógio controlado: dormir avança o tempo; nenhum teste espera de verdade."""
    def __init__(self, inicio):
        self.t = q.ler(inicio)

    def agora(self):
        return self.t

    def dormir(self, s):
        self.t += timedelta(seconds=s)


class Ciclo(unittest.TestCase):
    def rodar(self, inicio, t0_txt=T0, n=8, falhas=()):
        """Roda ciclos com fonte de teste; 'falhas' são índices de leitura que caem."""
        rel, chamadas = Relogio(inicio), []

        def minuto(servico, m):
            chamadas.append(m)
            if len(chamadas) - 1 in falhas:
                raise TimeoutError('queda')
            idade = lambda v: {'id_veiculo': v, 'datetime': q.iso(m), 'datetime_servidor': None, 'latitude': -22.9,
                               'longitude': -43.2, 'velocidade': 10.0, 'servico': servico, 'fornecedor': 'x'}
            return [idade(v) for v in FROTA_SEL + FROTA_SEL[:3]], {'paginacaoIncompleta': False}

        tmp = tempfile.mkdtemp()
        self.addCleanup(__import__('shutil').rmtree, tmp)
        a = argparse_ns(servico='483', saida=os.path.join(tmp, 'e'), t0=t0_txt, slots=n, run_id='1', tentativa='1')
        with mock.patch.object(q, 'agora_utc', rel.agora), mock.patch.object(q, 'coletar_minuto', minuto), \
                mock.patch('builtins.print'):
            q.cmd_ciclo(a, dormir=rel.dormir)
        return q.carregar_execucoes(a.saida), chamadas

    def test_oito_slots_seguidos_sem_buraco(self):
        ex, _ = self.rodar('2026-12-14T00:08:00Z')
        self.assertEqual([x['execucao']['slotNominal'][11:16] for x in ex],
                         ['00:07', '00:22', '00:37', '00:52', '01:07', '01:22', '01:37', '01:52'])

    def test_sem_autorizacao_nao_coleta(self):
        for t0_txt in ('', 'amanha', '2026-12-20T00:00:00Z'):
            self.assertEqual(self.rodar('2026-12-14T00:08:00Z', t0_txt), ([], []))

    def test_para_sozinho_em_t0_mais_168h(self):
        ex, _ = self.rodar('2026-12-20T23:10:00Z')
        self.assertEqual([x['execucao']['slotNominal'][11:16] for x in ex], ['23:07', '23:22', '23:37', '23:52'])
        self.assertEqual(self.rodar('2026-12-21T00:08:00Z'), ([], []))

    def test_atraso_apos_encerramento_nao_le_a_fonte(self):
        for inicio in ('2026-12-17T00:04:00Z', '2026-12-21T00:04:00Z', '2026-12-21T00:00:00Z'):
            ex, chamadas = self.rodar(inicio, n=1)
            self.assertEqual((ex, chamadas), ([], []), inicio)

    def test_ciclo_que_cruza_t0_mais_72h_nao_mistura_janelas(self):
        ex, chamadas = self.rodar('2026-12-16T23:10:00Z')
        corte = t0 + q.SELECAO
        for x in ex:
            sel = x['execucao']['janela'] == 'selecao'
            for c in x['coletas']:
                self.assertEqual(q.ler(c['minutoConsultado']) < corte, sel)
                self.assertEqual(q.ler(c['coletadoEm']) < corte, sel)
        self.assertEqual(len(chamadas), 8)

    def test_retentativa_nao_ultrapassa_o_encerramento(self):
        for inicio in ('2026-12-16T23:59:30Z', '2026-12-20T23:59:30Z'):
            ex, chamadas = self.rodar(inicio, n=1, falhas=(0,))
            self.assertEqual(len(chamadas), 1, inicio)  # a repetição cairia 30 s depois do fim
            self.assertEqual(q.qualidade_do_slot(ex[0]), 'indisponivel')

    def test_analise_descarta_leitura_fora_da_janela_mesmo_se_gravada(self):
        for slot, ini in ((t0 + q.SELECAO, t0), (t0 + q.TOTAL, t0 + q.SELECAO)):
            raiz = tempfile.mkdtemp()
            self.addCleanup(__import__('shutil').rmtree, raiz)
            artefato(raiz, 'r', slot=slot - timedelta(minutes=8), atraso_s=720, veiculos=FROTA_SEL)
            cob, cols = q.cobertura(q.carregar_execucoes(raiz), t0, ini, slot)
            self.assertEqual((cols, cob['slotsCobertos'], cob['leiturasForaDaJanela']), ([], 0, 1))

    def test_iniciado_pouco_antes_de_t0_espera_o_primeiro_slot(self):
        ex, _ = self.rodar('2026-12-13T23:30:00Z')
        self.assertEqual(ex[0]['execucao']['slotNominal'], '2026-12-14T00:07:00Z')
        self.assertEqual(ex[0]['execucao']['atrasoEstimadoS'], 0)

    def test_queda_e_repetida_uma_vez_e_as_duas_ficam_registradas(self):
        ex, chamadas = self.rodar('2026-12-14T00:08:00Z', falhas=(0,))
        self.assertEqual(len(chamadas), 9)
        self.assertEqual(len(ex[0]['coletas']), 2)
        self.assertEqual(ex[0]['coletas'][0]['falha'], 'indisponivel')
        self.assertEqual(q.qualidade_do_slot(ex[0]), 'utilizavel')
        ex, _ = self.rodar('2026-12-14T00:08:00Z', falhas=(0, 1))
        self.assertEqual(q.qualidade_do_slot(ex[0]), 'indisponivel')

    def test_duplicidade_de_veiculo_e_sem_coordenadas(self):
        ex, _ = self.rodar('2026-12-14T00:08:00Z', n=1)
        c = ex[0]['coletas'][0]
        self.assertEqual((c['registros'], len(c['veiculos'])), (15, 12))
        self.assertNotIn('latitude', json.dumps(ex))

    def test_slots_do_ciclo_contam_na_cobertura(self):
        ex, _ = self.rodar('2026-12-14T00:08:00Z')
        cob, _ = q.cobertura(ex + ex[:1], t0, t0, t0 + q.SELECAO)
        self.assertEqual((cob['slotsComDado'], cob['naoContam']['duplicadas']), (8, 1))


class Projecao(unittest.TestCase):
    def test_primeira_rodada_e_reproduzida(self):
        s = importlib.util.spec_from_file_location('p', os.path.join(AQUI, '..', 'projetar_cobertura.py'))
        p = importlib.util.module_from_spec(s)
        s.loader.exec_module(p)
        c = list(p.cenarios().values())
        self.assertEqual(sum(c[0].values()), 29)  # igual ao observado
        print('\nPROJECAO', p.cenarios())


if __name__ == '__main__':
    unittest.main()
