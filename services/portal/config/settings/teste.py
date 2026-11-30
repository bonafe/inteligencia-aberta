"""Settings da suíte do núcleo: os de desenvolvimento mais uma extensão de teste (ADR 024).

O núcleo não traz domínio nenhum; para testar o contrato de extensões (piso, vocabulário, regras de
replicação, arquitetura) a suíte liga `tests.extensao_teste`, que só existe aqui.
"""
from .development import *  # noqa: F401,F403
from .development import INSTALLED_APPS

INSTALLED_APPS = [*INSTALLED_APPS, "tests.extensao_teste.apps.ExtensaoTesteConfig"]
