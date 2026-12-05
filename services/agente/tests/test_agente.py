import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.client import HTTPConnection
from pathlib import Path
from urllib.parse import urlencode

from agente import env, instalacao
from agente.__main__ import aplicar
from agente.instancia import Instancia, Recusado
from agente.seguranca import Acesso
from agente.web import criar_servidor


class Falso:
    """Um `docker` de mentira que anota o que foi pedido."""

    def __init__(self, servicos=None, rotulos=None):
        self.pedidos, self.servicos, self.rotulos = [], servicos or {}, rotulos or {}

    def __call__(self, args, cwd, tempo):
        self.pedidos.append(args)
        if args[:2] == ["docker", "ps"]:
            return 0, "abc\n" if self.rotulos else ""
        if args[:2] == ["docker", "inspect"]:
            return 0, json.dumps(self.rotulos)
        if "ps" in args:
            return 0, "\n".join(json.dumps({"Service": s, "State": e}) for s, e in self.servicos.items())
        return 0, "ok"

    def compose(self, verbo):
        return [p for p in self.pedidos if p[1] == "compose" and verbo in p]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name)
        for nome in ("docker-compose.yml", "docker-compose.prod.yml", "docker-compose.override.yml"):
            (self.repo / nome).write_text("services: {}\n")
        (self.repo / ".env").write_text("# comentário\nPOSTGRES_PASSWORD=segredo\nAGORA_SYNC_SECRET=CHANGE_ME\n")

    def instancia(self, falso, modo="producao"):
        return Instancia(self.repo, modo=modo, executar=falso)


class Recursos(Base):
    def test_ligar_gera_segredo_uma_vez_e_preserva_o_resto(self):
        falso = Falso()
        i = self.instancia(falso)
        i.ligar("agora", {"AGORA_SYNC_URL": "wss://ia.exemplo.com.br/agora-sync"})
        valores = env.ler(self.repo / ".env")
        self.assertEqual(valores["POSTGRES_PASSWORD"], "segredo")
        self.assertEqual(valores["COMPOSE_PROFILES"], "agora")
        self.assertGreater(len(valores["AGORA_SYNC_SECRET"]), 32)
        i.ligar("agora")
        self.assertEqual(env.ler(self.repo / ".env")["AGORA_SYNC_SECRET"], valores["AGORA_SYNC_SECRET"])
        self.assertIn("# comentário", (self.repo / ".env").read_text())

    def test_recusa_o_que_esta_fora_do_catalogo_sem_escrever(self):
        falso = Falso()
        i = self.instancia(falso)
        antes = (self.repo / ".env").read_text()
        for chave, variaveis in [("qualquer", {}), ("agora", {"AGORA_SYNC_URL": 'ws://x"\nA=1'}),
                                 ("agora", {"AGORA_SYNC_URL": "$(id)"}), ("ollama", {"OLLAMA_MODELOS": "a; rm -rf /"})]:
            with self.assertRaises(ValueError):
                i.ligar(chave, variaveis)
        with self.assertRaises(Recusado):
            i.log("--help")
        self.assertEqual((self.repo / ".env").read_text(), antes)
        self.assertFalse(falso.compose("up"))
        i.ligar("ollama", {"OLLAMA_MODELOS": "", "POSTGRES_PASSWORD": "outra"})
        self.assertEqual(env.ler(self.repo / ".env")["POSTGRES_PASSWORD"], "segredo")

    def test_desligar_remove_so_os_servicos_do_recurso_e_nunca_volumes(self):
        (self.repo / ".env").write_text("COMPOSE_PROFILES=agora,iped\n")
        falso = Falso({"agora-sync": "running", "portal": "running"})
        self.instancia(falso).desligar("agora")
        (rm,) = falso.compose("rm")
        self.assertEqual(rm[-1], "agora-sync")
        self.assertEqual(env.ler(self.repo / ".env")["COMPOSE_PROFILES"], "iped")
        self.assertFalse([p for p in falso.pedidos if {"down", "-v", "--volumes"} & set(p)])

    def test_perfil_ligado_por_script_nao_se_perde(self):
        falso = Falso({"ollama": "running"})
        self.instancia(falso).ligar("iped")
        self.assertEqual(env.ler(self.repo / ".env")["COMPOSE_PROFILES"], "ollama,iped")

    def test_adota_os_arquivos_da_instancia_existente(self):
        arquivos = f"{self.repo}/docker-compose.yml,{self.repo}/docker-compose.override.yml"
        i = self.instancia(Falso(rotulos={"com.docker.compose.project.config_files": arquivos}))
        self.assertEqual([p.name for p in i.arquivos()], ["docker-compose.yml", "docker-compose.override.yml"])
        self.assertFalse(i.producao())
        with self.assertRaises(Recusado):
            i.ligar("publico", {"IA_DOMINIO": "ia.exemplo.com.br", "ACME_EMAIL": "a@exemplo.com.br"})

    def test_so_observa_instancia_com_outro_env_ou_sem_env(self):
        falso = Falso(rotulos={"com.docker.compose.project.environment_file": "/outro/.env"})
        with self.assertRaises(Recusado):
            self.instancia(falso).reconstruir()
        (self.repo / ".env").unlink()
        with self.assertRaises(Recusado):
            self.instancia(Falso()).ligar("iped")


