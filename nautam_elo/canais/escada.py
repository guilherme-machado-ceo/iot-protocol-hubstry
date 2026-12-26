"""Escada de canais: em que condições as versões 1 e 2 do Nautam Elo falham.

    python3 -m nautam_elo.canais.escada resultado-canais.json            900 quadros por célula
    python3 -m nautam_elo.canais.escada resultado-ensaio.json --ensaio   54 quadros, níveis espaçados

C0  ruído branco gaussiano;
C1  C0 com o relógio do receptor 0,3% e 1% mais rápido;
C2  eco sintético com 0,3, 0,6 e 1,2 s de tempo de reverberação;
C3  respostas de sala medidas (banco SLR28, 16 kHz);
C4  ruído gravado (corpus MUSAN, 16 kHz) no lugar do gaussiano;
C5  passagem pelo codec de voz Opus a 8, 16 e 32 kbit/s, depois do ruído;
C6  C1, C3 e C4 juntos.

Leituras reais (as da versão publicada); canal emulado em software. A definição
de relação sinal-ruído (SNR) está em canal.py. Cada quadro tem sementes registradas:
as mesmas [sensor, repetição] dos números publicados para o ruído gaussiano,
[número do canal, repetição] para o eco e [número do canal, sensor, repetição]
para o trecho de ruído gravado. A sala é a de número (repetição mod 8) e o ruído
gravado, o de número ((sensor + repetição) mod 12), na ordem de bancos.json.
"""

from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

from nautam_elo import formato as v1
from nautam_elo.canais import bancos, canal
from nautam_elo.energia import MARGEM
from nautam_elo.experimentos import Alvo, alvos, wilson
from nautam_elo.v2 import formato as fm
from nautam_elo.v2 import modem, receber_suave
from nautam_elo.v2.comparar import _receber_v1, quadro
from nautam_elo.v2.receber import interpretar

REPETICOES = 50                 # x 18 leituras = 900 quadros por célula
FOLGA_INICIO = 48               # 1 ms, como nos números publicados
FOLGA_SIMBOLO = 144             # 3 ms: a folga que cada símbolo tem de cada lado
FOLGA_PILOTO = 1e-3             # 0,1% de erro na frequência do piloto
ALVO_PCT = 90.0
PERFIL = fm.Perfil()


@dataclass(frozen=True)
class Canal:
    numero: int
    nome: str
    snrs: Dict[str, Tuple[Optional[float], ...]]     # níveis de ruído por versão; None = sem ruído
    relogios: Tuple[float, ...] = (1.0,)             # alternam a cada repetição
    rt60: Optional[float] = None                     # eco sintético: tempo, em segundos, para cair 60 dB
    sala: bool = False                               # respostas medidas do SLR28
    ruido_gravado: bool = False                      # MUSAN no lugar do gaussiano
    kbps: Optional[int] = None                       # codec Opus, em kbit/s


def _niveis(a: int, b: int, passo: int = 1) -> Tuple[float, ...]:
    return tuple(float(x) for x in range(a, b - 1, -passo))


def _canais(v1_: dict, v2_: dict) -> List[Canal]:
    """Os doze canais da escada, com os níveis de ruído de cada versão. None = sem ruído."""
    def c(numero: int, nome: str, **campos: object) -> Canal:
        return Canal(numero, nome, {"v1": v1_[numero], "v2": v2_[numero]}, **campos)
    return [c(0, "C0 ruído gaussiano"),
            c(1, "C1 relógio +0,3%", relogios=(1.003,)),
            c(2, "C1 relógio +1%", relogios=(1.01,)),
            c(3, "C2 eco 0,3 s", rt60=0.3),
            c(4, "C2 eco 0,6 s", rt60=0.6),
            c(5, "C2 eco 1,2 s", rt60=1.2),
            c(6, "C3 salas medidas", sala=True),
            c(7, "C4 ruído gravado", ruido_gravado=True),
            c(8, "C5 Opus 8 kbit/s", kbps=8),
            c(9, "C5 Opus 16 kbit/s", kbps=16),
            c(10, "C5 Opus 32 kbit/s", kbps=32),
            c(11, "C6 relógio, sala e ruído gravado", relogios=(1.003, 1.01), sala=True, ruido_gravado=True)]


