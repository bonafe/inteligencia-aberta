# ADR 028 — Várias identidades de login por pessoa

**Status:** aceita — 2026-12-06 (Fase 1 implementada; Google, LinkedIn, Instagram, TikTok e passkey já ligados por configuração, ainda **não testados contra os provedores reais**).

## Contexto

O portal só tinha usuário e senha, um `User.email` sem verificação e nenhum envio de e-mail. A meta é baixar a
barreira para começar a usar a plataforma: cadastrar-se por e-mail ou por um provedor que a pessoa já tem, e
poder **juntar várias identidades à mesma conta** (vários e-mails, Google, LinkedIn, Instagram, TikTok,
passkey), provando quem é por qualquer uma.

## Decisão

1. **django-allauth** (sob `/contas/`) em vez de código próprio de autenticação: e-mails múltiplos com
   verificação, entrada por código, OAuth/OIDC, passkey (`allauth.mfa`) e conectar/desconectar já resolvidos e
   revisados por muita gente. O projeto acrescenta só os adaptadores (`apps/accounts/adapters.py`), a tela
   `/identidades/` e a trilha de auditoria.
2. **Uma pessoa, uma conta, várias identidades.** `EmailAddress`, `SocialAccount` e `Authenticator` do allauth
   apontam para o mesmo `User`. `/entrar/` e `/registro/` continuam as telas do portal (as rotas
   `/contas/login/` e `/contas/signup/` redirecionam para elas), para a regra "primeiro usuário vira
   administrador" e o travão `REGISTRO_ABERTO` valerem num só lugar (`services.cadastro_permitido` e
   `finalizar_cadastro`), inclusive no cadastro por provedor.
3. **Vínculo só por quem já está logado; nunca fusão automática.** `SOCIALACCOUNT_EMAIL_AUTHENTICATION=False`:
   um provedor com o e-mail de uma conta existente **não** entra nela. Juntar e tirar identidade pede
   autenticar de novo (`ACCOUNT_REAUTHENTICATION_REQUIRED`).
4. **Mínimo de dado do provedor.** `SOCIALACCOUNT_STORE_TOKENS=False`: guarda-se o `uid` (prova de identidade),
   não o acesso à conta do provedor.
5. **Provedor só existe com credencial da própria instância** (`<PROVEDOR>_CLIENT_ID` e `_SECRET`;
   `config/identidades.py`). Nada do dono no repositório.
6. **E-mail opcional na infraestrutura.** `ACCOUNT_EMAIL_VERIFICATION="optional"`: sem SMTP a instância funciona
   e os links vão para o log. Entrar por código só vai a endereço verificado.
7. **Trilha.** Adicionar, confirmar e remover identidade grava `AuditLog` (`identidade.*`), com e-mail mascarado e
   sem segredo. Não altera o modelo `AuditLog`.

## Alternativas

- **Implementação própria** (modelo `Identidade`, fluxos OAuth e e-mail): controle total, mas é código de
  autenticação para manter e auditar sozinhos. Rejeitada.
- **Unir contas automaticamente por e-mail verificado:** mais fluido, porém só é seguro com provedores que
  garantam o e-mail, e um provedor que minta toma a conta. Rejeitada; pode voltar por provedor, depois.
- **Verificação de e-mail obrigatória sempre:** bloquearia instâncias sem SMTP, inclusive o primeiro cadastro.

## Limites e pendências

- Instagram: o login básico foi descontinuado; o provedor do allauth passa pela Meta e precisa de aplicativo
  revisado. TikTok: Login Kit. **Nenhum dos quatro foi exercitado contra o provedor real.**
- A extensão do navegador autentica por JWT de usuário e senha: quem entrou só por provedor precisa definir senha.
- Sem convite por e-mail para organização (ainda por nome de usuário, `/membros/`).
- Usar a identidade como alegação/`did:key` da federação e SSO para apps SPA externos ficam para depois.
- Quem já tinha usuário: o `User.email` antigo não vira `EmailAddress` sozinho (fase sem compatibilidade).
