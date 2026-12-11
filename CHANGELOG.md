# Changelog

All notable changes to this project will be documented in this file.
Todas as mudanças relevantes deste projeto serão documentadas aqui.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [1.0.0] - Unreleased

### English

#### Added
- **Multi-Agent Architecture (FastAPI + WebSockets):**
  - `Maestro` (`backend/agents/maestro.py`): Main conversational orchestrator managing the 7-question profile quiz, A–I option menu, and agent dispatch.
  - `Scout` (`backend/agents/scout.py`): Job search and matching agent powered by the Firecrawl SDK (`backend/firecrawl_client.py`) with `tbs` recency filtering, LLM fallback when Firecrawl fails or runs out of credits, and deterministic mock fallback.
  - `Curator` (`backend/agents/curator.py`): Learning path agent recommending free resources, official documentation, videos, and accessible courses for missing skills.
  - `Coach` (`backend/agents/coach.py`): Mock interview simulator (5 technical and behavioral questions) with real-time feedback, scoring, and calibration against analyzed job descriptions and match gaps.
- **Full Application Pipeline & REST API (`backend/routers/`):**
  - Profile and quiz management (`/api/profile`).
  - Resume upload and parsing for PDF, DOCX, and TXT with automatic quiz pre-filling and profile update confirmation (`/api/resume`).
  - Job description analysis (`/api/job-description`), resume-to-job matching (`/api/resume-match`), safe resume tailoring suggestions (`/api/resume-tailoring`), Individual Development Plan (PDI 7/30/60 days) (`/api/pdi`), profile-resume-job reconciliation (`/api/reconciliation`), and application tracker CRUD (`/api/applications`).
- **Session Persistence & Artifact Lineage:**
  - Per-session Markdown/JSON storage in `data/` with file locks and atomic writes (`backend/session.py`).
  - Central artifact dependency graph and manifest/hash staleness tracking (`backend/artifact_lineage.py`, `backend/artifacts.py`, `docs/adr/0001-artifact-lineage.md`), returning HTTP 409 or controlled messages for stale/corrupted artifacts while preserving physical files.
- **Frontend (React 19 + TypeScript + Vite + Tailwind CSS):**
  - Conversational terminal UI (`ChatTerminal`, `ChatInput`, `ChatMessage`) over WebSocket (`useWebSocket`).
  - Interactive panels for `ProfilePanel`, `QuizPanel`, `ResumeUpload`, `JobDescriptionAnalyzer`, `ResumeMatchReport`, `ResumeTailoringSuggestions`, `PdiPlan`, `ScoutReport`, `CuratorReport`, `ApplicationTracker`, and `ApplicationPipeline`.
- **Authentication, `APP_MODE` & Rate Limiting (Phase 1):**
  - Added `APP_MODE` (`local` | `public`), `AUTH_SECRET`, `AUTH_TOKEN_TTL_SECONDS`, `ALLOWED_ORIGINS`, and `RATE_LIMIT_*` settings in `backend/config.py` and `backend/.env.example`.
  - Created `backend/auth.py` with `UserContext`, `scrypt` password hashing, HMAC-SHA256 JWT Bearer tokens, WebSocket `Origin` + token validation, and sliding-window rate limiting.
  - Added `users` table in `backend/db.py` and `/api/auth` endpoints (`POST /register`, `POST /login`, `GET /me`) in `backend/routers/auth.py`.
  - Enforced `UserContext` session isolation (`user-{user_id}`) in `backend/session.py` and `backend/routers/chat.py`, plus HTTP `429` rate limiting middleware in `backend/main.py`.
  - Added security and negative isolation tests in `backend/tests/test_auth.py`.
- **PostgreSQL Persistence Foundation (Stages 1 & 2):**
  - Added `STORAGE_BACKEND` (`file` | `postgres`) and `DATABASE_URL` configuration in `backend/config.py` and `backend/.env.example`.
  - Created `backend/db.py` with `psycopg` / `psycopg-pool` connection pooling, idempotent schema initialization (`sessions`, `session_artifacts`, `applications`), healthcheck, artifact CRUD helpers, and relational `applications` CRUD/stats helpers, plus unit tests in `backend/tests/test_db.py`.
  - Added PostgreSQL write-through mirroring and read fallback in `backend/session.py` and `backend/artifacts.py`, and wired PostgreSQL CRUD in `backend/routers/applications.py` when `STORAGE_BACKEND=postgres`.
  - Wired PostgreSQL pool lifecycle and `/health` database status in `backend/main.py`.
