#!/usr/bin/env python3
"""Captura fixtures reais da API SMTR para os testes do adaptador (NAUTAM-DT-02).

Transformação aplicada (minimização, independente da licença CC BY 4.0):
  - latitude e longitude TRUNCADAS para 3 casas decimais (erro < 0,001°, ~111 m);
  - só os campos lidos pelo adaptador são mantidos (os demais são descartados);
  - nenhum outro valor é alterado.
O script confere, antes de gravar, que a regra do município (BBOX_RIO) classifica
cada registro igual com a coordenada original e com a truncada.

Uso: python3 -I capturar_fixture.py --servico 483 --minutos 3 --saida DIR
"""
import argparse, gzip, json, math, os, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

BASE = 'https://its.mobilidade.rio/v1/geolocalizacao/veiculos'
UA = 'nautam-live/1.0 (Hubstry; fixture de teste)'
BBOX = (-23.10, -22.73, -43.81, -43.08)
CAMPOS = ('id_veiculo', 'fornecedor', 'sistema', 'servico', 'latitude', 'longitude', 'velocidade', 'datetime', 'datetime_servidor')

def trunc3(x):
    return math.trunc(x * 1000) / 1000 if isinstance(x, (int, float)) else x

def dentro(lat, lon):
    return BBOX[0] <= lat <= BBOX[1] and BBOX[2] <= lon <= BBOX[3]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--servico', default='483'); ap.add_argument('--minutos', type=int, default=3); ap.add_argument('--saida', required=True)
    a = ap.parse_args()
    base = datetime.now(timezone.utc).replace(second=0, microsecond=0) - timedelta(minutes=2)
    for k in range(a.minutos - 1, -1, -1):
        m = base - timedelta(minutes=k)
        iso = m.strftime('%Y-%m-%dT%H:%M:%SZ')
        q = urllib.parse.urlencode({'sistema': 'sppo', 'servico': a.servico, 'minuto_utc': iso, 'limit': 5000})
        req = urllib.request.Request(f'{BASE}?{q}', headers={'User-Agent': UA, 'Accept-Encoding': 'gzip'})
        coletado = datetime.now(timezone.utc)
        with urllib.request.urlopen(req, timeout=15) as r:
            corpo = r.read(); corpo = gzip.decompress(corpo) if r.headers.get('Content-Encoding') == 'gzip' else corpo
        d = json.loads(corpo)
        regs, divergentes = [], 0
        for x in d['data']:
            y = {c: x.get(c) for c in CAMPOS}
            y['latitude'], y['longitude'] = trunc3(x['latitude']), trunc3(x['longitude'])
            if isinstance(x['latitude'], (int, float)) and dentro(x['latitude'], x['longitude']) != dentro(y['latitude'], y['longitude']):
                divergentes += 1
            regs.append(y)
        if divergentes:
            raise SystemExit(f'{iso}: truncamento muda a classificação de {divergentes} registros; não gravar')
        saida = {
            '_proveniencia': {
                'natureza': 'observações reais com precisão geográfica reduzida',
                'fonte': BASE, 'consulta': {'sistema': 'sppo', 'servico': a.servico, 'minuto_utc': iso},
                'coletadoEm': coletado.strftime('%Y-%m-%dT%H:%M:%SZ'),
                'licenca': 'CC BY 4.0 — https://creativecommons.org/licenses/by/4.0/',
                'atribuicao': 'Secretaria Municipal de Transportes — SMTR, Prefeitura da Cidade do Rio de Janeiro — PCRJ',
                'ficha': 'https://www.data.rio/documents/bc16ed45dda5434999ed3e4e9dbee56f',
                'transformacao': 'latitude/longitude truncadas para 3 casas decimais; só os campos ' + ', '.join(CAMPOS),
                'verificacao': {'registros': len(regs), 'classificacaoMunicipioAlterada': 0},
            },
            'minuto_utc': d['minuto_utc'], 'next_cursor': d.get('next_cursor'), 'providers_status': d.get('providers_status'),
            'data': regs,
        }
        os.makedirs(a.saida, exist_ok=True)
        nome = os.path.join(a.saida, f"smtr-{a.servico}-{iso.replace(':', '').replace('-', '')}.json")
        with open(nome, 'w') as f:
            json.dump(saida, f, ensure_ascii=False, indent=0)
        print(nome, len(regs))
        time.sleep(0.3)

if __name__ == '__main__':
    main()
