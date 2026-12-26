"""Gera spec/vetores/elo-v2.json a partir da implementação de referência em Python.

Uso:
    python3 spec/vetores/gerar_vetores.py
    python3 spec/vetores/gerar_vetores.py --verificar
"""

from __future__ import annotations

import argparse
import json
import sys
from fractions import Fraction
from pathlib import Path
from typing import Any, Dict, List

RAIZ = Path(__file__).resolve().parents[2]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from nautam_elo import formato as v1  # noqa: E402
from nautam_elo.v2 import formato as fm  # noqa: E402
from nautam_elo.v2 import modem  # noqa: E402

ARQUIVO_SAIDA = Path(__file__).with_name("elo-v2.json")
TOLERANCIA_AUDIO = 1e-6


def _frac_str(r: Fraction) -> str:
    return f"{r.numerator}/{r.denominator}"


def _montar_bruto(codigo14: int, delta22: int, crc_override: int | None = None) -> List[int]:
    corpo = fm._bits(codigo14, 14) + fm._bits(delta22, fm.BITS_MINUTO)
    crc = v1.crc16(corpo) if crc_override is None else crc_override
    todos = corpo + fm._bits(crc, 16)
    dados = [fm._inteiro(todos[i:i + 4]) for i in range(0, len(todos), 4)]
    return fm.proteger(dados)


def _caso_valido(nome: str, categoria: str, razao: Fraction, minuto_unix: int, passo: int,
                 descricao: str) -> Dict[str, Any]:
    msg = fm.Mensagem(razao, minuto_unix, passo)
    simbolos = fm.codificar(msg)
    lida = fm.decodificar(simbolos)
    assert lida == msg
    indice = fm.RAZOES.index(razao)
    codigo14 = indice * fm.VALORES + passo
    delta22 = minuto_unix - fm.EPOCA
    corpo = fm._bits(codigo14, 14) + fm._bits(delta22, fm.BITS_MINUTO)
    crc = v1.crc16(corpo)
    return {
        "id": nome,
        "categoria": categoria,
        "operacao": "ida_e_volta",
        "descricao": descricao,
        "entrada": {
            "razao": _frac_str(razao),
            "indice_razao": indice,
            "minuto_unix": minuto_unix,
            "passo": passo,
        },
        "esperado": {
            "valido": True,
            "codigo_14_bits": codigo14,
            "delta_minuto": delta22,
            "crc16_hex": f"0x{crc:04X}",
            "simbolos": simbolos,
        },
    }


def _caso_codificar_recusado(nome: str, categoria: str, razao: Fraction, minuto_unix: int,
                             passo: int, motivo: str) -> Dict[str, Any]:
    msg = fm.Mensagem(razao, minuto_unix, passo)
    try:
        fm.codificar(msg)
    except ValueError:
        pass
    else:
        raise AssertionError(f"esperava recusa na codificação para {nome}")
    return {
        "id": nome,
        "categoria": categoria,
        "operacao": "codificar_recusado",
        "descricao": motivo,
        "entrada": {
            "razao": _frac_str(razao),
            "minuto_unix": minuto_unix,
            "passo": passo,
        },
        "esperado": {
            "valido": False,
        },
    }


def _caso_decodificar_corrigido(nome: str, base_msg: fm.Mensagem, pos: int, xor_erro: int,
                                descricao: str) -> Dict[str, Any]:
    certo = fm.codificar(base_msg)
    ruim = list(certo)
    ruim[pos] ^= xor_erro
    assert fm.decodificar(ruim) == base_msg
    return {
        "id": nome,
        "categoria": "um_erro_corrigivel",
        "operacao": "decodificar",
        "descricao": descricao,
        "entrada": {
            "simbolos": ruim,
            "posicao_erro": pos,
            "mascara_xor": xor_erro,
        },
        "esperado": {
            "valido": True,
            "razao": _frac_str(base_msg.razao),
            "minuto_unix": base_msg.minuto_unix,
            "passo": base_msg.passo,
            "simbolos_corrigidos": certo,
        },
    }


