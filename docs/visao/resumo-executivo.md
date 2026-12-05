# Inteligência Aberta
## Resumo Executivo

**Plataforma aberta, federada e distribuída de inteligência pessoal e organizacional**

### 1. Visão geral

O **Inteligência Aberta** é um projeto de software livre que propõe uma nova forma de organizar, preservar, compartilhar e utilizar informações e recursos de inteligência artificial. Seu objetivo é democratizar o acesso à inteligência digital, colocando pessoas e organizações no controle de seus dados, conhecimentos, recursos computacionais e relações digitais.

Mais do que uma plataforma de investigação baseada em fontes abertas (OSINT), o Inteligência Aberta busca constituir um **ambiente digital persistente, inteligente e federado**, capaz de acompanhar o usuário ao longo de sua vida, independentemente dos dispositivos, serviços ou modelos de inteligência artificial utilizados.

A proposta inverte a relação tradicional entre usuários e plataformas digitais: em vez de concentrar informações e experiências dentro dos serviços de grandes fornecedores, o Inteligência Aberta estabelece um espaço digital sob governança do próprio usuário, no qual diferentes serviços, agentes e modelos de IA podem atuar de maneira integrada.

**O princípio central é simples: as informações, a memória e as relações digitais pertencem às pessoas e organizações; as inteligências artificiais e os serviços tecnológicos trabalham para elas.**

### 2. O conceito de organização e espaço digital

No Inteligência Aberta, uma organização pode representar tanto uma instituição formal quanto uma única pessoa.

Cada organização possui seu próprio espaço de informações, conhecimentos, arquivos, conversas, agentes, permissões e recursos computacionais.

Uma organização pessoal, por exemplo, pode integrar o celular, computadores domésticos, servidores, dispositivos de armazenamento e serviços em nuvem de uma pessoa. Esses recursos formam um **ambiente local ampliado**, que não está restrito a um único equipamento ou localização física.

Nesse modelo, o processamento local significa utilizar recursos sob controle da organização, mesmo que estejam distribuídos entre diferentes máquinas conectadas por uma rede privada, como uma VPN.

O celular pode executar funções diretamente, inclusive offline, e recorrer a computadores mais potentes quando necessário. Da mesma forma, um computador pode acessar informações e serviços disponíveis em outros dispositivos autorizados.

Essa arquitetura permite aproveitar recursos computacionais existentes, reduzir a dependência de serviços centralizados e preservar a autonomia tecnológica.

### 3. Federação e colaboração entre organizações

A **federação é um dos fundamentos estruturais do projeto**.

O Inteligência Aberta prevê que diferentes organizações mantenham ambientes independentes, mas possam estabelecer relações de confiança e compartilhar seletivamente informações, conhecimentos e recursos.

Uma pessoa pode compartilhar determinados arquivos com sua família, colaborar em um projeto com colegas ou participar de uma rede de pesquisa com outras instituições, sem transferir o controle integral de seus dados.

O compartilhamento é orientado por políticas de acesso, classificação de confidencialidade, identidade criptográfica e rastreabilidade.

A arquitetura utiliza conceitos e padrões abertos, como JSON-LD, Schema.org, PROV-O e identidades descentralizadas, buscando interoperabilidade e independência tecnológica.

A federação também permite preservar a proveniência das informações: quem produziu determinado conteúdo, quais evidências o sustentam, quais transformações foram realizadas e como ele chegou a determinada organização.

Assim, o sistema não pretende apenas distribuir arquivos, mas viabilizar uma **rede descentralizada de conhecimento verificável**, na qual cada organização mantém sua autonomia e suas próprias avaliações sobre as informações recebidas.

### 4. Inteligência artificial como serviço integrado

O Inteligência Aberta não depende de um único modelo de linguagem.

Sua arquitetura integra modelos comerciais — hoje, os da Anthropic (Claude), com outros provedores previstos — e modelos abertos executados na infraestrutura da própria organização, via Ollama.

Uma camada de orquestração seleciona modelos, agentes e ferramentas de acordo com a tarefa, os recursos disponíveis, o custo computacional e as políticas de confidencialidade. Dados classificados como restritos ou confidenciais nunca são enviados a provedores externos: essa regra é aplicada de forma determinística, em toda chamada a um modelo.

