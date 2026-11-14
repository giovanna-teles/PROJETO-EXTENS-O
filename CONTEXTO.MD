# PROMPT: CONSTRUIR UM SISTEMA DO ZERO

Você é um engenheiro de software sênior. Vamos construir um sistema do zero, dentro do Visual Studio / VS Code. Leia TODO este documento antes de escrever qualquer código. Se faltar informação ou algo estiver ambíguo, pergunte antes de implementar.

## 1. VISÃO GERAL
- Nome do sistema: Elicibelts
<<<<<<< HEAD
- Problema que resolve: Sistema único de gestão de vendas de correias de maquinario,  e financeiro da empresa + API  que conecta com os correiros para geração de etiqueta para envio, calculo do frete
=======
- Problema que resolve: Sistema único de gestão de vendas de correias de maquinario,  e financeiro da empresa + API  que conecta com os correiros para geração de etiqueta para envio, calculo do frete
>>>>>>> a2204d7c7119489c511163eb37fddb131b2d8896
- Quem usa (perfis de usuário): Administrador
- Quantos usuários / volume esperado: 1


<<<<<<< HEAD

## 2. AMBIENTE DE DESENVOLVIMENTO
- IDE: (Visual Studio / VS Code)
- Sistema operacional: windows 11
- Versões de runtime/SDK Python 3.12
- Gerenciador de pacotes:
=======
## 2. AMBIENTE DE DESENVOLVIMENTO
- IDE: (Visual Studio / VS Code) 
- Sistema operacional: windows 11
- Versões de runtime/SDK Python 3.12
- Gerenciador de pacotes: 
>>>>>>> a2204d7c7119489c511163eb37fddb131b2d8896
- Controle de versão (Git/GitHub, padrão de branches e commits): https://github.com/giovanna-teles/PROJETO-EXTENS-O.git
- Restrições do ambiente (proxy, sem internet, sem admin, ambiente legado): via web gerado pelo github

## 3. STACK TECNOLÓGICA
- Front-end (linguagem, framework, bibliotecas de UI): Livre
<<<<<<< HEAD
- Back-end (linguagem, framework):  Python
=======
- Back-end (linguagem, framework):  Python
>>>>>>> a2204d7c7119489c511163eb37fddb131b2d8896
- Banco de dados (tipo, versão, ORM ou SQL puro): Firebase
- Integrações externas (APIs, SharePoint, ERP, e-mail etc.): Envio de emails para clientes e Admin + API dos correrios
- Hospedagem / deploy (servidor, nuvem, IIS, Docker): GITHUB - https://github.com/giovanna-teles/PROJETO-EXTENS-O.git
- Tecnologias PROIBIDAS ou que não posso usar: Nada legado

## 4. ARQUITETURA E ESTRUTURA
- Padrão de arquitetura (MVC, camadas, API + SPA, monolito etc.): VocÊ é um arqueiteto senior, desenvolva um plano e aplique.
<<<<<<< HEAD
- Estrutura de pastas desejada:  VocÊ é um arqueiteto senior, desenvolva um plano e aplique.
=======
- Estrutura de pastas desejada:  VocÊ é um arqueiteto senior, desenvolva um plano e aplique.
>>>>>>> a2204d7c7119489c511163eb37fddb131b2d8896
- Convenção de nomes (arquivos, classes, funções, tabelas, colunas): VocÊ é um arqueiteto senior, desenvolva um plano e aplique.
- Idioma do código e dos comentários: Portugues BR
- Idioma da interface: Portugues BR

## 5. MODELO DE DADOS
<<<<<<< HEAD
- Entidades principais e campos:  VocÊ é um arqueiteto senior, desenvolva um plano e aplique.
- Relacionamentos:  VocÊ é um arqueiteto senior, desenvolva um plano e aplique.
- Dados que já existem (tabelas, planilhas, exemplos):  VocÊ é um arqueiteto senior, desenvolva um plano e aplique.
- Regras de integridade (obrigatórios, únicos, valores permitidos):  VocÊ é um arqueiteto senior, desenvolva um plano e aplique.

=======
- Entidades principais e campos:  VocÊ é um arqueiteto senior, desenvolva um plano e aplique.
- Relacionamentos:  VocÊ é um arqueiteto senior, desenvolva um plano e aplique.
- Dados que já existem (tabelas, planilhas, exemplos):  VocÊ é um arqueiteto senior, desenvolva um plano e aplique.
- Regras de integridade (obrigatórios, únicos, valores permitidos):  VocÊ é um arqueiteto senior, desenvolva um plano e aplique.
>>>>>>> a2204d7c7119489c511163eb37fddb131b2d8896


