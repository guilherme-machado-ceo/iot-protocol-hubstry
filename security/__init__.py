"""HPG-Sec: autenticação, derivação de chaves e verificação de fase do Nautam.

Experimental (TRL 3), sem análise de segurança independente.
"""

from .hsl_auth import Dispositivo, ErroAutenticacao, Hub, Sessao
from .intrusion_detection import IntrusionDetector, IntrusionReport
from .key_rotation import chave_da_epoca, chave_do_dispositivo, hkdf

__all__ = ["Dispositivo", "ErroAutenticacao", "Hub", "IntrusionDetector", "IntrusionReport", "Sessao",
           "chave_da_epoca", "chave_do_dispositivo", "hkdf"]
