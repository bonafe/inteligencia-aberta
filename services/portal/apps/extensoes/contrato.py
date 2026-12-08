"""O que uma extensão de domínio declara ao núcleo (ADR 022).

Uma extensão é uma app Django que aponta, na sua `AppConfig`, para um `Extensao`:

    class MinhaExtensaoConfig(AppConfig):
        extensao = "apps.minha_extensao.extensao.EXTENSAO"

O núcleo lê só estes dados, pelo `registro`; nunca importa a extensão pelo nome. Tudo aqui é
declaração, sem comportamento: o que a extensão faz (projetar, escutar o parser de página) ela
faz do lado dela, pelos sinais e serviços públicos do núcleo.
"""

from dataclasses import dataclass, field

#: Versão do contrato de extensões que este núcleo oferece (ADR 023). Sobe quando o manifesto
#: ganha algo que uma extensão pode exigir; a extensão declara em `requer_api` o mínimo de que precisa.
#: 6: `apps.extensoes.nucleo`, a única porta da extensão para o núcleo (ADR 024).
#: 7: `Entrada` de dispositivos (ADR 025), com token e blobs na porta.
#: 8: `Entrada.entregar`, a leitura pelo app com o token da pessoa (ADR 031).
API_EXTENSOES = 8

#: Os mesmos valores de `Artifact.ClassificationLevel`, em ordem crescente.
NIVEIS = ("publico", "interno", "restrito", "confidencial")


def mais_alto(*niveis: str | None) -> str | None:
    """O mais restrito dos níveis informados (ignora `None`): classificação só sobe."""
    validos = [n for n in niveis if n is not None]
    return max(validos, key=NIVEIS.index) if validos else None


@dataclass(frozen=True)
class Vocabulario:
    """O namespace dos predicados da extensão (`fin:valor`), versionado e imutável: mudança
    incompatível cria `v2`, nunca altera o `v1` (federação, "Nome e namespace")."""

    prefixo: str
    uri: str


@dataclass(frozen=True)
class TipoDado:
    """Um tipo de objeto da extensão. `piso` é o nível mínimo de classificação: dado deste tipo
    nunca fica abaixo dele, mesmo que o documento de origem seja menos restrito (só sobe).

    `predicados` são os do vocabulário que dizem algo sobre este tipo: a alegação com um deles
    nasce, no mínimo, no `piso` (`registrar_alegacao`). Predicado do vocabulário da extensão que
    nenhum tipo declara é recusado. O `nome` é o que as regras de replicação usam em `tipo_objeto`.
    """

    nome: str
    rotulo: str
    piso: str = "publico"
    predicados: tuple[str, ...] = ()
    #: O documento de onde vem a alegação também sobe ao piso (exame de saúde: o laudo inteiro é
    #: confidencial, não só o que se extraiu dele). Auditado; nunca desce (`artifacts.elevacao`).
    eleva_fonte: bool = False

    def __post_init__(self):
        if self.piso not in NIVEIS:
            raise ValueError(f"piso desconhecido: {self.piso!r}")


@dataclass(frozen=True)
class Consumidor:
    """Algo que a extensão faz com a extração válida de um schema de página aprovado, ligado por
    schema na tela de revisão (`SchemaPagina.consumidores`). `chave` é estável: fica gravada."""

    chave: str
    rotulo: str
    descricao: str = ""
    #: Função (caminho pontuado) que recebe a `ExtracaoPagina` válida de um schema com este
    #: consumidor ligado. O núcleo chama (`apps.extensoes.signals`) e nunca deixa a falha subir.
    ao_validar: str = ""


@dataclass(frozen=True)
class AcaoLeitura:
    """Um botão no visualizador sobre uma leitura do documento: a extração válida do parser de
    página e/ou a estruturação por LLM concluída. As rotas são relativas ao `prefixo_url` da
    extensão, com `{id}` no lugar do id da leitura; o visualizador faz POST e mostra a `mensagem`
    (e o `link`) do JSON devolvido, ou o `error`."""

    rotulo: str
    extracao: str = ""
    estruturacao: str = ""


@dataclass(frozen=True)
class ItemMenu:
    rotulo: str
    url_name: str


@dataclass(frozen=True)
class FonteIngestao:
    """Um jeito de trazer dados de fora para o acervo (e-mail, um sistema, um dispositivo).

    `importar` é `"pacote.modulo.funcao"` com a assinatura
    `funcao(*, organizacao, usuario, caminho, nivel, simular, opcoes) -> dict` (o resumo). Quem
    chama é `manage.py importar_fonte <chave>`; a função cria artefatos pelos serviços públicos do
    núcleo (`artifacts.acervo`, `registrar_alegacao`)."""

    chave: str
    rotulo: str
    descricao: str
    importar: str


