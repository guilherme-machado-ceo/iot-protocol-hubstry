"""NAUTAM-MATH-01 — investigação matemática independente do Nautam IoT Protocol.

Pacote isolado do núcleo (hale_core, hpg_core, server/src). Não importa nem
altera o núcleo; reproduz as constantes do protocolo de forma independente e
as confronta com o núcleo apenas nos testes de cruzamento.

Módulos:
    constants          — constantes do protocolo (H16, HPM 1.0, HPM-D48)
    m01_fundamentos    — cardinalidade, Omnigrid, razões, prioridade, T_sync
    m02_ortogonalidade — teorema de ortogonalidade do HPM-D48 e limites
    m03_expansao       — condições necessárias e suficientes de uso simultâneo
    m04_escalabilidade — endereçamento, simultaneidade e throughput
    m05_reconstrucao   — quantização, clipping, SNR, resolução, FFT/Goertzel
    m06_benchmark      — benchmark NumPy/CuPy L4 (execução remota obrigatória)
"""

__version__ = "1.0.0"