def _caso_decodificar_recusado(nome: str, categoria: str, simbolos: List[int],
                               descricao: str, extra: Dict[str, Any] | None = None) -> Dict[str, Any]:
    try:
        fm.decodificar(simbolos)
    except ValueError as erro:
        motivo_ref = str(erro)
    else:
        raise AssertionError(f"esperava recusa na decodificação para {nome}")
    entrada: Dict[str, Any] = {"simbolos": simbolos}
    if extra:
        entrada.update(extra)
    return {
        "id": nome,
        "categoria": categoria,
        "operacao": "decodificar",
        "descricao": descricao,
        "entrada": entrada,
        "esperado": {
            "valido": False,
            "motivo_referencia": motivo_ref,
        },
    }


def _pontos_audio(msg: fm.Mensagem, razao_valor: float, com_tom: bool,
                  indices: List[tuple[int, str]]) -> Dict[str, Any]:
    perfil = fm.Perfil(com_tom=com_tom)
    onda = modem.modular(msg, razao_valor, perfil)
    pontos = []
    for idx, rotulo in indices:
        val = float(onda[idx])
        # Garante distância de meio-termo no arredondamento a 9 casas para estabilidade entre bibliotecas.
        escalado = val * 1e9
        assert abs((escalado - round(escalado))) < 0.45, (idx, val)
        pontos.append({
            "indice": idx,
            "segmento": rotulo,
            "valor": round(val, 9),
        })
    energia = sum(float(x) * float(x) for x in onda)
    return {
        "id": "audio_com_tom" if com_tom else "audio_padrao",
        "perfil": {"com_tom": com_tom, "amostras_por_simbolo": 2176 if com_tom else 2816},
        "entrada": {
            "razao": _frac_str(msg.razao),
            "minuto_unix": msg.minuto_unix,
            "passo": msg.passo,
            "razao_valor": round(razao_valor, 12),
        },
        "simbolos": fm.codificar(msg),
        "total_amostras": len(onda),
        "tolerancia_amostra": TOLERANCIA_AUDIO,
        "energia_soma_quadrados": round(energia, 6),
        "tolerancia_energia": 1e-4,
        "pontos_de_controle": pontos,
    }


BASE = fm.Mensagem(Fraction(9, 11), 29965560, 48)
MAX_MINUTO = fm.EPOCA + (1 << fm.BITS_MINUTO) - 1


def _validos() -> List[Dict[str, Any]]:
    """Válidos (12 casos)."""
    casos: List[Dict[str, Any]] = []
    validos = [
        ("valido_exemplo_spec_sbrj_temp", Fraction(9, 11), 29965560, 48,
         "Exemplo resolvido da especificação (SBRJ, 28 °C, 2026-12-22T10:00Z)"),
        ("valido_sbrj_vento", Fraction(6, 7), 29965560, 2,
         "Leitura de vento SBRJ (2 nós)"),
        ("valido_sumu_temp", Fraction(1, 6), 29965560, 40,
         "Leitura de temperatura SUMU (20 °C)"),
        ("valido_sabe_vento", Fraction(4, 9), 29965560, 7,
         "Leitura de vento SABE (7 nós)"),
        ("valido_scvm_temp", Fraction(7, 12), 29965560, 37,
         "Leitura de temperatura SCVM (17 °C)"),
        ("valido_spjc_vento", Fraction(9, 7), 29965560, 12,
         "Leitura de vento SPJC (12 nós)"),
        ("valido_segu_temp", Fraction(12, 7), 29965560, 47,
         "Leitura de temperatura SEGU (27 °C)"),
        ("valido_skcg_vento", Fraction(5, 2), 29965560, 15,
         "Leitura de vento SKCG (15 nós)"),
        ("valido_mmvr_temp", Fraction(13, 3), 29965560, 42,
         "Leitura de temperatura MMVR (22 °C)"),
        ("valido_raiz_1_1", Fraction(1, 1), 30000000, 40,
         "Razão central 1/1 (índice 79)"),
        ("valido_paridade_zero", Fraction(1, 16), 29934760, 0,
         "Mensagem válida cuja paridade RS é [0, 0]"),
        ("valido_meio_janela_tempo", Fraction(11, 13), 32031871, 55,
         "Instante próximo ao meio da janela de 22 bits"),
    ]
    for nome, r, minuto, passo, desc in validos:
        casos.append(_caso_valido(nome, "valido", r, minuto, passo, desc))
    return casos


