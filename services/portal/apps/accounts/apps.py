from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.accounts"
    label = "accounts"
    verbose_name = "Contas e Organizações"

    def ready(self):
        from .identidades import conectar_sinais

        conectar_sinais()