# Ensaio: níveis espaçados, para achar a faixa em que cada canal cai e estimar o tempo de máquina.
_G1, _G2 = _niveis(-12, -22, 2), _niveis(-16, -28, 2)
_E = (None, 10.0, 0.0, -6.0, -10.0, -14.0, -18.0, -22.0, -26.0)
_R = (None, 0.0, -10.0, -20.0, -26.0, -32.0, -38.0, -44.0)
ENSAIO = _canais(
    {0: _G1, 1: _G1, 2: _G1, 3: _E, 4: _E, 5: _E, 6: _E, 7: _R[1:], 8: (None, -10.0),
     9: (None,) + _G1, 10: (None,) + _G1, 11: _R},
    {0: _G2, 1: _G2, 2: _G2, 3: _E, 4: _E, 5: _E, 6: _E, 7: _R[1:], 8: (None, -10.0),
     9: (None,) + _G2, 10: (None,) + _G2, 11: _R})

# Medição: passos de 1 dB na versão 2 e de 2 dB na versão 1, em volta do ponto de 90% que o ensaio mostrou.
_S = (None, 0.0, -10.0)
CANAIS = _canais(
    {0: _niveis(-14, -20, 2), 1: _niveis(-14, -20, 2), 2: _niveis(-12, -18, 2), 3: _S, 4: _S, 5: _S, 6: _S,
     7: (4.0, 2.0, 0.0, -2.0, -6.0), 8: (None,), 9: (None,) + _niveis(-8, -14, 2),
     10: (None,) + _niveis(-10, -16, 2), 11: _S},
    {0: _niveis(-19, -24), 1: _niveis(-19, -24), 2: _niveis(-19, -24),
     3: (None, 0.0, -10.0) + _niveis(-14, -18), 4: (None, 0.0, -10.0) + _niveis(-15, -19),
     5: (None, 0.0, -6.0, -10.0, -14.0, -18.0), 6: (None, 10.0, 0.0, -10.0, -14.0, -18.0),
     7: (-8.0,) + _niveis(-10, -16) + (-20.0,), 8: (None,), 9: (None,) + _niveis(-13, -18),
     10: (None,) + _niveis(-16, -21), 11: (None, 0.0, -6.0, -10.0, -14.0, -20.0)})


@lru_cache(maxsize=None)
def _limpo(versao: str, indice: int) -> np.ndarray:
    return quadro(versao, next(a for a in alvos() if a.indice == indice))


def _gravacoes(banco: str, conjunto: str) -> list:
    return [bancos.ler(a, h) for a, h in bancos.arquivos(banco, conjunto).items()]


def preparar(c: Canal, versao: str, alvo: Alvo, rep: int, conjunto: str) -> tuple:
    """Sinal que chega ao receptor antes do ruído, o ruído, e onde e com que relógio o quadro começa."""
    sinal, onde = _limpo(versao, alvo.indice), MARGEM
    if c.rt60 or c.sala:
        if c.sala:
            salas = _gravacoes("slr28", conjunto)
            h = canal.sala_medida(*salas[rep % len(salas)])
        else:
            h = canal.eco_sintetico(c.rt60, [c.numero, rep])
        sinal, onde = canal.passar(sinal, h), onde + canal.atraso(h)
        sinal = np.pad(sinal, (0, -len(sinal) % 4800))    # tamanho redondo: a troca de relógio fica rápida
    potencia = float(np.sum(sinal ** 2)) / len(_limpo("v1", alvo.indice))
    relogio = c.relogios[rep % len(c.relogios)]
    if relogio != 1.0:
        sinal = canal.esticar(sinal, relogio)
    if c.ruido_gravado:
        ruidos = _gravacoes("musan", conjunto)
        gravacao, taxa = ruidos[(alvo.indice + rep) % len(ruidos)]
        ruido = canal.trecho_de_ruido(gravacao, taxa, len(sinal), [c.numero, alvo.indice, rep])
        ruido = ruido / np.sqrt(np.mean(ruido ** 2))
    else:
        tamanho = max(len(sinal), len(_limpo("v1", alvo.indice)) + 960)
        ruido = np.random.default_rng([alvo.indice, rep]).standard_normal(tamanho)[:len(sinal)]
    return sinal, ruido, potencia, onde * relogio, relogio


def chegar(c: Canal, sinal: np.ndarray, ruido: np.ndarray, potencia: float, db: Optional[float]) -> np.ndarray:
    """O áudio na entrada do receptor: soma o ruído no nível pedido e, se houver, passa pelo codec."""
    recebido = sinal if db is None else sinal + ruido * np.sqrt(potencia / 10 ** (db / 10))
    return canal.opus(recebido, c.kbps) if c.kbps else recebido


