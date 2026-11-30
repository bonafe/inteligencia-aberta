"""ADR 022, etapa 4: o piso de classificação de cada tipo de dado da extensão vale na alegação, na
decisão e na replicação; as regras de replicação só citam tipos conhecidos. Testado com a extensão de
teste (`tests/extensao_teste`, vocabulário `tst:`), já que o núcleo não traz domínio (ADR 024)."""
import pytest
from django.core.exceptions import ValidationError

from apps.accounts.models import Membership, Organization, User
from apps.artifacts.alegacoes import EvidenciaEntrada, registrar_alegacao
from apps.artifacts.models import Artifact
from apps.extensoes import registro
from apps.extensoes.contrato import Extensao, TipoDado, Vocabulario, mais_alto
from apps.federacao import politica, regras
from apps.federacao.models import RegraReplicacao

HASH = "ni:///sha-256;" + "B" * 43


@pytest.fixture
def org(db):
    dono = User.objects.create_user(username="dono-piso", password="x")
    org = Organization.objects.create(name="Piso", slug="piso", org_type="team", owner=dono)
    Membership.objects.create(user=dono, organization=org, role=Membership.Role.OWNER)
    return org


def _documento(org, nivel="publico"):
    return Artifact.objects.create(artifact_type=Artifact.Type.DOCUMENT, tenant=org, classification_level=nivel,
                                   info_type=Artifact.InfoType.FACT, content={}, blob_hash=HASH)


def _alegar(artefato, predicado, **extra):
    return registrar_alegacao(
        artefato=artefato, sujeito_ref=f"mencao:{HASH}#teste/1", predicado=predicado, objeto_literal="10,00",
        autor_ref="dominio:exemplo.com.br", produtor="teste", produtor_versao="1",
        evidencias=[EvidenciaEntrada(blob_hash=HASH, localizador_tipo="teste")], **extra,
    )


def test_mais_alto():
    assert mais_alto("publico", "restrito", None) == "restrito"
    assert mais_alto("confidencial", "interno") == "confidencial"
    assert mais_alto(None) is None


def test_alegacao_sobe_ao_piso_do_tipo_e_nunca_desce(org):
    artefato = _documento(org)
    assert _alegar(artefato, "tst:valor")[0].classification_level == "restrito"      # piso de tst:Registro
    Artifact.objects.filter(pk=artefato.pk).update(classification_level="confidencial")
    artefato.refresh_from_db()
    assert _alegar(artefato, "tst:data")[0].classification_level == "confidencial"   # acima do piso, fica
    assert _alegar(artefato, "schema:name")[0].classification_level == "confidencial"  # núcleo: sem piso


def test_predicado_da_extensao_nao_declarado_e_recusado(org):
    with pytest.raises(ValueError, match="não é declarado"):
        _alegar(_documento(org), "tst:inventado")


def test_decisao_nasce_no_piso_mesmo_pedindo_menos(org):
    claim, _ = registrar_alegacao(
        artefato=None, tenant=org, classificacao="publico", sujeito_ref="tst:lugar/praca",
        predicado="tst:nome", objeto_literal="Praça", autor_ref=f"urn:uuid:{org.owner.pk}",
        produtor="pessoa", produtor_versao="1",
        evidencias=[EvidenciaEntrada(blob_hash="", localizador_tipo="decisao")],
    )
    assert claim.classification_level == "interno"                     # piso de tst:Lugar


def test_registro_recusa_tipo_fora_do_vocabulario_ou_predicado_repetido():
    voc = Vocabulario("x", "https://exemplo/x#")
    with pytest.raises(ValueError, match="fora do vocabulário"):
        registro._validar_tipos(Extensao("x", "X", "1", voc, tipos=(TipoDado("x:A", "a", predicados=("y:b",)),)))
    with pytest.raises(ValueError, match="mais de um tipo"):
        registro._validar_tipos(Extensao("x", "X", "1", voc, tipos=(
            TipoDado("x:A", "a", predicados=("x:b",)), TipoDado("x:B", "b", predicados=("x:b",)))))
    with pytest.raises(ValueError, match="tipo repetido"):
        registro._validar_tipos(Extensao("x", "X", "1", voc, tipos=(TipoDado("x:A", "a"), TipoDado("x:A", "b"))))


def test_regra_so_cita_tipo_conhecido(org):
    comum = dict(organizacao=org, efeito="negar", sentido="enviar")
    assert RegraReplicacao.objects.create(**comum, tipo_objeto="tst:Registro").tipo_objeto == "tst:Registro"
    assert RegraReplicacao.objects.create(**comum, tipo_objeto="documento").tipo_objeto == "documento"
    with pytest.raises(ValidationError):
        RegraReplicacao.objects.create(**comum, tipo_objeto="tst:Inexistente")
    assert ("tst:Registro", "Registro de teste") in politica.tipos_de_objeto()


def test_decisao_de_replicacao_usa_o_piso_do_tipo(org):
    ctx = regras.Contexto(sentido="enviar", par_tipo="proprio", nivel="publico", tipo_objeto="tst:Registro")
    assert politica.decidir(org, ctx).nivel_efetivo == "restrito"
    sem_tipo = regras.Contexto(sentido="enviar", par_tipo="proprio", nivel="publico", tipo_objeto="documento")
    assert politica.decidir(org, sem_tipo).nivel_efetivo == "publico"


def test_simulacao_recusa_tipo_desconhecido(client, org):
    client.force_login(org.owner)
    dados = {"organizacao": org.pk, "sentido": "enviar", "par_tipo": "proprio", "nivel": "publico"}
    assert client.post("/cluster/regras/", {**dados, "tipo_objeto": "xyz"}).status_code == 400
    resp = client.post("/cluster/regras/", {**dados, "tipo_objeto": "tst:Registro"})
    assert resp.status_code == 200 and resp.context["decisao"].nivel_efetivo == "restrito"
