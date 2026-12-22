#!/usr/bin/env python3
"""Projeta a cobertura da qualificação SMTR a partir dos horários reais em que o GitHub iniciou execuções.

Não é medição nem promessa: supõe que o agendador repita o comportamento da primeira
rodada e que toda leitura dê certo. Só biblioteca padrão, sem rede.

Uso: python3 -I deploy/live/projetar_cobertura.py
"""
import importlib.util
import json
import os
from datetime import timedelta

AQUI = os.path.dirname(os.path.abspath(__file__))
DADOS = os.path.join(AQUI, 'evidencias', 'partidas-github-2026-12.json')
spec = importlib.util.spec_from_file_location('q', os.path.join(AQUI, 'qualificar_smtr.py'))
q = importlib.util.module_from_spec(spec)
spec.loader.exec_module(q)


def execucoes(partidas, slots_por_execucao):
    """Fila do GitHub: uma execução por vez; de várias em espera, só a última fica."""
    livre, espera, eventos = None, None, sorted(partidas)
    while eventos or espera:
        inicio = max(espera, livre) if espera else eventos.pop(0)
        espera = None
        livre = inicio + timedelta(minutes=1)
        if slots_por_execucao > 1:
            livre = q.slot_de(inicio) + (slots_por_execucao - 1) * q.CRON_PASSO + timedelta(minutes=1)
        while eventos and eventos[0] < livre:
            espera = eventos.pop(0)
        yield inicio


def slots_lidos(inicio, t0, n):
    for s in q.plano_do_ciclo(inicio, t0, n):
        if q.leitura_autorizada(s, max(s, inicio), t0):
            yield s


def cobertura(partidas, t0, n):
    lidos = {s for i in execucoes(partidas, n) for s in slots_lidos(i, t0, n)}
    corte = t0 + q.SELECAO
    selecao = sum(1 for s in lidos if s < corte)
    return {'selecao': selecao, 'validacao': len(lidos) - selecao}


def cenarios():
    with open(DADOS, encoding='utf-8') as f:
        d = json.load(f)
    t0, reais = q.ler_t0(d['t0']), [q.ler(p) for p in d['partidas']]
    n = q.SLOTS_POR_CICLO
    # Partidas manuais às 9h, 15h e 22h de Brasília (12h, 18h e 1h UTC), só na seleção.
    manuais = [t0 + timedelta(days=dia, hours=h, minutes=8) for dia in range(3) for h in (0, 6, 13)]
    return {'antes: 1 slot por execução': cobertura(reais, t0, 1),
            f'{n} slots por execução': cobertura(reais, t0, n),
            f'{n} slots + 9 partidas manuais': cobertura(reais + manuais, t0, n)}


if __name__ == '__main__':
    print('Projeção com partidas reais do GitHub (15 a 22/12/2026). Mínimo exigido: mais de 90% em cada janela.')
    for nome, c in cenarios().items():
        print(f"{nome}: seleção {c['selecao']}/288 ({c['selecao'] / 2.88:.1f}%), validação {c['validacao']}/384 ({c['validacao'] / 3.84:.1f}%)")