Modelos especializados podem executar atividades como classificação de solicitações, extração de informações, análise documental, reconhecimento de entidades, investigação, síntese e geração de respostas.

Os modelos mais leves podem funcionar diretamente no dispositivo do usuário. Operações mais complexas podem ser delegadas ao ambiente local ampliado ou, quando autorizado, a provedores externos.

Essa abordagem permite combinar a capacidade dos modelos comerciais com a autonomia, a privacidade e a eficiência dos modelos locais.

**A inteligência artificial é tratada como um componente substituível da arquitetura, e não como proprietária da experiência digital do usuário.**

### 5. Memória digital e conversação persistente

Uma das aplicações mais relevantes dessa arquitetura é a criação de uma interface de conversação independente dos provedores de inteligência artificial.

O Inteligência Aberta pode funcionar como uma camada intermediária entre o usuário e modelos de linguagem, preservando as conversas no espaço digital da própria organização.

Nesse modelo, o usuário pode iniciar uma conversa com determinado modelo, continuar com outro e recuperar informações de interações anteriores, sem perder seu histórico.

As conversas tornam-se parte de uma memória digital persistente, associada a documentos, projetos, pessoas, eventos e outros conhecimentos armazenados no sistema.

Essa memória pode ser consultada por agentes autorizados e enriquecida progressivamente, mantendo informações sobre fontes, modelos utilizados, transformações e decisões.

A plataforma também pode orquestrar serviços externos, como Google Drive e GitHub, permitindo que documentos, códigos, arquivos e conversas sejam utilizados de forma integrada.

Dessa maneira, o Inteligência Aberta não se limita a responder perguntas: ele contribui para **organizar e preservar a história digital do usuário, transformando interações dispersas em conhecimento reutilizável**.

### 6. Interfaces inteligentes, acessibilidade e funcionamento offline

A interação por linguagem natural, especialmente por voz, constitui um princípio fundamental do projeto.

O Inteligência Aberta pretende reduzir barreiras de acesso à tecnologia, permitindo que pessoas utilizem seus recursos sem precisar dominar interfaces complexas ou conhecimentos técnicos especializados.

A arquitetura contempla interfaces web e móveis, componentes reutilizáveis e processamento executado diretamente no navegador.

O reconhecimento de fala já roda no próprio dispositivo: o Ultima Agora, a camada de interface usada pelo Inteligência Aberta, executa o Whisper no navegador, sem enviar o áudio a servidores externos.

Modelos leves de classificação de intenções e seleção de ações também poderão executar tarefas no cliente, inclusive sem conexão com a internet.

O funcionamento offline é especialmente importante: informações previamente disponibilizadas permanecem acessíveis, respeitando o nível de confidencialidade que cada pessoa escolhe guardar no dispositivo, e determinadas operações podem ser realizadas localmente e sincronizadas posteriormente.

A proposta é que a inteligência acompanhe o usuário, inclusive em situações de conectividade limitada, utilizando os recursos disponíveis em cada momento.

### 7. Plataforma modular de conhecimento e investigação

A origem do projeto está na inteligência de fontes abertas. A captura de páginas, a extração de texto e dados estruturados e a consulta a fontes externas já funcionam; os agentes especializados de planejamento, correlação, validação, análise e redação estão especificados e em construção.

Essa capacidade permanece central, mas evolui para uma plataforma mais abrangente de gestão de conhecimento pessoal e organizacional.

Sua arquitetura combina serviços independentes, interfaces de programação, ferramentas integradas por MCP e mecanismos de processamento assíncrono.

O sistema trabalha com informações estruturadas e não estruturadas, incluindo documentos, páginas web, imagens, arquivos pessoais e registros de diferentes domínios.

A rastreabilidade é um requisito transversal. O projeto separa o que uma fonte *alega* do que o sistema *sabe*: cada alegação nasce ligada à evidência que a sustenta, e decisões de pessoas são registradas como tal. Assim, conclusões produzidas por modelos de IA não são automaticamente tratadas como verdades.

A modularidade é levada ao limite: o repositório principal é um núcleo, e cada domínio é uma extensão que se conecta a ele sem que o núcleo precise conhecê-la. Gestão financeira e acompanhamento de saúde já funcionam como extensões, mantidas em repositório próprio; investigação documental e outros domínios seguem o mesmo caminho.

