"""Testes offline do protocolo temporal da qualificação SMTR (NAUTAM-DT-03).

Dados sintéticos, só para o CI (sem rede, sem coordenadas).
Rodar: python3 -I -m unittest discover -s deploy/live/testes
"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import timedelta

AQUI = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(AQUI, '..', 'qualificar_smtr.py')
spec = importlib.util.spec_from_file_location('q', SCRIPT)
q = importlib.util.module_from_spec(spec)
spec.loader.exec_module(q)

T0 = '2026-12-14T00:00:00Z'
t0 = q.ler(T0)


PADRAO = {'slot': None, 'evento': 'schedule', 'atraso_s': 120, 'tentativa': 1, 'veiculos': (), 'erro': False, 't0_txt': T0}


def artefato(raiz, nome, **opcoes):
    """Pasta de artefato sintética: execucao.json + uma coleta (sem coordenadas)."""
    o = {**PADRAO, **opcoes}
    slot, atraso_s = o['slot'], o['atraso_s']
    pasta = os.path.join(raiz, nome)
    os.makedirs(pasta)
    inicio = (slot or t0) + timedelta(seconds=atraso_s)
    coleta = {'minutoConsultado': q.iso(inicio - timedelta(minutes=2)), 'coletadoEm': q.iso(inicio), 'servico': '483'}
    if o['erro']:
        coleta['erro'] = 'URLError: fora do ar'
    else:
        coleta['veiculos'] = {v: {'antigo': False, 'idadeIngestaoS': 30.0, 'latenciaFonteS': 5.0, 'fornecedor': 'x'}
                              for v in o['veiculos']}
    with open(os.path.join(pasta, 'coleta-x.json'), 'w') as f:
        json.dump(coleta, f)
    exe = {'versao': 2, 'evento': o['evento'], 'tentativa': o['tentativa'], 't0': o['t0_txt'], 'inicio': q.iso(inicio),
           'slotNominal': q.iso(slot) if slot else None, 'atrasoS': atraso_s if slot else None}
    with open(os.path.join(pasta, 'execucao.json'), 'w') as f:
        json.dump(exe, f)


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
        ultimo = self.d('schedule', '2026-12-21T00:01:00Z')  # slot 23:52 do dia 20, atrasado
        self.assertEqual((ultimo['coletar'], ultimo['janela']), ('true', 'validacao'))

    def test_encerra_sem_coletar_apos_168h(self):
        d = self.d('schedule', '2026-12-21T00:08:00Z')
        self.assertEqual((d['coletar'], d['motivo']), ('false', 'qualificacao_encerrada'))
        self.assertEqual(self.d('schedule', '2027-03-01T12:08:00Z')['coletar'], 'false')

    def test_manual_coleta_fora_da_amostra(self):
        d = self.d('workflow_dispatch', '2027-03-01T12:00:00Z', '')
        self.assertEqual((d['coletar'], d['janela'], d['slot']), ('true', 'manual', ''))


class Protocolo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = os.path.join(self.tmp.name, 'artefatos')
        os.makedirs(self.raiz)
        frota_sel = [f'A{i:02d}' for i in range(12)]
        frota_val = [f'B{i:02d}' for i in range(12)]  # só na validação: não pode mudar a seleção
        for k, s in enumerate(q.slots(t0, t0 + q.TOTAL)):
            if k % 50 == 7:
                continue  # ausente
            sel = s < t0 + q.SELECAO
            artefato(self.raiz, f'r{k}', slot=s, atraso_s=900 - 60 if k % 40 == 0 else 120,
                     veiculos=frota_sel + ([] if sel else frota_val * 3), erro=(k == 300))
        artefato(self.raiz, 'manual', evento='workflow_dispatch', veiculos=['Z99'])
        artefato(self.raiz, 'duplicada', slot=t0 + timedelta(minutes=7), atraso_s=200, veiculos=['Z98'])
        artefato(self.raiz, 'retentativa', slot=t0 + timedelta(minutes=22), tentativa=2, veiculos=['Z97'])
        artefato(self.raiz, 'outro-t0', slot=t0 + timedelta(minutes=37), t0_txt='2026-12-01T00:00:00Z', veiculos=['Z96'])
        self.selecao = os.path.join(self.tmp.name, 'selecao.json')

    def tearDown(self):
        self.tmp.cleanup()

    def rodar(self, *args):
        return subprocess.run([sys.executable, '-I', SCRIPT, *args], capture_output=True, text=True)

    def test_selecao_recusa_janela_incompleta(self):
        r = self.rodar('selecionar', '--entrada', self.raiz, '--t0', T0, '--saida', self.selecao, '--agora', '2026-12-16T23:59:00Z')
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(os.path.exists(self.selecao))

    def test_selecao_congelada_e_validacao(self):
        r = self.rodar('selecionar', '--entrada', self.raiz, '--t0', T0, '--saida', self.selecao, '--agora', '2026-12-17T01:00:00Z')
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
        self.assertEqual(v['cobertura']['indisponiveis'], 1)
        self.assertGreater(v['cobertura']['atrasadas'], 0)
        self.assertEqual(v['canaisPresentesEmOperacao']['mediana'], 12)
        self.assertEqual(v['resultado'], 'PASS')
        parcial = json.loads(self.rodar('validar', '--entrada', self.raiz, '--selecao', self.selecao, '--agora', '2026-12-19T00:00:00Z').stdout)
        self.assertEqual(parcial['resultado'], 'PARCIAL')

    def test_selecao_adulterada_e_recusada(self):
        self.rodar('selecionar', '--entrada', self.raiz, '--t0', T0, '--saida', self.selecao, '--agora', '2026-12-17T01:00:00Z')
        with open(self.selecao) as f:
            sel = json.load(f)
        sel['mapa'][0] = 'B00'
        with open(self.selecao, 'w') as f:
            json.dump(sel, f)
        r = self.rodar('validar', '--entrada', self.raiz, '--selecao', self.selecao)
        self.assertNotEqual(r.returncode, 0)


if __name__ == '__main__':
    unittest.main()
