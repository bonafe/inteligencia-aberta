"""O painel: HTML montado no servidor, sem JavaScript. Uma ação demorada por vez, em segundo plano."""

import threading
from html import escape
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import env, instalacao, recursos
from .instancia import Instancia, Recusado
from .seguranca import Acesso

CORPO_MAXIMO = 16384
ESTILO = """
:root{--fundo:#f4f5f7;--cartao:#fff;--texto:#111827;--suave:#5b6472;--borda:#d9dde3;--acao:#1d4ed8;--erro:#b91c1c;--ok:#15803d}
@media(prefers-color-scheme:dark){:root{--fundo:#0f1216;--cartao:#181d24;--texto:#e6e9ee;--suave:#9aa4b2;--borda:#2c343f;--acao:#3b82f6;--erro:#f87171;--ok:#4ade80}}
body{margin:0;background:var(--fundo);color:var(--texto);font:15px/1.5 system-ui,sans-serif}
main{max-width:52rem;margin:0 auto;padding:1rem}
section{background:var(--cartao);border:1px solid var(--borda);border-radius:10px;padding:1rem 1.25rem;margin:1rem 0}
h1{font-size:1.4rem}h2{font-size:1.05rem;margin:.2rem 0}.suave{color:var(--suave);font-size:.88rem}
.erro{color:var(--erro)}.ok{color:var(--ok)}form{display:inline}label{display:block;margin:.5rem 0 .2rem}
label.opcao{display:flex;gap:.5rem;align-items:baseline}label.opcao input{width:auto}
select{background:var(--fundo);color:var(--texto);border:1px solid var(--borda);border-radius:6px;padding:.5rem;max-width:30rem;width:100%}
code{word-break:break-all}
input{background:var(--fundo);color:var(--texto);border:1px solid var(--borda);border-radius:6px;padding:.5rem;width:100%;box-sizing:border-box;max-width:30rem}
button{background:var(--acao);color:#fff;border:0;border-radius:6px;padding:.55rem .9rem;margin:.5rem .4rem 0 0;cursor:pointer;font:inherit}
button.menor{background:transparent;color:var(--texto);border:1px solid var(--borda)}
pre{background:var(--fundo);border:1px solid var(--borda);border-radius:6px;padding:.75rem;overflow:auto;max-height:30rem;font-size:.78rem}
a{color:var(--acao)}
"""


class Tarefa:
    """A ação em andamento ou a última terminada."""

    def __init__(self):
        self.trava = threading.Lock()
        self.nome, self.rodando, self.erro, self.saida = "", False, "", ""

    def iniciar(self, nome: str, funcao, ao_fim) -> bool:
        if not self.trava.acquire(blocking=False):
            return False
        self.nome, self.rodando, self.erro, self.saida = nome, True, "", ""

        def rodar():
            try:
                self.saida = funcao()
            except (Recusado, ValueError) as e:
                self.erro = str(e)
            except Exception as e:                      # o painel não cai por causa de uma ação
                self.erro = f"falha inesperada: {type(e).__name__}"
            finally:
                self.rodando = False
                ao_fim(not self.erro)
                self.trava.release()

        threading.Thread(target=rodar, daemon=True).start()
        return True


def pagina(titulo: str, corpo: str, atualizar: bool = False) -> str:
    recarga = '<meta http-equiv="refresh" content="4">' if atualizar else ""
    return (f'<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">{recarga}'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(titulo)}</title>'
            f'<style>{ESTILO}</style></head><body><main><h1>{escape(titulo)}</h1>{corpo}</main></body></html>')


def pagina_de_acesso(configurado: bool, erro: str = "") -> str:
    aviso = f'<p class="erro">{escape(erro)}</p>' if erro else ""
    if configurado:
        corpo = ('<section><form method="post" action="/entrar"><label>Senha</label>'
                 '<input type="password" name="senha" required autofocus><br><button>Entrar</button></form></section>')
    else:
        corpo = ('<section><p>Primeiro acesso. O código aparece no terminal da máquina:<br>'
                 '<span class="suave">docker compose -f docker-compose.agente.yml logs agente</span></p>'
                 '<form method="post" action="/primeiro-acesso"><label>Código</label><input name="codigo" required>'
                 '<label>Nova senha (12 caracteres ou mais)</label><input type="password" name="senha" required>'
                 '<br><button>Definir senha</button></form></section>')
    return pagina("Painel da instância", aviso + corpo)


