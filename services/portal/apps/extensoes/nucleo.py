"""O que uma extensão pode usar do núcleo (ADR 024): a única porta, além de `apps.extensoes.contrato`.

Uma extensão (ADR 022/023) vive fora deste repositório e é carregada pelo administrador da instância.
Para o núcleo poder mudar por dentro sem quebrá-la sem aviso, ela só importa daqui:

    from apps.extensoes.nucleo import Artifact, registrar_alegacao, orgs_do_usuario

`tests/test_arquitetura_extensoes.py` falha se uma extensão instalada importar outra coisa do núcleo.
Acrescentar um nome é ampliar a API: some-se `API_EXTENSOES` (`contrato.py`) quando a extensão
puder precisar dele. Tirar ou mudar o sentido de um nome quebra as extensões: só com ADR.

Os nomes são resolvidos na hora do uso (PEP 562), como se a extensão importasse o módulo de origem:
importar este módulo no `models.py` de uma extensão não puxa views nem tasks do núcleo.
"""
from importlib import import_module

_NOMES: dict[str, tuple[str, str]] = {
    # ── modelos ──────────────────────────────────────────────────────────────
    "Organization": ("apps.accounts.models", "Organization"),
    "TokenDispositivo": ("apps.accounts.models", "TokenDispositivo"),
    "Artifact": ("apps.artifacts.models", "Artifact"),
    "AuditLog": ("apps.artifacts.models", "AuditLog"),
    "Claim": ("apps.artifacts.models", "Claim"),
    "EstruturacaoLLM": ("apps.artifacts.models", "EstruturacaoLLM"),
    "ExtracaoPagina": ("apps.artifacts.models", "ExtracaoPagina"),
    "SchemaPagina": ("apps.artifacts.models", "SchemaPagina"),
    # ── alegações (o único jeito de registrar o que uma fonte diz ou uma pessoa decide) ──
    "registrar_alegacao": ("apps.artifacts.alegacoes", "registrar_alegacao"),
    "EvidenciaEntrada": ("apps.artifacts.alegacoes", "EvidenciaEntrada"),
    "EVIDENCIA_DECISAO": ("apps.artifacts.alegacoes", "EVIDENCIA_DECISAO"),
    "LITERAL_MAXIMO": ("apps.artifacts.alegacoes", "LITERAL_MAXIMO"),
    "truncar_trecho": ("apps.artifacts.alegacoes", "truncar_trecho"),
    # ── acesso e isolamento por organização ──────────────────────────────────
    "orgs_do_usuario": ("apps.accounts.views", "orgs_do_usuario"),
    "eh_admin": ("apps.accounts.permissoes", "eh_admin"),
    "exige_admin": ("apps.accounts.permissoes", "exige_admin"),
    "artefatos_visiveis": ("apps.extensoes.dominio", "artefatos_visiveis"),
    # ── conteúdo capturado ───────────────────────────────────────────────────
    "ler_blob": ("apps.federacao.blobs", "ler_blob"),
    "gravar_blob": ("apps.federacao.blobs", "gravar_blob"),
    "apagar_blob": ("apps.federacao.blobs", "apagar_blob"),
    "BUCKET_ENTRADA": ("apps.federacao.blobs", "BUCKET_ENTRADA"),
    "hash_ni": ("config.conteudo_hash", "hash_ni"),
    "html_do_mhtml": ("apps.artifacts.tasks", "_html_do_mhtml"),
    "dom_parser": ("apps.artifacts.extractors.dom_parser", None),
    "parse_valor": ("apps.artifacts.extractors.valores", "parse_valor"),
    "hash_valido": ("config.conteudo_hash", "formato_valido"),
    "importar_pasta": ("apps.artifacts.acervo", "importar_pasta"),
    # ── observabilidade ──────────────────────────────────────────────────────
    "emit": ("apps.events.emit", "emit"),
    "correlacao_do_artefato": ("apps.artifacts.tasks", "correlacao_do_artefato"),
    # ── dados e etapas da extensão (ADR 023) ─────────────────────────────────
    "anexar_dados": ("apps.extensoes.dados", "anexar"),
    "ler_dados": ("apps.extensoes.dados", "ler"),
    "etapa_registrada": ("apps.extensoes.registro", "etapa"),
    "artefato_casa_etapa": ("apps.extensoes.registro", "casa"),
    "executar_etapa": ("apps.extensoes.tasks", "executar_etapa"),
}

__all__ = sorted(_NOMES)


def __getattr__(nome: str):
    try:
        modulo, atributo = _NOMES[nome]
    except KeyError:
        raise AttributeError(f"o núcleo não oferece {nome!r} às extensões (apps.extensoes.nucleo)") from None
    alvo = import_module(modulo)
    return alvo if atributo is None else getattr(alvo, atributo)


def __dir__():
    return __all__
