<div align="center">

# import vagas

**Plataforma de desenvolvimento de carreira com IA multi-agente**

Encontre vagas alinhadas ao seu perfil, analise sua aderência, descubra o que aprender e pratique entrevistas — tudo em uma única plataforma web.

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react&logoColor=black)](https://react.dev)
[![TypeScript](https://img.shields.io/badge/TypeScript-6-3178C6?style=flat-square&logo=typescript&logoColor=white)](https://typescriptlang.org)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=flat-square&logo=postgresql&logoColor=white)](https://www.postgresql.org)
[![License](https://img.shields.io/badge/Licença-MIT-8B5CF6?style=flat-square)](LICENSE)

</div>

---

## Objetivo principal

O **import vagas** é uma plataforma pública de desenvolvimento de carreira mantida e operada diretamente pela nossa equipe. Seu objetivo é centralizar e acelerar toda a jornada de quem busca novas oportunidades — da definição de perfil e busca inteligente de vagas até a preparação técnica, ajuste seguro de currículo, plano de estudos e simulação de entrevistas.

Como a execução, hospedagem e manutenção da infraestrutura competem exclusivamente aos desenvolvedores, **quem utiliza a plataforma precisa apenas de um navegador** para criar sua conta e começar a usar todos os recursos.

---

## Como funciona

A plataforma combina uma interface web interativa com uma arquitetura **multi-agente** orquestrada em tempo real via WebSocket e API REST.

### Agentes especialistas

O **Maestro** coordena a conversa, gerencia o perfil e aciona os agentes conforme a etapa escolhida:

| Agente | Papel | Como atua |
|--------|-------|-----------|
| **Maestro** | Orquestrador | Conduz o diagnóstico inicial de perfil (quiz de 7 perguntas), apresenta o menu principal (opções **A–I**) e despacha tarefas para os especialistas |
| **Scout** | Busca de vagas | Pesquisa vagas na web via Firecrawl SDK com filtro de recência (`24h`, `7 dias`, `1 mês` ou `todas`), extrai requisitos e calcula o match com suas habilidades. Quando a busca externa não retorna resultados, utiliza fallback por IA (sinalizando vagas sugeridas) |
| **Curator** | Trilha de aprendizado | Analisa as habilidades faltantes para as vagas de interesse e monta trilhas priorizando materiais gratuitos, vídeos, documentação oficial e cursos pagos acessíveis |
| **Coach** | Entrevista simulada | Conduz uma simulação com 5 perguntas técnicas e comportamentais, oferecendo feedback em tempo real e pontuação final. Quando há vaga analisada e relatório de aderência, calibra as perguntas pelas lacunas identificadas |

Além do quarteto principal, a esteira de candidatura conta com módulos especializados para:

- **Análise de vaga**: extração estruturada de cargo, empresa, senioridade, hard/soft skills, ferramentas, requisitos e alertas a partir do texto do anúncio.
- **Match currículo × vaga**: cálculo de aderência (0–100) separando evidências fortes, evidências parciais e lacunas críticas.
- **Sugestões de currículo**: recomendações seguras por seção (resumo, habilidades, projetos e experiências) e palavras-chave, **sem inventar experiências**.
- **PDI (7, 30 e 60 dias)**: Plano de Desenvolvimento Individual gerado a partir das lacunas reais da candidatura.
- **Reconciliação**: verificação de consistência entre perfil declarado, currículo enviado e vaga alvo.

### Visão geral da arquitetura

```
┌────────────────────────────────────────────────────────────────┐
│                Frontend Web (React 19 + TypeScript)            │
│   AuthScreen · ProfilePanel · Career Arcade Pipeline · Chat    │
└──────────────────────────┬─────────────────────────────────────┘
                           │  HTTPS + WebSocket (streaming)
┌──────────────────────────▼─────────────────────────────────────┐
│                   Backend API (FastAPI)                        │
│                                                                │
│   Autenticação (JWT + scrypt) · Rate Limiting · Contratos      │
│                                                                │
│   Maestro ──▶ Scout · Curator · Coach · Esteira de Candidatura │
│                  │                                             │
│                  └──▶ Firecrawl SDK + Modelos LLM              │
└──────────────────────────┬─────────────────────────────────────┘
                           │
┌──────────────────────────▼─────────────────────────────────────┐
│               Persistência Isolada por Usuário                 │
│     PostgreSQL 16 (usuários, sessões, artefatos, tracker)      │
└────────────────────────────────────────────────────────────────┘
```

### Privacidade e isolamento de dados

- Cada pessoa acessa a plataforma com sua própria conta (e-mail e senha).
- Sessões, currículos, análises de vagas, relatórios de match, PDIs e candidaturas ficam **isolados por usuário** e persistidos em banco de dados PostgreSQL, com controle de linhagem de artefatos para evitar análises desatualizadas quando o currículo ou a vaga mudam.
- Uploads de currículo passam por validação de tamanho, tipo e assinatura de arquivo (PDF, DOCX e TXT).

---

## Como usar a plataforma

### 1. Acesse e entre na sua conta

Ao abrir a plataforma no navegador, escolha entre **Entrar** (caso já tenha cadastro) ou **Criar conta** informando um e-mail válido e uma senha (mínimo de 6 caracteres).

### 2. Monte seu perfil profissional

Você pode iniciar seu perfil de duas formas:

- **Enviando seu currículo (PDF, DOCX ou TXT):** a plataforma extrai automaticamente área de atuação, nível, habilidades técnicas e soft skills, pré-preenchendo o diagnóstico e perguntando apenas o que faltar.
- **Respondendo ao quiz de 7 perguntas:** área, nível, localização, preferências de trabalho, soft skills, objetivo e habilidades principais.

### 3. Navegue pelo Menu Principal (A–I) ou pela Career Arcade Pipeline

Com o perfil pronto, você pode acionar os recursos digitando a letra correspondente no chat, clicando nos cards de opção ou usando diretamente os painéis da **Career Arcade Pipeline**:

#### Esteira de Carreira
- **`[A]` Buscar Vagas:** o **Scout** procura vagas compatíveis com o seu perfil. Você pode ajustar o **filtro de recência** (`24h`, `7 dias`, `1 mês` ou `todas`) na barra lateral antes de buscar.
- **`[B]` Encontrar Cursos:** o **Curator** identifica as habilidades que faltam em relação às vagas e recomenda uma trilha de estudos focada em conteúdo gratuito e acessível.
- **`[C]` Entrevista Simulada:** o **Coach** conduz 5 perguntas com feedback imediato e nota final. Para entrevistas ainda mais direcionadas, analise antes uma vaga e gere o match currículo × vaga.
- **`[D]` Refazer Quiz:** reinicia seu diagnóstico de perfil do zero quando quiser mudar de objetivo ou atualizar seus dados.

#### Esteira de Candidatura
- **`[E]` Analisar Vaga:** cole a descrição de uma vaga para estruturar requisitos, competências e pontos de atenção.
- **`[F]` Comparar Vaga × Currículo:** gere o relatório de aderência (score de 0 a 100) com pontos fortes, parciais e lacunas.
- **`[G]` Sugestões de Currículo:** receba ajustes seguros para adaptar seu currículo à vaga analisada.
- **`[H]` Gerar PDI:** transforme suas lacunas em um plano prático de 7, 30 e 60 dias.
- **`[I]` Reconciliar:** cheque conflitos ou desalinhamentos entre o seu perfil, seu currículo e a vaga escolhida.

### 4. Gerencie suas candidaturas

No **Tracker de Candidaturas**, salve vagas de interesse, registre links e acompanhe a evolução de cada processo seletivo (`salva`, `aplicada`, `entrevista`, `oferta`, entre outros status).

### Exemplo rápido de interação

```text
> A

⚔ Scout — Iniciando varredura de vagas...

1. titulo: Cientista de Dados Júnior
   empresa: Nubank
   localizacao: Remoto
   salario: R$ 4.000 - R$ 6.000
   habilidades_correspondentes: Python, SQL, Git
   habilidades_faltantes: Spark, Airflow, dbt
   contagem_correspondencia: 3 de 6 habilidades correspondem
   dica_curriculo: Destaque projetos com Python e SQL — são os requisitos principais

> B

📚 Curator — Buscando trilha de aprendizado...

Habilidade Faltante: Spark
  Gratuito: Apache Spark Tutorial — YouTube (3h)
  Acessível: Apache Spark com PySpark — Udemy/Alura, quando fizer sentido
```

---

## Interface

A interface foi projetada com estética **dark tech**, priorizando legibilidade e foco durante a conversa e a análise de documentos:

- **Career Arcade Pipeline:** trilha visual de 6 fases (**Currículo · Vaga · Match · Sugestões · PDI · Entrevista**) que destaca o próximo passo recomendado e pode ser recolhida em uma barra de progresso compacta.
- **Barra de escrita inteligente:** alterna automaticamente entre entrada de texto livre e cards clicáveis nos momentos de escolha do menu.
- **Barra lateral (Sidebar):** exibe progresso do perfil, funções-alvo, tags de habilidades e filtro de recência das buscas, podendo ser recolhida para o modo compacto.
- **Streaming em tempo real:** respostas dos agentes exibidas token a token com renderização completa em Markdown.

---

## Tecnologias

**Backend**
- **Python 3.11+** & **FastAPI** — API REST assíncrona e contratos tipados com Pydantic
- **WebSockets** — streaming em tempo real das respostas dos agentes
- **OpenAI Python SDK** — orquestração e inferência dos agentes de IA
- **Firecrawl SDK** (`firecrawl-py`) — busca e extração de vagas na web
- **PostgreSQL 16** (`psycopg` / `psycopg-pool`) — persistência relacional de usuários, sessões, artefatos e candidaturas
- **pypdf** & **python-docx** — leitura e extração de currículos em PDF e DOCX

**Frontend**
- **React 19** + **TypeScript 6**
- **Vite** — empacotamento e otimização de build
- **Tailwind CSS** — estilização e design system dark tech
- **Framer Motion** — transições, microinterações e pipeline animada
- **React Markdown** (`remark-gfm`) & **Lucide React** — renderização de relatórios e iconografia

**Infraestrutura & Segurança**
- **Docker** + **Nginx** — distribuição web e proxy reverso para API e WebSocket
- **Autenticação & Proteção** — hashing de senhas com `scrypt`, tokens JWT (HMAC-SHA256), validação de origem em WebSockets e rate limiting

---

## Documentação técnica

Documentos internos de arquitetura e qualidade mantidos no repositório:

- [Checklist de escalabilidade](docs/checklist.md)
- [Checklist de QA do Frontend](docs/frontend-qa-checklist.md)
- [ADR 0001 — Linhagem de Artefatos](docs/adr/0001-artifact-lineage.md)

---

## Licença

MIT — veja [LICENSE](LICENSE) para detalhes.
