# ADR 024 — O repositório é o núcleo

**Status:** aceita — 2026-11-30. Gastos e Saúde já saíram; o IPED (`apps/forense`) ainda não.

## Contexto

Os ADRs 022 e 023 tornaram os domínios extensões e permitiram ligá-las de fora do repositório, mas os
dois domínios que provaram o contrato (Gastos, ADR 021, e Saúde) continuaram dentro de `apps/`. O efeito
foi o de sempre: o núcleo cresce com o que é de um uso particular, os testes do núcleo passam a depender
de `fin:` e o site anuncia como "o projeto" o que é uma aplicação dele. E, dentro do mesmo repositório, a
fronteira não era testada de verdade: as extensões importavam o que quisessem do núcleo, inclusive
funções privadas (`artifacts.tasks._ler_mhtml`, `_html_do_mhtml`, `accounts.views.orgs_do_usuario`).
Uma refatoração no núcleo as quebraria sem aviso.

## Decisão

1. **Este repositório guarda só o núcleo**: captura e pipeline, artefatos, alegações e evidências,
   classificação e `policy_engine`, eventos, contas e organizações, cluster e pares, federação, o host de
   extensões e o do Agora, o acervo genérico e o parser por tipo de página (que declara schema e valida;
   quem decide o que fazer com a extração é a extensão). Um domínio (finanças pessoais, saúde, construção,
   perícia) é uma extensão e vive noutro repositório.
2. **A extensão só entra no núcleo por uma porta**: `apps.extensoes.nucleo` (modelos, alegações, acesso
   por organização, conteúdo capturado, eventos, dados e etapas), além do `apps.extensoes.contrato`. Os nomes
   são resolvidos na hora do uso, como se a extensão importasse o módulo de origem.
   `tests/test_arquitetura_extensoes.py` falha se uma extensão instalada, ou um dos `exemplos/`, importar
   outra coisa de `apps.*` ou `config.*`, ou se uma extensão viver em `apps/`. Ampliar a porta sobe
   `API_EXTENSOES` (agora 6). Tirar ou mudar o sentido de um nome quebra as extensões, por isso só se faz
   com ADR.
3. **Como a instância recebe a extensão**: a pasta `EXTENSOES_DIR` (padrão `./extensoes`, ignorada pelo
   git) é montada só leitura em `/opt/ia-extensoes`, que está no `PYTHONPATH` do portal, dos workers, do
   beat e do bootstrap. `EXTENSOES` nomeia o que se liga. A extensão sem dependências além das do núcleo
   roda assim; a que precisa de pacote `pip` próprio pede uma imagem derivada (de quem implanta).
4. **O núcleo se testa sem domínio**: a suíte usa `config.settings.teste`, que liga só
   `tests/extensao_teste` (vocabulário `tst:`, dois tipos com piso). Os testes de um domínio vão com ele.
5. **Gastos e Saúde** foram para o repositório irmão `inteligencia-aberta-extensoes` (pacotes `ia_gastos` e
   `ia_saude`, entry points `gastos` e `saude`), com seus testes (rodam no container do portal,
   `scripts/testar.sh` de lá) e docs. Os *labels* do Django continuam `financeiro` e `saude`: tabelas e
   migrations são as mesmas e os dados de uma instância existente seguem valendo.

## Consequências

- O site e o `CLAUDE.md` descrevem o núcleo; os domínios aparecem como exemplos de extensão.
- Os templates das extensões ainda estendem `base.html` e citam nomes de rota do núcleo: é acoplamento de
  apresentação, fora do teste de imports. Fica como está até doer.
- **Pendente: o IPED** (`apps/forense`, `infra/iped`, serviços `iped` e `worker-iped` no compose). Ainda
  não é extensão, e o acervo do núcleo usa `forense.caminhos`. Sair exige decidir como uma extensão traz
  um serviço de compose próprio (um arquivo `-f` do repositório da extensão é o candidato).
- Os ADRs 021 e 022 citam `apps/financeiro` e `apps/saude`: são registro histórico e não foram reescritos.
