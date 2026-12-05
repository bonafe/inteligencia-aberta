"""As ações sobre a instância desta máquina, sempre por `docker compose` com argumentos montados aqui
(sem shell). Nunca `down -v`, nunca apaga volume nem dado."""

import json
import os
import shutil
import subprocess
from pathlib import Path

from . import env, recursos

ARQUIVOS = {"producao": ("docker-compose.yml", "docker-compose.prod.yml"),
            "desenvolvimento": ("docker-compose.yml", "docker-compose.override.yml")}


class Recusado(Exception):
    """A ação não pode ser feita; a mensagem é segura para mostrar."""


def _executar(argumentos: list[str], cwd: Path, tempo: int) -> tuple[int, str]:
    ambiente = {k: v for k, v in os.environ.items() if not k.startswith("COMPOSE_")}
    r = subprocess.run(argumentos, cwd=cwd, env=ambiente, capture_output=True, text=True, timeout=tempo)
    return r.returncode, (r.stdout if r.returncode == 0 else r.stdout + r.stderr)


class Instancia:
    def __init__(self, repo: Path, projeto: str = "inteligencia-aberta", modo: str = "producao", executar=_executar,
                 dados: Path | None = None):
        if modo not in ARQUIVOS:
            raise ValueError(f"modo desconhecido: {modo}")
        self.repo, self.projeto, self.modo, self._executar = Path(repo), projeto, modo, executar
        self.env = self.repo / ".env"
        self.dados = Path(dados) if dados else self.repo / "data"
        self._docker_info: dict | None = None

    # ── descoberta ──

    def _rotulos(self) -> dict[str, str]:
        """Os rótulos do compose num contêiner do projeto: com que arquivos a instância foi subida."""
        _, ids = self._executar(["docker", "ps", "-aq", "--filter",
                                 f"label=com.docker.compose.project={self.projeto}"], self.repo, 30)
        if not ids.split():
            return {}
        codigo, saida = self._executar(["docker", "inspect", "--format", "{{json .Config.Labels}}", ids.split()[0]],
                                       self.repo, 30)
        return json.loads(saida) if codigo == 0 else {}

    def tem_conteineres(self) -> bool:
        codigo, saida = self._executar(["docker", "ps", "-aq", "--filter",
                                        f"label=com.docker.compose.project={self.projeto}"], self.repo, 30)
        return codigo != 0 or bool(saida.split())           # sem resposta do Docker: não presumir vazio

    def docker_info(self) -> dict:
        if self._docker_info is None:
            codigo, saida = self._executar(["docker", "info", "--format", "{{json .}}"], self.repo, 30)
            try:
                self._docker_info = json.loads(saida) if codigo == 0 else {}
            except ValueError:
                self._docker_info = {}
        return self._docker_info

    def gpu(self) -> bool:
        return "nvidia" in (self.docker_info().get("Runtimes") or {})

    def arquivos(self) -> list[Path]:
        """Os mesmos arquivos de uma instância já existente (se forem deste checkout); senão, os do modo."""
        usados = [Path(p) for p in self._rotulos().get("com.docker.compose.project.config_files", "").split(",") if p]
        if usados and all(p.parent == self.repo and p.exists() for p in usados):
            return usados
        nomes = list(ARQUIVOS[self.modo])
        if self.gpu() and (self.repo / "docker-compose.gpu.yml").exists():
            nomes.append("docker-compose.gpu.yml")          # só altera o serviço `ollama`
        return [self.repo / n for n in nomes]

    def producao(self) -> bool:
        return any(p.name == "docker-compose.prod.yml" for p in self.arquivos())

    def impedimento(self) -> str:
        """Por que não se pode alterar esta instância (vazio = pode)."""
        if not self.env.exists():
            return "Ainda não há instância configurada (falta o arquivo .env)."
        usado = self._rotulos().get("com.docker.compose.project.environment_file", "")
        if usado and any(Path(p) != self.env for p in usado.split(",")):
            return f"Esta instância foi subida com outro arquivo de ambiente ({usado}); o painel só a observa."
        return ""

    # ── compose ──

    def _compose(self, *argumentos: str, tempo: int = 120, perfis: tuple[str, ...] = ()) -> tuple[int, str]:
        base = ["docker", "compose", "-p", self.projeto, "--project-directory", str(self.repo)]
        if self.env.exists():
            base += ["--env-file", str(self.env)]
        for arquivo in self.arquivos():
            base += ["-f", str(arquivo)]
        for perfil in perfis:
            base += ["--profile", perfil]
        return self._executar(base + list(argumentos), self.repo, tempo)

    def _todos_os_perfis(self) -> tuple[str, ...]:
        return tuple(r.perfil for r in recursos.CATALOGO if r.perfil)

    def servicos(self) -> dict[str, str]:
        """`{serviço: estado}` dos contêineres que existem."""
        codigo, saida = self._compose("ps", "-a", "--format", "json", perfis=self._todos_os_perfis())
        if codigo != 0:
            raise Recusado(saida.strip()[-600:] or "o docker compose falhou")
        saida = saida.strip()
        linhas = json.loads(saida) if saida.startswith("[") else [json.loads(x) for x in saida.splitlines() if x]
        return {x["Service"]: " ".join(filter(None, (x.get("State"), x.get("Health")))) for x in linhas}

    def perfis_ativos(self, servicos: dict[str, str] | None = None) -> list[str]:
        """Os do `.env` e os dos serviços rodando (quem subiu por script passa o perfil pelo ambiente)."""
        ativos = [p for p in env.ler(self.env).get("COMPOSE_PROFILES", "").split(",") if p]
        servicos = self.servicos() if servicos is None else servicos
        for r in recursos.CATALOGO:
            if r.perfil and r.perfil not in ativos and any(servicos.get(s, "").startswith("running") for s in r.servicos):
                ativos.append(r.perfil)
        return ativos

    # ── ações ──

    def _exigir(self) -> None:
        if motivo := self.impedimento():
            raise Recusado(motivo)

    def _subir(self, *extra: str) -> str:
        codigo, saida = self._compose("up", "-d", *extra, tempo=3600)
        if codigo != 0:
            raise Recusado(saida.strip()[-3000:])
        return saida

    def subir(self) -> str:
        """Sobe o que o `.env` descreve (o primeiro `up`, com construção das imagens)."""
        self._exigir()
        return self._subir("--build")

    def ligar(self, chave: str, variaveis: dict[str, str] | None = None) -> str:
        self._exigir()
        r = recursos.recurso(chave)
        if r.so_producao and not self.producao():
            raise Recusado(f"“{r.rotulo}” só existe numa instância de produção.")
        atuais, mudancas = env.ler(self.env), {}
        for v in r.variaveis:                           # valida tudo antes de escrever qualquer coisa
            informado = (variaveis or {}).get(v.nome, "")
            mudancas[v.nome] = v.validar(informado or atuais.get(v.nome, ""))
        for nome in r.segredos:
            if env.segredo_vazio(atuais.get(nome)):
                mudancas[nome] = recursos.novo_segredo()
        mudancas.update(dict(r.ao_ligar))
        if r.perfil:
            ativos = self.perfis_ativos()
            mudancas["COMPOSE_PROFILES"] = ",".join(ativos + ([] if r.perfil in ativos else [r.perfil]))
        if mudancas:
            env.gravar(self.env, mudancas)
        return self._subir()

    def desligar(self, chave: str) -> str:
        self._exigir()
        r = recursos.recurso(chave)
        if not r.perfil:                                # o núcleo só para; nada é removido
            codigo, saida = self._compose("stop", tempo=600, perfis=self._todos_os_perfis())
            if codigo != 0:
                raise Recusado(saida.strip()[-3000:])
            return saida
        ativos = [p for p in self.perfis_ativos() if p != r.perfil]
        existentes = [s for s in r.servicos if s in self.servicos()]
        if existentes:
            codigo, saida = self._compose("rm", "--stop", "--force", *existentes, tempo=600, perfis=(r.perfil,))
            if codigo != 0:
                raise Recusado(saida.strip()[-3000:])
        env.gravar(self.env, {**dict(r.ao_desligar), "COMPOSE_PROFILES": ",".join(ativos)})
        return self._subir()                            # quem lê as variáveis é recriado

    def reiniciar(self, chave: str) -> str:
        self._exigir()
        r = recursos.recurso(chave)
        existentes = [s for s, estado in self.servicos().items() if s in r.servicos and s != "bootstrap"]
        if not existentes:
            raise Recusado("não há serviço deste recurso para reiniciar")
        codigo, saida = self._compose("restart", *existentes, tempo=900, perfis=self._todos_os_perfis())
        if codigo != 0:
            raise Recusado(saida.strip()[-3000:])
        return saida

    def reconstruir(self) -> str:
        self._exigir()
        env.gravar(self.env, {"COMPOSE_PROFILES": ",".join(self.perfis_ativos())})
        return self._subir("--build")

    def log(self, servico: str) -> str:
        if not recursos.servico_conhecido(servico):
            raise Recusado("serviço desconhecido")
        codigo, saida = self._compose("logs", "--no-color", "--tail", "200", servico, perfis=self._todos_os_perfis())
        if codigo != 0:
            raise Recusado(saida.strip()[-600:])
        return saida

    def maquina(self) -> dict:
        memoria = {}
        for linha in Path("/proc/meminfo").read_text().splitlines():
            nome, valor = linha.split(":", 1)
            memoria[nome] = int(valor.split()[0]) / 1024 / 1024
        disco = shutil.disk_usage(self.dados if self.dados.exists() else self.repo)
        info = self.docker_info()
        return {"cpus": os.cpu_count(), "ram_total": memoria["MemTotal"], "ram_livre": memoria["MemAvailable"],
                "disco_total": disco.total / 1e9, "disco_livre": disco.free / 1e9,
                "gpu": self.gpu(), "mac": "Docker Desktop" in info.get("OperatingSystem", "") and info.get("Architecture") == "aarch64",
                "arquitetura": info.get("Architecture", "?")}