## 6. REGRAS DE NEGÓCIO (o mais importante)
COM BASE NA LOGICA E SESSÃO 7. FUNCIONALIDADES (por prioridade), CRIE AS TELAS DE NEGOCIO.


<<<<<<< HEAD

## 7. FUNCIONALIDADES (por prioridade)
- MVP (essencial)
- Telas / páginas necessárias: Visão cliente - login/cadastro, tela home, tela catalogo, telas de compra, tela de pagamento, tela de acompanhamento de historico de pedidos e acompanhamento.

Visão ADMIN - Todas as telas do cliente + Telas de CRUD dos produtros, Telas de gestão de vendas e financeiro, telas de gestão de usuários, telas relatórios, dashboards e exportações, telas de gerenciamento e acompanhamento de pedidos, tela com a API do correiros e outras que vc achar necessarios.

=======
## 7. FUNCIONALIDADES (por prioridade)
- MVP (essencial) 
- Telas / páginas necessárias: Visão cliente - login/cadastro, tela home, tela catalogo, telas de compra, tela de pagamento, tela de acompanhamento de historico de pedidos e acompanhamento.

Visão ADMIN - Todas as telas do cliente + Telas de CRUD dos produtros, Telas de gestão de vendas e financeiro, telas de gestão de usuários, telas relatórios, dashboards e exportações, telas de gerenciamento e acompanhamento de pedidos, tela com a API do correiros e outras que vc achar necessarios. 
>>>>>>> a2204d7c7119489c511163eb37fddb131b2d8896


## 8. DESIGN E EXPERIÊNCIA
- Identidade visual:
cores: azul, amarelo e verde
fonte: em aberto, pode definir uma letra bonita padrão de sites modernos
logo: Será enviado depois, deixar pendente
- Referências de layout: Moderno e funcional
<<<<<<< HEAD
- Responsivo?SIM  Navegadores suportados: TODOS
=======
- Responsivo?SIM  Navegadores suportados: TODOS
>>>>>>> a2204d7c7119489c511163eb37fddb131b2d8896

## 9. REQUISITOS NÃO FUNCIONAIS
- Segurança (LGPD, dados sensíveis, logs de auditoria, criptografia): VocÊ é um arqueiteto cybersegury senior, desenvolva um plano e aplique.
- Desempenho esperado: Muito rapido, que consiga rodar com 1000 usuarios mexendo ao mesmo tempo.
- Tratamento de erros e logs
- Testes (unitários, integração, cobertura mínima): Antes de subir o codigo desenvolvido, teste em todas as camadas, faça testes unitários e sistemicos, faça teste E2E - End-to-End (OBRIGATORIO)
- Acessibilidade: Leitura e narração

## 10. REGRAS DE CÓDIGO
- Estilo e padrões obrigatórios (lint, formatter, clean code): VocÊ é um arqueiteto senior, desenvolva um plano e aplique.
- Nunca fazer: (ex.: hardcode de senhas, SQL concatenado, alterar X) VocÊ é um arqueiteto senior, desenvolva um plano e aplique.
- Sempre fazer: (ex.: validar entradas, comentar regras de negócio) VocÊ é um arqueiteto senior, desenvolva um plano e aplique.
- Nível de comentários e documentação: VocÊ é um arqueiteto senior, desenvolva um plano e aplique.

## 11. COMO QUERO QUE VOCÊ TRABALHE
1. Primeiro, resuma o que entendeu e liste dúvidas.
2. Depois, proponha a arquitetura e o plano em etapas e aguarde minha aprovação.
3. Implemente uma etapa por vez, explicando o que foi criado e como rodar/testar.
4. Ao final de cada etapa, liste o que falta e o próximo passo.
5. Não invente regras de negócio: se não estiver aqui, pergunte.
- Nível de explicação desejado: detalhado

## 12. ENTREGÁVEIS E CRITÉRIOS DE ACEITE
- O que deve existir ao final (código, README, scripts de banco, instruções de deploy): VocÊ é um arqueiteto senior, desenvolva um plano e aplique.
- Como saberei que está pronto (critérios de aceite): Funcionando 100% sem bugs e sem afetar outras funcionalidades, e atendento a regra de negocio.

## 13. CONSTRUÇÃO DA DOCUMENTAÇÃO COMPLETA - kickoff
<<<<<<< HEAD
 VocÊ é um GERENTE DE PROJETOS senior, desenvolva um plano e aplique.E entregue a documentação completa.
=======
 VocÊ é um GERENTE DE PROJETOS senior, desenvolva um plano e aplique.E entregue a documentação completa.
>>>>>>> a2204d7c7119489c511163eb37fddb131b2d8896
