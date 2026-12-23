#!/usr/bin/env python3
"""Compara a API do Nautam em execução na AWS e no Google Cloud.

Três alvos: aws (produção, só GET público, sem chave), gcp (Cloud Run) e ref (a mesma
imagem executada no runner). As rotas com chave são comparadas entre gcp e ref, porque
testá-las na AWS exigiria criar uma chave no banco de produção.
Só usa a biblioteca padrão. Sai com código 1 se o contrato divergir.
"""
import argparse
import http.client
import json
import os
import ssl
import statistics
import time
from urllib.parse import urlsplit

VOLATEIS = {"timestamp", "uptime", "geradoEm", "lastSeen", "createdAt", "updatedAt", "id"}


class Alvo:
    def __init__(self, nome, url, token=None):
        u = urlsplit(url)
        if not u.hostname:
            raise SystemExit(f"URL inválida para {nome}")
        self.nome, self.host, self.porta, self.tls, self.token = nome, u.hostname, u.port, u.scheme == "https", token
        self.con = None

    def pedir(self, metodo, rota, corpo=None, chave=None):
        """Devolve (status, corpo em bytes, ms). Status 0 quando a conexão falha."""
        cab = {"accept": "*/*"}
        if self.token:
            cab["X-Serverless-Authorization"] = f"Bearer {self.token}"
        if chave:
            cab["x-api-key"] = chave
        dados = None
        if corpo is not None:
            dados = json.dumps(corpo).encode()
            cab["content-type"] = "application/json"
        inicio = time.perf_counter()
        try:
            if self.con is None:
                self.con = (http.client.HTTPSConnection(self.host, self.porta, timeout=30, context=ssl.create_default_context())
                            if self.tls else http.client.HTTPConnection(self.host, self.porta, timeout=30))
            self.con.request(metodo, rota, body=dados, headers=cab)
            r = self.con.getresponse()
            conteudo = r.read()
            return r.status, conteudo, (time.perf_counter() - inicio) * 1000
        except (OSError, http.client.HTTPException):
            if self.con:
                self.con.close()
            self.con = None
            return 0, b"", (time.perf_counter() - inicio) * 1000


def normalizar(v):
    if isinstance(v, dict):
        return {k: normalizar(x) for k, x in sorted(v.items()) if k not in VOLATEIS}
    if isinstance(v, list):
        return [normalizar(x) for x in v]
    return float(f"{v:.9g}") if isinstance(v, float) else v


def resposta(alvo, metodo, rota, corpo=None, chave=None):
    st, b, _ = alvo.pedir(metodo, rota, corpo, chave)
    try:
        return st, normalizar(json.loads(b))
    except ValueError:
        return st, b.decode("utf-8", "replace")


PUBLICAS = [
    ("Saúde com banco", "GET", "/api/health", 200),
    ("Contrato OpenAPI completo", "GET", "/docs/json", 200),
    ("Painel (HTML)", "GET", "/live", 200),
    ("Painel (JavaScript)", "GET", "/live/app.js", 200),
    ("Rota protegida sem chave", "GET", "/api/harmonic/hn", 401),
    ("Rota inexistente", "GET", "/api/nao-existe", 404),
]
AUTENTICADAS = [
    ("Conjunto H16", "GET", "/api/harmonic/hn", None, 200),
    ("Tabela de canais", "GET", "/api/harmonic/channels", None, 200),
    ("Composição e decodificação", "POST", "/api/harmonic/fft", {}, 200),
    ("Entrada inválida recusada", "POST", "/api/harmonic/fft", {"harmonics": [{"a": 2, "b": 2}]}, 400),
    ("Simulação gravada no banco", "POST", "/api/harmonic/simulate", {"harmonics": [{"a": 3, "b": 2}]}, 200),
    ("Registro de dispositivo", "POST", "/api/devices/register", {"deviceId": "portabilidade-1"}, 201),
    ("Leitura do dispositivo", "GET", "/api/devices/portabilidade-1", None, 200),
]
# Informativas: o Cloud Run pode reservar caminhos terminados em "z".
SONDAS = ["/api/livez", "/api/readyz"]
LATENCIA = [("/live", "arquivo servido pela API, sem banco"), ("/api/health", "consulta mínima ao banco")]


def percentil(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, round(p / 100 * (len(xs) - 1)))]


