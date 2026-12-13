#!/usr/bin/env python3
"""Qualificação da fonte SMTR (GPS de ônibus do Rio) para o Nautam Live — NAUTAM-DT-02.

Só lê a API pública da Secretaria Municipal de Transportes (SMTR), sem chave.
Nunca grava coordenadas: elas só servem, em memória, para checar se a posição
está dentro do município. Só a biblioteca padrão do Python.

Subcomandos:
  coletar     --servico 483 --saida DIR [--minutos 1]
      Lê os minutos UTC fechados mais recentes (defasagem de 2 min) e grava um
      resumo agregado e minimizado em DIR/coleta-<minuto>.json.
  selecionar  --entrada DIR --inicio ISO --fim ISO [--n 12]
      Escolhe a frota do mapa de canais só com coletas da JANELA DE SELEÇÃO.
  validar     --entrada DIR --inicio ISO --fim ISO --mapa id1,id2,... [--cron-min 15]
      Mede, numa JANELA INDEPENDENTE, a presença e a estabilidade da frota
      escolhida e as execuções previstas, realizadas, atrasadas e ausentes.
"""
import argparse
import collections
import glob
import gzip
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


def ler_coleta(caminho):
    with open(caminho) as f:
        return json.load(f)


def carregar(entrada, inicio, fim):
    """Coletas da janela [inicio, fim), em qualquer subpasta (um artefato por execução)."""
    ini, fi = ler(inicio), ler(fim)
    caminhos = glob.glob(os.path.join(entrada, '**', 'coleta-*.json'), recursive=True)
    coletas = [ler_coleta(c) for c in caminhos]
    return sorted((d for d in coletas if ini <= ler(d['minutoConsultado']) < fi), key=lambda d: d['minutoConsultado'])


def cmd_selecionar(a):
    cols = [c for c in carregar(a.entrada, a.inicio, a.fim) if 'erro' not in c]
    if not cols:
        sys.exit('nenhuma coleta válida na janela de seleção')
    pres = collections.Counter(v for c in cols for v in c['veiculos'] if atual(c, v))
    # Regra v0: mais minutos com observação atual; empate por id crescente. Canais em ordem de id.
    escolhidos = sorted(sorted(pres, key=lambda v: (-pres[v], v))[:a.n])
    print(json.dumps({'janelaSelecao': [a.inicio, a.fim], 'coletas': len(cols), 'veiculosVistos': len(pres),
                      'regra': 'top-N por minutos com observação atual; empate por id; canais em ordem de id',
                      'mapa': escolhidos, 'presenca': {v: pres[v] for v in escolhidos}}, ensure_ascii=False, indent=1))


def quantil(xs, p):
    return sorted(xs)[min(len(xs) - 1, int(p * len(xs)))] if xs else None


def execucoes(todas, inicio, fim, cron_min):
    """Execuções previstas pelo cron nominal contra realizadas, atrasadas e ausentes."""
    passo = timedelta(minutes=cron_min)
    previstas, t = [], ler(inicio)
    while t < ler(fim):
        previstas.append(t)
        t += passo
    realizadas = [ler(c['coletadoEm']) for c in todas]
    atrasos, ausentes = [], 0
    for p in previstas:
        cand = [r for r in realizadas if p <= r < p + passo]
        if cand:
            atrasos.append((min(cand) - p).total_seconds())
        else:
            ausentes += 1
    return {'previstas': len(previstas), 'realizadas': len(todas), 'comErroDaFonte': sum(1 for c in todas if 'erro' in c),
            'ausentes': ausentes, 'atrasoMedianoS': statistics.median(atrasos) if atrasos else None, 'atrasoP95S': quantil(atrasos, 0.95)}


def atual(c, v):
    return v in c['veiculos'] and not c['veiculos'][v]['antigo']


def idades_do_mapa(cols, mapa):
    return [x['idadeIngestaoS'] for c in cols for v, x in c['veiculos'].items() if v in mapa]


def latencias(cols):
    return [x['latenciaFonteS'] for c in cols for x in c['veiculos'].values() if x['latenciaFonteS'] is not None]


def canais_presentes(cols, mapa):
    presentes = [sum(1 for v in mapa if atual(c, v)) for c in cols]
    return {'mediana': statistics.median(presentes) if presentes else None, 'min': min(presentes, default=None), 'de': len(mapa)}


def cmd_validar(a):
    todas = carregar(a.entrada, a.inicio, a.fim)
    cols = [c for c in todas if 'erro' not in c]
    mapa = a.mapa.split(',')
    idades, lat = idades_do_mapa(cols, mapa), latencias(cols)
    print(json.dumps({
        'janelaValidacao': [a.inicio, a.fim], 'mapa': mapa,
        'execucoes': execucoes(todas, a.inicio, a.fim, a.cron_min),
        'canaisPresentes': canais_presentes(cols, mapa),
        'presencaPorVeiculo': {v: sum(1 for c in cols if atual(c, v)) for v in mapa},
        'idadeIngestaoS': {'p50': quantil(idades, 0.5), 'p95': quantil(idades, 0.95)},
        'latenciaFonteS': {'p50': quantil(lat, 0.5), 'p95': quantil(lat, 0.95)},
    }, ensure_ascii=False, indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    c = sub.add_parser('coletar'); c.add_argument('--servico', default='483'); c.add_argument('--saida', required=True); c.add_argument('--minutos', type=int, default=1)
    s = sub.add_parser('selecionar'); s.add_argument('--entrada', required=True); s.add_argument('--inicio', required=True); s.add_argument('--fim', required=True); s.add_argument('--n', type=int, default=12)
    v = sub.add_parser('validar'); v.add_argument('--entrada', required=True); v.add_argument('--inicio', required=True); v.add_argument('--fim', required=True); v.add_argument('--mapa', required=True); v.add_argument('--cron-min', type=int, default=15)
    a = ap.parse_args()
    {'coletar': cmd_coletar, 'selecionar': cmd_selecionar, 'validar': cmd_validar}[a.cmd](a)


if __name__ == '__main__':
    main()