def _extremos() -> List[Dict[str, Any]]:
    """Valores e endereços nos extremos (8 casos)."""
    casos: List[Dict[str, Any]] = []
    extremos_validos = [
        ("extremo_codigo_0", Fraction(1, 16), fm.EPOCA, 0,
         "Menor endereço (1/16), menor passo (0) e minuto na época"),
        ("extremo_codigo_12878", Fraction(16, 1), MAX_MINUTO, 80,
         "Maior endereço (16/1), maior passo (80), código 12.878 e minuto máximo"),
        ("extremo_menor_razao_passo_80", Fraction(1, 16), 29965560, 80,
         "Menor razão (1/16) com passo máximo (80)"),
        ("extremo_maior_razao_passo_0", Fraction(16, 1), 29965560, 0,
         "Maior razão (16/1) com passo mínimo (0)"),
        ("extremo_passo_0", Fraction(9, 11), 29965560, 0,
         "Passo mínimo (0) em endereço intermediário"),
        ("extremo_passo_80", Fraction(9, 11), 29965560, 80,
         "Passo máximo (80) em endereço intermediário"),
    ]
    for nome, r, minuto, passo, desc in extremos_validos:
        casos.append(_caso_valido(nome, "extremo", r, minuto, passo, desc))

    casos.append(_caso_codificar_recusado(
        "extremo_passo_negativo_recusado", "extremo", Fraction(9, 11), 29965560, -1,
        "Passo negativo (-1) deve ser recusado na codificação"))
    casos.append(_caso_codificar_recusado(
        "extremo_passo_81_recusado", "extremo", Fraction(9, 11), 29965560, 81,
        "Passo 81 (acima de 80) deve ser recusado na codificação"))
    return casos


def _minutos_limite() -> List[Dict[str, Any]]:
    """Minuto nos limites (6 casos)."""
    casos: List[Dict[str, Any]] = []
    casos.append(_caso_valido(
        "minuto_limite_inferior_exato", "minuto_limite", Fraction(9, 11), fm.EPOCA, 48,
        "Minuto exatamente na época (delta = 0, 2026-12-01T00:00Z)"))
    casos.append(_caso_valido(
        "minuto_limite_inferior_mais_1", "minuto_limite", Fraction(9, 11), fm.EPOCA + 1, 48,
        "Um minuto após a época (delta = 1)"))
    casos.append(_caso_valido(
        "minuto_limite_superior_menos_1", "minuto_limite", Fraction(9, 11), MAX_MINUTO - 1, 48,
        "Um minuto antes do limite superior (delta = 4.194.302)"))
    casos.append(_caso_valido(
        "minuto_limite_superior_exato", "minuto_limite", Fraction(9, 11), MAX_MINUTO, 48,
        "Minuto máximo representável em 22 bits (delta = 4.194.303, 2034-11-21T17:03Z)"))
    casos.append(_caso_codificar_recusado(
        "minuto_antes_da_epoca_recusado", "minuto_limite", Fraction(9, 11), fm.EPOCA - 1, 48,
        "Minuto anterior à época (EPOCA - 1) deve ser recusado"))
    casos.append(_caso_codificar_recusado(
        "minuto_acima_do_maximo_recusado", "minuto_limite", Fraction(9, 11), MAX_MINUTO + 1, 48,
        "Minuto acima de 22 bits (EPOCA + 2^22) deve ser recusado"))
    return casos


def _um_erro() -> List[Dict[str, Any]]:
    """1 símbolo errado que deve ser corrigido (15 casos: todas as 15 posições)."""
    casos: List[Dict[str, Any]] = []
    mascaras_1_erro = [1, 2, 3, 4, 5, 7, 6, 8, 10, 11, 12, 13, 14, 15, 9]
    for pos, mascara in enumerate(mascaras_1_erro):
        parte = "paridade RS" if pos >= 13 else ("CRC" if pos >= 9 else "dados")
        casos.append(_caso_decodificar_corrigido(
            f"um_erro_pos_{pos:02d}", BASE, pos, mascara,
            f"1 símbolo errado na posição {pos} ({parte}), máscara XOR {mascara}"))
    return casos


