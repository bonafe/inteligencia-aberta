import os
from datetime import timedelta
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent

# Load environment variables from the root .env file
env_path = BASE_DIR.parent.parent / ".env"
load_dotenv(dotenv_path=env_path)

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "inseguro-apenas-para-dev")

DEBUG = False

ALLOWED_HOSTS = []

# Registro público de contas: **aberto por padrão**, em qualquer ambiente. O primeiro
# usuário que se cadastra vira superusuário (o administrador da instância); quem
# se cadastra depois ganha uma conta e uma organização só sua e não vê nada dos
# outros até receber permissão (o isolamento é por organização). REGISTRO_ABERTO=false
# é o travão opcional: fecha o cadastro assim que existe o primeiro usuário.
REGISTRO_ABERTO = os.environ.get("REGISTRO_ABERTO", "true").lower() == "true"

INSTALLED_APPS = [
    # daphne precisa vir ANTES de staticfiles: ele substitui o runserver por um
    # servidor ASGI de desenvolvimento, e é o que faz o WebSocket funcionar em dev
    # sem mudar o comando do docker-compose.override.yml.
    "daphne",
    "channels",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework_simplejwt",
    "drf_spectacular",
    "apps.accounts.apps.AccountsConfig",
    "apps.artifacts.apps.ArtifactsConfig",
    "apps.infrastructure.apps.InfrastructureConfig",
    "apps.events.apps.EventsConfig",
    "apps.cluster.apps.ClusterConfig",
    "apps.federacao.apps.FederacaoConfig",
    "apps.forense.apps.ForenseConfig",
    "apps.agora.apps.AgoraConfig",
    "apps.extensoes.apps.ExtensoesConfig",
    # Domínios (Gastos, Saúde…) não vivem aqui: são extensões ligadas por EXTENSOES (ADR 024).
]

# Extensões de fora do repositório, escolhidas pelo administrador da instância (ADR 023):
# EXTENSOES=nome-do-entry-point,pacote.apps.MinhaConfig
from config.extensoes_externas import apps_das_extensoes  # noqa: E402

INSTALLED_APPS += [a for a in apps_das_extensoes(os.environ.get("EXTENSOES", "")) if a not in INSTALLED_APPS]

# Identidades de login (ADR 028): e-mails verificados, entrar por código, provedores externos e
# passkey, tudo pelo django-allauth, sob /contas/. Um provedor só entra se a instância tiver as
# credenciais do aplicativo dela (config/identidades.py); sem elas ele nem existe.
from config.identidades import apps_dos_provedores, provedores_configurados  # noqa: E402

SOCIALACCOUNT_PROVIDERS = provedores_configurados(os.environ)
INSTALLED_APPS += [
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.mfa",
    *apps_dos_provedores(SOCIALACCOUNT_PROVIDERS),
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # Serve os estáticos a partir do próprio processo ASGI. Sem isto, o daphne
    # de produção (ver Dockerfile) não entregaria o CSS/JS do painel de eventos
    # e da galeria — o runserver de desenvolvimento os serve sozinho, o que
    # esconderia o problema até o deploy.
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    # Exige sessão autenticada em toda URL fora da allowlist (secure-by-default).
    # Precisa vir DEPOIS do AuthenticationMiddleware (usa request.user).
    "apps.accounts.middleware.LoginRequiredMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "allauth.account.middleware.AccountMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.extensoes.context_processors.extensoes",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("POSTGRES_DB", "inteligencia_aberta"),
        "USER": os.environ.get("POSTGRES_USER", "postgres"),
        "PASSWORD": os.environ.get("POSTGRES_PASSWORD", ""),
        "HOST": os.environ.get("POSTGRES_HOST", "db"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
    }
}

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Sao_Paulo"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
# Ativos próprios do projeto (árvore JSON compartilhada entre a galeria e o
# painel de eventos). Em produção, `collectstatic` os leva para STATIC_ROOT.
STATICFILES_DIRS = [BASE_DIR / "static"]

# WhiteNoise com hash no nome do arquivo: permite cache longo sem servir
# versão velha depois de um deploy. Exige `collectstatic` (feito no Dockerfile).
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "/entrar/"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "/entrar/"