- **Infrastructure, Testing & Documentation:**
  - Docker Compose setup for backend, PostgreSQL 16 (`postgres-data` volume and `pg_isready` healthcheck), frontend (Nginx), and mock server (`docker-compose.yml`, `backend/mock_server.py`) ready for Debian 13 Linux Docker deployment.
  - GitHub Actions CI workflows for Backend (`pytest`), Frontend (`vitest`, `eslint`, `vite build`), Data Guard (`scripts/validate_data_guard.py`), and Docs Check (`.github/workflows/`) triggered on both `main` and `dev`.
  - Architecture Decision Records, scalability checklist (`docs/checklist.md`), and full project audit (`AUDITORIA_IMPORT_VAGAS.md`).

#### Changed
- **Documentation (`README.md`):**
  - Refocused `README.md` on the platform's main objective, multi-agent architecture, technology stack (including PostgreSQL 16 and user-isolated authentication), and end-user usage guide.
  - Removed local setup, execution, and self-hosting instructions (`git clone`, `pip`/`npm`, Docker, `.env`, and environment variable tables), as platform execution is handled exclusively by the developers.
- **Frontend Readability & Sidebar (`frontend/src/index.css`):**
  - Widened the desktop left sidebar (`.sidebar` and `.profile-panel`) from `280px` to `320px`.
  - Scaled up base and small UI typography (`9px–15px` bumped to `12px–16px`) across the navigation menu, squad cards, pipeline cards, quiz, and chat components.

---

### Português

#### Adicionado
- **Arquitetura Multi-Agente (FastAPI + WebSockets):**
  - `Maestro` (`backend/agents/maestro.py`): Orquestrador conversacional principal responsável pelo quiz de perfil de 7 perguntas, menu de opções (A–I) e despacho para os agentes.
  - `Scout` (`backend/agents/scout.py`): Agente de busca e matching de vagas integrado ao Firecrawl SDK (`backend/firecrawl_client.py`) com filtro de recência (`tbs`), fallback para LLM quando o Firecrawl falha ou fica sem créditos e simulação determinística como último recurso.
  - `Curator` (`backend/agents/curator.py`): Agente de trilha de aprendizado que prioriza materiais gratuitos, documentação oficial, vídeos e cursos acessíveis para habilidades faltantes.
  - `Coach` (`backend/agents/coach.py`): Simulador de entrevistas (5 perguntas técnicas e comportamentais) com feedback em tempo real, pontuação final e calibração pela vaga analisada e lacunas do match.
- **Esteira Completa de Candidatura & API REST (`backend/routers/`):**
  - Gerenciamento de perfil e quiz (`/api/profile`).
  - Upload e análise de currículos em PDF, DOCX e TXT com pré-preenchimento automático do quiz e confirmação de atualização de perfil (`/api/resume`).
  - Análise de descrição de vaga (`/api/job-description`), match currículo × vaga (`/api/resume-match`), sugestões seguras de ajuste de currículo (`/api/resume-tailoring`), Plano de Desenvolvimento Individual — PDI de 7/30/60 dias (`/api/pdi`), reconciliação perfil × currículo × vaga (`/api/reconciliation`) e CRUD do tracker de candidaturas (`/api/applications`).
- **Persistência por Sessão & Linhagem de Artefatos:**
  - Armazenamento por sessão em arquivos Markdown/JSON dentro de `data/` com locks e escrita atômica (`backend/session.py`).
  - Grafo central de dependências e manifesto com hashes para rastreamento de atualidade (`backend/artifact_lineage.py`, `backend/artifacts.py`, `docs/adr/0001-artifact-lineage.md`), retornando HTTP 409 ou mensagens controladas para artefatos obsoletos/corrompidos preservando os arquivos físicos.
