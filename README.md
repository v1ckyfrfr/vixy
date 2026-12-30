# Vixy AI — Unified Multi-Provider AI Workspace

[![Node.js](https://img.shields.io/badge/Node.js-22%2B-339933?logo=node.js&logoColor=white)](https://nodejs.org/)
[![Express](https://img.shields.io/badge/Express-5.x-000000?logo=express&logoColor=white)](https://expressjs.com/)
[![Firebase](https://img.shields.io/badge/Firebase-Admin%20v14%20%7C%20Auth%20v11-FFCA28?logo=firebase&logoColor=black)](https://firebase.google.com/)
[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)
[![Architecture](https://img.shields.io/badge/Architecture-Multi--Provider%20AI-6366f1)](#multi-provider-ai-architecture)

> **Vixy AI** is an enterprise-grade, multi-provider AI workspace that unifies frontier language models, real-time grounded web search, structured document generation, interactive downloadable file artifacts, persistent project workspaces, and reusable markdown skills into a cohesive, high-performance interface.

---

## Table of Contents

- [Overview & Product Identity](#overview--product-identity)
- [System Architecture](#system-architecture)
- [Web Search Engine Deep Dive](#web-search-engine-deep-dive)
  - [Multi-Source Retrieval Pipeline](#multi-source-retrieval-pipeline)
  - [Intelligent Query Adaptation & Global News Search](#intelligent-query-adaptation--global-news-search)
  - [Machine-Verifiable Temporal Engine & Date Extraction](#machine-verifiable-temporal-engine--date-extraction)
  - [Publisher Attribution & Multi-Part Domain Normalization](#publisher-attribution--multi-part-domain-normalization)
  - [Live Web Scraping & Page Extraction](#live-web-scraping--page-extraction)
  - [How the AI Interacts with Web Search](#how-the-ai-interacts-with-web-search)
- [Document Engine & Artifact Generation Deep Dive](#document-engine--artifact-generation-deep-dive)
  - [Structured Document IR & 16 Enterprise Templates](#structured-document-ir--16-enterprise-templates)
  - [Multi-Stage Document Pipeline](#multi-stage-document-pipeline)
  - [Dual Rendering Engine: Markdown & Print-Ready HTML](#dual-rendering-engine-markdown--print-ready-html)
  - [Revision Engine & Multi-Version History](#revision-engine--multi-version-history)
  - [Interactive File Artifacts (`vixy-file`)](#interactive-file-artifacts-vixy-file)
  - [How the AI Utilizes the Document & Artifact Tools](#how-the-ai-utilizes-the-document--artifact-tools)
- [Core Workspace Capabilities](#core-workspace-capabilities)
  - [Multi-Provider Model Orchestration & Health Pool](#multi-provider-model-orchestration--health-pool)
  - [Project Workspaces & Context RAG](#project-workspaces--context-rag)
  - [Reusable Markdown Skills (`SKILL.md`)](#reusable-markdown-skills-skillmd)
  - [Memory Extraction & Long-Term Recall](#memory-extraction--long-term-recall)
- [Production Infrastructure & Security](#production-infrastructure--security)
- [Technology Stack](#technology-stack)
- [Installation & Setup](#installation--setup)
- [Configuration & Environment Variables](#configuration--environment-variables)
- [API Reference](#api-reference)
- [Evaluation & Testing](#evaluation--testing)

---

## Overview & Product Identity

Conventional AI interfaces treat the user session as a single chat prompt attached to a single model provider. **Vixy AI** is engineered as a unified workspace:

```text
VIXY AI WORKSPACE
  ├── Multi-Provider Model Orchestration (Gemini, OpenAI, Anthropic, Groq, Cerebras, Together, Mistral, OpenRouter)
  ├── Grounded Web Search Engine (Multi-Source, DoH Bypass, Date Verification, Publisher Normalization)
  ├── Structured Document Engine (Document IR, 16 Outlines, Validation, Print-Ready HTML & GFM)
  ├── AI File Artifact Generation (One-Click Downloads, Live Sandboxed Previews, Code Deduplication)
  ├── Project Workspaces (Multi-File Ingestion, Owner Isolation, Scoped RAG)
  ├── Reusable Markdown Skills System (SKILL.md Workflows)
  └── Enterprise Security & Infrastructure (Multi-Worker Cluster, Redis Cooldowns, CSRF, Daily UTC Caps)
```

New users immediately gain access to multi-provider capabilities, grounded research, verified citations, and runnable artifacts from a single responsive interface without juggling disparate tools or paying multiple isolated subscriptions.

---

## System Architecture

```mermaid
flowchart TD
    User([User Browser / Mobile]) -->|HTTPS / SSE| ReverseProxy[Nginx / Cloudflare]
    ReverseProxy --> Cluster[Multi-Worker Cluster Master]
    Cluster --> Worker[Express 5 Worker Node]

    subgraph Security Layer
        Worker --> RateLimiter[Redis / In-Memory Rate Limiter]
        Worker --> CSRF[Cookie CSRF & Helmet Shield]
        Worker --> Auth[Firebase Admin Auth & Session Tokens]
    end

    subgraph Core AI Router
        Auth --> ContextMgr[Context Manager & Token Budgeter]
        ContextMgr --> IntentDetector{Intent Decision Engine}
    end

    subgraph Tool & Retrieval Subsystems
        IntentDetector -->|Web Research| WebSearchEngine[Web Search Engine]
        IntentDetector -->|Formal Documents| DocEngine[Structured Document Engine]
        IntentDetector -->|Downloadable Files| ArtifactEngine[File Artifact Tool]
        IntentDetector -->|Project Context| ProjectRAG[Project Vector & Lexical RAG]
    end

    subgraph External Retrieval
        WebSearchEngine -->|DoH Bypass| DDG[DuckDuckGo HTML]
        WebSearchEngine -->|Live Feeds| GNews[Google News RSS]
        WebSearchEngine -->|Encyclopedic| Wiki[Wikipedia API]
        WebSearchEngine -->|Deep Scrape| CheerioScraper[Safe Page Extractor]
        WebSearchEngine -->|Optional Premium| Tavily[Tavily API]
    end

    subgraph AI Provider Pool
        WebSearchEngine --> ProviderRouter[Multi-Provider Failover Router]
        DocEngine --> ProviderRouter
        ArtifactEngine --> ProviderRouter
        ProjectRAG --> ProviderRouter
        ProviderRouter --> Gemini[Google Gemini SDK]
        ProviderRouter --> Claude[Anthropic Claude API]
        ProviderRouter --> OpenAI[OpenAI API]
        ProviderRouter --> OpenSourcePool[Groq / Cerebras / Together / Mistral]
    end

    ProviderRouter -->|Stream / JSON| Worker
    Worker -->|SSE Stream / Rendered Blocks| User
```

---

## Web Search Engine Deep Dive

Vixy has a [standalone web crawler, hybrid index and AI search tool](WEB-SEARCH-WORKFLOW.md). Run `npm run search:index` for a local snapshot. On Vercel, apply the search migration and configure `CRON_SECRET` for daily PostgreSQL updates. Agents can search it offline using `vixy_search` or use the authenticated `POST /api/ai/search` route. Chat also uses live providers for fresh information, specialist sources and gaps in the index.

### Multi-Source Retrieval Pipeline

1. **DuckDuckGo HTML Engine with DoH Bypass**:
   - Executes live searches via `html.duckduckgo.com` with strict Safe Search (`kp=1`).
   - Integrates a custom Node.js `https.Agent` utilizing **DNS-over-HTTPS (DoH)** with Cloudflare (`1.1.1.1`) and Google (`8.8.8.8`) upstream resolvers.
   - A background IP refresher periodically updates resolved addresses to eliminate DNS blocking, SNI tampering, or local ISP filtering with zero latency impact.
   - Automatically unescapes and cleans redirect wrappers (`//duckduckgo.com/l/?uddg=...`).

2. **Google News RSS Feed**:
   - Fetches live breaking news, chronological timestamps, and publisher tags directly from regional and global Google News feeds.
   - Automatically computes relative time deltas (`diffHours`, `diffMins`, `diffDays`) using `Intl.RelativeTimeFormat`.
   - Aggregates multi-source article clusters (`relatedCoverage`) into high-density context.

3. **Wikipedia Multilingual API**:
   - Queries regional Wikipedia endpoints (`id.wikipedia.org` or `en.wikipedia.org`) for encyclopedic definitions, historical context, and official release timelines via MediaWiki API extracts.

4. **First-Party Documentation Engine**:
   - Directly checks official product and model newsrooms (such as Anthropic Newsroom and OpenAI API documentation) for authoritative facts regarding model releases and technical specifications.

5. **Tavily Search API (Optional)**:
   - When `TAVILY_API_KEY` is provided, integrates premium search with news topics and configurable temporal freshness ranges.

---

### Intelligent Query Adaptation & Global News Search

Vixy dynamically adapts queries to bridge linguistic and regional divides:

- **Global News Expansion (`FOREIGN_REGION_RULES`)**:
  Identifies when a user query in Bahasa Indonesia, Malay, or another language targets foreign or global events across 30+ countries and regions (e.g., United States, Japan, UK, China, South Korea, Germany, France, Russia, Ukraine, Middle East, EU, etc.).
- **Dual-Language Retrieval**:
  When international news is requested in Indonesian (e.g., *"berita terbaru perang di timur tengah"*), the engine constructs a high-precision international English query (e.g., `"middle east conflict war news headlines today 2026"`) to retrieve authoritative primary sources while preserving the user's conversation language for the final response.
- **Temporal Token Deduplication**:
  Cleans repetitive keywords and deduplicates calendar years using `deduplicateQueryTokens`.

---

### Machine-Verifiable Temporal Engine & Date Extraction

AI search responses require verifiable recency. Vixy applies a four-tier date extraction engine across all search results:

1. **Relative Timestamp Parser**: Recognizes `"3 hours ago"`, `"2 jam yang lalu"`, `"kemarin"`, `"yesterday"`, and converts them to precise UTC ISO strings.
2. **ISO Timestamp Matcher**: Parses `YYYY-MM-DD` and `YYYY-MM-DDTHH:mm:ssZ` standards.
3. **Multilingual Calendar Date Parser**: Detects both day-first (`"17 Sep 2026"`, `"17 September 2026"`) and month-first (`"Sep 17, 2026"`) formats across English and Indonesian month names.
4. **URL Path Date Extractor (`extractPublishedDateFromUrl`)**: Extracts publication dates directly from URL path patterns (e.g., `/2026/09/17/article-slug` or `/2026-09-17-slug`) when snippets omit explicit timestamps.
5. **Freshness Cutoff Enforcement**: For queries categorized as `news_event`, records older than the dynamic cutoff window (defaulting to 3–7 days) are filtered out to prevent stale reporting.

---

### Publisher Attribution & Multi-Part Domain Normalization

To ensure sources never degrade into ambiguous `"Web"` placeholders or raw subdomain prefixes:

- **Multi-Part Public Suffix Resolution (`derivePublisherNameFromDomain`)**:
  Accurately identifies registrants across complex ccTLDs, including `.co.id`, `.go.id`, `.ac.id`, `.gov.uk`, `.ac.uk`, `.edu.au`, `.co.jp`, etc.
  - `portal.komdigi.go.id` → **Komdigi**
  - `pgsd.fip.unesa.ac.id` → **Unesa**
  - `jakarta.telkomuniversity.ac.id` → **Telkom University**
  - `analysis.netray.id` → **Netray**
- **Brand Mapping**:
  Maintains clean title casing for major global and national publishers (BBC, CNN, GitHub, The New York Times, Kompas, Detik, Tempo, Antara, etc.).
- **End-to-End Display Synchronization**:
  Normalizes `source`, `domain`, `date`, and `publishedAt` identically across the search engine, database persistence layer, chat session reloads, and the frontend Sources accordion and citation popovers.

---

### Live Web Scraping & Page Extraction

When high-relevance search hits require deeper evidence, Vixy's `webResearchService` triggers an autonomous deep-scrape (`scrapeWebPage`):
- Fetches target web pages with automated timeout and payload caps.
- Strips non-content boilerplate (scripts, styles, navigation, footer chrome, cookie banners).
- Extracts OpenGraph and JSON-LD schema metadata (including canonical `publishedAt` dates and authors).
- Extracts substantive article paragraphs and injects them directly into the model's grounding context.

---

### How the AI Interacts with Web Search

The AI uses web search as a grounded verification tool through a structured contract:

1. **Autonomous Search Decision**:
   The server-side intent analyzer inspects query temporality, named entities, current year indicators, and verification needs. The AI receives explicit intent metadata (`searchDecision`).
2. **Grounded Context Injection**:
   Search results are structured into a clean verification block displaying:
   ```text
   Search Results (Search Intent: news_event, Verified Freshness: 3 days):
   [1] "Headline..."
       URL: https://...
       Publisher: Komdigi | Date: 17 Sep 2026
       Evidence: "..."
   ```
3. **Strict Citation Protocol**:
   The AI is instructed to cite factual claims using bracketed numbers (`[1]`, `[2]`). In the UI, these are converted into interactive citation pills that display publisher badges and snippets upon click.
4. **Anti-Hallucination Policy**:
   If the multi-source retrieval yields conflicting or inconclusive results, the AI is prompted to report the uncertainty transparently rather than fabricating details.

---

## Document Engine & Artifact Generation Deep Dive

Vixy features two complementary document and file generation architectures:
1. **The Structured Document Engine**: Generates formal, publication-ready reports, proposals, and essays based on strict schemas and outlines.
2. **The File Artifact Tool (`vixy-file`)**: Generates downloadable code, web apps, configuration files, and scripts with one-click browser download and live sandboxed previews.

---

### Structured Document IR & 16 Enterprise Templates

The Document Engine uses an Intermediate Representation (**Document IR** / `DOCUMENT_IR_SCHEMA`) rather than unvalidated raw text. This guarantees structural consistency across 16 professional document types:

| Template ID | Document Type | Primary Use Case |
| :--- | :--- | :--- |
| `observation_report` | **Observation Report** | Field phenomenon, business, or operational inspection report |
| `business_report` | **Business Report** | Executive metrics, market analysis, and financial reporting |
| `proposal` | **Project Proposal** | Scope of work, budgeting, milestones, and resource allocation |
| `technical_report` | **Technical Report** | Architecture diagrams, specifications, and system reviews |
| `project_report` | **Project Status Report** | Progress tracking, risk registers, and milestone delivery |
| `case_study` | **Case Study** | Problem statement, methodology, intervention, and results |
| `internship_report` | **Internship Report** | Student/trainee field activities, organizational learning |
| `meeting_report` | **Meeting Minutes** | Discussion records, decisions taken, and action items matrix |
| `research_report` | **Research Report** | Literature review, methodology, empirical findings, discussion |
| `essay` | **Academic Essay** | Thesis statement, supporting arguments, and synthesis |
| `summary` | **Executive Summary** | Distilled brief of long-form reports or strategy dossiers |
| `cv_resume` | **Professional CV** | Work experience, skills inventory, and education history |
| `formal_letter` | **Formal Letter** | Official correspondence, invitations, and memorandums |
| `memo` | **Internal Memorandum** | Departmental notices, policy changes, and action briefs |
| `sop` | **Standard Operating Procedure**| Step-by-step operational workflows and safety guidelines |
| `general_report` | **General Report** | Flexible multi-section structured report |

---

### Multi-Stage Document Pipeline

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant Router as AI / Document Router
    participant Planner as Document Planner
    participant Writer as Multi-Model Writer
    participant Validator as IR Validator & Normalizer
    participant Renderer as Dual Rendering Engine
    participant DB as SQLite / PostgreSQL Store

    User->>Router: "Generate a technical feasibility report on microservices..."
    Router->>Planner: Detect document type & load template outline
    Planner->>Writer: Build system prompt with outline & JSON schema
    Writer->>Writer: Model generates Document IR JSON
    Writer->>Validator: Normalize & validate JSON structure
    Validator->>Validator: Compute quality score & structure signature
    Validator->>Renderer: Render GFM Markdown & Print-Ready HTML
    Renderer->>DB: Save document & create Version 1 in document_versions
    DB->>User: Return Document View & Preview Workspace
```

1. **Document Planner**: Inspects user instructions, selects the template via `detectDocumentType`, and merges custom section goals with standard requirements.
2. **Multi-Model Writer**: Prompts the model with strict JSON schema instructions, requiring structured sections, subsection purposes, highlights, tables, and callouts.
3. **Normalizer & Resilient Parser**: Automatically extracts JSON payloads even if the model encloses them in Markdown fences or encounters minor formatting discrepancies.
4. **Validator & Quality Scoring**: Validates the Document IR against the template contract, calculating a quality score (0–100) based on structure completeness, depth, and citation integrity.

---

### Dual Rendering Engine: Markdown & Print-Ready HTML

Once validated, the Document IR compiles into two output targets:
- **GitHub Flavored Markdown (`renderToMarkdown`)**: Clean markdown formatted with ASCII tables, blockquotes, and headings for interoperability.
- **Print-Ready HTML (`renderToHTML`)**: Standalone semantic HTML styled with executive serif typography, CSS grid layouts, page-break print styles (`@media print`), and responsive tables ready for one-click browser printing to PDF.

---

### Revision Engine & Multi-Version History

Vixy avoids full document regeneration when users request modifications:
- **Targeted Patching (`applyRevisionPatch`)**: Re-prompts the AI with the existing Document IR and user revision notes.
- **Diff Tracking**: Detects changed section IDs and computes a revision summary.
- **Version Rollback**: Every generation and revision records a new entry in `document_versions`. Users can inspect differences and revert to earlier versions at any time.

---

### Interactive File Artifacts (`vixy-file`)

When users ask Vixy to write, package, or convert code into a downloadable file (e.g., *"Convert this HTML code into a downloadable file"* or *"Create a calculator web app in HTML"*), the workspace activates the **File Artifact Engine**:

```text
┌────────────────────────────────────────────────────────┐
│  📄 calculator.html                                     │
│  HTML Document · 345 lines · 10.0 KB                   │
│                                                        │
│  [👁 Live Preview]   [📋 Copy]   [⬇ Download calculator.html] │
│                                                        │
│  ▾ See File (345 lines)                          │
└────────────────────────────────────────────────────────┘
```

#### Key Capabilities:
- **Instant Browser Download**: The UI generates an in-memory `Blob` and triggers a native file download with appropriate MIME headers (`text/html`, `text/javascript`, `text/x-python`, etc.).
- **Sandboxed Live Preview**: Interactive preview pane (isolated iframe) for HTML, CSS, SVG, and client-side JavaScript.
- **Collapsible Code Viewer**: Syntax-highlighted code drawer with one-click clipboard copy.
- **Deduplication Engine**: When generating an artifact, Vixy suppresses redundant Markdown code blocks so the chat does not render the exact same source code twice.
- **Conversation History Packaging (`useHistoryCode`)**: When packaging code discussed earlier in the session, the AI can reference previous code snippets without re-emitting identical tokens, saving credits and generation time.

---

### How the AI Utilizes the Document & Artifact Tools

The AI chooses the appropriate generation path via autonomous intent classification:

```text
User Request
  │
  ├── Formal Report / Proposal / SOP / Essay
  │     └── Routed to Document Engine -> Generates Document IR -> Dual Render (HTML / MD)
  │
  ├── Code / Script / Interactive App / File Download
  │     └── Emits ```vixy-file or calls generate_file_artifact -> Interactive Download Card
  │
  └── General Chat / Explanation
        └── Standard Markdown stream
```

- **Tool Calling Schema (`generate_file_artifact`)**:
  ```json
  {
    "tool": "generate_file_artifact",
    "arguments": {
      "filename": "kalkulator.html",
      "language": "html",
      "content": "<!DOCTYPE html>...",
      "useHistoryCode": false
    }
  }
  ```
- **Fenced Code Block Compatibility (`vixy-file`)**:
  ```text
  ```vixy-file
  filename: script.py
  # Full executable Python script
  ```
  ```

---

## Core Workspace Capabilities

### Multi-Provider Model Orchestration & Health Pool

Vixy bridges proprietary and open-weight model providers through a unified streaming interface:

| Provider | Supported Models & Roles | Integration Type |
| :--- | :--- | :--- |
| **Google Gemini** | Gemini 2.5 Flash, Gemini 2.5 Pro, Thinking Mode | Native SDK (`@google/genai`) |
| **Anthropic** | Claude 3.7 Sonnet, Claude 3.5 Haiku | Direct REST / Streaming |
| **OpenAI** | GPT-4o, GPT-4o-mini, o1, o3-mini | Direct REST / Streaming |
| **Groq** | Llama 3.3 70B Versatile, Mixtral | High-Speed Inference Engine |
| **DeepSeek** | V4.1 Flash (text and images), V4 Pro (text) | Direct API, streaming and project tools |
| **Cerebras** | Llama 3.3 70B, Llama 3.1 8B | Wafer-Scale Ultra-Low Latency |
| **Together AI** | Kimi K3, Qwen 3.5 9B | Hosted inference |
| **Mistral AI** | Mistral Large, Codestral | Native Mistral API |
| **OpenRouter** | DeepSeek V3.2, R1 0528 and other providers | Unified Gateway |
| **Hugging Face**| FLUX.1, Stable Diffusion XL | Authenticated Owner Image Gen |

#### Local-first Vixy Auto

Run `npm start` and choose **Vixy Auto**. The server discovers installed weights in the directory below. Opening chat with Auto selected or using local-only mode requests a background preload of one local model. With an embedded CPU model the cluster uses one Node worker to keep a single inference slot. Set `VIXY_AUTO_LOCAL=0` to restore hosted-only Auto and the usual cluster size. Manual model selections keep their own routes.

- Exact greetings, acknowledgements and simple integer calculations use built-in replies. Short text tasks in English or Indonesian can use llama.cpp. The DeepSeek profile has limited Indonesian support and prioritizes text transformations.
- Preloading starts after authentication, sends no prompt and requires available memory of at least the GGUF file size plus 1 GiB. A message sent during startup waits on the same worker. Set `VIXY_LOCAL_PREWARM=0` to load on demand. Preloading never calls the self-hosted service or a cloud model. The CPU worker releases the model after 60 seconds of inactivity. Set `VIXY_LOCAL_IDLE_MS` between 10000 and 600000 to adjust this interval.
- Auto keeps an installed model warm across requests. When the one-minute load average reaches the available CPU count, a new worker prefers Qwen3 0.6B if installed. An explicit `VIXY_AUTO_MODEL` always wins. A new worker uses up to three threads under normal load. When busy it uses one thread on machines with at most four logical CPUs and two on larger machines.
- Auto allows 20 seconds for a cold embedded worker to become healthy and 15 seconds for the first visible token. A warm worker or self-hosted endpoint gets the first-token budget only. Under CPU pressure, an embedded worker with no ready free fallback gets up to 35 seconds per stage. Repeated notifications cannot extend the deadlines. The overall inference deadline stays at 120 seconds.
- Auto can send the prompt and history to included cloud models for tasks requiring tools, web research, files, projects, skills, higher reasoning effort or more context. The same applies when local inference is unavailable, busy or times out before the first token. A cancelled or partially streamed answer never switches providers. `AI_FREE_FALLBACK=false` disables switching after a local attempt and the additional cloud attempt. For a guarantee of no hosted inference use `npm run start:local`.
- Local replies keep normal account limits and chat history. They skip remote memory extraction. With a configured Gemini key, automatic titles send up to 500 characters of the first message to `gemini-3.5-flash-lite`, including for device-assisted Auto. Set `AUTO_TITLE_REMOTE=false` to keep titles local. Strict local mode, missing keys and provider outages use local topic extraction.
- A Vercel deployment cannot use the laptop socket. For self-hosted inference, configure `VIXY_INFERENCE_ORIGIN` with a trusted HTTPS origin, `VIXY_INFERENCE_TOKEN` with its server-only bearer token and `VIXY_AUTO_MODEL` with the matching alias. The service must accept OpenAI-compatible streaming chat completions at `/v1/chat/completions`. Redirects are rejected. Never expose an unauthenticated llama.cpp port. Without this service a Vercel deployment uses the built-in replies and included providers.

Keep GGUF files outside the repo alongside the existing runtime. Use `VIXY_AUTO_MODEL` to select an installed alias. Run `npm run benchmark:local` for a serial comparison of installed models with six synthetic prompts, first-token latency and peak child RSS on Linux. This benchmark prints replies for manual quality review and never calls a hosted provider.

Use `VIXY_AUTO_MODEL=qwen2.5-1.5b node benchmarks/autoStart.js 5` to measure five fresh Auto workers. Each worker translates two short prompts with hosted fallback disabled and reports load time, first token and completion time. See the [local and Preview benchmark results](benchmarks/phase15-title-latency.md) for the comparison and limits.

| Auto alias | Download | SHA-256 |
| --- | --- | --- |
| `qwen3-0.6b` | [Qwen3-0.6B-Q8_0.gguf](https://huggingface.co/Qwen/Qwen3-0.6B-GGUF/blob/23749fefcc72300e3a2ad315e1317431b06b590a/Qwen3-0.6B-Q8_0.gguf) | `9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031` |
| `qwen2.5-1.5b` | [qwen2.5-1.5b-instruct-q4_k_m.gguf](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/blob/91cad51170dc346986eccefdc2dd33a9da36ead9/qwen2.5-1.5b-instruct-q4_k_m.gguf) | `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e` |

#### DeepSeek on the local CPU (Linux x86-64)

Run `npm run chat:local -- "Berapa 7 + 5?"` for a single terminal response. This command skips dotenv, accounts, the database, and web tools. The shell may save the question in its history.

Run `npm run start:local` to use the Vixy chat interface at <http://127.0.0.1:3001/chat>. Sign in normally. This separate single-process server binds only to loopback. Set `VIXY_LOCAL_PORT` to change its port. Stop it with Ctrl+C. Use the standard `npm start` for hybrid routing.

- Local mode overrides stored model choices, including Auto. Both chat endpoints use a private Unix socket to a local llama.cpp process. Missing weights, a busy CPU worker or a failed generation produce a local error. There is no hosted model fallback.
- Text chat uses only the latest complete turns that fit. The current message can contain up to 2,400 UTF-8 bytes. The runtime uses a 3,072-token context and up to 512 output tokens. It loads on demand, processes one request at a time and exits after 60 idle seconds.
- Local chats cost zero Vixy credits. Existing account limits, authentication, session storage and diagnostics still apply to the web app, including remote services configured in `.env`. Use terminal chat when you need inference without those services. Search, attachments, project tools, hosted titles and memory jobs are disabled during local chat.
- Keep the weights and runtime outside the repository. This mode is unavailable on Vercel.

The default model directory is `~/.local/share/vixy-ai/deepseek`. Override it with `VIXY_LOCAL_MODEL_DIR`. Use the following files in that directory.

| File | Tested source | SHA-256 |
| --- | --- | --- |
| `runtime/llama-server` and libraries alongside it | [llama.cpp b13697](https://github.com/ggml-org/llama.cpp/releases/tag/b13697), extracted from `llama-b13697-bin-ubuntu-x64.tar.gz` | Archive `0a003110108881ed9771c92b7097bc9ecb8320cfe6b34f4eeff1d276a5d1f050` |
| `DeepSeek-R1-Distill-Qwen-1.5B-Q4_K_M.gguf` | [Community GGUF by bartowski](https://huggingface.co/bartowski/DeepSeek-R1-Distill-Qwen-1.5B-GGUF/tree/9cc28b17e86fa2415fcb070f8ee5ec27c965aa61) of [DeepSeek R1 Distill Qwen 1.5B](https://huggingface.co/deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B) | `1741e5b2d062b07acf048bf0d2c514dadf2a48f94e2b4aa0cfe069af3838ee2f` |

Verify the local runtime and Vixy streaming controller with `VIXY_TEST_LOCAL_MODEL=1 node --test tests/localDeepSeek.test.js`. The test uses a temporary in-memory database, a billing fixture and a synthetic question.

#### DeepSeek open weights on hosted providers

Choose a model under **Paid models**. DeepSeek publishes the weights linked below. Vixy uses hosted inference and charges credits. Vixy Auto excludes all four routes.

| Official weights | Saved Vixy ID | Provider and API model | Input | Base credits |
| --- | --- | --- | --- | ---: |
| [V4.1 Flash 1214](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214) | `deepseek-flash` | DeepSeek · `deepseek-flash` | Text and images | 2 |
| [V4 Pro 0813](https://huggingface.co/deepseek-ai/DeepSeek-V4-Pro-0813) | `deepseek-v4-pro` | DeepSeek · `deepseek-v4-pro` | Text | 4 |
| [V3.2](https://huggingface.co/deepseek-ai/DeepSeek-V3.2) | `deepseek-v3` | [OpenRouter](https://openrouter.ai/deepseek/deepseek-v3.2) · `deepseek/deepseek-v3.2` | Text | 2 |
| [R1 0528](https://huggingface.co/deepseek-ai/DeepSeek-R1-0528) | `deepseek-r1` | [OpenRouter](https://openrouter.ai/deepseek/deepseek-r1-0528) · `deepseek/deepseek-r1-0528` | Text | 4 |

The [direct API](https://api-docs.deepseek.com/quick_start/pricing/) uses rolling aliases. Its two checkpoint links reflect the releases listed on 24 December 2026 UTC. Use `DEEPSEEK_API_KEYS` for the direct API and `OPENROUTER_API_KEY` for V3.2 and R1 0528. Existing saved selections continue to work. High costs 3× the base rate and Max costs 5× where supported.

- **Automatic Failover & Cooldowns**: If a provider triggers rate limits (`429`) or temporary outages (`503`), the key enters a shared cooldown in Redis, and the request transparently reroutes to the next provider in `AI_FALLBACK_PROVIDER_ORDER`.
- **Token Budget Packing**: Context manager bounds conversation history to the model's token limits, generating rolling background summaries for deep sessions.

---

### Project Workspaces & Context RAG

Projects transform Vixy from a transient chat into a persistent development environment:
- **Multi-File & Folder Ingestion**: Upload complete directory structures while preserving relative paths.
- **Owner-Scoped Security**: Secret detection rejects files containing private keys or credentials.
- **Targeted Code Editing Protocol**: In Project mode, the AI can propose multi-file patches that users can review and apply with a single click.

---

### Reusable Markdown Skills (`SKILL.md`)

Vixy supports modular, portable skills stored as standard Markdown files with frontmatter metadata:
- Define specialized personas, step-by-step auditing rules, or custom coding conventions.
- Skills are loaded on demand and isolated beneath Vixy's safety and system instructions.

---

### Memory Extraction & Long-Term Recall

- Background jobs asynchronously extract key user preferences, domain terminology, and project details.
- Relevant memories are injected into future sessions using semantic relevance scoring, providing persistent continuity without bloating context windows.

---

## Production Infrastructure & Security

- **Multi-Worker Node Cluster**: Built-in master/worker load balancer in `cluster.js` provides automatic worker recovery, zero-downtime reloads, and connection draining.
- **CSRF & Cookie Protection**: Session tokens are strictly stored in `HttpOnly`, `SameSite=Lax`, `Secure` cookies with cryptographic CSRF token validation on mutating routes.
- **Distributed Rate Limiting**: Redis-backed sliding-window rate limiters prevent brute-force authentication and model quota abuse.
- **Daily UTC Quota Enforcement**: Unpaid accounts have UTC-synchronized daily request quotas across chats, document generation, image synthesis, and web scraping.
- **SSRF Shielding**: The web search and scraper services validate URLs against private IP ranges (`10.0.0.0/8`, `127.0.0.0/8`, `192.168.0.0/16`, AWS metadata endpoints, etc.) to eliminate Server-Side Request Forgery risks.

---

## Technology Stack

```text
FRONTEND                          BACKEND RUNTIME                   DATA & CACHE
├─ Vanilla HTML5 / ES Modules     ├─ Node.js 22 (LTS)               ├─ PostgreSQL (Supabase / Neon)
├─ Custom CSS Design System       ├─ Express 5                      ├─ SQLite (Local fallback)
├─ Marked.js (Markdown Engine)    ├─ Cheerio (Page Scraping)        └─ Redis (Shared Limits & Cooldowns)
├─ Highlight.js (Code Rendering)  ├─ Firebase Admin SDK v14
└─ Custom Sandboxed Preview       └─ @google/genai SDK v0.1
```

---

## Installation & Setup

### Prerequisites

- **Node.js**: `v22.0.0` or higher
- **Package Manager**: `npm` v10+
- **Database**: PostgreSQL (recommended for production) or local SQLite
- **Redis**: Required for multi-node deployments (`REDIS_REQUIRED=true`), optional for local development

### 1. Clone & Install

```bash
git clone https://github.com/v1ckyfrfr/vixy.git
cd auth-app
npm install
```

### 2. Configure Firebase Admin

Download your service account credentials from the Firebase Console (**Project Settings** → **Service Accounts** → **Generate New Private Key**) and place the file in the project root as `serviceAccountKey.json`, or assign its content to `FIREBASE_SERVICE_ACCOUNT` in your environment.

### 3. Setup Environment Variables

```bash
cp .env.example .env
```

Configure your API keys and database credentials in `.env` (refer to the [Configuration Guide](#configuration--environment-variables)).

### 4. Optional Local Redis

```bash
docker compose -f deploy/redis/compose.yml up -d
```

### 5. Start the Application

```bash
# Development mode with auto-reload
npm run dev

# Production cluster mode
npm start
```

Access the application in your browser at `http://localhost:3000`.

---

## Configuration & Environment Variables

| Variable | Description | Default |
| :--- | :--- | :--- |
| `PORT` | HTTP port for Express server | `3000` |
| `DATABASE_URL` | PostgreSQL connection string | SQLite local fallback |
| `REDIS_URL` | Redis connection URL | `redis://127.0.0.1:6379` |
| `REDIS_REQUIRED` | Block readiness probe if Redis is unreachable | `false` |
| `GEMINI_API_KEY` | Primary Google Gemini API key | — |
| `GEMINI_API_KEYS` | Comma-separated Gemini key pool for failover | — |
| `OPENAI_API_KEY` | OpenAI API key for GPT-4o / o1 / o3-mini | — |
| `ANTHROPIC_API_KEY` | Anthropic API key for Claude 3.7 / 3.5 | — |
| `GROQ_API_KEYS` | Groq key pool for high-speed open-source models | — |
| `DEEPSEEK_API_KEYS` | Comma-separated server-side DeepSeek keys. A single key can also use `DEEPSEEK_API_KEY`. | — |
| `TOGETHER_API_KEY` | Together AI API key | — |
| `CEREBRAS_API_KEY` | Cerebras key for high-throughput Llama models | — |
| `MISTRAL_API_KEY` | Mistral AI API key | — |
| `OPENROUTER_API_KEY`| OpenRouter multi-provider gateway key | — |
| `TAVILY_API_KEY` | Tavily Search API key (optional) | — |
| `HF_TOKEN` | Hugging Face user access token for image models | — |
| `AI_FALLBACK_PROVIDER_ORDER` | Priority list for provider failover | `gemini,groq,together,cerebras` |
| `FREE_DAILY_CHAT_LIMIT` | Daily UTC request limit for free tier chats | `20` |
| `FREE_DAILY_IMAGE_LIMIT` | Daily UTC limit for AI image generation | `2` |
| `FREE_DAILY_SCRAPE_LIMIT`| Daily UTC limit for standalone scraping | `5` |

---

## API Reference

### Core AI & Chat

- `POST /api/ai/chat` — Send conversation message with optional file upload (multipart).
- `POST /api/ai/chat/stream` — Real-time Server-Sent Events (SSE) chat completion stream.
- `POST /api/ai/generate-image` — Generate AI images with specified aspect ratios.
- `POST /api/ai/scrape` — Autonomous web page scraping and content extraction.
- `POST /api/ai/generate-title` — Asynchronous conversation title generation.

### Document Engine

- `GET /api/documents/templates` — List all 16 supported structured document templates.
- `POST /api/documents/generate` — Generate a formal document from prompt and template.
- `GET /api/documents/list` — Retrieve user's saved documents.
- `GET /api/documents/:id` — Get full document representation (JSON IR, HTML, Markdown).
- `POST /api/documents/:id/revise` — Apply targeted revisions to an existing document.
- `GET /api/documents/:id/versions` — View revision history and diff snapshots.
- `POST /api/documents/:id/restore` — Restore document to a prior version.

### Sessions & Projects

- `GET /api/sessions` — List active user conversations with date groupings.
- `POST /api/projects` — Create an isolated project workspace.
- `POST /api/projects/:id/files` — Upload project files and directories for RAG indexing.
- `GET /api/skills` — List and manage active markdown skills.

---

## Evaluation & Testing

Vixy maintains test suites covering multi-provider routing, web search grounding, document integrity, and responsive UI behaviors:

```bash
# Run all unit and regression tests
npm test

# Run Web Search Engine regression tests
node --test tests/webSearchRegression.test.js

# Run context management and memory evaluation
npm run eval:context
```

---

## License

This project is licensed under the [Apache License 2.0](LICENSE).

---

## Author

**Vicky** ([@v1ckyfrfr](https://github.com/v1ckyfrfr))
