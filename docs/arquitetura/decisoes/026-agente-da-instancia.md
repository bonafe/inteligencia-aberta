# ADR 026 — Agente e painel da instância

**Status:** aceita — 2026-12-04. Implementados o controle (2026-12-04) e a instalação do zero (2026-12-05), nesta máquina.

## Contexto

Quem administra uma instância precisa escolher e controlar o que sobe sem usar a linha de comando. Isso exige
falar com o Docker, o que equivale a controlar a máquina; o portal, exposto a usuários e possivelmente à
internet, não pode ter esse acesso.

## Decisão

1. **Um agente separado** (`services/agente/`, `docker-compose.agente.yml`), em projeto compose próprio, é o
   único com o socket do Docker. Ele serve o próprio painel; o portal não tem acesso a ele.
2. **Catálogo fechado** (`agente/recursos.py`): núcleo, Agora, Ollama, IPED e Caddy. A tela envia a chave de um
   recurso e variáveis declaradas, com formato validado. Não há comando livre, imagem ou volume informados.
3. **Nunca apaga dados:** sem `down -v` nem remoção de volume. Atualizar código (`git pull`) fica fora.
4. **O estado fica no `.env`** (`COMPOSE_PROFILES` e variáveis), para o `docker compose` manual e a automação
   verem o mesmo. Segredos que faltam são gerados; os existentes nunca são trocados.
5. **Adota a instância existente** pelos rótulos do compose. Instância subida com outro arquivo de ambiente é só
   observada.
6. **Acesso:** loopback por padrão; código de primeiro acesso no terminal, senha (scrypt), sessão de uma hora,
   CSRF, conferência de `Host` e origem, trava por tentativas, registro das ações só por acréscimo.
7. Só biblioteca padrão do Python e HTML sem JavaScript, para haver pouco a auditar.

8. **Instalação só onde não há nada:** recusa com `.env`, contêineres ou dados existentes, porque segredos novos
   tornariam banco e armazenamento inacessíveis. A pasta de dados é definida ao subir o agente, nunca pela tela.
   Num domínio público o dono é criado junto, para um estranho não ser o primeiro cadastro.

## Consequências

- Quem entra no painel controla a máquina. Uma falha no agente tem o mesmo alcance.
- O painel não tem TLS próprio: acesso remoto só por VPN ou túnel SSH.
- As ações do painel ficam no registro do agente, não no `AuditLog` do portal.
- Variáveis que existam só no ambiente do shell que subiu a instância se perdem quando o agente a recria.
- Faltam: backup e guarda como recursos (o papel “guarda de backups” vem com eles), controle de outras máquinas.
