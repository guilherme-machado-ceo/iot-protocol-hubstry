"""Constantes do protocolo Nautam, reproduzidas de forma independente.

Fontes espelhadas (somente leitura, sem importação):
    - Hale Harmonic Addressing Engine (HALE) e Harmonic Protocol Grid (HPG):
      hale_core/hale_equation.py, hpg_core/omnigrid.py, hpg_core/hpm_config.py
    - Núcleo TypeScript em produção: server/src/protocol/h16.ts
    - Perfil digital: server/src/live/protocolo.ts (HPM-D48)
    - Plano digital: docs/planos/plano-nautam-digital-2026-11-03.md
    - Decisão congelada: .kiro/steering/hubstry-condicoes-reais.md
      (H16 = 159, definição retangular 1 <= a, b <= 16, mdc(a, b) = 1)

Toda constante traz o valor exato e a origem, para que a investigação não
dependa de estado mutável do núcleo.
"""

from __future__ import annotations

from fractions import Fraction

# ---------------------------------------------------------------------------
# H16 — conjunto de razões harmônicas (definição retangular, decisão D2)
# ---------------------------------------------------------------------------
H_N = 16  # numerador e denominador em [1, 16]

# ---------------------------------------------------------------------------
# HPM 1.0 — tabela de 12 canais (id, a, b, rotulo)
# Idêntica a hpm_config.py::_CHANNEL_DEFS e h16.ts::HPM10_DEFS.
# ---------------------------------------------------------------------------
HPM10_DEFS: tuple[tuple[int, int, int, str], ...] = (
    (1, 1, 1, "CH1"),    # 1/1  — fundamental, relógio mestre
    (2, 2, 1, "CH2"),    # 2/1  — oitava
    (3, 3, 2, "CH3"),    # 3/2  — quinta justa
    (4, 4, 3, "CH4"),    # 4/3  — quarta justa
    (5, 5, 4, "CH5"),    # 5/4  — terça maior
    (6, 3, 1, "CH6"),    # 3/1  — harmônico 3
    (7, 5, 3, "CH7"),    # 5/3  — sexta maior
    (8, 7, 4, "CH8"),    # 7/4  — sétima harmônica
    (9, 7, 5, "CH9"),    # 7/5  — tritono
    (10, 8, 5, "CH10"),  # 8/5  — sexta menor
    (11, 5, 2, "CH11"),  # 5/2  — décima maior
    (12, 7, 3, "CH12"),  # 7/3  — oitava + sétima
)

# Frequência fundamental do HPM 1.0 (16.384 kHz = 16384 Hz).
# Observação: o glossário de .kiro/specs/nautam-live/requirements.md escreve
# "16.384 Hz"; o código usa 16384.0 Hz. Discrepância documentada em
# MATRIZ_DE_EVIDENCIAS.md (item EV-DOC-01).
HPM10_F0 = 16384.0

# ---------------------------------------------------------------------------
# HPM-D48 — perfil digital coerente (Entrega 1 do plano digital)
# Igual a server/src/live/protocolo.ts::QUADRO e DF.
# ---------------------------------------------------------------------------
D48_F0 = 6000.0      # Hz
D48_FS = 48000.0     # Hz
D48_N = 480          # amostras por quadro
D48_DURACAO = D48_N / D48_FS  # 0.01 s = 10 ms
D48_DF = D48_FS / D48_N       # 100 Hz por bin
D48_NYQUIST = D48_FS / 2.0    # 24000 Hz
D48_PCM_BINS = 16             # PCM de 16 bits
D48_PCM_MAX = 32767

# Fator de escala do quadro: 12 tons de amplitude maxima 1.0 somam no maximo
# 12; 10**(-1/20) = 0.8913 < 1 garante sem clipping por construcao.
# Igual a server/src/live/protocolo.ts::ESCALA_PCM (10 channels at the time;
# aqui 12, como no código: /CANAIS.length com 12 canais).
D48_ESCALA_12 = 10.0 ** (-1.0 / 20.0) / 12

# Fases de Schroeder, igual a protocolo.ts::FASES.
def d48_fases() -> tuple[float, ...]:
    """Fases de Schroeder dos 12 canais: phi_i = -pi * i * (i+1) / 12."""
    n = len(HPM10_DEFS)
    return tuple(-3.141592653589793 * i * (i + 1) / n for i in range(n))


# ---------------------------------------------------------------------------
# Faixas declaradas por parâmetro (protocolo.ts::FAIXAS) — para M05
# ---------------------------------------------------------------------------
FAIXAS: dict[str, dict[str, float | str]] = {
    "pm25": {"unidade": "µg/m³", "min": 0.0, "max": 250.0},
    "pm10": {"unidade": "µg/m³", "min": 0.0, "max": 430.0},
    "o3": {"unidade": "ppm", "min": 0.0, "max": 0.2},
    "no2": {"unidade": "ppm", "min": 0.0, "max": 0.4},
    "carga": {"unidade": "MWmed", "min": 0.0, "max": 110000.0},
    "geracao_hidraulica": {"unidade": "MWmed", "min": 0.0, "max": 80000.0},
    "geracao_eolica": {"unidade": "MWmed", "min": 0.0, "max": 30000.0},
    "geracao_solar": {"unidade": "MWmed", "min": 0.0, "max": 30000.0},
}

AMPLITUDE_MIN = 0.1  # piso da amplitude normalizada (0.1 + 0.9 * x)
LIMIAR_PRESENCA = 0.05  # metade do piso (protocolo.ts::LIMIAR_PRESENCA)
SNR_OPERACIONAL_DB = 20.0  # snrDb da simulação Live (protocolo.ts)


def razoes_hpm() -> list[Fraction]:
    """Razões a/b (Fraction) dos 12 canais HPM 1.0, na ordem da tabela."""
    return [Fraction(a, b) for _, a, b, _ in HPM10_DEFS]


def bins_d48() -> list[int]:
    """Bins inteiros dos 12 canais no perfil HPM-D48: k = 60 * a/b."""
    return [int(Fraction(a, b) * (D48_F0 * D48_N / D48_FS)) for _, a, b, _ in HPM10_DEFS]


__all__ = [
    "H_N",
    "HPM10_DEFS",
    "HPM10_F0",
    "D48_F0",
    "D48_FS",
    "D48_N",
    "D48_DURACAO",
    "D48_DF",
    "D48_NYQUIST",
    "D48_PCM_BINS",
    "D48_PCM_MAX",
    "D48_ESCALA_12",
    "D48_PCM_MAX",
    "d48_fases",
    "FAIXAS",
    "AMPLITUDE_MIN",
    "LIMIAR_PRESENCA",
    "SNR_OPERACIONAL_DB",
    "razoes_hpm",
    "bins_d48",
]