def _dois_erros() -> List[Dict[str, Any]]:
    """2 símbolos errados que devem ser recusados (12 casos)."""
    casos: List[Dict[str, Any]] = []
    pares_2_erros = [
        ("dois_erros_s0_zero_0_1", (0, 5), (1, 5), "Mesma máscara em 0 e 1 (S0 = 0, S1 != 0)"),
        ("dois_erros_s0_zero_4_10", (4, 12), (10, 12), "Mesma máscara em 4 e 10 (S0 = 0, S1 != 0)"),
        ("dois_erros_s0_zero_paridade", (13, 9), (14, 9), "Mesma máscara nas duas paridades (S0 = 0, S1 != 0)"),
        ("dois_erros_s1_zero_0_1", (0, 2), (1, 1), "Combinação com S1 = 0, S0 != 0 nas posições 0 e 1"),
        ("dois_erros_s1_zero_2_5", (2, 8), (5, 1), "Combinação com S1 = 0, S0 != 0 nas posições 2 e 5"),
        ("dois_erros_s1_zero_12_14", (12, 4), (14, 1), "Combinação com S1 = 0, S0 != 0 em CRC e paridade"),
        ("dois_erros_crc_pega_0_2", (0, 1), (2, 3), "Dois erros em dados (S0 != 0, S1 != 0), recusado pelo CRC"),
        ("dois_erros_crc_pega_3_8", (3, 7), (8, 11), "Dois erros em dados (S0 != 0, S1 != 0), recusado pelo CRC"),
        ("dois_erros_crc_pega_5_11", (5, 6), (11, 14), "Erro em dado e CRC (S0 != 0, S1 != 0), recusado pelo CRC"),
        ("dois_erros_crc_pega_9_12", (9, 4), (12, 9), "Dois erros no CRC (S0 != 0, S1 != 0), recusado pelo CRC"),
        ("dois_erros_crc_pega_1_13", (1, 15), (13, 2), "Erro em dado e paridade p (S0 != 0, S1 != 0), recusado pelo CRC"),
        ("dois_erros_crc_pega_0_14", (0, 10), (14, 6), "Extremos 0 e 14 (S0 != 0, S1 != 0), recusado pelo CRC"),
    ]
    for nome, (p1, m1), (p2, m2), desc in pares_2_erros:
        ruim = fm.codificar(BASE)
        ruim[p1] ^= m1
        ruim[p2] ^= m2
        casos.append(_caso_decodificar_recusado(
            nome, "dois_erros_recusados", ruim, desc,
            {"posicoes_erro": [p1, p2], "mascaras_xor": [m1, m2]}))
    return casos


