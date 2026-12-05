"""Quem entra no painel controla a máquina: código de primeiro acesso (só no terminal), senha com scrypt,
sessões em memória, token contra CSRF, trava por tentativas e registro das ações só por acréscimo."""

import hashlib
import hmac
import json
import os
import secrets
import time
from pathlib import Path

SENHA_MINIMA = 12
TENTATIVAS, TRAVA_S = 5, 60
SESSAO_S = 3600


class Acesso:
    def __init__(self, estado: Path, agora=time.time):
        self.estado, self.agora = Path(estado), agora
        self.estado.mkdir(parents=True, exist_ok=True)
        self.arquivo = self.estado / "senha.json"
        self.codigo = None if self.configurado() else secrets.token_hex(8)
        self.sessoes: dict[str, dict] = {}
        self.falhas, self.travado_ate = 0, 0.0

    def configurado(self) -> bool:
        return self.arquivo.exists()

    def _tentativa(self, certo: bool) -> bool:
        if self.agora() < self.travado_ate:
            raise PermissionError("muitas tentativas; espere um minuto")
        self.falhas = 0 if certo else self.falhas + 1
        if self.falhas >= TENTATIVAS:
            self.falhas, self.travado_ate = 0, self.agora() + TRAVA_S
        return certo

    @staticmethod
    def _derivar(senha: str, sal: bytes) -> str:
        return hashlib.scrypt(senha.encode(), salt=sal, n=2**14, r=8, p=1).hex()

    def definir_senha(self, codigo: str, senha: str) -> None:
        if self.configurado():
            raise PermissionError("a senha já foi definida")
        if not self._tentativa(hmac.compare_digest(codigo.strip().encode(), (self.codigo or "").encode())):
            raise PermissionError("código incorreto")
        if len(senha) < SENHA_MINIMA:
            raise ValueError(f"a senha precisa de ao menos {SENHA_MINIMA} caracteres")
        sal = secrets.token_bytes(16)
        fd = os.open(self.arquivo, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump({"sal": sal.hex(), "hash": self._derivar(senha, sal)}, f)
        self.codigo = None

    def entrar(self, senha: str) -> str:
        if not self.configurado():
            raise PermissionError("defina a senha primeiro")
        guardada = json.loads(self.arquivo.read_text())
        certo = hmac.compare_digest(self._derivar(senha, bytes.fromhex(guardada["sal"])), guardada["hash"])
        if not self._tentativa(certo):
            raise PermissionError("senha incorreta")
        sessao = secrets.token_urlsafe(32)
        self.sessoes[sessao] = {"csrf": secrets.token_urlsafe(32), "ate": self.agora() + SESSAO_S}
        return sessao

    def sessao(self, chave: str) -> dict | None:
        s = self.sessoes.get(chave)
        if s and s["ate"] > self.agora():
            return s
        self.sessoes.pop(chave, None)
        return None

    def sair(self, chave: str) -> None:
        self.sessoes.pop(chave, None)

    def registrar(self, acao: str, **dados) -> None:
        """Sem valores de variáveis nem senhas: só o que foi feito e quando."""
        linha = json.dumps({"em": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "acao": acao, **dados}, ensure_ascii=False)
        with open(self.estado / "acoes.log", "a", encoding="utf-8") as f:
            f.write(linha + "\n")
