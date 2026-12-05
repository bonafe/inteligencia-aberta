"""`/localizacao/` e `/localizacao/gastos/`. Cada pessoa vê só a própria trilha; tudo é confidencial, então
cada abertura grava `AuditLog`. Nada sai da instância: sem mapa externo nem geocodificação."""

from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views import View

from apps.accounts.views import orgs_do_usuario
from apps.artifacts.models import AuditLog

from . import cruzamento, permanencias
from .lugares import Caderno
from .models import LoteRecebido, Permanencia, Ponto

POR_PAGINA = 200


def _org(request):
    orgs = orgs_do_usuario(request.user)
    pedida = request.GET.get("organizacao")
    if pedida:
        org = next((o for o in orgs if str(o.pk) == pedida), None)
    else:
        # a organização para onde o aparelho enviou por último; senão, a primeira
        ultimo = LoteRecebido.objects.filter(usuario=request.user, tenant__in=orgs).first()
        org = ultimo.tenant if ultimo else orgs.order_by("name").first()
    if org is None:
        raise Http404("Organização não encontrada.")
    return org


def _auditar(request, org, operacao: str) -> None:
    AuditLog.objects.create(user=request.user, organization=org, operation=operacao, outcome="permitido",
                            reason="tela de localização (confidencial)")


def _contexto(request, org, **extra) -> dict:
    return {"org": org, "organizacoes": list(orgs_do_usuario(request.user).order_by("name")), **extra}


class PermanenciasView(View):
    def get(self, request):
        org = _org(request)
        dela = {"tenant": org, "usuario": request.user}
        permanencias.atualizar(org.pk, request.user.pk)
        caderno = Caderno(org, request.user)
        linhas = []
        for p in Permanencia.objects.filter(**dela).order_by("-inicio")[:POR_PAGINA]:
            lugar = caderno.em(p.lat, p.lon)
            linhas.append({"p": p, "nome": lugar.nome if lugar else "", "dia": timezone.localtime(p.inicio).date()})
        _auditar(request, org, "localizacao.ver_permanencias")
        return render(request, "localizacao/permanencias.html", _contexto(
            request, org, linhas=linhas, ultimo_lote=LoteRecebido.objects.filter(**dela).first(),
            ultimo_ponto=Ponto.objects.filter(**dela).order_by("-instante").first()))

    def post(self, request):
        org = _org(request)
        p = get_object_or_404(Permanencia, pk=request.POST.get("permanencia"), tenant=org, usuario=request.user)
        Caderno(org, request.user).nomear(p.lat, p.lon, request.POST.get("nome", ""))
        return redirect(request.get_full_path())


def _mes(request) -> tuple[int, int]:
    try:
        ano, mes = (int(x) for x in request.GET.get("mes", "").split("-"))
        if 1 <= mes <= 12 and 1900 <= ano <= 2200:
            return ano, mes
    except ValueError:
        pass
    hoje = timezone.localdate()
    return hoje.year, hoje.month


class GastosView(View):
    def get(self, request):
        org = _org(request)
        permanencias.atualizar(org.pk, request.user.pk)
        ano, mes = _mes(request)
        linhas = cruzamento.cruzar(org, request.user, Caderno(org, request.user), ano, mes)
        _auditar(request, org, "localizacao.cruzar_gastos")
        return render(request, "localizacao/gastos.html", _contexto(request, org, linhas=linhas, mes=f"{ano}-{mes:02d}"))

    def post(self, request):
        org = _org(request)
        m = get_object_or_404(cruzamento.movimentos_de_consumo(org), pk=request.POST.get("movimento"))
        p = get_object_or_404(cruzamento.do_dia(org, request.user, m.data), pk=request.POST.get("permanencia"))
        Caderno(org, request.user).ligar_descritor(cruzamento.descritor_de(m), p.lat, p.lon)
        return redirect(request.get_full_path())