def _botao(acao: str, csrf: str, rotulo: str, classe: str = "", **campos) -> str:
    ocultos = "".join(f'<input type="hidden" name="{k}" value="{escape(v)}">' for k, v in {"csrf": csrf, **campos}.items())
    return f'<form method="post" action="/{acao}">{ocultos}<button class="{classe}">{escape(rotulo)}</button></form>'


def _secao_maquina(m: dict) -> str:
    return (f'<section><h2>Esta máquina</h2><p>{m["cpus"]} CPUs ({escape(m["arquitetura"])}) · RAM {m["ram_livre"]:.1f} de '
            f'{m["ram_total"]:.1f} GB livres · disco dos dados {m["disco_livre"]:.0f} de {m["disco_total"]:.0f} GB livres · '
            f'GPU NVIDIA: {"sim" if m["gpu"] else "não"}</p></section>')


def pagina_instalacao(instancia: Instancia, tarefa: Tarefa, csrf: str, erro: str = "", pedido: dict | None = None) -> str:
    m = instancia.maquina()
    partes = [_secao_maquina(m)]
    if motivo := instalacao.impedimento(instancia):
        partes.append(f'<section class="erro">{escape(motivo)}</section>')
    else:
        s = instalacao.sugestoes(m)
        pedido = pedido if pedido is not None else {"agora": s["agora"], "ollama": s["ollama"]}
        v = lambda nome: escape(str(pedido.get(nome, "")))
        marca = lambda nome: "checked" if pedido.get(nome) else ""
        avisos = "".join(f'<p class="suave">{escape(a)}</p>' for a in s["avisos"])
        opcoes = "".join(f'<option value="{k}"{" selected" if pedido.get("acesso") == k else ""}>{escape(r)}</option>'
                         for k, r in instalacao.ACESSOS.items())
        aviso_erro = f'<p class="erro">{escape(erro)}</p>' if erro else ""
        ollama = "" if m["mac"] else (
            f'<label class="opcao"><input type="checkbox" name="ollama" value="1" {marca("ollama")}>IA local (Ollama)</label>'
            f'<label>Modelos a baixar agora (opcional)</label><input name="modelos" value="{v("modelos")}" placeholder="qwen3.5:9b">')
        partes.append(
            f'<section><h2>Instalar o Inteligência Aberta</h2>{avisos}{aviso_erro}'
            f'<form method="post" action="/instalar"><input type="hidden" name="csrf" value="{escape(csrf)}">'
            f'<label>Nome desta instância</label><input name="nome" value="{v("nome")}" placeholder="casa" required>'
            f'<label>Como ela será acessada</label><select name="acesso">{opcoes}</select>'
            '<label>Endereço (IP na rede privada, ou o nome/domínio; vazio para “só nesta máquina”)</label>'
            f'<input name="endereco" value="{v("endereco")}">'
            '<label>E-mail para o certificado (só no domínio público)</label>'
            f'<input name="email" value="{v("email")}">'
            '<p class="suave">O núcleo (portal, captura, banco e armazenamento) vai sempre.</p>'
            f'<label class="opcao"><input type="checkbox" name="agora" value="1" {marca("agora")}>Ultima Agora em tempo real</label>'
            f'{ollama}<br><button>Instalar</button></form>'
            '<p class="suave">A primeira vez baixa e constrói as imagens: pode levar muitos minutos.</p></section>')
    partes.append(_botao("sair", csrf, "Sair", "menor"))
    return pagina("Painel da instância", "".join(partes), atualizar=tarefa.rodando)


def secao_resumo(resumo: dict) -> str:
    senha = (f'<p>Usuário <code>{escape(resumo["usuario"])}</code> · senha <code>{escape(resumo["senha"])}</code><br>'
             '<span class="suave">Anote agora e troque depois. Ela também está no .env e só é lida no primeiro início.</span></p>'
             if "senha" in resumo else
             '<p class="suave">Faça já o primeiro cadastro: quem se cadastra primeiro é o administrador.</p>')
    return (f'<section><h2>Sua instância</h2><p>Endereço: <a href="{escape(resumo["url"])}">{escape(resumo["url"])}</a></p>{senha}'
            '<p class="suave">O arquivo .env guarda as chaves desta instância. Sem ele os dados não se recuperam: '
            'guarde uma cópia em lugar seguro, fora desta máquina.</p></section>')


