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


def resumir(registros, servico, minuto, coletado_em):
    """Agrega por veículo, sem coordenadas. Mesmas regras do adaptador TypeScript."""
    motivos = collections.Counter()
    melhor = {}
    for r in registros:
        try:
            vid, dt = str(r['id_veiculo']), ler(r['datetime'])
            srv = ler(r['datetime_servidor']) if r.get('datetime_servidor') else None
            lat, lon, vel = float(r['latitude']), float(r['longitude']), r.get('velocidade')
        except (KeyError, TypeError, ValueError):
            motivos['esquema'] += 1
            continue
        if r.get('servico') != servico:
            motivos['outra_linha'] += 1
            continue
        if (srv and dt > srv + timedelta(seconds=FUTURO_TOLERANCIA_S)) or dt > coletado_em + timedelta(seconds=FUTURO_TOLERANCIA_S):
            motivos['futuro'] += 1
            continue
        if not (BBOX_RIO[0] <= lat <= BBOX_RIO[1] and BBOX_RIO[2] <= lon <= BBOX_RIO[3]):
            motivos['fora_do_municipio'] += 1
            continue
        if vel is None or not math.isfinite(float(vel)) or float(vel) < 0:
            motivos['velocidade_invalida'] += 1
            continue
        chave = (dt, str(r.get('fornecedor') or ''))
        atual = melhor.get(vid)
        # Mais recente vence; empate: fornecedor em ordem alfabética.
        if atual is None or dt > atual['dt'] or (dt == atual['dt'] and chave[1] < atual['fornecedor']):
            melhor[vid] = {'dt': dt, 'fornecedor': chave[1], 'srv': srv, 'vel': float(vel)}
    veiculos = {}
    for vid, m in sorted(melhor.items()):
        idade = (coletado_em - m['dt']).total_seconds()
        veiculos[vid] = {
            'latenciaFonteS': None if m['srv'] is None else round((m['srv'] - m['dt']).total_seconds(), 1),
            'idadeIngestaoS': round(idade, 1),
            'antigo': idade > IDADE_MAXIMA_S,
            'fornecedor': m['fornecedor'],
        }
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


def carregar(entrada, inicio, fim):
    ini, fi = ler(inicio), ler(fim)
    out = []
    for raiz, _, arqs in os.walk(entrada):
        for n in arqs:
            if n.startswith('coleta-') and n.endswith('.json'):
                with open(os.path.join(raiz, n)) as f:
                    d = json.load(f)
                if ini <= ler(d['minutoConsultado']) < fi:
                    out.append(d)
    return sorted(out, key=lambda d: d['minutoConsultado'])


def cmd_selecionar(a):
    cols = [c for c in carregar(a.entrada, a.inicio, a.fim) if 'erro' not in c]
    if not cols:
        sys.exit('nenhuma coleta válida na janela de seleção')
    pres = collections.Counter(v for c in cols for v, x in c['veiculos'].items() if not x['antigo'])
    # Regra v0: mais minutos com observação atual; empate por id crescente. Canais em ordem de id.
    escolhidos = sorted(sorted(pres, key=lambda v: (-pres[v], v))[:a.n])
    print(json.dumps({'janelaSelecao': [a.inicio, a.fim], 'coletas': len(cols), 'veiculosVistos': len(pres),
                      'regra': 'top-N por minutos com observação atual; empate por id; canais em ordem de id',
                      'mapa': escolhidos, 'presenca': {v: pres[v] for v in escolhidos}}, ensure_ascii=False, indent=1))


def cmd_validar(a):
    todas = carregar(a.entrada, a.inicio, a.fim)
    cols = [c for c in todas if 'erro' not in c]
    mapa = a.mapa.split(',')
    # Execuções previstas pelo cron nominal versus realizadas, atrasadas e ausentes.
    ini, fi = ler(a.inicio), ler(a.fim)
    previstas = []
    t = ini
    while t < fi:
        previstas.append(t)
        t += timedelta(minutes=a.cron_min)
    realizadas = [ler(c['coletadoEm']) for c in todas]
    atrasos, ausentes = [], 0
    for p in previstas:
        cand = [r for r in realizadas if p <= r < p + timedelta(minutes=a.cron_min)]
        if not cand:
            ausentes += 1
        else:
            atrasos.append((min(cand) - p).total_seconds())
    presentes_por_coleta = [sum(1 for v in mapa if v in c['veiculos'] and not c['veiculos'][v]['antigo']) for c in cols]
    idades = [x['idadeIngestaoS'] for c in cols for v, x in c['veiculos'].items() if v in mapa]
    lat = [x['latenciaFonteS'] for c in cols for x in c['veiculos'].values() if x['latenciaFonteS'] is not None]
    q = lambda xs, p: sorted(xs)[min(len(xs) - 1, int(p * len(xs)))] if xs else None
    print(json.dumps({
        'janelaValidacao': [a.inicio, a.fim], 'mapa': mapa,
        'execucoes': {'previstas': len(previstas), 'realizadas': len(todas), 'comErroDaFonte': len(todas) - len(cols),
                      'ausentes': ausentes, 'atrasoMedianoS': statistics.median(atrasos) if atrasos else None,
                      'atrasoP95S': q(atrasos, 0.95)},
        'canaisPresentes': {'mediana': statistics.median(presentes_por_coleta) if presentes_por_coleta else None,
                            'min': min(presentes_por_coleta, default=None), 'de': len(mapa)},
        'presencaPorVeiculo': {v: sum(1 for c in cols if v in c['veiculos'] and not c['veiculos'][v]['antigo']) for v in mapa},
        'idadeIngestaoS': {'p50': q(idades, 0.5), 'p95': q(idades, 0.95)},
        'latenciaFonteS': {'p50': q(lat, 0.5), 'p95': q(lat, 0.95)},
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