def receber_v2(sinal: np.ndarray, alvo: Alvo, onde: float, relogio: float, agora: int) -> dict:
    """Receptor atual e receptor suave no mesmo quadro, com o diagnóstico de cada etapa do atual."""
    sensores = v1.carregar_plano()
    s = sensores[alvo.indice]
    esperada = fm.Mensagem(s.razao, alvo.leitura["minuto_unix"], int(alvo.leitura[s.grandeza.nome] - s.grandeza.minimo))
    nota = {"sensor_id": alvo.indice, "inicio": False, "mensagem": False, "errada": False,
            "suave": False, "suave_errada": False, "tentativa": 0, "causa": "inicio"}
    achados = modem.localizar(sinal)
    perto = min(achados, key=lambda a: abs(a.inicio - onde), default=None)
    for a in achados:                                     # como o produto: todo início achado é lido
        lida = None
        try:
            medida = modem.demodular(sinal, a, PERFIL, (sensores[0].faixa[0], sensores[-1].faixa[1]))
        except ValueError:
            continue                                      # quadro cortado
        if a is perto and abs(a.inicio - onde) <= FOLGA_SIMBOLO:
            erros = sum(x != y for x, y in zip(medida["simbolos"], fm.codificar(esperada)))
            fora = abs(medida["piloto_hz"] * relogio / v1.F0 - 1) > FOLGA_PILOTO
            nota["causa"] = ("nenhuma" if erros <= 1 else "piloto" if fora else
                             "correcao" if erros == 2 else "simbolos")
        try:
            interpretar(medida, sensores)
            lida = fm.decodificar(medida["simbolos"])
            nota["mensagem"], nota["errada"] = nota["mensagem"] or lida == esperada, nota["errada"] or lida != esperada
        except ValueError:
            try:
                palavra, nota["tentativa"] = receber_suave.tentar_de_novo(sinal, a, PERFIL, sensores, agora)
                lida = fm.decodificar(palavra)
            except ValueError:
                continue
        nota["suave"], nota["suave_errada"] = nota["suave"] or lida == esperada, nota["suave_errada"] or lida != esperada
    nota["inicio"] = perto is not None and bool(abs(perto.inicio - onde) <= FOLGA_INICIO)
    return nota


def rodar(tarefa: tuple) -> tuple:
    """Todos os quadros de um canal e versão, em todos os níveis de ruído pedidos."""
    c, versao, repeticoes, conjunto, snrs = tarefa
    notas: Dict[Optional[float], List[dict]] = {db: [] for db in snrs}
    inicio = time.time()
    for alvo in alvos():
        agora = alvo.leitura["minuto_unix"] + 30          # o receptor ouve o quadro meia hora depois da leitura
        for rep in repeticoes:
            sinal, ruido, potencia, onde, relogio = preparar(c, versao, alvo, rep, conjunto)
            for db in snrs:
                recebido = chegar(c, sinal, ruido, potencia, db)
                if versao == "v1":
                    achado, certa, errada = _receber_v1(recebido, alvo)
                    nota = {"sensor_id": alvo.indice, "mensagem": bool(certa), "errada": bool(errada),
                            "inicio": achado is not None and abs(achado - onde) <= FOLGA_INICIO}
                else:
                    nota = receber_v2(recebido, alvo, onde, relogio, agora)
                notas[db].append({**nota, "rep": rep})
    return (c.nome, versao), notas, time.time() - inicio


# --- Resumo ----------------------------------------------------------------------------

CAUSAS = ("inicio", "piloto", "simbolos", "correcao")


def resumir(notas: List[dict], chave: str = "mensagem", errada: str = "errada") -> dict:
    certas, erradas = sum(x[chave] for x in notas), sum(x[errada] for x in notas)
    return {"certas": wilson(certas, len(notas)), "erradas_aceitas": erradas,
            "perdidas": len(notas) - sum(x[chave] or x[errada] for x in notas)}


def diagnostico(notas: List[dict]) -> dict:
    """Entre os quadros que o receptor atual perdeu, a primeira etapa que falhou."""
    perdidos = [x for x in notas if not x["mensagem"]]
    return {"inicio_no_lugar": wilson(sum(x["inicio"] for x in notas), len(notas)),
            "perdidos": len(perdidos), **{k: sum(x["causa"] == k for x in perdidos) for k in CAUSAS}}


def por_sala(notas: List[dict], conjunto: str) -> dict:
    """Mensagens certas em cada sala medida: [quadros, receptor atual, receptor suave (só na versão 2)]."""
    salas = [Path(a).stem for a in bancos.arquivos("slr28", conjunto)]
    return {sala: [sum(1 for x in notas if x["rep"] % len(salas) == i)]
            + [sum(x[k] for x in notas if x["rep"] % len(salas) == i) for k in ("mensagem", "suave") if k in notas[0]]
            for i, sala in enumerate(salas)}


