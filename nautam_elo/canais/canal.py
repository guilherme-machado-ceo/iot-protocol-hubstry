"""Blocos de canal emulado, todos a 48 kHz. Canal emulado não é teste em campo.

Ordem da cadeia, igual em todos os canais:

    quadro limpo -> sala (eco) -> relógio do receptor -> soma do ruído -> codec -> receptor

Relação sinal-ruído (SNR, do inglês signal-to-noise ratio), definição única:

    SNR = 10 log10( (energia do sinal / N) / potência média do ruído )

* é medida no ponto da soma: na entrada do receptor, depois da sala e antes do codec;
* a energia do sinal é a soma dos quadrados de tudo o que sai da sala, com a
  cauda do eco, antes da troca de relógio (que a muda em menos de 1%: 0,04 dB);
* N é o tamanho do quadro limpo de referência da versão 1 (1,2 s mais 20 ms de
  silêncio de cada lado: 59.520 amostras). É a conta dos números já publicados;
* a potência do ruído é a média dos quadrados em toda a banda de 0 a 24 kHz, sem
  filtro nem ponderação. O ruído gaussiano entra com a variância nominal; o
  gravado, que só tem energia até 8 kHz, com a potência do trecho usado.

A soma é feita em escada.chegar; a energia e o ruído vêm de escada.preparar.

Só NumPy. O codec Opus é a biblioteca libopus (licença BSD de 3 cláusulas),
chamada por ctypes; se ela não estiver instalada, só o canal C5 fica indisponível.
"""

from __future__ import annotations

import ctypes
import ctypes.util
from functools import lru_cache

import numpy as np

from nautam_elo import formato as v1
from nautam_elo.comparar import esticar

TAXA = v1.TAXA


def reamostrar(x: np.ndarray, de: int, para: int) -> np.ndarray:
    """Muda a taxa por FFT (transformada rápida de Fourier), sem criar nada acima da banda original."""
    n = int(round(len(x) * para / de))
    return np.fft.irfft(np.fft.rfft(x), n) * (n / len(x))


def passar(x: np.ndarray, h: np.ndarray) -> np.ndarray:
    """Convolução do sinal com a resposta ao impulso da sala."""
    n = len(x) + len(h) - 1
    m = 1 << int(np.ceil(np.log2(n)))
    return np.fft.irfft(np.fft.rfft(x, m) * np.fft.rfft(h, m), m)[:n]


def eco_sintetico(rt60: float, semente: list, direto_db: float = 0.0) -> np.ndarray:
    """Caminho direto mais cauda de ruído que cai 60 dB em `rt60` segundos.

    `direto_db` é a energia do caminho direto sobre a da cauda (0 dB: iguais).
    """
    n = int(rt60 * TAXA)
    t = np.arange(n) / TAXA
    cauda = np.random.default_rng(semente).standard_normal(n) * 10 ** (-3 * t / rt60)
    cauda[:int(0.002 * TAXA)] = 0.0                      # a primeira reflexão chega 2 ms depois
    h = cauda / np.sqrt(np.sum(cauda ** 2)) * 10 ** (-direto_db / 20)
    h[0] = 1.0
    return h


