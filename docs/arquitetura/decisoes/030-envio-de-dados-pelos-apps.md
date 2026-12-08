# ADR 030 — Envio de dados pelos apps (degrau 2 da integração)

**Status:** aceita — 2026-12-06. Implementado e testado no núcleo (escopo, organização, CORS, pré-voo). O `ia_plantaterra` declara a entrada `plantaterra.projeto` (um projeto por envio, ver abaixo). **Não** há ainda o lado do aplicativo nem teste com um app em página HTTPS.

## Contexto

Os apps da rede são local-first e funcionam sem a instância (P6). A integração vem em degraus (P18): 1) arquivo,
2) **envio** (só ida; é um backup), 3) sincronização (ida e volta, conflitos). O ADR 029 deu ao app uma forma de
a pessoa entrar; faltava uma porta em que ele entregue dados com esse login. A porta `/entrada/<chave>/` já existe
(ADR 025) e as extensões já sabem receber por ela (idempotente, corpo bruto guardado, projeção refeita dele).

## Decisão

1. **Reaproveitar `/entrada/<chave>/`**, não criar uma segunda API. Ela passa a aceitar também o **token OIDC da
   pessoa** (`Authorization: Bearer`, token que não começa por `iad_`), além do `TokenDispositivo`.
2. **Escopo por entrada: `entrada:<chave>`**, gerado das entradas das extensões instaladas
   (`apps/accounts/oidc.py`, `IDP_OIDC_ADAPTER`). A pessoa o concede na tela de consentimento, onde aparece como
   "Enviar dados de … (só envia; não lê nada)". O app só pode pedir os escopos de entrada com que foi registrado
   (`oidc_cliente criar --entrada <chave>`, que recusa chave desconhecida).
3. **Só envia.** O escopo não lê nada: não existe rota de leitura por token de app. A leitura veio depois, por escopo próprio (ADR 031).
4. **A extensão não muda:** recebe `receber(remetente, corpo)`; `Remetente` tem `user`, `organization`, `nome`
   (o do app), como o token de dispositivo. Idempotência e "só responde 2xx depois de gravar" seguem sendo dela.
5. **Organização por envio:** `X-Organizacao: <slug>` ou, sem ele, a mais antiga da pessoa (a individual). Precisa
   ser membro vigente e não `guest`; senão 401. O token não escolhe a organização, só a pessoa que envia.
6. **CORS só para origem https de um aplicativo registrado que tenha o escopo daquela entrada** (`origem_permitida`),
   no envio e no pré-voo (`OPTIONS`, cabeçalhos `Authorization, Content-Type, X-Organizacao`). O token de
   dispositivo não ganha CORS.

## Granularidade: a unidade do envio é o que a pessoa nomeia

Um app não manda o backup inteiro. O envio é do tamanho da **unidade que a pessoa escolhe** (P16: no PlantaTerra, o
projeto/propriedade), e quem recebe **recusa** o que passar disso, sem confiar que o app se limitou: o
`ia_plantaterra.recebimento` exige exatamente um projeto e só as fichas de espécie que as plantas dele usam.
A chave da entrada carrega a unidade (`plantaterra.projeto`). Cada extensão define a sua; o núcleo só garante
quem enviou, o escopo e a organização. Consequências boas: o corpo cabe nos 5 MB, o arquivo bruto guardado
é só o do projeto enviado, e o consentimento fala de "um projeto", não da conta toda.

## Alternativas

- **API REST nova por app/domínio:** o núcleo passaria a conhecer domínio (ADR 024). Rejeitada.
- **Escopo único `dados`:** a pessoa autorizaria "tudo" a um app. Rejeitada: um escopo por entrada deixa o
  consentimento dizer o que o app faz.
- **Deixar o app escolher a organização no token:** token de app não deve decidir onde grava. Rejeitada.

## Limites e pendências

- **Ainda não há o lado do aplicativo** (escolher o projeto, montar o envio, ligar o botão). Pelo P14 isso vira um
  adaptador/módulo que o app liga, sem o app depender da plataforma.
- **Um projeto maior que 5 MB não passa.** Com a granularidade isso deve ser raro, mas um projeto com muitos
  pontos de leitura pode estourar; a saída seria envio em partes ou um limite maior só para esta porta.
- **Custo da reconstrução:** cada envio guarda um registro e a projeção de plantios é refeita relendo todos os
  envios da organização. Envio a cada mudança fica caro com o tempo; prefira envio sob demanda.
- **A pessoa não escolhe o nível de classificação** no envio (o projeto nasce `restrito`, a ficha `interno`); a
  porta não passa cabeçalhos ao receptor.
- **Sem limite de taxa** (como no ADR 025).
- **Token vale até expirar (1 h) mesmo se a pessoa sair do papel de membro:** a checagem de papel é feita a cada envio,
  mas o escopo concedido não é revogável por tela (só revogando o token no allauth).
- **Cliente vanilla:** `clients/js/entrada-cliente/` (entrar por PKCE, guardar o token na sessão, enviar; sem texto de interface, erros por código) é a origem de uma cópia rastreável (P19, `scripts/copiar_cliente_js.sh`, com `--conferir`). Usado hoje só pelo PlantaTerra. Renovação e leitura são opcionais desde a ADR 031; fila e reenvio ficam com cada app.
- A origem do app precisa ser https (ADR 029).