- **Frontend (React 19 + TypeScript + Vite + Tailwind CSS):**
  - Interface conversacional em estilo terminal (`ChatTerminal`, `ChatInput`, `ChatMessage`) via WebSocket (`useWebSocket`).
  - Painéis interativos para `ProfilePanel`, `QuizPanel`, `ResumeUpload`, `JobDescriptionAnalyzer`, `ResumeMatchReport`, `ResumeTailoringSuggestions`, `PdiPlan`, `ScoutReport`, `CuratorReport`, `ApplicationTracker` e `ApplicationPipeline`.
- **Autenticação, `APP_MODE` & Rate Limiting (Fase 1):**
  - Adicionadas configurações `APP_MODE` (`local` | `public`), `AUTH_SECRET`, `AUTH_TOKEN_TTL_SECONDS`, `ALLOWED_ORIGINS` e `RATE_LIMIT_*` em `backend/config.py` e `backend/.env.example`.
  - Criado `backend/auth.py` com `UserContext`, hash de senha `scrypt`, tokens JWT HS256, validação de `Origin` + token no WebSocket e rate limiting em janela deslizante.
  - Adicionada tabela `users` em `backend/db.py` e rotas `/api/auth` (`POST /register`, `POST /login`, `GET /me`) em `backend/routers/auth.py`.
  - Aplicado isolamento estrito de sessão por `UserContext` (`user-{user_id}`) em `backend/session.py` e `backend/routers/chat.py`, além de middleware HTTP `429` em `backend/main.py`.
  - Adicionados testes de segurança e isolamento negativo em `backend/tests/test_auth.py`.
- **Fundação de Persistência PostgreSQL (Etapas 1 e 2):**
  - Adicionadas as configurações `STORAGE_BACKEND` (`file` | `postgres`) e `DATABASE_URL` em `backend/config.py` e `backend/.env.example`.
  - Criado `backend/db.py` com pool de conexões `psycopg` / `psycopg-pool`, criação idempotente de schema (`sessions`, `session_artifacts`, `applications`), healthcheck, helpers CRUD de artefatos e CRUD/estatísticas relacionais de `applications`, além de testes unitários em `backend/tests/test_db.py`.
  - Adicionados espelhamento write-through e fallback de leitura em `backend/session.py` e `backend/artifacts.py`, além de CRUD direto no PostgreSQL em `backend/routers/applications.py` quando `STORAGE_BACKEND=postgres`.
  - Integrado o ciclo de vida do pool PostgreSQL e o status do banco em `/health` no `backend/main.py`.
- **Infraestrutura, Testes & Documentação:**
  - Configuração Docker Compose para backend, PostgreSQL 16 (volume `postgres-data` e healthcheck `pg_isready`), frontend (Nginx) e servidor mock (`docker-compose.yml`, `backend/mock_server.py`) pronta para deploy em Docker no Linux Debian 13.
  - Workflows de CI no GitHub Actions para Backend (`pytest`), Frontend (`vitest`, `eslint`, `vite build`), Data Guard (`scripts/validate_data_guard.py`) e Docs Check (`.github/workflows/`) com gatilhos para `main` e `dev`.
  - Registros de Decisão de Arquitetura (ADR), checklist de escalabilidade (`docs/checklist.md`) e auditoria completa do projeto (`AUDITORIA_IMPORT_VAGAS.md`).

#### Alterado
- **Documentação (`README.md`):**
  - Redirecionado o `README.md` para o objetivo principal da plataforma, funcionamento da arquitetura multi-agente, stack tecnológica (incluindo PostgreSQL 16 e autenticação com isolamento por usuário) e guia de uso para o usuário final.
  - Removidas as instruções de instalação, execução local, Docker, `.env` e tabela de variáveis de ambiente, já que a operação da plataforma compete exclusivamente aos desenvolvedores.
- **Legibilidade e Menu Lateral do Frontend (`frontend/src/index.css`):**
  - Ampliada a largura da barra lateral esquerda em desktop (`.sidebar` e `.profile-panel`) de `280px` para `320px`.
  - Aumentada a escala tipográfica base e dos textos pequenos (`9px–15px` ajustados para `12px–16px`) em todo o menu de navegação, squad, esteira, quiz e chat.