def _crc_invalidos() -> List[Dict[str, Any]]:
    """CRC inválido com paridade RS válida (8 casos)."""
    casos: List[Dict[str, Any]] = []
    base_cod14 = fm.RAZOES.index(BASE.razao) * fm.VALORES + BASE.passo
    base_delta22 = BASE.minuto_unix - fm.EPOCA
    base_corpo = fm._bits(base_cod14, 14) + fm._bits(base_delta22, fm.BITS_MINUTO)
    base_crc = v1.crc16(base_corpo)

    casos.append(_caso_decodificar_recusado(
        "crc_invalido_lsb", "crc_invalido",
        _montar_bruto(base_cod14, base_delta22, base_crc ^ 0x0001),
        "Bit menos significativo do CRC invertido, paridade RS recalculada"))
    casos.append(_caso_decodificar_recusado(
        "crc_invalido_msb", "crc_invalido",
        _montar_bruto(base_cod14, base_delta22, base_crc ^ 0x8000),
        "Bit mais significativo do CRC invertido, paridade RS recalculada"))
    casos.append(_caso_decodificar_recusado(
        "crc_invalido_invertido", "crc_invalido",
        _montar_bruto(base_cod14, base_delta22, base_crc ^ 0xFFFF),
        "Todos os 16 bits do CRC invertidos, paridade RS recalculada"))
    casos.append(_caso_decodificar_recusado(
        "crc_invalido_zerado", "crc_invalido",
        _montar_bruto(base_cod14, base_delta22, 0x0000),
        "CRC zerado (0x0000) com paridade RS válida"))
    casos.append(_caso_decodificar_recusado(
        "crc_invalido_codigo_alterado", "crc_invalido",
        _montar_bruto(base_cod14 ^ 1, base_delta22, base_crc),
        "Campo de 14 bits alterado em 1 bit mantendo CRC original e RS válido"))
    casos.append(_caso_decodificar_recusado(
        "crc_invalido_minuto_alterado", "crc_invalido",
        _montar_bruto(base_cod14, base_delta22 ^ 1, base_crc),
        "Minuto alterado em 1 bit mantendo CRC original e RS válido"))
    crc_ruim_com_erro_rs = _montar_bruto(base_cod14, base_delta22, base_crc ^ 0x00FF)
    crc_ruim_com_erro_rs[7] ^= 5
    casos.append(_caso_decodificar_recusado(
        "crc_invalido_apos_correcao_rs", "crc_invalido",
        crc_ruim_com_erro_rs,
        "CRC inválido com 1 erro RS: correção RS recupera payload ainda com CRC errado"))
    casos.append(_caso_decodificar_recusado(
        "crc_invalido_tudo_zero", "crc_invalido",
        [0] * 15,
        "Quadro todo zerado (síndromes RS nulas, mas CRC de 36 zeros não é zero)"))
    return casos


def _reservados() -> List[Dict[str, Any]]:
    """Códigos reservados no campo de 14 bits: 12.879 a 16.383 (8 casos)."""
    casos: List[Dict[str, Any]] = []
    reservados = [
        ("reservado_12879_inicio", 12879, 0, "Primeiro código reservado (12.879, índice 159, passo 0)"),
        ("reservado_12880", 12880, 30840, "Código reservado 12.880 (índice 159, passo 1)"),
        ("reservado_12959", 12959, 30840, "Código reservado 12.959 (índice 159, passo 80)"),
        ("reservado_12960", 12960, 100000, "Código reservado 12.960 (índice 160, passo 0)"),
        ("reservado_14000", 14000, 2000000, "Código reservado no meio da faixa (14.000)"),
        ("reservado_16382", 16382, (1 << fm.BITS_MINUTO) - 2, "Penúltimo código reservado (16.382)"),
        ("reservado_16383_fim", 16383, (1 << fm.BITS_MINUTO) - 1, "Último código reservado (16.383, todos os 14 bits em 1)"),
    ]
    for nome, cod14, delta22, desc in reservados:
        casos.append(_caso_decodificar_recusado(
            nome, "codigo_reservado", _montar_bruto(cod14, delta22), desc,
            {"codigo_14_bits": cod14, "delta_minuto": delta22}))

    res_com_erro = _montar_bruto(12879, 30840)
    res_com_erro[2] ^= 11
    casos.append(_caso_decodificar_recusado(
        "reservado_12879_apos_correcao_rs", "codigo_reservado", res_com_erro,
        "Código reservado 12.879 com 1 erro RS: mesmo após correção RS e CRC válido, deve ser recusado",
        {"codigo_14_bits": 12879, "delta_minuto": 30840, "posicao_erro": 2, "mascara_xor": 11}))
    return casos