# ── Identidades (ADR 028) ────────────────────────────────────────────────────
AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]
ACCOUNT_ADAPTER = "apps.accounts.adapters.ContaAdapter"
SOCIALACCOUNT_ADAPTER = "apps.accounts.adapters.ContaSocialAdapter"
ACCOUNT_LOGIN_METHODS = {"username", "email"}
ACCOUNT_SIGNUP_FIELDS = ["email*", "username*", "password1*", "password2*"]
# "optional": o e-mail não verificado entra, como sempre entrou (a instância sem SMTP precisa
# funcionar). A verificação vale para o que depende dela: entrar por código, recuperar senha,
# e o e-mail só conta como identidade depois de confirmado.
ACCOUNT_EMAIL_VERIFICATION = "optional"
ACCOUNT_LOGIN_BY_CODE_ENABLED = True            # entrar sem senha, com um código enviado ao e-mail
ACCOUNT_FORMS = {"request_login_code": "apps.accounts.forms.PedidoDeCodigoForm"}   # código só a e-mail verificado
ACCOUNT_REAUTHENTICATION_REQUIRED = True        # juntar/tirar identidade pede a senha (ou outra prova) de novo
# Nunca une contas sozinho por e-mail igual: quem tem a mesma pessoa em duas contas entra por uma
# e conecta a outra. Evita tomada de conta por um provedor que não garanta o e-mail.
SOCIALACCOUNT_EMAIL_AUTHENTICATION = False
SOCIALACCOUNT_STORE_TOKENS = False              # guarda só a prova de identidade, não o acesso à conta do provedor
SOCIALACCOUNT_LOGIN_ON_GET = False              # o botão do provedor é um POST (CSRF)
MFA_SUPPORTED_TYPES = ["totp", "recovery_codes", "webauthn"]
MFA_PASSKEY_LOGIN_ENABLED = True

# ── Provedor OpenID Connect (ADR 029) ────────────────────────────────────────
# A instância como emissor de identidade para apps satélites (SPAs, extensão): código de
# autorização com PKCE. Só liga com a chave privada da instância. Os tokens provam QUEM a pessoa
# é (escopos openid/profile/email); acesso a dados é outra decisão e ainda não existe.
from config.oidc import chave_privada  # noqa: E402

IDP_OIDC_PRIVATE_KEY = chave_privada(os.environ)
if IDP_OIDC_PRIVATE_KEY:
    INSTALLED_APPS += ["allauth.idp.oidc"]
IDP_OIDC_ACCESS_TOKEN_FORMAT = "opaque"
IDP_OIDC_ADAPTER = "apps.accounts.oidc.OIDCAdapter"   # escopos entrada:<chave> (ADR 030)
IDP_OIDC_DCR_ENABLED = False                    # nada de registro aberto de clientes: só dono/admin
IDP_OIDC_INTROSPECTION_ENABLED = False
# Conexão durável dos apps (ADR 031): o refresh token é trocado a cada uso e expira sem uso em 90 dias.
IDP_OIDC_ROTATE_REFRESH_TOKEN = True
IDP_OIDC_REFRESH_TOKEN_EXPIRES_IN = 90 * 24 * 3600

# E-mail: sem EMAIL_HOST a instância "envia" para o log do portal (serve em dev e no primeiro
# boot; a tela de identidades avisa). Com EMAIL_HOST usa SMTP de verdade.
EMAIL_HOST = os.environ.get("EMAIL_HOST", "")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "true").lower() == "true"
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "Inteligência Aberta <nao-responda@localhost>")
EMAIL_BACKEND = (
    "django.core.mail.backends.smtp.EmailBackend" if EMAIL_HOST
    else "django.core.mail.backends.console.EmailBackend"
)

