"""Apoio aos testes do nautam_kit: rodar a linha de comando."""

import contextlib
import io
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from nautam_kit.__main__ import principal  # noqa: E402


def comando(*args):
    """Roda `python3 -m nautam_kit` em outro processo, como um usuário faria."""
    return subprocess.run([sys.executable, "-m", "nautam_kit", *args], cwd=RAIZ, capture_output=True, text=True)


def saida(*args):
    """Roda a linha de comando neste processo e devolve (código de saída, texto)."""
    texto = io.StringIO()
    with contextlib.redirect_stdout(texto), contextlib.redirect_stderr(texto):
        codigo = principal(list(args))
    return codigo, texto.getvalue()
