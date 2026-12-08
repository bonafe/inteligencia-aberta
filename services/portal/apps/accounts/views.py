from django.apps import apps
from allauth.account.utils import setup_user_email
from django.conf import settings
from django.contrib.auth import get_user_model, login
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from .forms import RegistrationForm
from .membros import PAPEIS_CONCEDIVEIS, ErroMembro, adicionar_membro
from .models import Membership, Organization
from .permissoes import exige_admin, orgs_onde_e_admin
from .services import cadastro_permitido, finalizar_cadastro


def orgs_do_usuario(user):
    """Organizações às quais o usuário pertence (via Membership).

    Fonte única de verdade para isolamento de tenant nas views — usado para
    filtrar querysets de Artifact e afins, garantindo que um usuário nunca
    acesse dado de organização que não é dele.
    """
    return Organization.objects.filter(memberships__user=user)


def registro(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    User = get_user_model()
    # Fechado depois do primeiro usuário: numa instância exposta, estranhos não
    # podem criar conta (e organização) por conta própria. Vale para GET e POST,
    # e também para o cadastro por provedor (ver adapters.py).
    primeiro_usuario = not User.objects.exists()
    if not cadastro_permitido():
        return render(request, "accounts/registro_fechado.html", status=403)
    if request.method == "POST":
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.email = form.cleaned_data["email"]
            user.save()
            # O primeiro usuário vira administrador e todos ganham uma organização só sua
            # (finalizar_cadastro). O risco aceito é operacional: quem sobe o ambiente deve
            # criar sua conta antes de expor a porta do portal (ADR 007).
            finalizar_cadastro(user)
            # O e-mail entra como identidade **não verificada**; o link de confirmação vai por
            # e-mail (ou para o log do portal, se a instância não tem SMTP).
            principal = setup_user_email(request, user, [])
            if principal is not None:
                principal.send_confirmation(request, signup=True)
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            return redirect("dashboard")
    else:
        form = RegistrationForm()
    return render(request, "accounts/registro.html", {"form": form, "primeiro_usuario": primeiro_usuario})


@login_required
def dashboard(request):
    return render(request, "accounts/dashboard.html")


class EntrarView(LoginView):
    """Tela de login. Numa instância **sem nenhum usuário** não há com o que entrar: vai direto
    para o cadastro, onde o primeiro usuário vira o administrador."""

    template_name = "accounts/login.html"

    def get_context_data(self, **kwargs):
        from allauth.mfa import app_settings as mfa

        ctx = super().get_context_data(**kwargs)
        ctx["passkey"] = bool(getattr(mfa, "PASSKEY_LOGIN_ENABLED", False))
        return ctx

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated and not get_user_model().objects.exists():
            return redirect("registro")
        return super().dispatch(request, *args, **kwargs)


@login_required
def membros(request, org_id=None):
    """Quem administra a organização lista os membros e adiciona gente (por nome de usuário), com workspace opcional."""
    from apps.agora.models import Workspace

    if org_id is None:
        primeira = orgs_onde_e_admin(request.user).order_by("name").first()
        if primeira is None:
            return render(request, "accounts/membros.html", {"sem_org": True}, status=403)
        return redirect("membros", org_id=primeira.pk)
    org = get_object_or_404(Organization, pk=org_id)
    exige_admin(request.user, org)

    if request.method == "POST":
        workspace = None
        if request.POST.get("workspace"):
            workspace = Workspace.objects.filter(pk=request.POST["workspace"], organization=org).first()
        try:
            if request.POST.get("workspace") and workspace is None:
                raise ErroMembro("Workspace não encontrado nesta organização.")
            r = adicionar_membro(
                request.user, org, request.POST.get("username", ""), request.POST.get("papel", ""),
                workspace=workspace, papel_workspace=request.POST.get("papel_workspace"),
            )
        except ErroMembro as erro:
            messages.error(request, str(erro))
        else:
            nome = r.usuario.get_username()
            if r.ja_era_membro:
                messages.info(request, f"{nome} já era membro desta organização (papel mantido: {r.membership.get_role_display()}).")
            else:
                messages.success(request, f"{nome} foi adicionado(a) como {r.membership.get_role_display()}.")
            if workspace is not None:
                messages.success(request, f"{nome} tem acesso a “{workspace.title}” como {Workspace.Role(r.workspace_papel).label}.")
        return redirect("membros", org_id=org.pk)

    return render(request, "accounts/membros.html", {
        "org": org,
        "orgs": orgs_onde_e_admin(request.user).order_by("name"),
        "membros": Membership.objects.filter(organization=org).select_related("user").order_by("user__username"),
        "workspaces": Workspace.objects.filter(organization=org, archived_at__isnull=True).order_by("title"),
        "papeis": [(p.value, p.label) for p in PAPEIS_CONCEDIVEIS],
        "papeis_workspace": [(v, l) for v, l in Workspace.Role.choices if v != "owner"],
    })


@login_required
def dispositivos(request):
    """Cada pessoa cria e revoga os tokens dos próprios aparelhos (ADR 025). O token só aparece uma vez."""
    from apps.extensoes import registro

    from . import dispositivos as D
    from .models import TokenDispositivo

    from . import conexoes
    from .models import ConexaoApp

    novo = None
    if request.method == "POST":
        if request.POST.get("sair_de_tudo"):
            conexoes.sair_de_tudo(request.user, request.session.session_key)
            messages.success(request, "Todos os apps foram desconectados e as outras sessões do portal encerradas.")
            return redirect("dispositivos")
        if request.POST.get("desconectar"):
            conexao = get_object_or_404(ConexaoApp, pk=request.POST["desconectar"], user=request.user)
            nome = conexao.cliente_nome
            conexoes.desconectar(conexao)
            messages.success(request, f"“{nome}” foi desconectado.")
            return redirect("dispositivos")
        try:
            if request.POST.get("revogar"):
                token = get_object_or_404(TokenDispositivo, pk=request.POST["revogar"], user=request.user)
                D.revogar(token, request.user)
                messages.success(request, f"Token de “{token.nome}” revogado.")
                return redirect("dispositivos")
            org = get_object_or_404(orgs_do_usuario(request.user), pk=request.POST.get("organizacao"))
            token, segredo = D.criar(request.user, org, request.POST.get("nome", ""), request.POST.get("escopo", ""))
        except D.ErroDispositivo as erro:
            messages.error(request, str(erro))
        else:
            novo = {"token": token, "segredo": segredo,
                    "url": request.build_absolute_uri(reverse("entrada", args=[token.escopo]))}

    return render(request, "accounts/dispositivos.html", {
        "novo": novo,
        "conectados": conexoes.listar(request.user) if apps.is_installed("allauth.idp.oidc") else [],
        "tokens": TokenDispositivo.objects.filter(user=request.user).select_related("organization"),
        "organizacoes": orgs_do_usuario(request.user).order_by("name"),
        "entradas": registro.entradas(),
    })


@login_required
def identidades(request):
    """Minhas identidades (ADR 028): tudo com que a pessoa prova quem é, num lugar só.

    A gestão em si (adicionar e-mail, conectar provedor, cadastrar passkey) é das telas do
    django-allauth em /contas/, que pedem a senha de novo; aqui se lê o conjunto e se leva até lá.
    """
    from allauth.socialaccount.adapter import get_adapter as adapter_social

    from . import identidades as I

    provedores = [
        {"id": p.id, "nome": p.name} for p in adapter_social().list_providers(request)
    ]
    dados = I.listar(request.user)
    return render(request, "accounts/identidades.html", {
        **dados,
        "provedores": provedores,
        "formas": I.formas_de_entrar(request.user),
        "smtp": bool(settings.EMAIL_HOST),
    })
