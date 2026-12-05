"""O catálogo fechado do que o painel liga e desliga. O que não está aqui o agente não faz: a tela só
manda a chave de um recurso e valores de variáveis declaradas, cada uma com o formato que aceita."""

import re
import secrets
from dataclasses import dataclass

URL_WS = r"wss?://[A-Za-z0-9.\-:\[\]]+(/[A-Za-z0-9._\-/]*)?"
DOMINIO = r"[A-Za-z0-9]([A-Za-z0-9\-]*[A-Za-z0-9])?(\.[A-Za-z0-9\-]+)+"
EMAIL = r"[A-Za-z0-9._%+\-]+@" + DOMINIO
MODELOS = r"([A-Za-z0-9._\-/:]+( [A-Za-z0-9._\-/:]+)*)?"


@dataclass(frozen=True)
class Variavel:
    nome: str
    rotulo: str
    formato: str
    obrigatoria: bool = True
    exemplo: str = ""

    def validar(self, valor: str) -> str:
        valor = valor.strip()
        if not valor:
            if self.obrigatoria:
                raise ValueError(f"informe: {self.rotulo}")
            return ""
        if len(valor) > 500 or not re.fullmatch(self.formato, valor):
            raise ValueError(f"valor inválido em “{self.rotulo}”")
        return valor


@dataclass(frozen=True)
class Recurso:
    chave: str
    rotulo: str
    descricao: str
    servicos: tuple[str, ...]
    #: Profile do compose; vazio = o núcleo (sempre ativo, não se desliga, só se para).
    perfil: str = ""
    variaveis: tuple[Variavel, ...] = ()
    #: Segredos gerados se ainda não houver valor. Nunca sobrescritos.
    segredos: tuple[str, ...] = ()
    ao_ligar: tuple[tuple[str, str], ...] = ()
    ao_desligar: tuple[tuple[str, str], ...] = ()
    so_producao: bool = False


NUCLEO = "nucleo"

CATALOGO = (
    Recurso(NUCLEO, "Núcleo", "Portal, captura, processamento, banco e armazenamento.",
            ("portal", "orchestrator", "mcp", "worker", "worker-ollama", "beat", "db", "qdrant", "redis",
             "garage", "bootstrap")),
    Recurso("agora", "Ultima Agora em tempo real", "Documentos colaborativos, presença e chat.",
            ("agora-sync",), perfil="agora",
            variaveis=(Variavel("AGORA_SYNC_URL", "Endereço do tempo real, como o navegador o vê", URL_WS,
                                exemplo="wss://ia.exemplo.com.br/agora-sync"),),
            segredos=("AGORA_SYNC_SECRET", "AGORA_SYNC_ADMIN_TOKEN"),
            ao_ligar=(("AGORA_SYNC_ADMIN_URL", "http://agora-sync:8787"),),
            ao_desligar=(("AGORA_SYNC_URL", ""),)),
    Recurso("ollama", "IA local (Ollama em contêiner)",
            "Modelos nesta máquina. Em Mac use o Ollama nativo: em contêiner ele não alcança a GPU.",
            ("ollama", "ollama-pull"), perfil="ollama",
            variaveis=(Variavel("OLLAMA_MODELOS", "Modelos a baixar (separados por espaço)", MODELOS,
                                obrigatoria=False, exemplo="qwen3.5:9b"),),
            ao_ligar=(("OLLAMA_HOST", "http://ollama:11434"),),
            ao_desligar=(("OLLAMA_HOST", ""),)),
    Recurso("iped", "Processamento forense (IPED)", "Roda o IPED sem rede sobre uma pasta somente leitura.",
            ("iped", "worker-iped"), perfil="iped"),
    Recurso("publico", "Porta pública (Caddy, HTTPS)", "Para máquina com domínio e IP público.",
            ("caddy",), perfil="publico", so_producao=True,
            variaveis=(Variavel("IA_DOMINIO", "Domínio", DOMINIO, exemplo="ia.exemplo.com.br"),
                       Variavel("ACME_EMAIL", "E-mail para o certificado", EMAIL))),
)


def recurso(chave: str) -> Recurso:
    for r in CATALOGO:
        if r.chave == chave:
            return r
    raise ValueError("recurso desconhecido")


def servico_conhecido(nome: str) -> bool:
    return any(nome in r.servicos for r in CATALOGO)


def novo_segredo() -> str:
    return secrets.token_urlsafe(48)
