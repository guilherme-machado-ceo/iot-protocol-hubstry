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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--aws", required=True)
    ap.add_argument("--gcp", required=True)
    ap.add_argument("--ref", required=True)
    ap.add_argument("--amostras", type=int, default=60)
    ap.add_argument("--evidencias", help="JSON com digests e metadados, incluído no relatório")
    ap.add_argument("--saida", default="relatorio-portabilidade")
    a = ap.parse_args()
    chave = os.environ["CHAVE_TESTE"]
    aws, gcp, ref = Alvo("aws", a.aws), Alvo("gcp", a.gcp, os.environ.get("GCP_ID_TOKEN")), Alvo("ref", a.ref)

    contrato = []
    for nome, m, rota, esperado in PUBLICAS:
        rs = {t.nome: resposta(t, m, rota) for t in (aws, gcp, ref)}
        ok = all(s == esperado for s, _ in rs.values()) and rs["aws"][1] == rs["gcp"][1]
        contrato.append({"teste": nome, "rota": f"{m} {rota}", "comparados": "AWS × GCP", "status": {k: s for k, (s, _) in rs.items()}, "ok": ok})
    for nome, m, rota, corpo, esperado in AUTENTICADAS:
        rs = {t.nome: resposta(t, m, rota, corpo, chave) for t in (gcp, ref)}
        ok = all(s == esperado for s, _ in rs.values()) and rs["gcp"][1] == rs["ref"][1]
        contrato.append({"teste": nome, "rota": f"{m} {rota}", "comparados": "GCP × referência", "status": {k: s for k, (s, _) in rs.items()}, "ok": ok})
    sondas = {r: {t.nome: t.pedir("GET", r)[0] for t in (aws, gcp)} for r in SONDAS}

    latencia = []
    for rota, descricao in LATENCIA:
        tempos, falhas = {"aws": [], "gcp": []}, {"aws": 0, "gcp": 0}
        for i in range(a.amostras + 5):  # as 5 primeiras são aquecimento
            for t in (aws, gcp) if i % 2 else (gcp, aws):
                st, _, ms = t.pedir("GET", rota)
                if i >= 5:
                    if st == 200:
                        tempos[t.nome].append(ms)
                    else:
                        falhas[t.nome] += 1
                time.sleep(0.05)
        for n in ("aws", "gcp"):
            xs = tempos[n]
            latencia.append({"rota": rota, "descricao": descricao, "nuvem": n, "amostras": a.amostras, "falhas": falhas[n],
                             "mediana_ms": round(statistics.median(xs), 1) if xs else None,
                             "p95_ms": round(percentil(xs, 95), 1) if xs else None})

    ev = json.load(open(a.evidencias, encoding="utf-8")) if a.evidencias else {}
    aprovado = all(c["ok"] for c in contrato)
    json.dump({"aprovado": aprovado, "evidencias": ev, "contrato": contrato, "sondas": sondas, "latencia": latencia},
              open(a.saida + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    L = ["# Portabilidade do Nautam: AWS e Google Cloud", "", f"Contrato: **{'equivalente' if aprovado else 'DIVERGENTE'}** ({sum(c['ok'] for c in contrato)} de {len(contrato)} testes)", ""]
    if ev:
        L += ["| Evidência | Valor |", "|---|---|"] + [f"| {k} | `{v}` |" for k, v in ev.items()] + [""]
    L += ["| Teste | Rota | Comparação | Resultado |", "|---|---|---|---|"]
    L += [f"| {c['teste']} | `{c['rota']}` | {c['comparados']} | {'igual' if c['ok'] else 'DIVERGENTE ' + str(c['status'])} |" for c in contrato]
    L += ["", "| Rota | Nuvem | Respostas válidas | Mediana (ms) | Percentil 95 (ms) |", "|---|---|---|---|---|"]
    L += [f"| `{x['rota']}` ({x['descricao']}) | {x['nuvem'].upper()} | {x['amostras'] - x['falhas']}/{x['amostras']} | {x['mediana_ms']} | {x['p95_ms']} |" for x in latencia]
    L += ["", "Sondas: " + "; ".join(f"`{r}` AWS {s['aws']}, GCP {s['gcp']}" for r, s in sondas.items()), "",
          "Limites: amostra curta, que não mede disponibilidade contratual; a API tem 0,25 vCPU na AWS e 1 vCPU no Cloud Run; o banco é gerenciado na AWS e descartável no Google Cloud."]
    texto = "\n".join(L) + "\n"
    open(a.saida + ".md", "w", encoding="utf-8").write(texto)
    print(texto)
    raise SystemExit(0 if aprovado else 1)


if __name__ == "__main__":
    main()