@dataclass(frozen=True)
class EtapaProcessamento:
    """Uma etapa que o núcleo executa para cada artefato novo que combina com o filtro.

    `executar` é `"pacote.modulo.funcao"` com a assinatura `funcao(artefato, resultado)`:
    `resultado` é o acumulador de `apps.events.emit.etapa` (`.ok()`, `.vazio()`, `.ignorado()`);
    exceção vira evento `falhou`. Tem de ser **idempotente** (pode rodar de novo com `rodar_etapa`).

    Filtro: `tipos` (valores de `Artifact.Type`), `categorias` (`content["categoria"]`, vazio =
    qualquer) e `sufixos` (fim de `content["nome"]`, vazio = qualquer). `fila` é a fila Celery
    (vazio = a padrão); uma fila própria precisa de um worker que a escute (`celery -Q <fila>`)."""

    chave: str
    rotulo: str
    executar: str
    tipos: tuple[str, ...] = ("arquivo",)
    categorias: tuple[str, ...] = ()
    sufixos: tuple[str, ...] = ()
    fila: str = ""
    #: Versão da lógica da etapa (API 5). O núcleo grava, por artefato, a versão que terminou
    #: `ok`/`vazio`; subir este número faz `rodar_etapa --pendentes` refazer o que ficou com a antiga.
    versao: int = 1


@dataclass(frozen=True)
class Agendamento:
    """Uma tarefa Celery da extensão que o Beat dispara a cada `a_cada_s` segundos."""

    chave: str
    tarefa: str
    a_cada_s: float


@dataclass(frozen=True)
class Entrada:
    """Um endereço em que um aparelho ou programa de fora entrega dados (API 6, ADR 025).

    O núcleo monta `POST /entrada/<chave>/`, autentica o `TokenDispositivo` daquela chave e limita o
    corpo; a extensão só recebe `receber(token, corpo: bytes) -> (status_http, dict)`, com
    `token.user` e `token.organization` já conferidos. `receber` é `"pacote.modulo.funcao"`, tem de
    ser idempotente (aparelhos reenviam) e só deve responder 2xx depois de gravar."""

    chave: str
    rotulo: str
    receber: str
    #: Opcional (API 8): `entregar(leitor, parametros: dict) -> (status_http, dict)` atende `GET /entrada/<chave>/`.
    #: Só com o token OIDC de uma pessoa com o escopo `ler:<chave>` (nunca token de dispositivo). A extensão
    #: devolve apenas o que essa pessoa pode ver.
    entregar: str = ""


@dataclass(frozen=True)
class PackUI:
    """Componentes `ia-*` que a extensão traz para o Ultima Agora.

    `base` é a pasta, relativa a `static/` da extensão (`minha_ext/pack/`), que contém os componentes;
    `manifestos` são os `*.manifest.json` relativos a `base` (`ia-xyz/ia-xyz.manifest.json`). O núcleo
    entrega a lista ao Agora na abertura e inclui a pasta inteira no precache offline. Os módulos do
    componente importam o Agora por caminho absoluto (`/static/agora/core/...`)."""

    base: str
    manifestos: tuple[str, ...]


@dataclass(frozen=True)
class Extensao:
    nome: str
    rotulo: str
    versao: str
    vocabulario: Vocabulario
    #: Módulo de rotas e o prefixo em que é montado (`gastos/`).
    urls: str = ""
    prefixo_url: str = ""
    tipos: tuple[TipoDado, ...] = field(default_factory=tuple)
    consumidores: tuple[Consumidor, ...] = field(default_factory=tuple)
    acoes_leitura: tuple[AcaoLeitura, ...] = field(default_factory=tuple)
    menu: tuple[ItemMenu, ...] = field(default_factory=tuple)
    #: Mínimo de `API_EXTENSOES` de que a extensão precisa; núcleo mais antigo a recusa na subida.
    requer_api: int = 1
    #: `nome` de outras extensões que têm de estar instaladas (o registro recusa se faltar).
    dependencias: tuple[str, ...] = field(default_factory=tuple)
    fontes: tuple[FonteIngestao, ...] = field(default_factory=tuple)
    etapas: tuple[EtapaProcessamento, ...] = field(default_factory=tuple)
    agendamentos: tuple[Agendamento, ...] = field(default_factory=tuple)
    packs: tuple[PackUI, ...] = field(default_factory=tuple)
    #: Módulo de rotas de leitura para os componentes, montado em `/agora/api/v1/dominio/<nome>/`
    #: (o componente lê com `this.domain.get('/<nome>/…')`). Isolar por organização é da view
    #: (`apps.extensoes.dominio.artefatos_visiveis`).
    dominio_urls: str = ""
    entradas: tuple[Entrada, ...] = field(default_factory=tuple)

    def tipo(self, nome: str) -> TipoDado | None:
        return next((t for t in self.tipos if t.nome == nome), None)