def nivel_de_90(celulas: Dict[str, dict], chave: str, limite: Optional[int] = None) -> Optional[float]:
    """SNR, por interpolação linear, em que a taxa de mensagens certas cai abaixo de 90%, vindo do sinal forte.

    None se o nível mais forte medido com ruído já está abaixo de 90%, ou se nenhum nível medido está.
    `limite` troca a taxa medida pelo limite inferior (0) ou superior (1) do intervalo de Wilson.
    """
    def taxa(c: dict) -> float:
        return c[chave]["certas"]["pct"] if limite is None else c[chave]["certas"]["ic95"][limite]
    pontos = sorted(((float(db), taxa(c)) for db, c in celulas.items() if db != "sem ruido"), reverse=True)
    for (x1, y1), (x0, y0) in zip(pontos, pontos[1:]):
        if y1 < ALVO_PCT:
            return None
        if y0 < ALVO_PCT:
            return round(x0 + (ALVO_PCT - y0) * (x1 - x0) / (y1 - y0), 2)
    return None


def _ganho(v2: Dict[str, dict]) -> dict:
    """Ganho do receptor suave no nível de 90%, e o ganho mínimo: atual no limite superior, suave no inferior."""
    def menos(a: Optional[float], b: Optional[float]) -> Optional[float]:
        return None if a is None or b is None else round(a - b, 2)
    return {"ganho_do_suave_db": menos(nivel_de_90(v2, "atual"), nivel_de_90(v2, "suave")),
            "ganho_minimo_db": menos(nivel_de_90(v2, "atual", 1), nivel_de_90(v2, "suave", 0))}


def _nome(db: Optional[float]) -> str:
    return "sem ruido" if db is None else f"{db:g}"


def medir(canais: List[Canal], repeticoes: range, conjunto: str, processos: Optional[int] = None) -> dict:
    tarefas = [(c, versao, repeticoes, conjunto, snrs) for c in canais for versao, snrs in c.snrs.items()]
    saida: dict = {"canal": "emulado em software", "leituras": "reais (NOAA, METAR)", "conjunto": conjunto,
                   "quadros_por_celula": len(repeticoes) * len(alvos()), "repeticoes": [repeticoes.start, repeticoes.stop],
                   "snr": "na banda de 0 a 24 kHz, medida na entrada do receptor, antes do codec (ver canal.py)",
                   "canais": {}, "segundos_de_maquina": {}}
    with ProcessPoolExecutor(processos) as fila:
        for (c, *_), ((nome, versao), notas, segundos) in zip(tarefas, fila.map(rodar, tarefas)):
            saida["segundos_de_maquina"][f"{nome}, {versao}"] = round(segundos)
            celulas = saida["canais"].setdefault(nome, {}).setdefault(versao, {})
            for db, ns in notas.items():
                if versao == "v1":
                    celulas[_nome(db)] = {"atual": resumir(ns),
                                          "inicio_no_lugar": wilson(sum(x["inicio"] for x in ns), len(ns))}
                else:
                    celulas[_nome(db)] = {"atual": resumir(ns), "suave": resumir(ns, "suave", "suave_errada"),
                                          "diagnostico_do_atual": diagnostico(ns),
                                          "suave_ganha": sum(x["suave"] and not x["mensagem"] for x in ns),
                                          "suave_perde": sum(x["mensagem"] and not x["suave"] for x in ns)}
                if c.sala:
                    celulas[_nome(db)]["por_sala"] = por_sala(ns, conjunto)
            print(f"{nome}, {versao}: {segundos:.0f} s", file=sys.stderr, flush=True)
    for nome, versoes in saida["canais"].items():
        saida["canais"][nome]["snr_de_90_pct"] = {
            "v1": nivel_de_90(versoes.get("v1", {}), "atual"), "v2": nivel_de_90(versoes.get("v2", {}), "atual"),
            "v2_suave": nivel_de_90(versoes.get("v2", {}), "suave"), **_ganho(versoes.get("v2", {}))}
    return saida


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--ensaio" in sys.argv:
        resultado = medir(ENSAIO, range(3), "avaliacao")
    else:
        resultado = medir(CANAIS, range(REPETICOES), "avaliacao")
    texto = json.dumps(resultado, ensure_ascii=False, indent=1)
    Path(args[0]).write_text(texto + "\n", encoding="utf-8") if args else print(texto)
