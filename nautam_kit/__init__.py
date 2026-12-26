"""nautam_kit: dispositivos virtuais de uma loja que se autenticam e trocam mensagens rastreáveis.

Só software e só biblioteca padrão. Valores virtuais de exemplo. Experimental (TRL 3).
"""

from .enderecos import ErroPlano, Plano, carregar_plano, identificar, montar, plano_para
from .loja import AVISO, Loja, RelogioVirtual, Resultado, rodar_cenario
from .meio import Meio, MeioMemoria, Quadro
from .senml import para_senml
from .trilha import Laudo, Trilha, compromisso, verificar

__all__ = ["AVISO", "ErroPlano", "Laudo", "Loja", "Meio", "MeioMemoria", "Plano", "Quadro", "RelogioVirtual",
           "Resultado", "Trilha", "carregar_plano", "compromisso", "identificar", "montar", "para_senml",
           "plano_para", "rodar_cenario", "verificar"]