def testar_contrato(aws, gcp, ref, chave):
    """Rotas públicas: AWS × GCP. Rotas com chave: GCP × referência."""
    casos = [(nome, m, rota, None, None, esp, (aws, gcp), (aws, gcp, ref)) for nome, m, rota, esp in PUBLICAS]
    casos += [(nome, m, rota, corpo, chave, esp, (gcp, ref), (gcp, ref)) for nome, m, rota, corpo, esp in AUTENTICADAS]
    contrato = []
    for nome, metodo, rota, corpo, ch, esperado, (x, y), alvos in casos:
        rs = {t.nome: resposta(t, metodo, rota, corpo, ch) for t in alvos}
        status = {n: st for n, (st, _) in rs.items()}
        ok = set(status.values()) == {esperado} and rs[x.nome][1] == rs[y.nome][1]
        contrato.append({"teste": nome, "rota": f"{metodo} {rota}", "status": status, "ok": ok,
                         "comparados": "AWS × GCP" if ch is None else "GCP × referência"})
    return contrato


def coletar(rota, alvos, amostras):
    """Mede alternando a ordem das nuvens; as 5 primeiras rodadas são aquecimento."""
    medidas = {t.nome: [] for t in alvos}
    for i in range(amostras + 5):
        for t in alvos if i % 2 else alvos[::-1]:
            st, _, ms = t.pedir("GET", rota)
            medidas[t.nome].append(ms if st == 200 else None)
            time.sleep(0.05)
    return {n: xs[5:] for n, xs in medidas.items()}


def resumir(rota, descricao, nuvem, medidas):
    xs = [m for m in medidas if m is not None]
    return {"rota": rota, "descricao": descricao, "nuvem": nuvem, "amostras": len(medidas), "falhas": len(medidas) - len(xs),
            "mediana_ms": round(statistics.median(xs), 1) if xs else None,
            "p95_ms": round(percentil(xs, 95), 1) if xs else None}


def medir_latencia(aws, gcp, amostras):
    return [resumir(rota, descricao, n, m) for rota, descricao in LATENCIA
            for n, m in coletar(rota, (aws, gcp), amostras).items()]


def redigir(r):
    contrato, ev = r["contrato"], r["evidencias"]
    L = ["# Portabilidade do Nautam: AWS e Google Cloud", "",
         f"Contrato: **{'equivalente' if r['aprovado'] else 'DIVERGENTE'}** ({sum(c['ok'] for c in contrato)} de {len(contrato)} testes)", ""]
    if ev:
        L += ["| Evidência | Valor |", "|---|---|"] + [f"| {k} | `{v}` |" for k, v in ev.items()] + [""]
    L += ["| Teste | Rota | Comparação | Resultado |", "|---|---|---|---|"]
    L += [f"| {c['teste']} | `{c['rota']}` | {c['comparados']} | {'igual' if c['ok'] else 'DIVERGENTE ' + str(c['status'])} |" for c in contrato]
    L += ["", "| Rota | Nuvem | Respostas válidas | Mediana (ms) | Percentil 95 (ms) |", "|---|---|---|---|---|"]
    L += [f"| `{x['rota']}` ({x['descricao']}) | {x['nuvem'].upper()} | {x['amostras'] - x['falhas']}/{x['amostras']} | {x['mediana_ms']} | {x['p95_ms']} |" for x in r["latencia"]]
    L += ["", "Sondas: " + "; ".join(f"`{rota}` AWS {s['aws']}, GCP {s['gcp']}" for rota, s in r["sondas"].items()), "",
          "Limites: amostra curta, que não mede disponibilidade contratual; a API tem 0,25 vCPU na AWS e 1 vCPU no Cloud Run; o banco é gerenciado na AWS e descartável no Google Cloud."]
    return "\n".join(L) + "\n"


def ler_evidencias(caminho):
    if not caminho:
        return {}
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--aws", required=True)
    ap.add_argument("--gcp", required=True)
    ap.add_argument("--ref", required=True)
    ap.add_argument("--amostras", type=int, default=60)
    ap.add_argument("--evidencias", help="JSON com digests e metadados, incluído no relatório")
    ap.add_argument("--saida", default="relatorio-portabilidade")
    a = ap.parse_args()
    aws, gcp, ref = Alvo("aws", a.aws), Alvo("gcp", a.gcp, os.environ.get("GCP_ID_TOKEN")), Alvo("ref", a.ref)

    contrato = testar_contrato(aws, gcp, ref, os.environ["CHAVE_TESTE"])
    r = {"aprovado": all(c["ok"] for c in contrato), "evidencias": ler_evidencias(a.evidencias), "contrato": contrato,
         "sondas": {rota: {t.nome: t.pedir("GET", rota)[0] for t in (aws, gcp)} for rota in SONDAS},
         "latencia": medir_latencia(aws, gcp, a.amostras)}
    texto = redigir(r)
    with open(a.saida + ".json", "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False, indent=2)
    with open(a.saida + ".md", "w", encoding="utf-8") as f:
        f.write(texto)
    print(texto)
    raise SystemExit(0 if r["aprovado"] else 1)


if __name__ == "__main__":
    main()