def _audio() -> List[Dict[str, Any]]:
    """Áudio: pontos de controle com tolerância declarada, nos 2 perfis."""
    # SBRJ temperatura: galho (4/5, 5/6), valor 28 °C (passo 48) -> pos = 0.58
    razao_valor_sbrj = (4 / 5) + ((5 / 6) - (4 / 5)) * (0.10 + 0.80 * (48 / 80))

    indices_padrao = [
        (0, "varredura_inicio"),
        (72, "varredura_rampa_subida"),
        (1000, "varredura_corpo_1"),
        (4800, "varredura_meio"),
        (9528, "varredura_rampa_descida"),
        (9599, "varredura_fim"),
        (9600, "pausa_inicio"),
        (10080, "pausa_meio"),
        (10559, "pausa_fim"),
        (10560, "piloto_inicio"),
        (10635, "piloto_rampa_subida"),
        (12965, "piloto_corpo"),
        (15359, "piloto_fim"),
        (15360, "simbolo_00_inicio"),
        (15435, "simbolo_00_rampa"),
        (16773, "simbolo_00_corpo"),
        (29440 + 700, "simbolo_05_corpo"),
        (49152 + 700, "simbolo_12_corpo"),
        (54784 + 700, "simbolo_14_corpo"),
        (57599, "quadro_fim"),
    ]
    indices_com_tom = [
        (0, "varredura_inicio"),
        (72, "varredura_rampa_subida"),
        (4800, "varredura_meio"),
        (9600, "pausa_inicio"),
        (10635, "piloto_rampa_subida"),
        (12965, "piloto_corpo"),
        (15360, "tom_valor_inicio"),
        (15435, "tom_valor_rampa_subida"),
        (20166, "tom_valor_corpo"),
        (24886, "tom_valor_rampa_descida"),
        (24959, "tom_valor_fim"),
        (24960, "simbolo_00_inicio"),
        (24960 + 75, "simbolo_00_rampa"),
        (24960 + 1005, "simbolo_00_corpo"),
        (24960 + 5 * 2176 + 1006, "simbolo_05_corpo"),
        (24960 + 12 * 2176 + 1005, "simbolo_12_corpo"),
        (24960 + 14 * 2176 + 1005, "simbolo_14_corpo"),
        (57599, "quadro_fim"),
    ]

    return [
        _pontos_audio(BASE, razao_valor_sbrj, False, indices_padrao),
        _pontos_audio(BASE, razao_valor_sbrj, True, indices_com_tom),
    ]


def construir_vetores() -> Dict[str, Any]:
    casos = [*_validos(), *_extremos(), *_minutos_limite(), *_um_erro(), *_dois_erros(), *_crc_invalidos(), *_reservados()]
    return {
        "especificacao": "spec/elo-v2.md",
        "versao_formato": "elo-v2",
        "gerador": "spec/vetores/gerar_vetores.py",
        "parametros": {
            "taxa_hz": v1.TAXA,
            "f0_hz": v1.F0,
            "n_dados": fm.N_DADOS,
            "n_paridade": fm.N_PARIDADE,
            "n_simbolos": fm.N_SIMBOLOS,
            "valores": fm.VALORES,
            "epoca_minuto_unix": fm.EPOCA,
            "bits_minuto": fm.BITS_MINUTO,
            "codigo_reservado_inicio": len(fm.RAZOES) * fm.VALORES,
            "codigo_reservado_fim": (1 << 14) - 1,
            "crc16_check_123456789": "0x29B1",
        },
        "total_casos_simbolicos": len(casos),
        "casos": casos,
        "audio": {
            "metodo": "pontos_de_controle_com_tolerancia",
            "justificativa": (
                "Funções trigonométricas em ponto flutuante (sin/cos) podem variar em alguns "
                "ULPs entre versões do NumPy, bibliotecas matemáticas e arquiteturas; pontos "
                "de controle com tolerância declarada validam a forma de onda sem fragilidade "
                "de hash binário."
            ),
            "tolerancia_padrao_float64": TOLERANCIA_AUDIO,
            "perfis": _audio(),
        },
    }


def serializar(dados: Dict[str, Any]) -> str:
    return json.dumps(dados, ensure_ascii=False, indent=2) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--verificar", action="store_true",
                    help="falha com código 1 se spec/vetores/elo-v2.json divergir do gerado")
    ap.add_argument("--saida", type=Path, default=ARQUIVO_SAIDA)
    args = ap.parse_args()

    gerado = serializar(construir_vetores())
    if args.verificar:
        if not args.saida.exists():
            print(f"arquivo ausente: {args.saida}", file=sys.stderr)
            return 1
        atual = args.saida.read_text(encoding="utf-8")
        if atual != gerado:
            print(f"{args.saida} diverge do gerado pelo Python", file=sys.stderr)
            return 1
        print(f"OK: {args.saida} confere exatamente com o Python.")
        return 0

    args.saida.write_text(gerado, encoding="utf-8")
    print(f"Gerado {args.saida} ({len(gerado)} bytes).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