REDIS_URL = os.environ.get("REDIS_URL", "redis://redis:6379/0")
CELERY_BROKER_URL = REDIS_URL
# Cache no Redis (banco 2). Guarda os nonces do canal assinado entre instâncias
# (anti-replay): precisa ser compartilhado entre processos — um cache por processo
# deixaria um replay passar por outro worker.
CACHE_URL = os.environ.get("CACHE_URL", REDIS_URL.rsplit("/", 1)[0] + "/2")
CACHES = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": CACHE_URL}}
CELERY_RESULT_BACKEND = REDIS_URL
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TIMEZONE = "America/Sao_Paulo"
CELERY_TASK_TRACK_STARTED = True

# ── Tempo real (Django Channels) ─────────────────────────────────────────────
# O painel de eventos recebe cada etapa do pipeline por WebSocket. O channel
# layer usa o db 1 do Redis, separado do broker do Celery (db 0), para que a
# fila de tarefas e o fanout do painel não compartilhem keyspace.
ASGI_APPLICATION = "config.asgi.application"

CHANNEL_LAYER_URL = os.environ.get("CHANNEL_LAYER_URL", REDIS_URL.rsplit("/", 1)[0] + "/1")
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {"hosts": [CHANNEL_LAYER_URL], "capacity": 2000, "expiry": 30},
    },
}

QDRANT_HOST = os.environ.get("QDRANT_HOST", "qdrant")
QDRANT_PORT = int(os.environ.get("QDRANT_PORT", "6333"))
EMBEDDING_MODEL = os.environ.get(
    "EMBEDDING_MODEL",
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
)
EMBEDDING_DIM = int(os.environ.get("EMBEDDING_DIM", "384"))
FRAGMENT_CHUNK_SIZE = int(os.environ.get("FRAGMENT_CHUNK_SIZE", "1000"))
FRAGMENT_OVERLAP = int(os.environ.get("FRAGMENT_OVERLAP", "100"))

# Quantos artefatos-documento mais recentes entram na carga inicial do Mapa
# Vivo (apps/artifacts graph.py) — o restante é acessível via paginação "carregar mais antigos".
MAPA_VIVO_LIMITE_ARTEFATOS = int(os.environ.get("MAPA_VIVO_LIMITE_ARTEFATOS", "150"))

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
# Chave que cifra em repouso as chaves de LLM cadastradas por organização
# (`LLMProvider.api_key_encrypted`, Fernet). Opcional: sem ela, deriva-se de
# DJANGO_SECRET_KEY — nesse caso trocar o SECRET_KEY invalida as chaves salvas.
# Para trocar de forma controlada, defina esta (32 bytes em base64 urlsafe:
# `python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`).
FIELD_ENCRYPTION_KEY = os.environ.get("FIELD_ENCRYPTION_KEY", "")
LLM_CLASSIFIER_MODEL = os.environ.get("LLM_CLASSIFIER_MODEL", "claude-haiku-4-5")
LLM_EXTRACTOR_MODEL = os.environ.get("LLM_EXTRACTOR_MODEL", "claude-sonnet-5")

# Ollama é uma capacidade do NÓ (ADR 009), não da stack. OLLAMA_HOST é o Ollama que
# ESTA instância usa — e só ela, de dentro dos containers:
#   container → http://ollama:11434 (serviço do compose, `COMPOSE_PROFILES=ollama`)
#   nativo    → http://host.docker.internal:11434 (padrão; Macs, onde o Docker não
#               acessa a GPU Metal; exige `extra_hosts: host-gateway` no Linux)
#   nenhum    → vazio: esta máquina não tem LLM local e depende dos peers do cluster
# Commit do build, gravado na imagem pelo Dockerfile (não vem do ambiente). Exposto em /health e aos pares.
try:
    IA_VERSION = Path("/etc/ia-version").read_text().strip()
except OSError:
    IA_VERSION = ""

OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://host.docker.internal:11434")
# O que esta máquina ANUNCIA aos peers no heartbeat (`Maquina.ollama_endpoint`): precisa
# ser alcançável por outro nó (IP da VPN), ao contrário de `http://ollama:11434`, que só
# existe na rede do compose. Sem valor, cai em OLLAMA_HOST (comportamento anterior).
OLLAMA_ENDPOINT_ANUNCIADO = os.environ.get("OLLAMA_ENDPOINT_ANUNCIADO") or OLLAMA_HOST
OLLAMA_TIMEOUT_S = int(os.environ.get("OLLAMA_TIMEOUT_S", "120"))
# Sem isto, o Ollama usa o default de 4096 tokens de contexto mesmo em modelos
# que suportam muito mais — em modelos "thinking" o raciocínio sozinho estoura
# 4096 antes de sobrar espaço para a resposta final, e a chamada volta vazia.
OLLAMA_NUM_CTX = int(os.environ.get("OLLAMA_NUM_CTX", "4096"))
# Threads de CPU que o Ollama usa para inferência. Sem isto (e sem um Modelfile
# próprio que fixe `num_thread`), o Ollama subestima a máquina em alguns casos
# e roda com uma fração da capacidade disponível. Aplicado em toda chamada,
# para todo modelo — não depende do usuário lembrar de escolher um modelo
# "-max" específico na UI (ver infra/ollama/Modelfile-qwen-max, que faz o
# mesmo ajuste só para um modelo, para uso fora do app via `ollama run`).
# Default: todas as CPUs visíveis para o processo (o container, tipicamente
# igual ao host, salvo cgroup limitando).
OLLAMA_NUM_THREAD = int(os.environ.get("OLLAMA_NUM_THREAD") or os.cpu_count() or 4)

# ── Segurança / Autenticação ─────────────────────────────────────────────────
# JWT_SIGNING_KEY: segredo compartilhado com o orchestrator — o portal assina os
# tokens da extensão, o orchestrator valida. Cai para SECRET_KEY se não definido
# (ok em dev; em produção deve ser explícito e igual nos dois serviços).
JWT_SIGNING_KEY = os.environ.get("JWT_SIGNING_KEY", SECRET_KEY)

# INTERNAL_API_TOKEN: segredo do canal serviço-a-serviço. O orchestrator o envia
# no header X-Internal-Token ao criar artefatos; a API interna do portal valida.
INTERNAL_API_TOKEN = os.environ.get("INTERNAL_API_TOKEN", "")

# ── Cluster (apps.cluster) ───────────────────────────────────────────────────
# Cada instância é completa (banco e armazenamento próprios). O cluster cuida
# só do roteamento de LLM entre máquinas e do heartbeat; replicar dados entre
# instâncias é a federação (ADR 010). Ver ADR-006 e ADR-009.
#
# CLUSTER_MACHINE_ID: id da `Maquina` que ESTA instância representa. Vazio na
# instalação comum — a própria instância se autorregistra no heartbeat quando
# há uma única organização (ver apps/cluster/tasks.py).
CLUSTER_MACHINE_ID = os.environ.get("CLUSTER_MACHINE_ID", "")
# LLM_GATEWAY_TOKEN: segredo do gateway compatível com OpenAI em
# POST /v1/chat/completions (apps.cluster.gateway) — só fala com Ollama das
# máquinas do cluster, nunca com provider externo. Vazio = gateway desligado
# (404), fail-closed por padrão.
LLM_GATEWAY_TOKEN = os.environ.get("LLM_GATEWAY_TOKEN", "")
# Base (sem /v1) que esta máquina ANUNCIA aos peers para chegarem ao seu gateway
# pela VPN, ex.: http://100.64.0.7:8000. Vazio = não anuncia (peers não a usam
# via gateway). Só faz sentido com LLM_GATEWAY_TOKEN definido.
LLM_GATEWAY_ENDPOINT_ANUNCIADO = os.environ.get("LLM_GATEWAY_ENDPOINT_ANUNCIADO", "")

SIMPLE_JWT = {
    "SIGNING_KEY": JWT_SIGNING_KEY,
    "ALGORITHM": "HS256",
    "ACCESS_TOKEN_LIFETIME": timedelta(hours=12),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "AUTH_HEADER_TYPES": ("Bearer",),
}

# DRF é usado APENAS nas rotas de token (/api/v1/token/*). As demais views do
# portal continuam sendo django.views.View puras com autenticação de sessão.
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

