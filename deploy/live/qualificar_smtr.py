#!/usr/bin/env python3
"""Qualificação da fonte SMTR (GPS de ônibus do Rio) para o Nautam Live — NAUTAM-DT-02/DT-03.

Só lê a API pública da Secretaria Municipal de Transportes (SMTR), sem chave.
Nunca grava coordenadas: elas só servem, em memória, para checar se a posição
está dentro do município. Só a biblioteca padrão do Python.

Protocolo temporal (NAUTAM-DT-03): T0 é uma hora cheia UTC, definida depois da
ativação efetiva do cron. Seleção = [T0, T0+72h); validação = [T0+72h, T0+168h).
Cada execução agendada é atribuída a um slot nominal do cron (minutos 7, 22, 37, 52).
Execuções manuais, novas tentativas e duplicatas no mesmo slot não contam como slots.

Subcomandos:
  janela      --evento E --inicio ISO --t0 ISO|""
      Decide se a execução coleta (só slots agendados em [T0, T0+168h) e
      execuções manuais). Imprime linhas chave=valor para $GITHUB_OUTPUT.
  coletar     --servico 483 --saida DIR [--minutos 1]
      Lê os minutos UTC fechados mais recentes (defasagem de 2 min) e grava um
      resumo agregado e minimizado em DIR/coleta-<minuto>.json.
  registrar   --saida DIR --evento E --inicio ISO ... (ver --help)
      Grava DIR/execucao.json: slot nominal, início, instantes de coleta e término.
  selecionar  --entrada DIR --t0 ISO --saida selecao.json [--n 12]
      Escolhe a frota só com a JANELA DE SELEÇÃO e congela o resultado em arquivo
      (não sobrescreve). Recusa rodar antes de T0+72h.
  validar     --entrada DIR --selecao selecao.json
      Mede, só na JANELA DE VALIDAÇÃO, cobertura, presença e idade da frota
      congelada, e aplica os critérios de aceite. Não altera a seleção.
"""
import argparse
import collections
import glob
import gzip
import hashlib
import json
import math
import os
import statistics
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

BASE = 'https://its.mobilidade.rio/v1/geolocalizacao/veiculos'
UA = 'nautam-live/1.0 (Hubstry; qualificacao de fonte)'
TIMEOUT_S = 15
DEFASAGEM_MIN = 2          # minuto consultado = minuto UTC atual - 2 (SLA da fonte: até 60 s)
IDADE_MAXIMA_S = 240       # mesma regra do adaptador (server/src/live/config.ts)
FUTURO_TOLERANCIA_S = 10
BBOX_RIO = (-23.10, -22.73, -43.81, -43.08)  # lat_min, lat_max, lon_min, lon_max (município, com folga de ~1 km)

# Protocolo temporal NAUTAM-DT-03 (cron '7,22,37,52 * * * *').
CRON_PASSO = timedelta(minutes=15)
CRON_DESLOCAMENTO_MIN = 7
SELECAO = timedelta(hours=72)
TOTAL = timedelta(hours=168)
ATRASO_LIMIAR_S = 300       # acima disso o slot conta como coberto, mas atrasado
SEM_DADO_MAXIMO = 0.10      # ausentes + indisponíveis abaixo de 10% dos slots nominais
CANAIS_MINIMOS = 8          # mediana mínima de canais atuais (de 12) no horário de operação
BRT = timezone(timedelta(hours=-3))  # Brasília, sem horário de verão desde 2019
OPERACAO_BRT = (6, 22)      # das 6h às 22h, horário de Brasília


def iso(d):
    return d.strftime('%Y-%m-%dT%H:%M:%SZ')


