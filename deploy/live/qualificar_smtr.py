#!/usr/bin/env python3
"""Qualificação da fonte SMTR (GPS de ônibus do Rio) para o Nautam Live — NAUTAM-DT-02/DT-03.

Só lê a API pública da Secretaria Municipal de Transportes (SMTR), sem chave.
Nunca grava coordenadas: elas só servem, em memória, para checar se a posição
está dentro do município. Só a biblioteca padrão do Python.

Protocolo temporal (NAUTAM-DT-03): T0 é uma hora cheia UTC, definida depois da
ativação efetiva do cron. Seleção = [T0, T0+72h); validação = [T0+72h, T0+168h).
Cada execução agendada é atribuída a um slot nominal do cron (minutos 7, 22, 37, 52).
Execuções manuais, novas tentativas e duplicatas no mesmo slot não contam como slots.
O cron do GitHub mostrou-se irregular (29 de 672 coletas em 7 dias); por isso cada
execução coleta vários slots seguidos (evento "ciclo").

Subcomandos:
  janela      --evento E --inicio ISO --t0 ISO|""
      Decide se a execução coleta (só slots agendados em [T0, T0+168h) e
      execuções manuais). Imprime linhas chave=valor para $GITHUB_OUTPUT.
  coletar     --servico 483 --saida DIR [--minutos 1]
      Lê os minutos UTC fechados mais recentes (defasagem de 2 min) e grava um
      resumo agregado e minimizado em DIR/coleta-<minuto>.json.
  ciclo       --saida DIR --t0 ISO|"" [--slots 22]
      Coleta slots consecutivos na mesma execução, esperando o horário de cada um.
      Um slot por pasta. Fora de [T0, T0+168h) não coleta.
  registrar   --saida DIR --evento E --inicio ISO ... (ver --help)
      Grava DIR/execucao.json: slot nominal, início, instantes de coleta e término.
  selecionar  --entrada DIR --t0 ISO --saida selecao.json [--n 12]
      Escolhe a frota só com a JANELA DE SELEÇÃO e congela o resultado em arquivo
      (não sobrescreve). Recusa rodar antes de T0+78h (72h + 6h para os últimos artefatos).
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
FICHA = 'https://www.data.rio/documents/bc16ed45dda5434999ed3e4e9dbee56f'
LICENCA = 'CC BY 4.0'
ATRIBUICAO = 'Secretaria Municipal de Transportes — SMTR, Prefeitura da Cidade do Rio de Janeiro — PCRJ'
BBOX_RIO = (-23.10, -22.73, -43.81, -43.08)  # lat_min, lat_max, lon_min, lon_max (município, com folga de ~1 km)

# Protocolo temporal NAUTAM-DT-03 (cron '7,22,37,52 * * * *').
CRON_PASSO = timedelta(minutes=15)
CRON_DESLOCAMENTO_MIN = 7
SELECAO = timedelta(hours=72)
TOTAL = timedelta(hours=168)
# Uma execução iniciada antes de T0+72h pode entregar seu artefato até 6 h depois (limite do GitHub).
CONGELAR_APOS = SELECAO + timedelta(hours=6)
EVENTOS_DA_AMOSTRA = ('schedule', 'ciclo')
SLOTS_POR_CICLO = 22        # 5h30 por execução; o limite do GitHub é de 6 h
REPETIR_APOS_S = 60         # uma nova leitura no mesmo slot se a primeira não for utilizável
ATRASO_LIMIAR_S = 300       # acima disso o slot conta como coberto, mas atrasado
SEM_DADO_MAXIMO = 0.10      # ausentes + indisponíveis abaixo de 10% dos slots nominais
CANAIS_MINIMOS = 8          # mediana mínima de canais atuais (de 12) no horário de operação
FROTA = 12                  # identidades distintas exigidas para a frota ser homologável
IDADE_P95_MAXIMA_S = IDADE_MAXIMA_S  # provisório: 240 s, o limiar do adaptador (meta preliminar de 120 s revista)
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
        return json.loads(corpo), r.status, time.monotonic() - t0, hashlib.sha256(corpo).hexdigest()


class RespostaInvalida(ValueError):
    """Envelope fora do formato esperado (integridade da resposta)."""


def validar_envelope(d):
    if not isinstance(d, dict) or not isinstance(d.get('data'), list):
        raise RespostaInvalida('envelope sem lista "data"')
    if d.get('next_cursor') is not None and not isinstance(d['next_cursor'], str):
        raise RespostaInvalida('next_cursor inválido')
    return d


def coletar_minuto(servico, minuto):
    registros, paginas, cursor, status, latencias, provedores, hashes = [], 0, None, None, [], {}, []
    while True:
        p = {'sistema': 'sppo', 'servico': servico, 'minuto_utc': iso(minuto), 'limit': 5000}
        if cursor:
            p['cursor'] = cursor
        d, status, dt, sha = pedir(p)
        hashes.append(sha)
        validar_envelope(d)
        paginas += 1
        latencias.append(round(dt, 3))
        registros += d['data']
        provedores = d.get('providers_status') or provedores
        cursor = d.get('next_cursor')
        if not cursor or paginas >= 3:
            break
        time.sleep(0.25)  # bem abaixo de 5 req/s
    return registros, {'paginas': paginas, 'latenciasS': latencias, 'http': status, 'provedores': provedores,
                       'paginacaoIncompleta': bool(cursor), 'respostaSha256': hashes,
                       'fonte': {'url': BASE, 'ficha': FICHA, 'licenca': LICENCA, 'atribuicao': ATRIBUICAO}}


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


def tipo_de_falha(e):
    """Rede, timeout e HTTP de erro = API indisponível; o resto = resposta inválida."""
    return 'indisponivel' if isinstance(e, OSError) else 'resposta_invalida'


def agora_utc():
    return datetime.now(timezone.utc)


def ler_minuto(servico, minuto):
    """Resumo de um minuto. A falha vira evidência; nunca é preenchida com outro valor."""
    try:
        regs, meta = coletar_minuto(servico, minuto)
        return {**resumir(regs, servico, minuto, agora_utc()), **meta}
    except Exception as e:
        return {'minutoConsultado': iso(minuto), 'coletadoEm': iso(agora_utc()), 'servico': servico,
                'erro': f'{type(e).__name__}: {e}'[:300], 'falha': tipo_de_falha(e)}


def gravar_coleta(saida, res):
    with open(os.path.join(saida, f"coleta-{res['minutoConsultado'].replace(':', '')}.json"), 'w') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: res.get(k) for k in ('minutoConsultado', 'registros', 'rejeitados', 'erro')}, ensure_ascii=False))


def minuto_fechado(agora):
    return agora.replace(second=0, microsecond=0) - timedelta(minutes=DEFASAGEM_MIN)


def cmd_coletar(a):
    os.makedirs(a.saida, exist_ok=True)
    base = minuto_fechado(agora_utc())
    for k in range(a.minutos - 1, -1, -1):
        gravar_coleta(a.saida, ler_minuto(a.servico, base - timedelta(minutes=k)))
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


def limites(janela, t0):
    return (t0, t0 + SELECAO) if janela == 'selecao' else (t0 + SELECAO, t0 + TOTAL)


def dentro(janela, t0, *instantes):
    ini, fim = limites(janela, t0)
    return all(ini <= x < fim for x in instantes)


def leitura_autorizada(slot, agora, t0):
    """Slot, horário real e minuto consultado precisam cair na mesma janela.

    Sem isso, uma execução às 12h04 leria um minuto posterior a um encerramento às
    12h00 e o contaria no slot das 11h52.
    """
    janela, _ = janela_de(slot, t0)
    return janela is not None and dentro(janela, t0, slot, agora, minuto_fechado(agora))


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
    if janela and not leitura_autorizada(slot, inicio, t0):
        janela, motivo = None, 'fora_da_janela_do_slot'
    return {**nao, 'coletar': 'true' if janela else 'false', 'janela': janela or '', 'motivo': motivo}


def cmd_janela(a):
    for k, v in decidir(a.evento, ler(a.inicio), a.t0.strip()).items():
        print(f'{k}={v}')


def plano_do_ciclo(agora, t0, n):
    """Slots que esta execução deve coletar.

    T0 é a autorização do fundador: sem ele, antes dele ou depois de T0+168h, a lista é vazia.
    """
    if t0 is None:
        return []
    primeiro = slot_de(agora)
    return [s for s in (primeiro + k * CRON_PASSO for k in range(n)) if t0 <= s < t0 + TOTAL]


def esperar_ate(instante, dormir):
    falta = (instante - agora_utc()).total_seconds()
    if falta > 0:
        dormir(falta)


def coletar_slot(a, slot, t0, dormir):
    """Lê o slot só se o horário real ainda pertence à janela dele. Devolve se houve leitura."""
    inicio = agora_utc()
    if not leitura_autorizada(slot, inicio, t0):
        return False
    pasta = os.path.join(a.saida, iso(slot).replace(':', ''))
    os.makedirs(pasta, exist_ok=True)
    res = ler_minuto(a.servico, minuto_fechado(inicio))
    gravar_coleta(pasta, res)
    if qualidade(res) != 'utilizavel':
        dormir(REPETIR_APOS_S)
        agora = agora_utc()
        if leitura_autorizada(slot, agora, t0):  # a repetição também respeita o encerramento
            gravar_coleta(pasta, ler_minuto(a.servico, minuto_fechado(agora)))
    gravar_execucao(pasta, {
        'evento': 'ciclo', 'cron': '', 'runId': a.run_id, 'tentativa': int(a.tentativa), 't0': iso(t0),
        'janela': janela_de(slot, t0)[0], 'slotNominal': iso(slot), 'slotNominalOrigem': 'grade_de_15_min',
        'inicio': iso(inicio), 'atrasoEstimadoS': round((inicio - slot).total_seconds(), 1)})
    return True


def cmd_ciclo(a, dormir=time.sleep):
    try:
        t0 = ler_t0(a.t0.strip()) if a.t0.strip() else None
    except ValueError:
        t0 = None
    lidos = []
    for s in plano_do_ciclo(agora_utc(), t0, a.slots):
        esperar_ate(s, dormir)
        if coletar_slot(a, s, t0, dormir):
            lidos.append(s)
    print(json.dumps({'t0': a.t0, 'slotsColetados': [iso(s) for s in lidos]}))


def gravar_execucao(pasta, dados):
    coletas = [ler_coleta(c) for c in glob.glob(os.path.join(pasta, 'coleta-*.json'))]
    reg = {'versao': 3, **dados, 'instantesColeta': sorted(c['coletadoEm'] for c in coletas), 'termino': iso(agora_utc())}
    with open(os.path.join(pasta, 'execucao.json'), 'w') as f:
        json.dump(reg, f, ensure_ascii=False, indent=1)
    print(json.dumps(reg, ensure_ascii=False))


def cmd_registrar(a):
    gravar_execucao(a.saida, {
        'evento': a.evento, 'cron': a.cron, 'runId': a.run_id, 'tentativa': int(a.tentativa),
        't0': a.t0 or None, 'janela': a.janela, 'slotNominal': a.slot or None,
        'slotNominalOrigem': 'estimativa_pelo_inicio' if a.slot else None, 'inicio': a.inicio,
        'atrasoEstimadoS': (ler(a.inicio) - ler(a.slot)).total_seconds() if a.slot else None})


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
    if e.get('evento') not in EVENTOS_DA_AMOSTRA or not e.get('slotNominal'):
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


QUALIDADES = ('indisponivel', 'resposta_invalida', 'paginacao_incompleta', 'sem_veiculos', 'sem_telemetria_atual')
ROTULOS = dict(zip(QUALIDADES, ('indisponiveis', 'respostasInvalidas', 'paginacaoIncompleta',
                                'semVeiculos', 'semTelemetriaAtual')))


def qualidade(c):
    """Disponibilidade da API > integridade da resposta > telemetria válida e atual."""
    if 'erro' in c:
        return c.get('falha', 'indisponivel')
    if c.get('paginacaoIncompleta'):
        return 'paginacao_incompleta'
    if not c.get('veiculos'):
        return 'sem_veiculos'
    if not any(atual(c, v) for v in c['veiculos']):
        return 'sem_telemetria_atual'
    return 'utilizavel'


def coletas_utilizaveis(x):
    return [c for c in x['coletas'] if qualidade(c) == 'utilizavel']


def so_da_janela(x, t0, ini):
    """Defesa na análise: descarta leitura cujo minuto ou horário real cai fora da janela do slot."""
    janela = 'selecao' if ini == t0 else 'validacao'
    boas = [c for c in x['coletas'] if dentro(janela, t0, ler(c['minutoConsultado']), ler(c['coletadoEm']))]
    return {**x, 'coletas': boas}, len(x['coletas']) - len(boas)


def qualidade_do_slot(x):
    qs = [qualidade(c) for c in x['coletas']] or ['indisponivel']
    return 'utilizavel' if 'utilizavel' in qs else qs[-1]


def resumo_atrasos(atrasos):
    return {'p50': quantil(atrasos, 0.5), 'p95': quantil(atrasos, 0.95), 'max': max(atrasos, default=None)}


def cobertura(execs, t0, ini, fim):
    """Cobertura efetiva da janela contra os slots nominais (estimados) do cron."""
    nominais = len(slots(ini, fim))
    escolhidas, excluidas = por_slot(execs, t0, ini, fim)
    filtradas = {s: so_da_janela(x, t0, ini) for s, x in escolhidas.items()}
    fora = sum(n for _, n in filtradas.values())
    escolhidas = {s: x for s, (x, _) in filtradas.items() if x['coletas']}
    atrasos = [x['execucao']['atrasoEstimadoS'] for x in escolhidas.values()]
    quals = collections.Counter(qualidade_do_slot(x) for x in escolhidas.values())
    com_dado = quals['utilizavel']
    cob = {'janela': [iso(ini), iso(fim)], 'slotsNominais': nominais, 'slotsCobertos': len(escolhidas),
           'ausentes': nominais - len(escolhidas), **{ROTULOS[q]: quals[q] for q in QUALIDADES},
           'slotsComDado': com_dado, 'coberturaEfetiva': round(com_dado / nominais, 4) if nominais else None,
           'atribuicaoSlot': 'estimada pelo início efetivo; atraso > 15 min não é identificável',
           'atrasadasEstimadas': sum(1 for s in atrasos if s > ATRASO_LIMIAR_S), 'limiarAtrasoS': ATRASO_LIMIAR_S,
           'atrasoEstimadoS': resumo_atrasos(atrasos),
           'naoContam': {k: excluidas.get(k, 0) for k in ('manuais', 'novasTentativas', 'duplicadas', 'outroT0')},
           'leiturasForaDaJanela': fora}
    cols = [c for x in escolhidas.values() for c in coletas_utilizaveis(x)]
    return cob, sorted(cols, key=lambda c: c['minutoConsultado'])


def atual(c, v):
    return v in c['veiculos'] and not c['veiculos'][v]['antigo']


def sha_mapa(mapa):
    return hashlib.sha256(','.join(mapa).encode()).hexdigest()


def agora_de(a):
    return ler(a.agora) if a.agora else datetime.now(timezone.utc)


def cmd_pode_congelar(a):
    """sim entre T0+78h e T0+168h; depois do fim, congelar deixaria de ser anterior ao resultado."""
    try:
        t0 = ler_t0(a.t0.strip())
    except ValueError:
        print('nao')
        return
    print('sim' if t0 + CONGELAR_APOS <= agora_de(a) < t0 + TOTAL else 'nao')


def cmd_selecionar(a):
    t0 = ler_t0(a.t0)
    if agora_de(a) < t0 + CONGELAR_APOS:
        sys.exit(f'seleção ainda não pode ser congelada: aguarde {iso(t0 + CONGELAR_APOS)}')
    cob, cols = cobertura(carregar_execucoes(a.entrada), t0, t0, t0 + SELECAO)
    if not cols:
        sys.exit('nenhuma coleta válida na janela de seleção')
    pres = collections.Counter(v for c in cols for v in c['veiculos'] if atual(c, v))
    # Regra v0: mais minutos com observação atual; empate por id crescente. Canais em ordem de id.
    escolhidos = sorted(sorted(pres, key=lambda v: (-pres[v], v))[:a.n])
    sel = {'protocolo': 'NAUTAM-DT-03', 't0': iso(t0), 'janelaSelecao': [iso(t0), iso(t0 + SELECAO)],
           'congeladaEm': iso(agora_de(a)), 'cobertura': cob, 'coletas': len(cols), 'veiculosVistos': len(pres),
           'regra': 'top-N por minutos com observação atual; empate por id; canais em ordem de id',
           'mapa': escolhidos, 'mapaSha256': sha_mapa(escolhidos), 'presenca': {v: pres[v] for v in escolhidos},
           'frotaHomologavel': frota_ok(escolhidos)}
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


def frota_ok(mapa):
    return len(mapa) == FROTA and len(set(mapa)) == FROTA


def limite(valor, regra, aprovado):
    """Critério obrigatório: métrica ausente nunca é aprovada."""
    if valor is None:
        return {'valor': None, 'regra': regra, 'ok': False, 'motivo': 'metrica_ausente'}
    return {'valor': valor, 'regra': regra, 'ok': bool(aprovado(valor))}


def sem_dado(cob):
    return None if cob.get('coberturaEfetiva') is None else round(1 - cob['coberturaEfetiva'], 4)


def criterios(cob, oper, idade_p95, sel):
    return {
        'frota12Distintos': {'valor': len(set(sel['mapa'])), 'exigido': FROTA, 'ok': frota_ok(sel['mapa'])},
        'semDadoValidacao': limite(sem_dado(cob), '< 0.10', lambda v: v < SEM_DADO_MAXIMO),
        'semDadoSelecao': limite(sem_dado(sel['cobertura']), '< 0.10', lambda v: v < SEM_DADO_MAXIMO),
        'canaisEmOperacao': limite(oper['mediana'], '>= 8', lambda v: v >= CANAIS_MINIMOS),
        'idadeP95S': limite(idade_p95, '<= 240', lambda v: v <= IDADE_P95_MAXIMA_S),
        'somenteLinha483': {'ok': None, 'nota': 'não verificável: a consulta já filtra servico=483'},
    }


def resultado(crit, parcial):
    obrigatorios = [c for c in crit.values() if c['ok'] is not None]
    if parcial:
        return 'PARCIAL'
    if any(c.get('motivo') == 'metrica_ausente' for c in obrigatorios):
        return 'INCONCLUSIVO'
    return 'PASS' if all(c['ok'] for c in obrigatorios) else 'FAIL'


def cmd_validar(a):
    sel, t0 = ler_selecao(a.selecao)
    if a.t0 and ler_t0(a.t0) != t0:
        sys.exit('seleção congelada para outro T0')
    congelada = ler(sel['congeladaEm'])
    if not t0 + CONGELAR_APOS <= congelada < t0 + TOTAL:
        sys.exit('seleção congelada fora do prazo: [T0+78h, T0+168h)')
    mapa = sel['mapa']
    ini, fim = t0 + SELECAO, t0 + TOTAL
    cob, cols = cobertura(carregar_execucoes(a.entrada), t0, ini, fim)
    oper = canais_presentes([c for c in cols if em_operacao(c)], mapa)
    idades, lat = idades_do_mapa(cols, mapa), latencias(cols)
    crit = criterios(cob, oper, quantil(idades, 0.95), sel)
    print(json.dumps({
        'protocolo': 'NAUTAM-DT-03', 't0': iso(t0), 'janelaValidacao': [iso(ini), iso(fim)],
        'mapa': mapa, 'mapaSha256': sel['mapaSha256'], 'frotaCongeladaEm': sel['congeladaEm'], 'cobertura': cob,
        'canaisPresentes': canais_presentes(cols, mapa), 'canaisPresentesEmOperacao': oper,
        'presencaPorVeiculo': {v: sum(1 for c in cols if atual(c, v)) for v in mapa},
        'idadeIngestaoS': {'p50': quantil(idades, 0.5), 'p95': quantil(idades, 0.95)},
        'latenciaFonteS': {'p50': quantil(lat, 0.5), 'p95': quantil(lat, 0.95)},
        'criterios': crit, 'resultado': resultado(crit, agora_de(a) < fim),
    }, ensure_ascii=False, indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    j = sub.add_parser('janela'); j.add_argument('--evento', required=True); j.add_argument('--inicio', required=True); j.add_argument('--t0', default='')
    c = sub.add_parser('coletar'); c.add_argument('--servico', default='483'); c.add_argument('--saida', required=True); c.add_argument('--minutos', type=int, default=1)
    r = sub.add_parser('registrar'); r.add_argument('--saida', required=True); r.add_argument('--evento', required=True); r.add_argument('--inicio', required=True)
    r.add_argument('--cron', default=''); r.add_argument('--run-id', default=''); r.add_argument('--tentativa', default='1')
    r.add_argument('--t0', default=''); r.add_argument('--janela', default=''); r.add_argument('--slot', default='')
    y = sub.add_parser('ciclo'); y.add_argument('--servico', default='483'); y.add_argument('--saida', required=True); y.add_argument('--t0', default='')
    y.add_argument('--slots', type=int, default=SLOTS_POR_CICLO); y.add_argument('--run-id', default=''); y.add_argument('--tentativa', default='1')
    s = sub.add_parser('selecionar'); s.add_argument('--entrada', required=True); s.add_argument('--t0', required=True); s.add_argument('--saida', required=True); s.add_argument('--n', type=int, default=12)
    s.add_argument('--agora', help='só para testes')
    v = sub.add_parser('validar'); v.add_argument('--entrada', required=True); v.add_argument('--selecao', required=True); v.add_argument('--t0', default='')
    k = sub.add_parser('pode-congelar'); k.add_argument('--t0', required=True); k.add_argument('--agora', help='só para testes')
    v.add_argument('--agora', help='só para testes')
    a = ap.parse_args()
    {'janela': cmd_janela, 'coletar': cmd_coletar, 'registrar': cmd_registrar, 'ciclo': cmd_ciclo,
     'pode-congelar': cmd_pode_congelar, 'selecionar': cmd_selecionar, 'validar': cmd_validar}[a.cmd](a)


if __name__ == '__main__':
    main()