# drf-spectacular: gera o schema OpenAPI e o Swagger UI em /api/docs/.
# SERVE_PERMISSIONS=AllowAny é deliberado: a página de documentação (descrição
# dos endpoints, sem dados reais) fica pública para fins didáticos e para
# desenvolvedores novos explorarem a API sem precisar de conta. Isso não afeta
# a segurança dos endpoints em si — cada um continua exigindo sua própria
# credencial (JWT, sessão ou token de serviço) quando de fato chamado.
SPECTACULAR_SETTINGS = {
    "TITLE": "Inteligência Aberta — API do Portal",
    "DESCRIPTION": (
        "Endpoints REST do portal: emissão/renovação de JWT usado pela extensão "
        "Chrome. A criação de artefatos (canal orchestrator→portal) é uma view "
        "Django simples protegida por token de serviço e não aparece aqui — "
        "ver docs/seguranca/autenticacao.md."
    ),
    "VERSION": "1.0.0",
    "SERVE_PERMISSIONS": ["rest_framework.permissions.AllowAny"],
    "SERVE_AUTHENTICATION": [],
}

CELERY_BEAT_SCHEDULE = {
    # Heartbeat de recursos da máquina; sem Maquina identificável a task roda e
    # não faz nada (ver apps/cluster/tasks.py:emitir_heartbeat_maquina).
    "emitir-heartbeat-maquina": {
        "task": "apps.cluster.tasks.emitir_heartbeat_maquina",
        "schedule": 30.0,
    },
    # Cada instância puxa o estado dos pares próprios (canal assinado). Ver apps/cluster/pull.py.
    "puxar-pares": {
        "task": "apps.cluster.tasks.puxar_pares",
        "schedule": 30.0,
    },
    # Acompanha as operações de modelo (progresso dos pares; operações travadas). Barato: sai cedo se não há nada ativo.
    "acompanhar-operacoes": {
        "task": "apps.cluster.tasks.acompanhar_operacoes",
        "schedule": 5.0,
    },
}
# Catch-up do pipeline: cada instância varre os seus próprios artefatos.
CELERY_BEAT_SCHEDULE["scan-unprocessed-documents"] = {
    "task": "apps.artifacts.tasks.scan_unprocessed_documents",
    "schedule": 120.0,  # a cada 2 minutos
}

# ── Canal assinado entre instâncias (apps.federacao.canal) ───────────────────
# FEDERACAO_ENDPOINT_ANUNCIADO: a base por onde os pares alcançam ESTA instância
# (ex.: http://100.x.y.z:8000, o IP da VPN). Vai nos convites de enrolamento.
FEDERACAO_ENDPOINT_ANUNCIADO = os.environ.get("FEDERACAO_ENDPOINT_ANUNCIADO", "").rstrip("/")
# Tolerância de relógio entre instâncias (segundos); exige NTP nas duas pontas.
FEDERACAO_JANELA_RELOGIO_S = int(os.environ.get("FEDERACAO_JANELA_RELOGIO_S", "60"))
# Permite par por HTTP puro em endereço público (desaconselhado; ver endpoints.py).
FEDERACAO_PERMITE_HTTP_PUBLICO = os.environ.get("FEDERACAO_PERMITE_HTTP_PUBLICO", "false").lower() == "true"
# Limite de requisições por minuto de cada par ao canal de controle.
FEDERACAO_LIMITE_POR_MINUTO = int(os.environ.get("FEDERACAO_LIMITE_POR_MINUTO", "120"))

# Administração do Ollama (apps.cluster.ollama_admin): por padrão só o registry oficial.
OLLAMA_PERMITE_REGISTRY_EXTERNO = os.environ.get("OLLAMA_PERMITE_REGISTRY_EXTERNO", "false").lower() == "true"
# Onde o volume do Ollama está montado DENTRO do container do portal (para medir o espaço livre dos
# modelos). Vazio = desconhecido: a API do Ollama não informa disco. Ver docs/deploy.md.
OLLAMA_DATA_DIR_NA_PORTAL = os.environ.get("OLLAMA_DATA_DIR_NA_PORTAL", "")
# A instalação de modelos (horas, às vezes) roda numa fila própria, com um worker dedicado de concorrência baixa
# (serviço `worker-ollama`), para não disputar com as extrações.
CELERY_TASK_ROUTES = {
    "apps.cluster.tasks.executar_operacao_modelo": {"queue": "ollama_admin"},
    # O IPED é pesado em CPU/memória: fila própria, atendida só pelo `worker-iped` (ADR 019).
    "apps.forense.tasks.executar_processamento_iped": {"queue": "iped"},
}
# Espaço mínimo que deve sobrar no volume do Ollama depois de instalar (GB).
OLLAMA_RESERVA_DISCO_GB = float(os.environ.get("OLLAMA_RESERVA_DISCO_GB", "10"))


