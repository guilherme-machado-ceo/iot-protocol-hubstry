"""Nautam IoT Protocol — Interactive Dashboard (Executive Edition).

Streamlit dashboard that executes the real HALE + HPG pipeline
and visualizes harmonic protocol operations.

Includes executive-friendly explanations for C-level / government audiences.

Usage:
    cd iot-protocol-hubstry
    streamlit run dashboard.py

Opens at http://localhost:8501
"""

import numpy as np
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

import dados_reais
from hale_core.hale_equation import HALEPipeline
from hale_core.psi_functions import psi1, psi2, psi3, psi4
from hpg_core.omnigrid import cardinality_hn, omnigrid_2d
from hpg_core.hpm_config import get_channel_table
from hpg_core.signal_processing import generate_composite_signal

# ─── Page Config ─────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="Nautam IoT Protocol — Dashboard",
    page_icon="🌊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── Custom CSS ───────────────────────────────────────────────────────────────

st.markdown("""
<style>
    .metric-card {
        background: linear-gradient(135deg, #0a0f1a 0%, #1a1040 100%);
        border: 1px solid #2a2a5a;
        border-radius: 12px;
        padding: 16px;
        text-align: center;
    }
    .metric-value {
        font-size: 2rem;
        font-weight: bold;
        color: #00ffff;
    }
    .metric-label {
        font-size: 0.85rem;
        color: #8888aa;
        margin-top: 4px;
    }
    div[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0a0f1a 0%, #0d1a2a 100%);
    }
    .section-header {
        font-size: 1.5rem;
        font-weight: bold;
        color: #00ffff;
        border-bottom: 2px solid #00ffff;
        padding-bottom: 8px;
        margin-bottom: 16px;
    }
    .exec-box {
        background: #000000;
        border-left: 4px solid #00ffff;
        border-radius: 0 12px 12px 0;
        padding: 16px 20px;
        margin: 8px 0 16px 0;
        color: #ffffff;
        font-size: 0.95rem;
        line-height: 1.6;
    }
    .exec-box strong {
        color: #00ffff;
    }
</style>
""", unsafe_allow_html=True)

# ─── Dados reais ──────────────────────────────────────────────────────────────

FONTES = {
    "⚡ Energia — ONS (Brasil)": ("ons", dados_reais.ler_ons),
    "🚌 Ônibus, linha 483 — SMTR (Rio de Janeiro)": ("smtr", dados_reais.ler_smtr),
}


# Falha levanta exceção e não fica em cache: a próxima visita tenta de novo.
@st.cache_data(ttl=60, show_spinner="Lendo a fonte pública...")
def ler_fonte(nome):
    return FONTES[nome][1]()


# ─── Sidebar ─────────────────────────────────────────────────────────────────