def sala_medida(h: np.ndarray, taxa: int, maximo_s: float = 1.2) -> np.ndarray:
    """Resposta medida, levada a 48 kHz. Começa 2 ms antes do pico e dura no máximo `maximo_s`."""
    pico = int(np.argmax(np.abs(h)))
    h = h[max(0, pico - int(0.002 * taxa)):pico + int(maximo_s * taxa)].copy()
    fim = min(len(h), int(0.005 * taxa))
    h[-fim:] *= np.linspace(1, 0, fim)                    # o corte da cauda não vira estalo
    return reamostrar(np.concatenate([h, np.zeros(len(h) // 8)]), taxa, TAXA)[:len(h) * TAXA // taxa]


def atraso(h: np.ndarray) -> int:
    """Amostra da primeira chegada: é onde o receptor deve achar o início.

    É o pico dos primeiros 5 ms a partir do ponto em que a resposta passa de metade
    do seu máximo. Em sala grande, uma reflexão pode ser mais forte que o caminho direto.
    """
    a = np.abs(h)
    primeiro = int(np.argmax(a >= 0.5 * a.max()))
    return primeiro + int(np.argmax(a[primeiro:primeiro + int(0.005 * TAXA)]))


def trecho_de_ruido(gravacao: np.ndarray, taxa: int, n: int, semente: list) -> np.ndarray:
    """`n` amostras a 48 kHz de um ponto sorteado da gravação (repetida, se for curta)."""
    precisa = int(np.ceil(n * taxa / TAXA)) + 2
    longa = np.tile(gravacao, int(np.ceil(precisa / len(gravacao))) + 1)
    sorteio, minimo = np.random.default_rng(semente), 0.01 * np.mean(gravacao ** 2)
    for _ in range(50):                                  # evita trecho de silêncio: nele não há ruído a medir
        inicio = int(sorteio.integers(len(gravacao)))
        if np.mean(longa[inicio:inicio + precisa] ** 2) >= minimo:
            break
    return reamostrar(longa[inicio:inicio + precisa], taxa, TAXA)[:n]


# --- Codec de voz Opus, pela biblioteca libopus --------------------------------------

@lru_cache(maxsize=1)
def _libopus() -> ctypes.CDLL:
    caminho = ctypes.util.find_library("opus")
    if caminho is None:
        raise OSError("libopus não encontrada: o canal com codec fica indisponível")
    lib = ctypes.CDLL(caminho)
    lib.opus_encoder_create.restype = lib.opus_decoder_create.restype = ctypes.c_void_p
    lib.opus_get_version_string.restype = ctypes.c_char_p
    lib.opus_encode.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_int]
    lib.opus_decode.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p,
                                ctypes.c_int, ctypes.c_int]
    lib.opus_encoder_destroy.argtypes = lib.opus_decoder_destroy.argtypes = [ctypes.c_void_p]
    return lib


def versao_opus() -> str:
    return _libopus().opus_get_version_string().decode()


_VOZ, _FIXAR_TAXA, _LER_ATRASO, _LER_BANDA = 2048, 4002, 4027, 4009   # constantes de opus_defines.h
_BLOCO = 960                                                          # 20 ms
NIVEL_OPUS = 0.1                                                      # valor eficaz na entrada do codec


def opus(sinal: np.ndarray, kbps: int) -> np.ndarray:
    """Codifica e decodifica em modo de voz, a 48 kHz e um canal. Devolve o áudio já alinhado."""
    lib, erro = _libopus(), ctypes.c_int()
    cod = ctypes.c_void_p(lib.opus_encoder_create(TAXA, 1, _VOZ, ctypes.byref(erro)))
    dec = ctypes.c_void_p(lib.opus_decoder_create(TAXA, 1, ctypes.byref(erro)))
    try:
        lib.opus_encoder_ctl(cod, _FIXAR_TAXA, ctypes.c_int(kbps * 1000))
        espera = ctypes.c_int()
        lib.opus_encoder_ctl(cod, _LER_ATRASO, ctypes.byref(espera))
        ganho = NIVEL_OPUS / np.sqrt(np.mean(sinal ** 2))
        n = -(-(len(sinal) + espera.value) // _BLOCO) * _BLOCO
        entrada = np.zeros(n, dtype=np.int16)
        entrada[:len(sinal)] = np.round(np.clip(sinal * ganho, -1, 1) * 32767)
        saida, pacote = np.zeros(n, dtype=np.int16), ctypes.create_string_buffer(4000)
        for i in range(0, n, _BLOCO):
            tam = lib.opus_encode(cod, entrada[i:i + _BLOCO].ctypes.data, _BLOCO, pacote, len(pacote))
            lido = lib.opus_decode(dec, pacote, tam, saida[i:i + _BLOCO].ctypes.data, _BLOCO, 0)
            if tam < 0 or lido != _BLOCO:
                raise OSError("falha no codec Opus")
        return saida[espera.value:espera.value + len(sinal)] / 32767 / ganho
    finally:
        lib.opus_encoder_destroy(cod)
        lib.opus_decoder_destroy(dec)


__all__ = ["TAXA", "atraso", "eco_sintetico", "esticar", "opus", "passar", "reamostrar", "sala_medida",
           "trecho_de_ruido", "versao_opus"]
