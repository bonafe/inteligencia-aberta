import uuid
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


class User(AbstractUser):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        db_table = "accounts_user"


class Organization(models.Model):
    class Type(models.TextChoices):
        INDIVIDUAL = "individual", "Individual"
        TEAM = "team", "Equipe"
        INSTITUTIONAL = "institutional", "Institucional"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    slug = models.SlugField(unique=True)
    org_type = models.CharField(max_length=20, choices=Type.choices)
    owner = models.ForeignKey(User, on_delete=models.PROTECT, related_name="owned_organizations")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accounts_organization"

    def __str__(self):
        return self.name


class Membership(models.Model):
    class Role(models.TextChoices):
        OWNER = "owner", "Dono"
        ADMIN = "admin", "Administrador"
        MEMBER = "member", "Membro"
        GUEST = "guest", "Convidado"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="memberships")
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="memberships")
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.MEMBER)
    invited_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="sent_invitations"
    )
    joined_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "accounts_membership"
        unique_together = ("user", "organization")

    def __str__(self):
        return f"{self.user} → {self.organization} ({self.role})"


class TokenDispositivo(models.Model):
    """Credencial de longa duração de um aparelho ou programa que só **envia** dados (ADR 025).

    Vale para uma única entrada (`escopo` = `Entrada.chave` de uma extensão), age em nome de um
    usuário numa organização e não dá acesso a leitura nenhuma. Do token só se guarda o SHA-256.
    Nunca é apagado: revoga-se, e o que ele enviou continua rastreável.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT, related_name="tokens_dispositivo")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="tokens_dispositivo")
    nome = models.CharField(max_length=80)
    escopo = models.CharField(max_length=100)
    token_hash = models.CharField(max_length=64, unique=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    ultimo_uso_em = models.DateTimeField(null=True, blank=True)
    revogado_em = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "accounts_token_dispositivo"
        ordering = ["-criado_em"]

    def __str__(self):
        return f"{self.nome} ({self.escopo})"


class Team(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="teams")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accounts_team"

    def __str__(self):
        return f"{self.organization} / {self.name}"


class ConexaoApp(models.Model):
    """Um app satélite conectado num aparelho (uma concessão OIDC com refresh token; ADR 031)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="apps_conectados")
    grant_id = models.CharField(max_length=100, unique=True)
    cliente_id = models.CharField(max_length=100)
    cliente_nome = models.CharField(max_length=200)
    agente = models.CharField(max_length=200, blank=True)
    #: Hashes dos refresh tokens já trocados: reapresentar um deles derruba a conexão.
    usados = models.JSONField(default=list)
    criada_em = models.DateTimeField(auto_now_add=True)
    usada_em = models.DateTimeField(default=timezone.now)