with st.sidebar:
    st.image("https://img.shields.io/badge/by-Hubstry%20Deep%20Tech-0E8A7A.svg", width=200)
    st.markdown("## Nautam IoT Protocol")
    st.markdown("---")
    st.markdown("**Dashboard POC** — executa o pipeline real HALE + HPG.")

    st.markdown("---")
    st.markdown("### Navegação / Navigation")
    page = st.radio(
        "Seção",
        [
            "📊 Visão Geral",
            "🎵 HALE Pipeline",
            "📟 Omnigrid 2D",
            "📡 Sinal com dados reais",
        ],
    )

    st.markdown("---")
    st.markdown("### Parâmetros Globais / Global Parameters")
    global_f0 = st.number_input(
        "Frequência Fundamental f₀ (Hz)",
        min_value=100.0,
        max_value=100000.0,
        value=16384.0,
        step=1.0,
        key="global_f0",
    )
    global_N = st.slider("Denominador Máximo N", 2, 64, 16, key="global_N")

    st.markdown("---")

    # ── Para Decisores ──
    st.markdown("### 📋 Resumo Executivo")
    st.markdown(
        """
<div style='background: linear-gradient(135deg, #0d2137 0%, #0a1628 100%);
border-left: 4px solid #00ffff; border-radius: 0 12px 12px 0;
padding: 12px 16px; font-size: 0.92rem; color: #ffffff;'>
<strong style='color: #00ffff;'>O que é este dashboard?</strong><br><br>
Este painel é um <strong>POC</strong> que executa a <strong>matemática real</strong>
do protocolo Nautam — as fórmulas publicadas nos papers científicos.
Os dados vêm de fontes públicas oficiais: ONS (energia) e SMTR (ônibus do Rio).
O canal de transmissão é emulado em software.<br><br>
Navegue pelas seções para ver cada camada do protocolo em ação:
endereçamento, canais e sinal digital.
</div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("---")
    st.markdown(
        "<small style='color: #999;'>"
        "DOI: [10.5281/zenodo.18901934](https://doi.org/10.5281/zenodo.18901934) | "
        "DOI: [10.5281/zenodo.19056387](https://doi.org/10.5281/zenodo.19056387)"
        "</small>",
        unsafe_allow_html=True,
    )

# ─── Main Content ─────────────────────────────────────────────────────────────

st.title("🌊 Nautam IoT Protocol — Dashboard")
st.caption("HALE + HPG Framework | Pipeline real em Python")
st.markdown(
    "<div class='exec-box'>"
    "<strong>Contexto:</strong> Este dashboard é um <strong>POC (Proof of Concept)</strong> "
    "que executa a <strong>matemática real</strong> do protocolo Nautam — as mesmas fórmulas "
    "publicadas nos papers científicos (DOI: 18901934, 19056387). As leituras da "
    "seção de sinal são reais, publicadas pelo ONS e pela SMTR. O canal é emulado em software; "
    "rádio, alcance e energia não foram medidos. / "
    "This dashboard is a <strong>POC (Proof of Concept)</strong> that executes the "
    "<strong>real mathematics</strong> of the Nautam protocol — the same formulas published "
    "in the scientific papers deposited on Zenodo (DOI: 18901934, 19056387). Readings in the signal section "
    "are real, published by ONS and SMTR. The channel is emulated in software; radio, range and energy were not measured."
    "</div>",
    unsafe_allow_html=True,
)

# ═══════════════════════════════════════════════════════════════════════════════
# PAGE 0: Overview
# ═══════════════════════════════════════════════════════════════════════════════

def pagina_visao_geral():
    st.header("Visão Geral do Protocolo / Protocol Overview")

    with st.expander("📖 O que esta seção mostra? / What does this section show?"):
        st.markdown(
            """
**PT-BR:** Visão geral do protocolo Nautam. As métricas mostram a capacidade
de endereçamento e comunicação do protocolo. **Canais H_N** são as
razões harmônicas disponíveis para endereçamento.
**Endereços O_N** dobram essa capacidade usando polaridade (+/-).
**Canais HPM 1.0** são os 12 canais-padrão para implantação inicial.
**f₀** é a frequência mestra que sincroniza toda a rede.

**EN:** Overview of the Nautam protocol. The metrics show the addressing and
communication capacity. **H_N Channels** are the
harmonic ratios available for addressing. **O_N Addresses** double the capacity using polarity.
**HPM 1.0 Channels** are the 12 standard channels for initial deployment.
**f₀** is the master frequency that synchronizes the entire network.
            """
        )

    # Quick metrics
    col1, col2, col3, col4 = st.columns(4)
    cardinality = cardinality_hn(global_N)
    table = get_channel_table()
    t_sync = global_f0 / cardinality if cardinality > 0 else 0

    with col1:
        st.metric("Canais H_N", cardinality)
        st.caption("Slots de comunicação únicos")
    with col2:
        st.metric("Endereços O_N", cardinality * 2)
        st.caption("Capacidade dobrada (polaridade)")
    with col3:
        st.metric("Canais HPM 1.0", len(table))
        st.caption("Canais padrão de implantação")
    with col4:
        st.metric("f₀ (Hz)", f"{global_f0:,.0f}")
        st.caption("Frequência mestra da rede")

    st.markdown("---")

    # Architecture diagram
    st.subheader("Arquitetura — 4 Camadas / Architecture — 4 Layers")

    with st.expander("📖 Como funciona a arquitetura? / How does the architecture work?"):
        st.markdown(
            """
**PT-BR:** O protocolo opera em 4 camadas sobrepostas:
- **L1 — Grid:** Base matemática que gera os endereços para cada dispositivo.
- **L2 — Sinal:** Transforma endereços em sinais físicos (ondas harmônicas).
- **L3 — Endereçamento (HALE):** Pipeline completa de atribuição automática de endereço.
- **L4 — Segurança:** Módulos experimentais no repositório, sem uso neste painel.

**EN:** The protocol operates in 4 stacked layers:
- **L1 — Grid:** Mathematical base generating addresses for each device.
- **L2 — Signal:** Transforms addresses into physical signals (harmonic waves).
- **L3 — Addressing (HALE):** Full automatic address assignment pipeline.
- **L4 — Security:** Experimental modules in the repository, not used in this dashboard.
            """
        )

    layers = [
        {"camada": "L4: HPG-Sec", "nome": "Segurança / Security", "desc": "Módulos experimentais, fora deste painel", "cor": "#ff4444"},
        {"camada": "L3: HALE", "nome": "Endereçamento / Addressing", "desc": "Pipeline f₀ → H → h → ψ → c → M → g", "cor": "#44ff44"},
        {"camada": "L2: HPG Signal", "nome": "Sinal / Signal", "desc": "Sinal Composto s(t), Decodificação FFT, Verificação Espectral", "cor": "#4488ff"},
        {"camada": "L1: HPG Core", "nome": "Grid", "desc": "H_N, O_N, Totiente de Euler, HPM 1.0", "cor": "#ffaa00"},
    ]

    fig_arch = go.Figure()
    for i, layer in enumerate(layers):
        fig_arch.add_trace(go.Bar(
            y=[layer["camada"]],
            x=[1],
            orientation="h",
            marker_color=layer["cor"],
            text=f"  {layer['nome']}: {layer['desc']}",
            textposition="inside",
            textfont=dict(color="white", size=12),
            showlegend=False,
        ))

    fig_arch.update_layout(
        height=200,
        barmode="stack",
        margin=dict(l=20, r=20, t=20, b=20),
        xaxis=dict(visible=False),
        yaxis=dict(autorange="reversed"),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    st.plotly_chart(fig_arch, use_container_width=True)

    st.markdown("---")

    # HPM 1.0 Channel Table
    st.subheader("Tabela de Canais HPM 1.0 / Channel Table")
    st.dataframe(
        table,
        column_config={
            "id": st.column_config.NumberColumn("ID", width="small"),
            "label": st.column_config.TextColumn("Label", width="small"),
            "ratio": st.column_config.TextColumn("Razão a/b"),
            "frequency_hz": st.column_config.NumberColumn("Frequência (Hz)", format="%.1f"),
            "priority": st.column_config.NumberColumn("Prioridade", format="%.4f"),
        },
        hide_index=True,
        use_container_width=True,
    )

    # Mathematical formulas
    st.markdown("---")
    st.subheader("Fórmulas Fundamentais / Core Formulas")
    with st.expander("📖 O que essas fórmulas significam? / What do these formulas mean?"):
        st.markdown(
            """
**PT-BR:**
- **H_N:** O conjunto de todas as frequências harmônicas disponíveis.
  Cada fração a/b representa um slot de comunicação único.
- **|H_N|:** Quantidade total de slots (determinada pela função totiente de Euler).
- **O_N:** Espaço de endereços bidimensional — cada slot tem polaridade positiva
  e negativa, dobrando a capacidade.
- **s(t):** O sinal digital composto — várias leituras representadas ao mesmo
  tempo, uma por canal.
- **P(a/b):** Prioridade de canal — canais mais "baixos" têm maior prioridade.
- **T_sync:** Período de ressincronização — tempo entre realinhamentos.

**EN:**
- **H_N:** The set of all available harmonic frequencies.
  Each fraction a/b represents a unique communication slot.
- **|H_N|:** Total number of slots (determined by Euler's totient function).
- **O_N:** 2D address space — each slot has positive and negative polarity,
  doubling the capacity.
- **s(t):** The composite digital signal — several readings represented at the
  same time, one per channel.
- **P(a/b):** Channel priority — lower channels have higher priority.
- **T_sync:** Resynchronization period — time between realignments.
            """
        )

    col1, col2 = st.columns(2)
    with col1:
        st.code("H_N = { a/b ∈ Q⁺ : gcd(a,b)=1, b≤N, a≤N }", language="text")
        st.code("|H_N| = Σ φ(b)  para b=1..N", language="text")
        st.code("O_N = H_N × {-1, +1}", language="text")
    with col2:
        st.code("s(t) = Σ Aₖ sin(2π(aₖ/bₖ)f₀t + φₖ)", language="text")
        st.code("P(a/b) = 1 / (a + b)", language="text")
        st.code("T_sync = lcm(b₁, b₂, ...) / f₀", language="text")

# ═══════════════════════════════════════════════════════════════════════════════
# PAGE 1: HALE Pipeline
# ═══════════════════════════════════════════════════════════════════════════════

def pagina_hale():
    st.header("Pipeline HALE: f₀ → H → h → ψ → c → M → g")

    st.markdown(
        "<div class='exec-box'>"
        "<strong>Em termos simples / In simple terms:</strong><br>"
        "A Pipeline HALE é o processo de <strong>atribuir automaticamente</strong> "
        "um endereço exclusivo a cada dispositivo IoT conectado. "
        "A frequência mestra (f₀) é dividida matematicamente em subfrequências "
        "harmônicas, cada uma se tornando um canal de comunicação único. "
        "O resultado é um endereço determinístico para cada razão. A coexistência em "
        "rádio ainda não foi medida.<br><br>"
        "The HALE Pipeline is the process of <strong>automatically assigning</strong> "
        "a unique address to every connected IoT device. The master frequency (f₀) "
        "is mathematically divided into harmonic subfrequencies, each becoming a "
        "unique communication channel. Result: a deterministic address "
        "for each ratio. Radio coexistence has not been measured."
        "</div>",
        unsafe_allow_html=True,
    )

    col1, col2 = st.columns([1, 2])

    with col1:
        st.subheader("Parâmetros / Parameters")
        psi_name = st.selectbox(
            "Função ψ",
            ["ψ1: Razão Direta", "ψ2: Totiente", "ψ3: Projeção Trigonométrica", "ψ4: Composta Espectral"],
        )
        psi_map = {
            "ψ1: Razão Direta": psi1,
            "ψ2: Totiente": psi2,
            "ψ3: Projeção Trigonométrica": psi3,
            "ψ4: Composta Espectral": psi4,
        }
        selected_psi = psi_map[psi_name]

        divisors = st.multiselect(
            "Filtrar por divisores b (vazio = todos)",
            options=list(range(1, global_N + 1)),
            default=[],
        )

        run_btn = st.button("▶ Executar Pipeline", type="primary", use_container_width=True)

    if run_btn:
        pipeline = HALEPipeline(
            f0=global_f0,
            max_denominator=global_N,
            psi_function=selected_psi,
        )
        result = pipeline.execute(divisors=divisors if divisors else None)

        with col2:
            # Metrics
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("H_N |Canais|", result.grid_size)
            c2.metric("O_N |Endereços|", result.omnigrid_size)
            c3.metric("T_sync (ms)", f"{result.resync_period * 1000:.4f}")
            c4.metric("Cardinalidade", result.cardinality)

            st.caption(
                "Canais = razões harmônicas do conjunto. "
                "Endereços = total de posições únicas na grade. "
                "T_sync = tempo de alinhamento periódico."
            )

            # Pipeline steps visualization
            st.subheader("Etapas do Pipeline / Pipeline Steps")
            steps = [
                ("f₀", f"Frequência Fundamental: {result.f0:,.1f} Hz — o pulso da rede", "#ffaa00"),
                ("H", f"Conjunto H_{global_N}: {result.grid_size} razões racionais únicas — os slots", "#4488ff"),
                ("h", f"Cardinalidade: |H_{global_N}| = {result.cardinality} — total de endereços calculado", "#44ff88"),
                ("ψ", f"Função {psi_name}: mapeamento para endereços numéricos", "#ff44ff"),
                ("c", f"Frequências absolutas: Hz reais de cada canal + prioridades", "#ff8844"),
                ("M", f"Códigos de endereço: hash SHA-256 truncado para identificação", "#88ff44"),
                ("g", f"Grid final: {result.omnigrid_size} endereços bidimensionais prontos", "#00ffff"),
            ]

            for step_id, step_desc, color in steps:
                st.markdown(
                    f"<div style='border-left: 4px solid {color}; "
                    f"padding: 8px 16px; margin: 4px 0; border-radius: 0 8px 8px 0; "
                    f"background: rgba(255,255,255,0.05);'>"
                    f"<strong>{step_id}</strong> → {step_desc}</div>",
                    unsafe_allow_html=True,
                )

            st.markdown("---")

            # Channel grid table
            st.subheader(f"Grid de Canais ({len(result.grid)} canais) / Channel Grid")
            grid_data = [
                {
                    "Razão a/b": str(ch.ratio),
                    "f (Hz)": f"{ch.frequency_hz:,.1f}",
                    "Prioridade": f"{ch.priority:.4f}",
                    "ψ(a/b)": f"{ch.psi_value:.6f}",
                    "Endereço": ch.address_code,
                }
                for ch in result.grid
            ]
            st.dataframe(grid_data, hide_index=True, use_container_width=True)

            # Frequency distribution chart
            if result.grid:
                freqs = [ch.frequency_hz for ch in result.grid]
                ratios = [str(ch.ratio) for ch in result.grid]

                fig = px.bar(
                    x=ratios,
                    y=freqs,
                    title="Distribuição de Frequências por Canal / Frequency Distribution",
                    labels={"x": "Razão a/b", "y": "Frequência (Hz)"},
                )
                fig.update_traces(marker_color="#00ffff")
                fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
                st.plotly_chart(fig, use_container_width=True)

# ═══════════════════════════════════════════════════════════════════════════════
# PAGE 2: Omnigrid 2D
# ═══════════════════════════════════════════════════════════════════════════════

def pagina_omnigrid():
    st.header("Omnigrid 2D: O_N = H_N × {-1, +1}")

    st.markdown(
        "<div class='exec-box'>"
        "<strong>Em termos simples / In simple terms:</strong><br>"
        "O Omnigrid é o espaço de endereços completo do protocolo. "
        "Se H_N tem 159 razões, o Omnigrid tem 318 — cada razão ganha "
        "uma polaridade positiva (+) e uma negativa (-), como os polos "
        "de um imã. Isso amplia o espaço teórico de endereçamento para 318 "
        "combinações. Essa cardinalidade descreve o espaço matemático de "
        "endereços; não representa, por si só, capacidade simultânea de "
        "comunicação nem quantidade validada de dispositivos.<br><br>"
        "The Omnigrid is the full address space. If H_N has 159 ratios, "
        "O_N has 318 — each ratio gets a positive (+) and negative (-) "
        "polarity. This expands the theoretical address space to 318 "
        "combinations; it does not, by itself, represent simultaneous "
        "communication capacity or a validated number of devices."
        "</div>",
        unsafe_allow_html=True,
    )

    st.caption(f"N = {global_N} | |O_N| = {cardinality_hn(global_N) * 2} endereços / addresses")

    grid = omnigrid_2d(global_N)

    col1, col2 = st.columns([1, 3])

    with col1:
        st.subheader("Estatísticas / Statistics")
        st.metric("Endereços +1", len([g for g in grid if g["polarity"] == 1]))
        st.caption("Endereços com polaridade positiva")
        st.metric("Endereços -1", len([g for g in grid if g["polarity"] == -1]))
        st.caption("Endereços com polaridade negativa")
        st.metric("Total O_N", len(grid))
        st.caption("Capacidade total de endereçamento")

        st.markdown("---")
        st.subheader("Amostra / Sample")
        sample_size = min(20, len(grid))
        for item in grid[:sample_size]:
            st.code(
                f"{item['address_id']}  f={float(item['ratio'])*global_f0:,.1f} Hz",
                language="text",
            )

    with col2:
        # Scatter plot of the Omnigrid
        x_vals = [float(g["ratio"]) for g in grid]
        y_vals = [g["polarity"] for g in grid]
        colors = ["#00ffff" if p == 1 else "#ff4444" for p in y_vals]
        labels = [g["address_id"] for g in grid]

        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=x_vals,
            y=y_vals,
            mode="markers+text",
            marker=dict(
                color=colors,
                size=8,
                opacity=0.8,
            ),
            text=labels,
            textposition="top center",
            textfont=dict(size=7, color="#ffffff"),
            name="Endereços",
        ))

        fig.update_layout(
            title=f"Omnigrid O_{global_N} ({len(grid)} endereços / addresses)",
            xaxis_title="Razão Harmônica a/b",
            yaxis_title="Polaridade",
            yaxis=dict(tickvals=[-1, 1], ticktext=["-1", "+1"]),
            height=500,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
        )
        st.plotly_chart(fig, use_container_width=True)

# ═══════════════════════════════════════════════════════════════════════════════
# PAGE 3: Signal with real readings (HPM-D48)
# ═══════════════════════════════════════════════════════════════════════════════

# Perfil HPM-D48: todos os 12 canais caem em bins inteiros de 100 Hz.
D48_F0, D48_SR, D48_N = 6000.0, 48000.0, 480
D48_ESCALA = 10 ** (-1 / 20) / 12  # sem saturação do PCM mesmo com os 12 canais no máximo


def transmitir_d48(leituras, snr_db):
    """Codifica as leituras num quadro de 10 ms, aplica o canal emulado e recupera os valores."""
    canais = get_channel_table()[:len(leituras)]
    harmonicos = [
        {"a": c["a"], "b": c["b"], "amplitude": dados_reais.amplitude(l) * D48_ESCALA, "phase": -np.pi * i * (i + 1) / 12}
        for i, (c, l) in enumerate(zip(canais, leituras))
    ]
    t, sinal, _ = generate_composite_signal(D48_F0, harmonicos, D48_N / D48_SR, D48_SR)
    recebido = np.round(sinal * 32767) / 32767  # PCM de 16 bits
    if snr_db is not None:
        sigma = np.sqrt(np.mean(recebido ** 2) / 10 ** (snr_db / 10))
        recebido = recebido + np.random.default_rng(483).normal(0, sigma, D48_N)
    espectro = 2 * np.abs(np.fft.rfft(recebido)) / D48_N / D48_ESCALA
    amplitudes = [float(espectro[round(c["a"] / c["b"] * D48_F0 * D48_N / D48_SR)]) for c in canais]
    linhas = [linha_da_tabela(c, l, a) for c, l, a in zip(canais, leituras, amplitudes)]
    return linhas, t, recebido, amplitudes


def linha_da_tabela(canal, l, amplitude):
    recuperado = dados_reais.valor_de(amplitude, l)
    return {
        "Canal": f"{canal['label']} ({canal['ratio']})",
        "Leitura": l.nome,
        "Publicado": l.valor,
        "Recuperado": recuperado,
        "Erro absoluto": abs(recuperado - l.valor),
        "Unidade": l.unidade,
        "Saturada": "sim" if dados_reais.saturada(l) else "não",
        "Instante (UTC)": l.observado_em.strftime("%d/%m/%Y %H:%M:%S"),
    }


def mostrar_tabela(linhas, leituras, fonte):
    st.dataframe(
        linhas, hide_index=True, use_container_width=True,
        column_config={c: st.column_config.NumberColumn(format="%.3f") for c in ("Publicado", "Recuperado", "Erro absoluto")},
    )
    st.caption(f"Fonte: {dados_reais.ATRIBUICAO[FONTES[fonte][0]]}.")
    if any(map(dados_reais.saturada, leituras)):
        st.warning("Há leitura acima da faixa de transmissão. O excesso não foi transmitido e não pode ser recuperado.")


def mostrar_graficos(linhas, t, recebido, amplitudes):
    fundo = {"height": 300, "paper_bgcolor": "rgba(0,0,0,0)", "plot_bgcolor": "rgba(0,0,0,0)"}
    fig_time = go.Figure(go.Scatter(x=t * 1000, y=recebido, mode="lines", line=dict(color="#00ffff", width=1)))
    fig_time.update_layout(title=f"Quadro digital de 10 ms ({len(linhas)} leituras reais)",
                           xaxis_title="Tempo (ms)", yaxis_title="Amplitude", **fundo)
    st.plotly_chart(fig_time, use_container_width=True)
    fig_fft = go.Figure(go.Bar(x=[x["Canal"] for x in linhas], y=amplitudes, marker_color="#4488ff"))
    fig_fft.update_layout(title="Amplitude recebida por canal", xaxis_title="Canal (razão a/b)",
                          yaxis_title="Amplitude normalizada", **fundo)
    st.plotly_chart(fig_fft, use_container_width=True)


def pagina_sinal():
    st.header("Sinal com dados reais — perfil HPM-D48 / Signal with real data")

    st.markdown(
        "<div class='exec-box'>"
        "<strong>Em termos simples / In simple terms:</strong><br>"
        "Cada leitura pública vira a intensidade de um tom. Os tons são somados num "
        "único sinal digital de 10 ms, e o receptor recupera cada valor a partir dele. "
        "As leituras são reais; o canal é emulado em software.<br><br>"
        "Each public reading becomes the strength of one tone. The tones are added into a "
        "single 10 ms digital signal, and the receiver recovers each value from it. "
        "Readings are real; the channel is emulated in software. "
        "Isto demonstra a codificação dos valores; ainda não é um protocolo completo, "
        "nem há vantagem demonstrada sobre técnicas existentes."
        "</div>",
        unsafe_allow_html=True,
    )

    col1, col2 = st.columns([1, 2])
    with col1:
        fonte = st.radio("Fonte / Source", list(FONTES))
        com_ruido = st.checkbox("Emular ruído no canal / Emulate channel noise", value=False)
        snr_db = st.slider("SNR emulada (Signal-to-Noise Ratio, relação sinal-ruído), em dB", 0, 40, 20, disabled=not com_ruido)
        if st.button("🔄 Atualizar / Refresh"):
            ler_fonte.clear()

    try:
        leituras = ler_fonte(fonte)
    except dados_reais.FonteIndisponivel as e:
        st.error(f"Fonte pública indisponível agora; nenhum valor substituto é exibido. / Source unavailable. ({e})")
        return

    linhas, t, recebido, amplitudes = transmitir_d48(leituras, snr_db if com_ruido else None)
    with col2:
        mostrar_tabela(linhas, leituras, fonte)
        st.caption(f"Canal emulado em software, com ruído gaussiano: SNR de {snr_db} dB, semente fixa 483."
                   if com_ruido else "Canal emulado em software, sem ruído.")
        mostrar_graficos(linhas, t, recebido, amplitudes)


PAGINAS = {
    "📊 Visão Geral": pagina_visao_geral,
    "🎵 HALE Pipeline": pagina_hale,
    "📟 Omnigrid 2D": pagina_omnigrid,
    "📡 Sinal com dados reais": pagina_sinal,
}
PAGINAS[page]()

# ─── Footer ──────────────────────────────────────────────────────────────────

st.markdown("---")
st.markdown(
    "<div style='text-align: center; color: #666; font-size: 0.85rem;'>"
    "<strong>Nautam</strong> by <strong>Hubstry Deep Tech</strong> | "
    "Fundada em 2023 | Brasil<br>"
    "Autor: Guilherme Gonçalves Machado | "
    "ORCID: 0009-0008-1083-0784<br>"
    "DOI: <a href='https://doi.org/10.5281/zenodo.18901934'>10.5281/zenodo.18901934</a> | "
    "DOI: <a href='https://doi.org/10.5281/zenodo.19056387'>10.5281/zenodo.19056387</a>"
    "</div>",
    unsafe_allow_html=True,
)