class SemCliques(Base):
    def test_aplica_o_mesmo_catalogo_e_falha_fora_dele(self):
        falso = Falso()
        arquivo = self.repo / "pedido.json"
        arquivo.write_text(json.dumps({"recursos": {"iped": {"ligado": True}, "agora": {"ligado": False}}}))
        self.assertEqual(aplicar(self.instancia(falso), arquivo), 0)
        self.assertEqual(env.ler(self.repo / ".env")["COMPOSE_PROFILES"], "iped")
        self.assertFalse(falso.compose("rm"))
        arquivo.write_text(json.dumps({"recursos": {"outro": {"ligado": True}}}))
        self.assertEqual(aplicar(self.instancia(falso), arquivo), 1)


MAQUINA = {"ram_total": 15.0, "disco_livre": 80.0, "gpu": False, "mac": False}


class Instalacao(Base):
    def setUp(self):
        super().setUp()
        (self.repo / ".env").unlink()
        (self.repo / ".env.example").write_text("# modelo\nPOSTGRES_PASSWORD=CHANGE_ME\nDATA_DIR=./data\n")

    def planejar(self, **pedido):
        return instalacao.planejar(MAQUINA, {"nome": "no-a", "acesso": "local", **pedido})

    def test_cria_env_com_segredos_nos_formatos_e_so_uma_vez(self):
        variaveis, resumo = self.planejar(agora="1")
        i = self.instancia(Falso())
        instalacao.criar_env(i, variaveis)
        valores = env.ler(i.env)
        self.assertEqual(i.env.stat().st_mode & 0o777, 0o600)
        self.assertNotIn("CHANGE_ME", i.env.read_text())
        self.assertRegex(valores["S3_ACCESS_KEY"], r"^GK[0-9a-f]{24}$")
        self.assertRegex(valores["GARAGE_RPC_SECRET"], r"^[0-9a-f]{64}$")
        self.assertRegex(valores["FIELD_ENCRYPTION_KEY"], r"^[A-Za-z0-9_\-]{43}=$")
        self.assertEqual(valores["DATA_DIR"], str(self.repo / "data"))
        self.assertEqual(valores["COMPOSE_PROFILES"], "agora")
        self.assertEqual(resumo, {"url": "http://localhost:8000"})
        antes = i.env.read_text()
        with self.assertRaises(Recusado):
            instalacao.criar_env(i, self.planejar()[0])
        self.assertEqual(i.env.read_text(), antes)

    def test_nao_instala_sobre_dados_nem_sobre_conteineres(self):
        (self.repo / "data" / "postgres").mkdir(parents=True)
        (self.repo / "data" / "postgres" / "PG_VERSION").write_text("16")
        for i in (self.instancia(Falso()), Instancia(self.repo, executar=Falso(rotulos={"a": "b"}), dados=self.repo / "x"),
                  self.instancia(Falso(), modo="desenvolvimento")):
            with self.assertRaises(Recusado):
                instalacao.criar_env(i, self.planejar()[0])
            self.assertFalse(i.env.exists())

    def test_formas_de_acesso(self):
        v, _ = self.planejar(acesso="rede", endereco="100.64.0.5")
        self.assertEqual((v["BIND_ADDR"], v["TLS_MODE"], v["COMPOSE_PROFILES"]), ("100.64.0.5", "none", ""))
        for ruim in ("0.0.0.0", "8.8.8.8", "127.0.0.1", "ia.exemplo.com.br", ""):
            with self.assertRaises(ValueError):
                self.planejar(acesso="rede", endereco=ruim)
        v, resumo = self.planejar(acesso="dominio", endereco="ia.exemplo.com.br", email="a@exemplo.com.br", agora="1")
        self.assertEqual((v["REGISTRO_ABERTO"], v["COMPOSE_PROFILES"]), ("false", "agora,publico"))
        self.assertEqual(v["AGORA_SYNC_URL"], "wss://ia.exemplo.com.br/agora-sync")
        self.assertEqual(v["DJANGO_SUPERUSER_PASSWORD"], resumo["senha"])
        for ruim in ({"nome": "Com Espaço"}, {"acesso": "qualquer"}, {"acesso": "dominio", "endereco": "x$(id).com"}):
            with self.assertRaises(ValueError):
                self.planejar(**ruim)


