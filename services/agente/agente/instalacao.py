"""A primeira instalação: olha a máquina, sugere, e cria o `.env` a partir do `.env.example` com segredos
novos. Só instala onde não há nada: nunca sobre um `.env`, contêineres ou dados existentes."""

import base64
import ipaddress
import os
import secrets
from pathlib import Path

from . import env, recursos
from .instancia import Instancia, Recusado

ACESSOS = {"local": "Só nesta máquina", "rede": "Rede privada ou VPN (HTTP)",
           "proxy": "HTTPS por um proxy seu", "dominio": "Domínio público (Caddy, HTTPS)"}
NOME = r"[a-z0-9]([a-z0-9\-]{0,38}[a-z0-9])?"
#: Pastas de `DATA_DIR` cujo conteúdo depende dos segredos de quando foi criado.
DADOS_QUE_PRENDEM = ("postgres", "garage")


def gerar_segredos() -> dict[str, str]:
    """Os formatos exigidos por cada serviço (ver `.env.example`)."""
    return {
        **{n: secrets.token_urlsafe(32) for n in ("DJANGO_SECRET_KEY", "JWT_SIGNING_KEY", "INTERNAL_API_TOKEN",
                                                  "MCP_API_TOKEN", "POSTGRES_PASSWORD")},
        "S3_ACCESS_KEY": "GK" + secrets.token_hex(12),
        "S3_SECRET_KEY": secrets.token_hex(32),
        "GARAGE_RPC_SECRET": secrets.token_hex(32),
        # Chave Fernet: 32 bytes em base64 urlsafe. Cifra também a identidade da instância.
        "FIELD_ENCRYPTION_KEY": base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(),
    }


def sugestoes(maquina: dict) -> dict:
    """Aproximadas: o consumo do IA completo não foi medido em máquina pequena."""
    avisos, ram = [], maquina["ram_total"]
    if ram < 6:
        avisos.append("Pouca memória para o IA completo: ele não foi medido em máquina deste tamanho.")
    if maquina["disco_livre"] < 20:
        avisos.append("Menos de 20 GB livres: as imagens e os dados podem não caber.")
    if maquina["mac"]:
        avisos.append("Docker Desktop: memória e CPUs são as da máquina virtual. Para IA local, instale o Ollama "
                      "nativo no Mac; a instância já procura por ele.")
    ollama = not maquina["mac"] and (maquina["gpu"] and ram >= 12 or ram >= 24)
    if not maquina["gpu"] and not maquina["mac"]:
        avisos.append("Sem GPU NVIDIA no Docker: modelos locais rodam na CPU, devagar.")
    return {"agora": ram >= 4, "ollama": bool(ollama), "avisos": avisos}


def impedimento(instancia: Instancia) -> str:
    """Por que não se pode instalar aqui (vazio = pode)."""
    if instancia.env.exists():
        return "Já existe um arquivo .env."
    if not instancia.producao():
        return "A instalação pela tela cria instâncias de produção; este painel está em modo de desenvolvimento."
    if instancia.tem_conteineres():
        return ("Há contêineres desta instância, mas o .env sumiu. Recupere o .env original: com segredos "
                "novos o banco e o armazenamento ficariam inacessíveis.")
    for nome in DADOS_QUE_PRENDEM:
        pasta = instancia.dados / nome
        if pasta.exists() and any(pasta.iterdir()):
            return (f"Já há dados em {pasta}. Recupere o .env que os criou ou escolha outra pasta de dados "
                    "(AGENTE_DATA_DIR); o painel não instala por cima.")
    return ""


def _endereco_privado(texto: str) -> str:
    try:
        ip = ipaddress.ip_address(texto)
    except ValueError:
        raise ValueError("informe o endereço IP desta máquina na rede ou VPN") from None
    if ip.version != 4 or ip.is_unspecified or ip.is_loopback or ip.is_global or ip.is_multicast:
        raise ValueError("o endereço precisa ser um IPv4 de rede privada ou VPN (nunca público nem 0.0.0.0)")
    return str(ip)