O ambiente **Ultima Agora** representa essa visão de interface componível, na qual diferentes componentes de informação e análise podem ser organizados e conectados pelo usuário.

### 8. Arquitetura tecnológica e estágio de desenvolvimento

O Inteligência Aberta possui um repositório público no GitHub, distribuído sob licença GNU AGPL-3.0, com código-fonte, documentação técnica e decisões arquiteturais.

Sua implementação utiliza principalmente Python, Django, FastAPI, PostgreSQL, Redis, Celery, Qdrant, armazenamento de objetos compatível com S3 por meio do Garage, Docker e integração com Ollama para modelos locais.

O projeto já apresenta componentes funcionais de captura e processamento de informações, classificação de dados, proveniência, gerenciamento de organizações, controle de máquinas, roteamento de modelos locais, extensões de domínio e interfaces colaborativas em tempo real e offline.

A arquitetura federada possui fundamentos implementados: identidade criptográfica, estabelecimento de confiança entre instâncias com conferência de impressão digital, políticas de replicação e a troca de espaços entre instâncias por pacote assinado, verificado e filtrado pelas políticas de quem envia e de quem recebe. A sincronização federada pela rede ainda está em desenvolvimento.

Da mesma forma, a memória conversacional persistente entre diferentes modelos, a integração abrangente com serviços externos e a execução de agentes leves diretamente no cliente representam frentes de evolução.

O projeto encontra-se, portanto, em desenvolvimento incremental, com uma base técnica concreta e uma visão arquitetural de longo prazo.

### 9. Impacto e potencial de aplicação

O Inteligência Aberta busca enfrentar três problemas fundamentais da sociedade digital contemporânea:

**Concentração tecnológica:** a dependência de plataformas centralizadas para armazenar informações, acessar serviços e utilizar inteligência artificial.

**Fragmentação da vida digital:** a dispersão de arquivos, conversas, conhecimentos e experiências entre dispositivos, aplicativos e fornecedores que não interoperam adequadamente.

**Desigualdade de acesso à inteligência:** a dificuldade de grande parte da população em obter análise qualificada de informações e apoio para compreender questões jurídicas, financeiras, administrativas, profissionais e pessoais.

Ao combinar software livre, federação, inteligência artificial, memória persistente e interfaces acessíveis, o projeto apresenta potencial de aplicação em ambientes pessoais, familiares, educacionais, empresariais, científicos e governamentais.

Sua visão de longo prazo inclui a possibilidade de infraestrutura pública de inteligência artificial, permitindo que governos e instituições disponibilizem capacidades de análise e assistência digital como serviço de interesse coletivo.

### 10. Síntese estratégica

O Inteligência Aberta propõe uma evolução na relação entre pessoas, informações e sistemas inteligentes.

Em vez de oferecer apenas mais uma aplicação de inteligência artificial, busca estabelecer uma infraestrutura digital na qual o usuário controla sua memória, seus conhecimentos, suas relações e os recursos tecnológicos utilizados para processá-los.

A organização constitui a unidade de governança. O ambiente local ampliado reúne os recursos computacionais sob seu controle. A federação permite colaboração entre organizações independentes. A inteligência artificial fornece capacidades de interpretação e ação. E as interfaces inteligentes tornam essas capacidades acessíveis no cotidiano, inclusive offline.

O resultado pretendido é um ecossistema em que as pessoas possam preservar sua história digital, compartilhar conhecimentos com autonomia e utilizar diferentes inteligências artificiais sem depender permanentemente de um único fornecedor.

**O Inteligência Aberta parte de uma convicção: a inteligência digital deve ampliar a autonomia humana, e não criar novas formas de dependência.**

Seu propósito é transformar essa convicção em uma plataforma aberta, interoperável e federada, capaz de colocar a inteligência artificial a serviço das pessoas, das organizações e da sociedade.

---

**Projeto:** Inteligência Aberta
**Repositório:** https://github.com/bonafe/inteligencia-aberta
**Licença:** AGPL-3.0
**Estágio:** Em desenvolvimento

*Resumo elaborado a partir da documentação do repositório e das diretrizes conceituais do projeto. As capacidades futuras são apresentadas como objetivos, não como funcionalidades já concluídas.*