def pagina_principal(instancia: Instancia, tarefa: Tarefa, csrf: str, resumo: dict | None = None) -> str:
    if not instancia.env.exists():
        return pagina_instalacao(instancia, tarefa, csrf)
    partes = [secao_resumo(resumo)] if resumo else []
    m = instancia.maquina()
    partes.append(_secao_maquina(m))
    if tarefa.nome:
        estado = ("em andamento…" if tarefa.rodando else "falhou" if tarefa.erro else "concluída")
        detalhe = f"<pre>{escape(tarefa.erro)}</pre>" if tarefa.erro else ""
        classe = "erro" if tarefa.erro else "ok"
        partes.append(f'<section><h2>{escape(tarefa.nome)}: <span class="{classe}">{estado}</span></h2>{detalhe}</section>')
    impedimento = instancia.impedimento()
    if impedimento:
        partes.append(f'<section class="erro">{escape(impedimento)}</section>')
    try:
        servicos = instancia.servicos()
        ativos = instancia.perfis_ativos(servicos)
    except Recusado as e:
        servicos, ativos = {}, []
        partes.append(f'<section class="erro"><pre>{escape(str(e))}</pre></section>')
    valores = env.ler(instancia.env)
    livre = not impedimento and not tarefa.rodando
    for r in recursos.CATALOGO:
        ligado = not r.perfil or r.perfil in ativos
        linhas = "".join(f'<div class="suave">{escape(s)}: {escape(servicos.get(s, "não criado"))} · '
                         f'<a href="/log?servico={escape(s)}">log</a></div>' for s in r.servicos
                         if ligado or s in servicos)
        acoes = ""
        if livre and r.perfil and not ligado and not (r.so_producao and not instancia.producao()):
            campos = "".join(f'<label>{escape(v.rotulo)}</label><input name="v_{v.nome}" placeholder="{escape(v.exemplo)}" '
                             f'value="{escape(valores.get(v.nome, ""))}">' for v in r.variaveis)
            acoes = (f'<form method="post" action="/ligar"><input type="hidden" name="csrf" value="{escape(csrf)}">'
                     f'<input type="hidden" name="recurso" value="{r.chave}">{campos}<br><button>Ligar</button></form>')
        elif livre and ligado:
            acoes = _botao("reiniciar", csrf, "Reiniciar", "menor", recurso=r.chave)
            if r.perfil:
                acoes += _botao("desligar", csrf, "Desligar", "menor", recurso=r.chave)
            else:
                acoes = (_botao("ligar", csrf, "Subir", recurso=r.chave) + acoes
                         + _botao("desligar", csrf, "Parar tudo", "menor", recurso=r.chave)
                         + _botao("reconstruir", csrf, "Reconstruir", "menor"))
        estado = "" if not r.perfil else ('<span class="ok">ligado</span>' if ligado else '<span class="suave">desligado</span>')
        partes.append(f'<section><h2>{escape(r.rotulo)} {estado}</h2><p class="suave">{escape(r.descricao)}</p>{linhas}{acoes}</section>')
    partes.append(_botao("sair", csrf, "Sair", "menor"))
    return pagina("Painel da instância", "".join(partes), atualizar=tarefa.rodando)