def ler(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00'))


def pedir(params):
    url = BASE + '?' + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Encoding': 'gzip', 'Accept': 'application/json'})
    t0 = time.monotonic()
    with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
        corpo = r.read()
        if r.headers.get('Content-Encoding') == 'gzip':
            corpo = gzip.decompress(corpo)
        return json.loads(corpo), r.status, time.monotonic() - t0


def coletar_minuto(servico, minuto):
    registros, paginas, cursor, status, latencias, provedores = [], 0, None, None, [], {}
    while True:
        p = {'sistema': 'sppo', 'servico': servico, 'minuto_utc': iso(minuto), 'limit': 5000}
        if cursor:
            p['cursor'] = cursor
        d, status, dt = pedir(p)
        paginas += 1
        latencias.append(round(dt, 3))
        registros += d.get('data') or []
        provedores = d.get('providers_status') or provedores
        cursor = d.get('next_cursor')
        if not cursor or paginas >= 3:
            break
        time.sleep(0.25)  # bem abaixo de 5 req/s
    return registros, {'paginas': paginas, 'latenciasS': latencias, 'http': status, 'provedores': provedores}


def interpretar(r):
    """Campos tipados do registro, ou None se o esquema não bate."""
    try:
        return {'vid': str(r['id_veiculo']), 'dt': ler(r['datetime']),
                'srv': ler(r['datetime_servidor']) if r.get('datetime_servidor') else None,
                'lat': float(r['latitude']), 'lon': float(r['longitude']), 'vel': r.get('velocidade'),
                'servico': r.get('servico'), 'fornecedor': str(r.get('fornecedor') or '')}
    except (KeyError, TypeError, ValueError):
        return None


def futuro(x, coletado_em):
    tol = timedelta(seconds=FUTURO_TOLERANCIA_S)
    return (x['srv'] is not None and x['dt'] > x['srv'] + tol) or x['dt'] > coletado_em + tol


def fora_do_municipio(x):
    return not (BBOX_RIO[0] <= x['lat'] <= BBOX_RIO[1] and BBOX_RIO[2] <= x['lon'] <= BBOX_RIO[3])


def velocidade_invalida(x):
    return x['vel'] is None or not math.isfinite(float(x['vel'])) or float(x['vel']) < 0


def checar(r, servico, coletado_em):
    """Devolve (motivo, None) se o registro é rejeitado, ou (None, leitura). Mesma ordem do adaptador TypeScript."""
    x = interpretar(r)
    if x is None:
        return 'esquema', None
    regras = (
        ('outra_linha', lambda: x['servico'] != servico),
        ('futuro', lambda: futuro(x, coletado_em)),
        ('fora_do_municipio', lambda: fora_do_municipio(x)),
        ('velocidade_invalida', lambda: velocidade_invalida(x)),
    )
    motivo = next((m for m, falhou in regras if falhou()), None)
    return (motivo, None) if motivo else (None, x)


def chave_desempate(x):
    """Mesma ordem do adaptador: fornecedor, menor velocidade, datetime_servidor mais antigo (nulo por último)."""
    srv = x['srv'].timestamp() if x['srv'] is not None else math.inf
    return (x['fornecedor'], float(x['vel']), srv)


def preferivel(nova, atual):
    """Mais recente vence; no mesmo instante, a menor chave de desempate."""
    if atual is None or nova['dt'] > atual['dt']:
        return True
    return nova['dt'] == atual['dt'] and chave_desempate(nova) < chave_desempate(atual)


def resumo_veiculo(m, coletado_em):
    idade = (coletado_em - m['dt']).total_seconds()
    latencia = None if m['srv'] is None else round((m['srv'] - m['dt']).total_seconds(), 1)
    return {'latenciaFonteS': latencia, 'idadeIngestaoS': round(idade, 1), 'antigo': idade > IDADE_MAXIMA_S, 'fornecedor': m['fornecedor']}


def resumir(registros, servico, minuto, coletado_em):
    """Agrega por veículo, sem coordenadas."""
    motivos = collections.Counter()
    melhor = {}
    for r in registros:
        motivo, leitura = checar(r, servico, coletado_em)
        if motivo:
            motivos[motivo] += 1
        elif preferivel(leitura, melhor.get(leitura['vid'])):
            melhor[leitura['vid']] = leitura
    veiculos = {vid: resumo_veiculo(m, coletado_em) for vid, m in sorted(melhor.items())}
    return {'minutoConsultado': iso(minuto), 'coletadoEm': iso(coletado_em), 'servico': servico,
            'registros': len(registros), 'rejeitados': dict(motivos), 'veiculos': veiculos}


def cmd_coletar(a):
    os.makedirs(a.saida, exist_ok=True)
    agora = datetime.now(timezone.utc).replace(microsecond=0)
    base = agora.replace(second=0) - timedelta(minutes=DEFASAGEM_MIN)
    for k in range(a.minutos - 1, -1, -1):
        minuto = base - timedelta(minutes=k)
        try:
            regs, meta = coletar_minuto(a.servico, minuto)
            res = resumir(regs, a.servico, minuto, datetime.now(timezone.utc))
            res.update(meta)
        except Exception as e:  # registra a falha como evidência; não aborta as outras
            res = {'minutoConsultado': iso(minuto), 'coletadoEm': iso(datetime.now(timezone.utc)), 'servico': a.servico,
                   'erro': f'{type(e).__name__}: {e}'[:300]}
        with open(os.path.join(a.saida, f"coleta-{iso(minuto).replace(':', '')}.json"), 'w') as f:
            json.dump(res, f, ensure_ascii=False, indent=1)
        print(json.dumps({k: res.get(k) for k in ('minutoConsultado', 'registros', 'rejeitados', 'erro')}, ensure_ascii=False))
        time.sleep(0.25)


def slot_de(t):
    """Slot nominal do cron mais recente que não é posterior a t."""
    b = t.replace(second=0, microsecond=0)
    return b - timedelta(minutes=(b.minute - CRON_DESLOCAMENTO_MIN) % 15)


def slots(ini, fim):
    """Slots nominais em [ini, fim)."""
    s = slot_de(ini)
    if s < ini:
        s += CRON_PASSO
    out = []
    while s < fim:
        out.append(s)
        s += CRON_PASSO
    return out


def ler_t0(txt):
    t = ler(txt)
    if t.utcoffset() != timedelta(0) or t.minute or t.second or t.microsecond:
        raise ValueError('T0 deve ser hora cheia UTC, ex.: 2026-12-14T00:00:00Z')
    return t


def janela_de(slot, t0):
    if slot < t0:
        return None, 'antes_de_t0'
    if slot >= t0 + TOTAL:
        return None, 'qualificacao_encerrada'
    return ('selecao' if slot < t0 + SELECAO else 'validacao'), 'slot_agendado'


def decidir(evento, inicio, t0_txt):
    """Só execuções agendadas dentro de [T0, T0+168h) entram na amostra; manuais coletam fora dela."""
    if evento != 'schedule':
        return {'coletar': 'true', 'janela': 'manual', 'slot': '', 't0': t0_txt, 'motivo': 'manual_fora_da_amostra'}
    slot = slot_de(inicio)
    nao = {'coletar': 'false', 'janela': '', 'slot': iso(slot), 't0': t0_txt}
    if not t0_txt:
        return {**nao, 'motivo': 't0_nao_definido'}
    try:
        t0 = ler_t0(t0_txt)
    except ValueError:
        return {**nao, 'motivo': 't0_invalido'}
    janela, motivo = janela_de(slot, t0)
    return {**nao, 'coletar': 'true' if janela else 'false', 'janela': janela or '', 'motivo': motivo}


def cmd_janela(a):
    for k, v in decidir(a.evento, ler(a.inicio), a.t0.strip()).items():
        print(f'{k}={v}')


def cmd_registrar(a):
    coletas = [ler_coleta(c) for c in glob.glob(os.path.join(a.saida, 'coleta-*.json'))]
    inicio = ler(a.inicio)
    reg = {'versao': 2, 'evento': a.evento, 'cron': a.cron, 'runId': a.run_id, 'tentativa': int(a.tentativa),
           't0': a.t0 or None, 'janela': a.janela, 'slotNominal': a.slot or None, 'inicio': a.inicio,
           'instantesColeta': sorted(c['coletadoEm'] for c in coletas),
           'termino': iso(datetime.now(timezone.utc)),
           'atrasoS': (inicio - ler(a.slot)).total_seconds() if a.slot else None}
    with open(os.path.join(a.saida, 'execucao.json'), 'w') as f:
        json.dump(reg, f, ensure_ascii=False, indent=1)
    print(json.dumps(reg, ensure_ascii=False))


def ler_coleta(caminho):
    with open(caminho) as f:
        return json.load(f)


def carregar_execucoes(entrada):
    """Uma entrada por artefato: execucao.json e as coletas da mesma pasta."""
    out = []
    for c in sorted(glob.glob(os.path.join(entrada, '**', 'execucao.json'), recursive=True)):
        pasta = os.path.dirname(c)
        out.append({'execucao': ler_coleta(c),
                    'coletas': [ler_coleta(x) for x in sorted(glob.glob(os.path.join(pasta, 'coleta-*.json')))]})
    return out


def quantil(xs, p):
    return sorted(xs)[min(len(xs) - 1, int(p * len(xs)))] if xs else None


def motivo_exclusao(e, t0):
    """Por que uma execução não conta como slot agendado (None se conta)."""
    if e.get('evento') != 'schedule' or not e.get('slotNominal'):
        return 'manuais'
    if e.get('t0') != iso(t0):
        return 'outroT0'
    if int(e.get('tentativa') or 1) > 1:
        return 'novasTentativas'
    return None


def por_slot(execs, t0, ini, fim):
    """Primeira execução válida por slot nominal em [ini, fim) e contagem das excluídas."""
    excluidas = collections.Counter()
    escolhidas = {}
    for x in sorted(execs, key=lambda x: x['execucao'].get('inicio', '')):
        e = x['execucao']
        motivo = motivo_exclusao(e, t0)
        if motivo == 'manuais':
            if ini <= ler(e['inicio']) < fim:
                excluidas[motivo] += 1
            continue
        if not ini <= ler(e['slotNominal']) < fim:
            continue
        if motivo:
            excluidas[motivo] += 1
        elif e['slotNominal'] in escolhidas:
            excluidas['duplicadas'] += 1
        else:
            escolhidas[e['slotNominal']] = x
    return escolhidas, excluidas


def coletas_validas(x):
    return [c for c in x['coletas'] if 'erro' not in c]


def cobertura(execs, t0, ini, fim):
    """Cobertura efetiva da janela contra os slots nominais do cron."""
    nominais = len(slots(ini, fim))
    escolhidas, excluidas = por_slot(execs, t0, ini, fim)
    atrasos = [x['execucao']['atrasoS'] for x in escolhidas.values()]
    indisponiveis = sum(1 for x in escolhidas.values() if not coletas_validas(x))
    sem_dado = nominais - len(escolhidas) + indisponiveis
    cob = {'janela': [iso(ini), iso(fim)], 'slotsNominais': nominais, 'slotsCobertos': len(escolhidas),
           'ausentes': nominais - len(escolhidas), 'indisponiveis': indisponiveis,
           'slotsComDado': nominais - sem_dado, 'coberturaEfetiva': round((nominais - sem_dado) / nominais, 4) if nominais else None,
           'atrasadas': sum(1 for s in atrasos if s > ATRASO_LIMIAR_S), 'limiarAtrasoS': ATRASO_LIMIAR_S,
           'atrasoS': {'p50': quantil(atrasos, 0.5), 'p95': quantil(atrasos, 0.95), 'max': max(atrasos, default=None)},
           'naoContam': {k: excluidas.get(k, 0) for k in ('manuais', 'novasTentativas', 'duplicadas', 'outroT0')}}
    cols = [c for x in escolhidas.values() for c in coletas_validas(x)]
    return cob, sorted(cols, key=lambda c: c['minutoConsultado'])


def atual(c, v):
    return v in c['veiculos'] and not c['veiculos'][v]['antigo']


def sha_mapa(mapa):
    return hashlib.sha256(','.join(mapa).encode()).hexdigest()


def agora_de(a):
    return ler(a.agora) if a.agora else datetime.now(timezone.utc)


def cmd_selecionar(a):
    t0 = ler_t0(a.t0)
    if agora_de(a) < t0 + SELECAO:
        sys.exit(f'janela de seleção incompleta: aguarde {iso(t0 + SELECAO)}')
    cob, cols = cobertura(carregar_execucoes(a.entrada), t0, t0, t0 + SELECAO)
    if not cols:
        sys.exit('nenhuma coleta válida na janela de seleção')
    pres = collections.Counter(v for c in cols for v in c['veiculos'] if atual(c, v))
    # Regra v0: mais minutos com observação atual; empate por id crescente. Canais em ordem de id.
    escolhidos = sorted(sorted(pres, key=lambda v: (-pres[v], v))[:a.n])
    sel = {'protocolo': 'NAUTAM-DT-03', 't0': iso(t0), 'janelaSelecao': [iso(t0), iso(t0 + SELECAO)],
           'congeladaEm': iso(agora_de(a)), 'cobertura': cob, 'coletas': len(cols), 'veiculosVistos': len(pres),
           'regra': 'top-N por minutos com observação atual; empate por id; canais em ordem de id',
           'mapa': escolhidos, 'mapaSha256': sha_mapa(escolhidos), 'presenca': {v: pres[v] for v in escolhidos}}
    with open(a.saida, 'x') as f:  # 'x': a seleção congelada nunca é sobrescrita
        json.dump(sel, f, ensure_ascii=False, indent=1)
    print(json.dumps(sel, ensure_ascii=False, indent=1))


def idades_do_mapa(cols, mapa):
    return [x['idadeIngestaoS'] for c in cols for v, x in c['veiculos'].items() if v in mapa]


def latencias(cols):
    return [x['latenciaFonteS'] for c in cols for x in c['veiculos'].values() if x['latenciaFonteS'] is not None]


def em_operacao(c):
    h = ler(c['minutoConsultado']).astimezone(BRT).hour
    return OPERACAO_BRT[0] <= h < OPERACAO_BRT[1]


def canais_presentes(cols, mapa):
    presentes = [sum(1 for v in mapa if atual(c, v)) for c in cols]
    return {'mediana': statistics.median(presentes) if presentes else None, 'min': min(presentes, default=None),
            'coletas': len(presentes), 'de': len(mapa)}


def ler_selecao(caminho):
    sel = ler_coleta(caminho)
    if sel.get('mapaSha256') != sha_mapa(sel['mapa']):
        sys.exit('seleção corrompida: mapaSha256 não confere com o mapa')
    t0 = ler_t0(sel['t0'])
    if sel.get('janelaSelecao') != [iso(t0), iso(t0 + SELECAO)]:
        sys.exit('seleção fora do protocolo: janela diferente de [T0, T0+72h)')
    return sel, t0


def criterios(cob, oper, sel):
    sem_dado = 1 - (cob['coberturaEfetiva'] or 0)
    sem_dado_sel = 1 - (sel['cobertura']['coberturaEfetiva'] or 0)
    return {
        'coberturaValidacao': {'semDado': round(sem_dado, 4), 'maximo': SEM_DADO_MAXIMO, 'ok': sem_dado < SEM_DADO_MAXIMO},
        'coberturaSelecao': {'semDado': round(sem_dado_sel, 4), 'maximo': SEM_DADO_MAXIMO, 'ok': sem_dado_sel < SEM_DADO_MAXIMO},
        'canaisEmOperacao': {'mediana': oper['mediana'], 'minimo': CANAIS_MINIMOS,
                             'ok': oper['mediana'] is not None and oper['mediana'] >= CANAIS_MINIMOS},
        'somenteLinha483': {'ok': None, 'nota': 'não verificável: a consulta já filtra servico=483'},
    }


def cmd_validar(a):
    sel, t0 = ler_selecao(a.selecao)
    mapa = sel['mapa']
    ini, fim = t0 + SELECAO, t0 + TOTAL
    cob, cols = cobertura(carregar_execucoes(a.entrada), t0, ini, fim)
    oper = canais_presentes([c for c in cols if em_operacao(c)], mapa)
    crit = criterios(cob, oper, sel)
    parcial = agora_de(a) < fim
    ok = all(c['ok'] for c in crit.values() if c['ok'] is not None)
    idades, lat = idades_do_mapa(cols, mapa), latencias(cols)
    print(json.dumps({
        'protocolo': 'NAUTAM-DT-03', 't0': iso(t0), 'janelaValidacao': [iso(ini), iso(fim)],
        'mapa': mapa, 'mapaSha256': sel['mapaSha256'], 'cobertura': cob,
        'canaisPresentes': canais_presentes(cols, mapa), 'canaisPresentesEmOperacao': oper,
        'presencaPorVeiculo': {v: sum(1 for c in cols if atual(c, v)) for v in mapa},
        'idadeIngestaoS': {'p50': quantil(idades, 0.5), 'p95': quantil(idades, 0.95)},
        'latenciaFonteS': {'p50': quantil(lat, 0.5), 'p95': quantil(lat, 0.95)},
        'criterios': crit, 'resultado': 'PARCIAL' if parcial else ('PASS' if ok else 'FAIL'),
    }, ensure_ascii=False, indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    j = sub.add_parser('janela'); j.add_argument('--evento', required=True); j.add_argument('--inicio', required=True); j.add_argument('--t0', default='')
    c = sub.add_parser('coletar'); c.add_argument('--servico', default='483'); c.add_argument('--saida', required=True); c.add_argument('--minutos', type=int, default=1)
    r = sub.add_parser('registrar'); r.add_argument('--saida', required=True); r.add_argument('--evento', required=True); r.add_argument('--inicio', required=True)
    r.add_argument('--cron', default=''); r.add_argument('--run-id', default=''); r.add_argument('--tentativa', default='1')
    r.add_argument('--t0', default=''); r.add_argument('--janela', default=''); r.add_argument('--slot', default='')
    s = sub.add_parser('selecionar'); s.add_argument('--entrada', required=True); s.add_argument('--t0', required=True); s.add_argument('--saida', required=True); s.add_argument('--n', type=int, default=12)
    s.add_argument('--agora', help='só para testes')
    v = sub.add_parser('validar'); v.add_argument('--entrada', required=True); v.add_argument('--selecao', required=True)
    v.add_argument('--agora', help='só para testes')
    a = ap.parse_args()
    {'janela': cmd_janela, 'coletar': cmd_coletar, 'registrar': cmd_registrar,
     'selecionar': cmd_selecionar, 'validar': cmd_validar}[a.cmd](a)


if __name__ == '__main__':
    main()