class Seguranca(Base):
    def test_codigo_senha_e_trava(self):
        relogio = [1000.0]
        acesso = Acesso(self.repo / "estado", agora=lambda: relogio[0])
        with self.assertRaises(PermissionError):
            acesso.definir_senha("errado", "x" * 12)
        with self.assertRaises(ValueError):
            acesso.definir_senha(acesso.codigo, "curta")
        acesso.definir_senha(acesso.codigo, "uma senha comprida")
        self.assertNotIn("comprida", (self.repo / "estado" / "senha.json").read_text())
        self.assertIsNone(Acesso(self.repo / "estado").codigo)
        for _ in range(5):
            with self.assertRaises(PermissionError):
                acesso.entrar("não")
        with self.assertRaisesRegex(PermissionError, "espere"):
            acesso.entrar("uma senha comprida")
        relogio[0] += 61
        sessao = acesso.entrar("uma senha comprida")
        relogio[0] += 3601
        self.assertIsNone(acesso.sessao(sessao))


class Web(Base):
    def setUp(self):
        super().setUp()
        self.falso = Falso({"portal": "running"})
        self.acesso = Acesso(self.repo / "estado")
        self.servidor = criar_servidor(("127.0.0.1", 0), self.instancia(self.falso), self.acesso, {"127.0.0.1"})
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()
        self.addCleanup(self.servidor.server_close)
        self.addCleanup(self.servidor.shutdown)

    def pedir(self, metodo, caminho, campos=None, **cabecalhos):
        c = HTTPConnection("127.0.0.1", self.servidor.server_port, timeout=5)
        c.request(metodo, caminho, urlencode(campos or {}), cabecalhos)
        r = c.getresponse()
        return r.status, r.read().decode(), r.headers

    def test_sem_sessao_nao_ha_estado_nem_acao(self):
        status, html, _ = self.pedir("GET", "/")
        self.assertIn("Primeiro acesso", html)
        self.assertNotIn("Núcleo", html)
        self.assertNotIn(self.acesso.codigo, html)
        self.assertEqual(self.pedir("POST", "/desligar", {"recurso": "nucleo"})[0], 403)
        self.assertEqual(self.pedir("GET", "/", Host="evil.example")[0], 421)
        self.assertFalse(self.falso.pedidos)

    def test_acao_exige_csrf_e_mesma_origem(self):
        status, _, cabecalhos = self.pedir("POST", "/primeiro-acesso",
                                           {"codigo": self.acesso.codigo, "senha": "uma senha comprida"})
        self.assertEqual(status, 303)
        cookie = cabecalhos["Set-Cookie"].split(";")[0]
        self.assertIn("SameSite=Strict", cabecalhos["Set-Cookie"])
        status, html, _ = self.pedir("GET", "/", Cookie=cookie)
        self.assertIn("Núcleo", html)
        csrf = self.acesso.sessao(cookie.split("=", 1)[1])["csrf"]
        self.assertEqual(self.pedir("POST", "/reiniciar", {"recurso": "nucleo"}, Cookie=cookie)[0], 403)
        self.assertEqual(self.pedir("POST", "/reiniciar", {"recurso": "nucleo", "csrf": csrf}, Cookie=cookie,
                                    Origin="http://evil.example")[0], 403)
        self.assertEqual(self.pedir("POST", "/reiniciar", {"recurso": "nucleo", "csrf": csrf}, Cookie=cookie)[0], 303)
        self.assertIn('"reiniciar"', (self.repo / "estado" / "acoes.log").read_text())


if __name__ == "__main__":
    unittest.main()