def criar_servidor(endereco, instancia: Instancia, acesso: Acesso, hosts: set[str]) -> ThreadingHTTPServer:
    tarefa = Tarefa()
    instalado: dict = {}                                # resumo da instalação, só em memória

    class Pedido(BaseHTTPRequestHandler):
        server_version, sys_version = "agente", ""
        timeout = 30

        def log_message(self, *args):                   # nada de caminhos e consultas no terminal
            pass

        def _responder(self, status: int, html: str = "", destino: str = "", cookie: str = ""):
            dados = html.encode()
            self.send_response(status)
            if destino:
                self.send_header("Location", destino)
            if cookie:
                self.send_header("Set-Cookie", cookie)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(dados)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy",
                             "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "same-origin")
            self.end_headers()
            self.wfile.write(dados)

        def _host_ok(self) -> bool:
            """Contra DNS rebinding: só atende pelos nomes declarados."""
            host = self.headers.get("Host", "")
            nome = host.rsplit(":", 1)[0] if not host.endswith("]") else host
            return nome.strip("[]") in hosts

        def _chave_de_sessao(self) -> str:
            cookie = SimpleCookie(self.headers.get("Cookie", ""))
            return cookie["sessao"].value if "sessao" in cookie else ""

        def do_GET(self):
            if not self._host_ok():
                return self._responder(HTTPStatus.MISDIRECTED_REQUEST)
            url = urlsplit(self.path)
            if url.path == "/health":
                return self._responder(200, "ok")
            sessao = acesso.sessao(self._chave_de_sessao())
            if sessao is None:
                return self._responder(200, pagina_de_acesso(acesso.configurado()))
            if url.path == "/":
                return self._responder(200, pagina_principal(instancia, tarefa, sessao["csrf"], instalado or None))
            if url.path == "/log":
                servico = parse_qs(url.query).get("servico", [""])[0]
                try:
                    texto = instancia.log(servico)
                except Recusado as e:
                    texto = str(e)
                return self._responder(200, pagina(f"Log: {servico}", f'<p><a href="/">voltar</a></p><pre>{escape(texto)}</pre>'))
            return self._responder(404)

        def do_POST(self):
            if not self._host_ok():
                return self._responder(HTTPStatus.MISDIRECTED_REQUEST)
            origem = self.headers.get("Origin")
            if origem and urlsplit(origem).netloc != self.headers.get("Host"):
                return self._responder(403)
            tamanho = int(self.headers.get("Content-Length") or 0)
            if not 0 <= tamanho <= CORPO_MAXIMO:
                return self._responder(413)
            f = {k: v[0] for k, v in parse_qs(self.rfile.read(tamanho).decode(errors="replace")).items()}
            caminho = urlsplit(self.path).path
            if caminho in ("/entrar", "/primeiro-acesso"):
                return self._acessar(caminho, f)
            sessao = acesso.sessao(self._chave_de_sessao())
            if sessao is None or f.get("csrf") != sessao["csrf"]:
                return self._responder(403)
            if caminho == "/sair":
                acesso.sair(self._chave_de_sessao())
                return self._responder(303, destino="/")
            if caminho == "/instalar":
                return self._instalar(f, sessao["csrf"])
            chave = f.get("recurso", "")
            try:
                rotulo = recursos.recurso(chave).rotulo if caminho != "/reconstruir" else "instância"
            except ValueError:
                return self._responder(400)
            variaveis = {k[2:]: v for k, v in f.items() if k.startswith("v_")}
            acoes = {"/ligar": ("Ligar", lambda: instancia.ligar(chave, variaveis)),
                     "/desligar": ("Desligar", lambda: instancia.desligar(chave)),
                     "/reiniciar": ("Reiniciar", lambda: instancia.reiniciar(chave)),
                     "/reconstruir": ("Reconstruir", instancia.reconstruir)}
            if caminho not in acoes:
                return self._responder(404)
            verbo, funcao = acoes[caminho]
            acesso.registrar(caminho[1:], recurso=chave, de=self.client_address[0])
            tarefa.iniciar(f"{verbo}: {rotulo}", funcao,
                           lambda deu: acesso.registrar(f"{caminho[1:]}.fim", recurso=chave, sucesso=deu))
            return self._responder(303, destino="/")

        def _instalar(self, f, csrf):
            if tarefa.rodando:
                return self._responder(303, destino="/")
            try:
                variaveis, resumo = instalacao.planejar(instancia.maquina(), f)
                instalacao.criar_env(instancia, variaveis)
            except (ValueError, Recusado, OSError) as e:
                erro = str(e) if not isinstance(e, OSError) else "não foi possível criar o .env"
                return self._responder(400, pagina_instalacao(instancia, tarefa, csrf, erro, f))
            instalado.update(resumo)
            acesso.registrar("instalar", acesso=f.get("acesso", ""),
                             perfis=env.ler(instancia.env).get("COMPOSE_PROFILES", ""), de=self.client_address[0])
            tarefa.iniciar("Instalar: instância", instancia.subir,
                           lambda deu: acesso.registrar("instalar.fim", sucesso=deu))
            return self._responder(303, destino="/")

        def _acessar(self, caminho, f):
            try:
                if caminho == "/primeiro-acesso":
                    acesso.definir_senha(f.get("codigo", ""), f.get("senha", ""))
                sessao = acesso.entrar(f.get("senha", ""))
            except (PermissionError, ValueError) as e:
                acesso.registrar("acesso.recusado", de=self.client_address[0])
                return self._responder(403, pagina_de_acesso(acesso.configurado(), str(e)))
            acesso.registrar("acesso", de=self.client_address[0])
            return self._responder(303, destino="/", cookie=f"sessao={sessao}; HttpOnly; SameSite=Strict; Path=/")

    return ThreadingHTTPServer(endereco, Pedido)