# --- Ultima Agora (workspaces colaborativos) ---
# O portal emite tokens curtos (HS256) que o serviço `agora-sync` valida. O segredo é compartilhado entre os
# dois; em produção é obrigatório (config/settings/production.py). Em desenvolvimento cai para um valor fixo.
AGORA_SYNC_SECRET = os.environ.get("AGORA_SYNC_SECRET", "inseguro-apenas-para-dev-agora-sync-0123456789")
# Endereço do serviço de tempo real **como o navegador o enxerga** (ws:// ou wss://). Vazio = o Agora funciona
# só localmente, sem colaboração.
AGORA_SYNC_URL = os.environ.get("AGORA_SYNC_URL", "")
# Canal servidor-a-servidor para avisar mudança de papel às conexões abertas (opcional).
AGORA_SYNC_ADMIN_URL = os.environ.get("AGORA_SYNC_ADMIN_URL", "")
AGORA_SYNC_ADMIN_TOKEN = os.environ.get("AGORA_SYNC_ADMIN_TOKEN", "")
# Offline-first: TETO do nível de classificação que o navegador de qualquer usuário pode guardar localmente (cópias do que
# ele consultou, para trabalhar sem rede). Cada pessoa escolhe o próprio nível em Configurações → Dados neste dispositivo,
# sempre até este teto (o padrão de cada um é `interno`, ou o teto, se menor). É decisão de segurança da instância: o que fica
# guardado viaja com o dispositivo e o IndexedDB não é cifrado. publico < interno < restrito < confidencial; `nenhum` desliga.
AGORA_OFFLINE_CACHE_NIVEL = os.environ.get("AGORA_OFFLINE_CACHE_NIVEL", "restrito").strip().lower() or "restrito"
if AGORA_OFFLINE_CACHE_NIVEL not in ("nenhum", "publico", "interno", "restrito", "confidencial"):
    raise RuntimeError(f"AGORA_OFFLINE_CACHE_NIVEL inválido: {AGORA_OFFLINE_CACHE_NIVEL!r} (nenhum, publico, interno, restrito ou confidencial)")


# --- Processamento forense com o IPED (apps.forense, ADR 019) ---
# Raízes do servidor de onde o IPED pode LER (separadas por ":"). Vazio = nada pode ser processado.
# Quem escolhe o que processar escolhe DENTRO delas; nunca digita um caminho livre do host.
IPED_RAIZES_PERMITIDAS = [r for r in os.environ.get("IPED_RAIZES_PERMITIDAS", "").split(":") if r]
# Onde o IPED está instalado e onde grava os casos (no container do `worker-iped`).
IPED_HOME = os.environ.get("IPED_HOME", "/opt/iped")
IPED_SAIDA_DIR = os.environ.get("IPED_SAIDA_DIR", "/iped-saida")
# Teto de tempo de um processamento (segundos). 0 = sem teto.
IPED_TIMEOUT_S = int(os.environ.get("IPED_TIMEOUT_S", str(24 * 3600)))
# Diretório de trabalho compartilhado com o contêiner `iped` (pedidos/estado/logs por arquivo) e a raiz de
# entrada somente leitura que ele enxerga. O portal só escreve pedidos; quem roda o IPED é o `iped-runner`.
IPED_TRABALHO_DIR = os.environ.get("IPED_TRABALHO_DIR", "/trabalho")
IPED_ENTRADA_RAIZ = os.environ.get("IPED_ENTRADA_RAIZ", "/entrada")
