"""A trilha de cada pessoa. A fonte da verdade é o corpo bruto no Garage (`LoteRecebido`); `Ponto` e
`Permanencia` são projeções que `reconstruir_localizacao` refaz. Tudo é filtrado por **organização e
usuário**: outro membro da organização não vê a trilha de ninguém."""

import uuid

from django.db import models

from apps.accounts.models import Organization, TokenDispositivo, User


class DaPessoa(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="+")
    usuario = models.ForeignKey(User, on_delete=models.CASCADE, related_name="+")

    class Meta:
        abstract = True


class LoteRecebido(DaPessoa):
    token = models.ForeignKey(TokenDispositivo, on_delete=models.PROTECT, related_name="+")
    blob_hash = models.CharField(max_length=100)
    caminho = models.CharField(max_length=300)
    pontos = models.PositiveIntegerField(default=0)
    ignorados = models.PositiveIntegerField(default=0)
    #: Instante do ponto mais antigo do lote: de onde as permanências precisam ser refeitas.
    desde = models.DateTimeField(null=True, blank=True)
    processado = models.BooleanField(default=False)
    recebido_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "localizacao_lote"
        ordering = ["-recebido_em"]
        constraints = [models.UniqueConstraint(fields=["tenant", "usuario", "blob_hash"], name="uniq_loc_lote")]


class Ponto(DaPessoa):
    lote = models.ForeignKey(LoteRecebido, on_delete=models.CASCADE, related_name="itens")
    #: `device_id` que o aparelho informa (ou o nome do token).
    aparelho = models.CharField(max_length=80)
    instante = models.DateTimeField()
    lat = models.FloatField()
    lon = models.FloatField()
    precisao = models.FloatField(null=True, blank=True)
    velocidade = models.FloatField(null=True, blank=True)
    movimento = models.CharField(max_length=80, blank=True)

    class Meta:
        db_table = "localizacao_ponto"
        ordering = ["instante"]
        constraints = [models.UniqueConstraint(fields=["tenant", "usuario", "aparelho", "instante"],
                                               name="uniq_loc_ponto")]
        indexes = [models.Index(fields=["tenant", "usuario", "instante"])]


class Permanencia(DaPessoa):
    """Um período em que a pessoa ficou num mesmo lugar (projeção de `Ponto`)."""

    inicio = models.DateTimeField()
    fim = models.DateTimeField()
    lat = models.FloatField()
    lon = models.FloatField()
    pontos = models.PositiveIntegerField()

    class Meta:
        db_table = "localizacao_permanencia"
        ordering = ["inicio"]
        indexes = [models.Index(fields=["tenant", "usuario", "inicio"])]
