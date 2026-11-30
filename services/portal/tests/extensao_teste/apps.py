from django.apps import AppConfig


class ExtensaoTesteConfig(AppConfig):
    """Extensão mínima ligada só na suíte (`config.settings.teste`): o núcleo é testado sem domínio real."""
    name = "tests.extensao_teste"
    label = "extensao_teste"
    extensao = "tests.extensao_teste.extensao.EXTENSAO"
