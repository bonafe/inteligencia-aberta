"""Onde uma extensão guarda o que descobriu sobre um artefato do núcleo.

`content["extensoes"][<nome da extensão>]` é um espaço por extensão: ela escreve só ali, o núcleo e as
outras extensões não o tocam. É informação derivada (proveniência), não fato do sistema — fatos viram
alegações (`registrar_alegacao`)."""


def anexar(artefato, extensao: str, dados: dict) -> None:
    mapa = dict((artefato.content or {}).get("extensoes", {}))
    mapa[extensao] = dados
    artefato.content = {**(artefato.content or {}), "extensoes": mapa}
    artefato.save(update_fields=["content", "updated_at"])


def ler(artefato, extensao: str) -> dict | None:
    return ((artefato.content or {}).get("extensoes") or {}).get(extensao)


#: Marcador do núcleo (não é de nenhuma extensão): que versão de cada etapa já terminou em cada artefato.
CHAVE_ETAPAS = "etapas_extensao"


def versao_da_etapa(artefato, chave: str) -> int:
    marca = ((artefato.content or {}).get(CHAVE_ETAPAS) or {}).get(chave) or {}
    return int(marca.get("versao") or 0)


def marcar_etapa(artefato, chave: str, versao: int, status: str) -> None:
    from django.utils import timezone

    artefato.refresh_from_db(fields=["content"])      # a etapa pode ter escrito o próprio espaço
    mapa = dict((artefato.content or {}).get(CHAVE_ETAPAS) or {})
    mapa[chave] = {"versao": versao, "status": status, "em": timezone.now().isoformat()}
    artefato.content = {**(artefato.content or {}), CHAVE_ETAPAS: mapa}
    artefato.save(update_fields=["content", "updated_at"])
