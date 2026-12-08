# ADR 031 — Conexão persistente e leitura pelos apps

**Status:** aceita — 2026-12-07. Exercitada com o NossoTreino em ambiente de teste (HTTPS local, dois usuários);
não em instância real nem em celular. Emenda a ADR 029 (sem renovação) e a ADR 030 (só envio).

## Contexto

Um app de uso diário precisa enviar sem a pessoa entrar a cada hora, e recuperar os dados num aparelho novo.

## Decisão

1. **Refresh token com rotação** (90 dias sem uso). Reapresentar um já trocado derruba a conexão. Trocar a senha
   derruba os apps. Vale para clientes registrados com a concessão (o `oidc_cliente` passa a dá-la).
2. **A pessoa vê e corta.** `/dispositivos/` lista os apps conectados, desconecta um ou "sai de todos os
   dispositivos" (apps e outras sessões do portal; **não** os tokens de dispositivo nem o JWT já emitido à
   extensão). Conectar e desconectar geram `AuditLog`.
3. **Leitura por escopo próprio** (`ler:<chave>`, `oidc_cliente --ler`): `GET /entrada/<chave>/`, só quando a
   extensão declara `Entrada.entregar` (API 8). Token de dispositivo nunca lê. Não há leitura genérica: a
   extensão escolhe o que devolve.
4. **A recusa de renovação leva CORS** à origem registrada do cliente; sem isso o app confunde conexão revogada
   com falta de rede.
5. **Compartilhar entre pessoas é decisão da extensão**, com consentimento de quem recebe (no NossoTreino,
   convite aceito, limitado a um aluno).

## Limites

- Um refresh token no navegador é legível por qualquer script da origem do app.
- Se a resposta de uma renovação se perde, o próximo uso parece reuso e a pessoa entra de novo.
- A leitura não passa pelo `policy_engine` (não há LLM nem terceiro): o limite é o escopo, a organização e o
  que a extensão entrega.
- Clientes registrados antes desta decisão precisam ser registrados de novo para renovar.