def _variaveis_de_acesso(acesso: str, endereco: str, email: str, agora: bool) -> tuple[dict, str]:
    """`(variáveis, URL do portal)`."""
    base = {"BIND_ADDR": "127.0.0.1", "TLS_MODE": "proxy"}
    if acesso == "local":
        url, ws = "http://localhost:8000", "ws://localhost:8787"
        base["TLS_MODE"] = "none"
        base["ALLOWED_HOSTS"] = "localhost,127.0.0.1"
        base["CSRF_TRUSTED_ORIGINS"] = "http://localhost:8000,http://127.0.0.1:8000"
    elif acesso == "rede":
        ip = _endereco_privado(endereco)
        url, ws = f"http://{ip}:8000", f"ws://{ip}:8787"
        base.update(BIND_ADDR=ip, TLS_MODE="none", ALLOWED_HOSTS=ip, CSRF_TRUSTED_ORIGINS=url)
    elif acesso in ("proxy", "dominio"):
        nome = recursos.Variavel("IA_DOMINIO", "Nome (domínio)", recursos.DOMINIO).validar(endereco).lower()
        url, ws = f"https://{nome}", f"wss://{nome}/agora-sync"
        base.update(ALLOWED_HOSTS=nome, CSRF_TRUSTED_ORIGINS=url)
        if acesso == "dominio":
            base["IA_DOMINIO"] = nome
            base["ACME_EMAIL"] = recursos.recurso("publico").variaveis[1].validar(email)
            base["REGISTRO_ABERTO"] = "false"
    else:
        raise ValueError("escolha como a instância será acessada")
    if agora:
        base["AGORA_SYNC_URL"] = ws
    return base, url


def planejar(maquina: dict, pedido: dict) -> tuple[dict, dict]:
    """Valida o pedido e devolve `(variáveis do .env, resumo para mostrar)`. Não escreve nada."""
    nome = recursos.Variavel("INSTANCIA_NOME", "Nome desta instância (minúsculas, números e hífen)", NOME)
    nome = nome.validar(str(pedido.get("nome", "")))
    acesso = str(pedido.get("acesso", ""))
    agora, ollama = bool(pedido.get("agora")), bool(pedido.get("ollama"))
    if ollama and maquina["mac"]:
        raise ValueError("no Mac use o Ollama nativo, não em contêiner")
    variaveis, url = _variaveis_de_acesso(acesso, str(pedido.get("endereco", "")).strip(),
                                          str(pedido.get("email", "")), agora)
    perfis = [p for p, quer in (("agora", agora), ("ollama", ollama), ("publico", acesso == "dominio")) if quer]
    variaveis.update(gerar_segredos())
    variaveis.update(DJANGO_SETTINGS_MODULE="config.settings.production", INSTANCIA_NOME=nome,
                     CLUSTER_LOCAL_APELIDO=nome, COMPOSE_PROFILES=",".join(perfis),
                     OLLAMA_HOST="http://host.docker.internal:11434" if maquina["mac"] else "")
    if agora:
        variaveis.update(AGORA_SYNC_SECRET=recursos.novo_segredo(), AGORA_SYNC_ADMIN_TOKEN=recursos.novo_segredo(),
                         AGORA_SYNC_ADMIN_URL="http://agora-sync:8787")
    if ollama:
        modelos = recursos.recurso("ollama").variaveis[0].validar(str(pedido.get("modelos", "")))
        variaveis.update(OLLAMA_HOST="http://ollama:11434", OLLAMA_MODELOS=modelos)
    resumo = {"url": url}
    if acesso == "dominio":
        # Na internet o primeiro cadastro poderia ser de um estranho: o dono nasce junto com a instância.
        email = variaveis["ACME_EMAIL"]
        resumo.update(usuario="admin", senha=secrets.token_urlsafe(18))
        variaveis.update(DJANGO_SUPERUSER_USERNAME="admin", DJANGO_SUPERUSER_EMAIL=email,
                         DJANGO_SUPERUSER_PASSWORD=resumo["senha"])
    return variaveis, resumo


def criar_env(instancia: Instancia, variaveis: dict[str, str]) -> None:
    """Cria o `.env` (0600, do dono do repositório). Falha se ele já existir."""
    if motivo := impedimento(instancia):
        raise Recusado(motivo)
    modelo = (instancia.repo / ".env.example").read_text(encoding="utf-8")
    fd = os.open(instancia.env, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(modelo)
        env.gravar(instancia.env, {**variaveis, "DATA_DIR": str(instancia.dados)})
        dono = os.stat(instancia.repo)
        if os.geteuid() == 0:
            os.chown(instancia.env, dono.st_uid, dono.st_gid)
    except BaseException:
        Path(instancia.env).unlink(missing_ok=True)     # criado por nós agora: pela metade não fica
        raise
