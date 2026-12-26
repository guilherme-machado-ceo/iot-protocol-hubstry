"""Linha de comando do nautam_kit.

    python3 -m nautam_kit                      cenário padrão
    python3 -m nautam_kit --senml              só as medidas, em SenML (JSON)
    python3 -m nautam_kit --saida PASTA        grava trilha, compromisso, chave e SenML
    python3 -m nautam_kit --ataques            seis ataques que precisam ser recusados
    python3 -m nautam_kit --dispositivos N     capacidade matemática e tempo medido com N dispositivos
    python3 -m nautam_kit verificar TRILHA [COMPROMISSO --chave ARQUIVO]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List

from . import trilha
from .ataques import demonstrar
from .enderecos import ErroPlano
from .loja import AVISO, Resultado, rodar_cenario
from .medida import capacidade, medir

LINHA = "-" * 78


def _valor(medida: dict) -> str:
    return str(medida["texto"]) if "texto" in medida else f"{medida['valor']} {medida['unidade']}"


def _cenario(r: Resultado) -> None:
    print(AVISO)
    print(LINHA)
    print("PLANO DE ENDEREÇOS (hub na fundamental 1/1)")
    for item in r.loja.plano.dispositivos:
        print(f"  {item.endereco:>5}  {item.papel:<12} estação {item.estacao}")
    registros = r.loja.trilha.registros
    print(f"\nAUTENTICAÇÃO: {sum(x['evento'] == 'autenticacao' for x in registros)} dispositivos, "
          "cada um com desafio, resposta, confirmação e pronto.")
    print("\nCENÁRIO (valores virtuais; instantes de um relógio virtual)")
    for e in r.eventos:
        medidas = "; ".join(f"{m['nome']} = {_valor(m)}" for m in e["medidas"])
        print(f"  {e['instante']}  {e['sentido']:<16} {e['endereco']:>5} {e['papel']:<12} {e['evento']}")
        print(f"      {medidas}  [origem: {e['origem']}]")
    print(f"\nTRILHA DE AUDITORIA: {len(registros)} registros encadeados por SHA-256 (resumo criptográfico).")
    print(f"  compromisso: {r.compromisso['eventos']} eventos, resumo final {r.compromisso['resumo_final'][:16]}...")
    print(f"  {trilha.verificar(registros, r.compromisso, r.chave_compromisso).texto()}")
    print("\nMUDA A CADA EXECUÇÃO (vem do módulo secrets): chaves, desafios, sessões, etiquetas e o pseudônimo")
    print(f"  pseudônimo do perfil nesta execução: {r.loja.pseudonimo} (não corresponde a pessoa alguma)")
    print("NÃO MUDA: endereços, leituras, ordem dos eventos e instantes.")
    print(LINHA)
    print(AVISO)


def _gravar(r: Resultado, pasta: Path) -> None:
    pasta.mkdir(parents=True, exist_ok=True)
    trilha.salvar(r.loja.trilha.registros, pasta / "trilha.jsonl")
    (pasta / "compromisso.json").write_text(json.dumps(r.compromisso, indent=2) + "\n", encoding="utf-8")
    chave = pasta / "chave-do-compromisso.txt"
    chave.touch(mode=0o600)
    chave.chmod(0o600)                           # só o dono lê, mesmo se o arquivo já existia
    chave.write_text(r.chave_compromisso.hex() + "\n", encoding="utf-8")
    (pasta / "leituras.senml.json").write_text(json.dumps(r.senml, indent=1) + "\n", encoding="utf-8")
    print(f"\nGravado em {pasta}: trilha.jsonl, compromisso.json, chave-do-compromisso.txt, leituras.senml.json",
          file=sys.stderr)
    print("Guarde a chave longe da trilha: quem tem a chave pode refazer trilha e compromisso.", file=sys.stderr)


def _ataques() -> int:
    print(AVISO)
    print(LINHA)
    resultados = demonstrar()
    for i, a in enumerate(resultados, 1):
        print(f"  {i}. {a.nome:<44} {'RECUSADO' if a.recusado else 'ACEITO (FALHA)'}: {a.motivo}")
    recusados = sum(a.recusado for a in resultados)
    print(LINHA)
    print(f"{recusados} de {len(resultados)} ataques recusados.")
    return 0 if recusados == len(resultados) else 1


def _dispositivos(n: int) -> int:
    print(AVISO)
    print(LINHA)
    c = capacidade()
    print("(a) CAPACIDADE MATEMÁTICA (contagem de endereços distintos; não depende de máquina)")
    for papel, quantos in c["por_papel"].items():
        print(f"  {papel:<12} {quantos:>3} endereços utilizáveis ({c['no_galho'][papel]} razões no galho do papel)")
    print(f"  total        {c['total']:>3} dispositivos, mais o hub em 1/1")
    print(f"  estações com todos os papéis: {c['estacoes_completas']}")
    print(LINHA)
    try:
        m = medir(n)
    except (ErroPlano, ValueError) as erro:
        print(f"(b) CAPACIDADE OPERACIONAL: não medida. {erro}.")
        print("    Nenhum endereço foi repetido para chegar a esse número.")
        return 2
    print(f"(b) CAPACIDADE OPERACIONAL MEDIDA com {m['dispositivos']} dispositivos (tempos desta execução)")
    for nome in ("autenticacao", "mensagem"):
        x = m[nome]
        print(f"  {nome:<12} mediana {x['mediana_us']:>8} µs   percentil 95 {x['p95_us']:>8} µs   "
              f"({x['amostras']} amostras: {m['o_que_foi_medido'][nome]})")
    a = m["ambiente"]
    print(f"  ambiente: {a['python']}, {a['sistema']}, {a['maquina']}, {a['nucleos']} núcleos")
    print(f"  {m['ressalva']}")
    return 0


def _verificar(args: List[str]) -> int:
    leitor = argparse.ArgumentParser(prog="python3 -m nautam_kit verificar",
                                     description="Confere a trilha e, se houver, o compromisso.")
    leitor.add_argument("trilha", type=Path)
    leitor.add_argument("compromisso", type=Path, nargs="?")
    leitor.add_argument("--chave", type=Path, help="arquivo com a chave do compromisso, em hexadecimal")
    a = leitor.parse_args(args)
    try:
        registros = trilha.ler(a.trilha)
        compromisso = trilha.ler_json(a.compromisso.read_text(encoding="utf-8")) if a.compromisso else None
        chave = bytes.fromhex(a.chave.read_text(encoding="utf-8").strip()) if a.chave else None
    except (OSError, ValueError) as erro:
        print(f"Não foi possível ler os arquivos: {erro}")
        return 1
    if compromisso is not None and chave is None:
        print("Compromisso sem chave (--chave): ele não pode ser conferido e foi ignorado.")
    laudo = trilha.verificar(registros, compromisso, chave)
    print(f"{len(registros)} registros lidos de {a.trilha}.")
    print(laudo.texto())
    return 1 if laudo.problemas else (0 if laudo.completa else 2)


def principal(args: List[str]) -> int:
    if args[:1] == ["verificar"]:
        return _verificar(args[1:])
    leitor = argparse.ArgumentParser(prog="python3 -m nautam_kit", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    leitor.add_argument("--senml", action="store_true", help="imprime só o pacote SenML (RFC 8428), em JSON")
    leitor.add_argument("--saida", type=Path, metavar="PASTA", help="grava trilha, compromisso, chave e SenML")
    leitor.add_argument("--ataques", action="store_true", help="mostra seis ataques sendo recusados")
    leitor.add_argument("--dispositivos", type=int, metavar="N", help="capacidade matemática e tempo medido")
    a = leitor.parse_args(args)
    if a.ataques:
        return _ataques()
    if a.dispositivos is not None:
        return _dispositivos(a.dispositivos)
    r = rodar_cenario()
    if a.senml:
        print(AVISO, file=sys.stderr)
        print(json.dumps(r.senml, indent=1))
    else:
        _cenario(r)
    if a.saida:
        _gravar(r, a.saida)
    return 0


if __name__ == "__main__":
    raise SystemExit(principal(sys.argv[1:]))
