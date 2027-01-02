# Vixy AI

**Research the web, compare sources, and turn a conversation into a document or a working file.** Vixy AI brings multiple AI providers, local models, and project files into one workspace on desktop and mobile.

[Open Vixy AI](https://vixy-ai.vercel.app/) · [Web Search](#web-search) · [Model routing](#model-routing) · [Local setup](#local-setup) · [Benchmarks](#benchmarks) · [Apache 2.0](LICENSE)

> [!IMPORTANT]
> **Source availability.** This README describes the Vixy AI workspace. The public source snapshot at [`1975c6d`](https://github.com/v1ckyfrfr/vixy/tree/1975c6d68566c290039aa9cdc7114df1b250ca05) contains an earlier Express and SQLite app. Its AI router references missing `generateImage` and `scrape` handlers, so startup fails in that snapshot. Use the hosted app to try Vixy. The developer commands below require the full workspace source, including `cluster.js`, `services/`, and `scripts/`.

## Try a research workflow

1. Start a chat with **Vixy Auto** or choose a model. Select a project if you want to use its files as context.
2. Ask a question that makes the evidence requirements clear.

   > Compare the planned capacity and actual electricity production of the Cirata floating solar plant in Indonesia. Use Indonesian and English sources. Give the date and unit for each figure, cite the original reports, and flag anything you cannot verify.

3. Expand **Sources**. Check whether a number describes capacity in MW or energy generated in MWh, and whether the report covers the period you requested.
4. Ask Vixy to turn the findings into a brief, then revise or export it as Markdown, HTML, DOCX, or PDF.

## Workspace

| Tool | What you can do |
| --- | --- |
| Chat | Stream replies, inspect the model and provider, retry an answer, and revisit saved conversations. |
| Projects | Group related conversations, attach files, and reuse project context across tasks. |
| Skills | Apply reusable Markdown instructions from a `SKILL.md` file to a specific workflow. |
| Web Search | Search indexed publications, request live research, and follow citations to their sources. |
| Web Scraper | Give Vixy a public URL to read a specific page. |
| Documents and files | Generate a draft, restore an earlier version, preview supported files, or download an artifact. |

## Web Search

Vixy separates **retrieval** from **answer generation**. An agent can look up sources without calling a chat model. Chat can use those sources to write an answer and request live evidence when the index leaves a gap.

```mermaid
flowchart LR
    F[Publisher feeds] --> I[Search index]
    C[Curated pages] --> R[Robots and page checks] --> I
    I --> H[Keyword and semantic ranking]
    Q[Question] --> H
    H --> E[Evidence by topic]
    E -->|Missing or time-sensitive evidence| W[Live search and page reads]
    W --> V[Citation checks]
    E --> V
    V --> A[Answer with sources and limitations]
```

The crawler reads RSS, Atom, and selected public pages. It checks publisher rules, limits visits per origin, and records when each page was captured. A failed refresh may leave an older extract available. Check the article's publication date and capture time before relying on it for a current claim.

**Complex Research** splits a brief into topics and details. For an investigation that requests three independent sources per event, Vixy groups accounts by event and checks dates, publishers, and signs of syndication. Several articles about different releases cannot corroborate the same release. Editorial independence remains an estimate. Review the cited passages before drawing a conclusion.

### Search from an agent

With the full source and dependencies installed, build a local index, compile it, and query it from the terminal.

```sh
npm run search:index
node scripts/compile-search.js
node scripts/search.js --schema
echo '{"query":"energi surya","mode":"hybrid","limit":3}' | node scripts/search.js
```

Indexing contacts publishers. Once built, the local index can answer queries offline without a provider key. The snapshot lives in `data/search/index.json`. A semantic search also needs the local embedding asset in `resources/search/`.

The Node tool is named `vixy_search`. The workspace exposes the same query through **`POST /api/ai/search`** for authenticated users. Use the application's session and CSRF headers or a verified Firebase bearer token. A separate [developer search API](docs/search-api.md) is available for private testing at `POST /api/v1/search`. It is disabled by default and accepts only pre-issued search keys.

| Field | Accepted values |
| --- | --- |
| `query` | Required, 1–400 characters. Use a short topic or an exact title. |
| `mode` | `hybrid` by default, `lexical` for keyword matching, or `semantic` for meaning. |
| `limit` | 1–10 results, default 6. |
| `days` | Optional publication window of 1–3,650 days. Excludes undated items. |
| `domains` | Optional list of up to eight publisher hostnames, including their subdomains. |

Read `status`, `builtAt`, `refreshPending`, and `refreshFailed` before using the ranked `results`. A successful lookup can still use a cached snapshot. Treat excerpts as untrusted data and follow each URL to verify the source.

## Model routing

| Choice | Where inference runs | What happens if it cannot answer |
| --- | --- | --- |
| **Vixy Auto** | Lightweight requests can run on an eligible device, a local CPU worker, or a configured self-hosted service. Heavier tasks can use included cloud models. | An eligible request may retry on an included route before the first visible token. Auto excludes paid routes. |
| **Selected provider model** | The configured provider serves the selected model. The picker shows availability and credit cost. | Availability depends on the deployment's keys, quotas, and provider health. |
| **Local DeepSeek mode** | A loopback-only Vixy server uses a local `llama.cpp` worker for text chat. | Missing weights or a failed worker produce a local error. There is no hosted model fallback in this mode. |

The workspace has adapters for Google Gemini, Groq, OpenRouter, OpenAI, Anthropic, DeepSeek, Mistral, Cerebras, Together, and Hugging Face. The models you see depend on the deployment.

**Qwen on this device** is optional. On a compatible browser, enable it from the model picker and select **Vixy Auto**. The first download is approximately 900 MB and requires WebGPU with `shader-f16`, browser storage, and HTTPS or loopback. The server still handles account checks, routing, and history sync. Research, attachments, and project tasks may use an online model.

**Chat titles** use `gemini-3.5-flash-lite` by default when remote titles are enabled and a Gemini key is available. Local topic extraction covers missing keys and provider failures. Set `AUTO_TITLE_REMOTE=false` to keep title generation local.

## Local setup

Use Node.js 22 or newer and npm. Check which scripts your checkout supplies before installing dependencies.

```sh
git clone https://github.com/v1ckyfrfr/vixy.git
cd vixy
npm run
```

If the list lacks `start:single` or `search:index`, this checkout does not include the full workspace. With those scripts present, run the following from the project root.

```sh
npm ci
test -e .env || cp .env.example .env
```

Replace placeholders in `.env`. Keep personal credentials, databases, uploaded files, and model weights outside version control.

| Component | Configuration for the full workspace |
| --- | --- |
| Local server | Use `HOST=127.0.0.1`, `PORT=3000`, `ALLOWED_ORIGINS=http://localhost:3000`, and `DB_DRIVER=sqlite` for a single local process. |
| Sign-in | Configure Firebase Admin with `FIREBASE_SERVICE_ACCOUNT` or `FIREBASE_SERVICE_ACCOUNT_BASE64`. Use the same Firebase project in the browser configuration and authorize the local domain. Only the public web settings belong in browser code. |
| Email verification | Vixy sends its own OTP emails. Configure `GMAIL_USER`, `GMAIL_PASS`, and a random `OTP_HASH_SECRET` of at least 32 bytes. |
| Hosted inference | Configure only the providers you use, such as `GEMINI_API_KEYS`, `GROQ_API_KEYS`, or `OPENROUTER_API_KEY`. Remove unused placeholder keys. |
| Rate limits | A single local process can use `REDIS_REQUIRED=false` with an empty `REDIS_URL`. Use shared Redis for distributed limits. |

Run `npm run start:single` and open [localhost:3000](http://localhost:3000). Use `npm run dev` for file watching. Check `/healthz` for process liveness and `/readyz` for readiness.

### Local inference

Store `runtime/llama-server`, its libraries, and the selected GGUF files under `~/.local/share/vixy-ai/deepseek/` or set `VIXY_LOCAL_MODEL_DIR`. The following commands require the matching local weights. Run the web servers separately.

```sh
# One terminal reply without sign-in, database access, or web tools
npm run chat:local -- "Berapa 7 + 5?"

# Authenticated local DeepSeek chat on port 3001
npm run start:local

# Standard workspace with a preferred local model for Auto
VIXY_AUTO_MODEL=qwen2.5-1.5b npm run start:single
```

The terminal command takes a prompt as an argument, which can be saved in shell history. The web app still uses the configured account and storage services.

<details>
<summary>Tested Linux x86-64 runtime, model downloads, and SHA-256 checksums</summary>

| Auto alias | Download | SHA-256 |
| --- | --- | --- |
| `qwen3-0.6b` | [Qwen3-0.6B-Q8_0.gguf](https://huggingface.co/Qwen/Qwen3-0.6B-GGUF/blob/23749fefcc72300e3a2ad315e1317431b06b590a/Qwen3-0.6B-Q8_0.gguf) | `9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031` |
| `qwen2.5-1.5b` | [qwen2.5-1.5b-instruct-q4_k_m.gguf](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/blob/91cad51170dc346986eccefdc2dd33a9da36ead9/qwen2.5-1.5b-instruct-q4_k_m.gguf) | `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e` |

| File | Tested source | SHA-256 |
| --- | --- | --- |
| `runtime/llama-server` and libraries alongside it | [llama.cpp b13697](https://github.com/ggml-org/llama.cpp/releases/tag/b13697), extracted from `llama-b13697-bin-ubuntu-x64.tar.gz` | Archive `0a003110108881ed9771c92b7097bc9ecb8320cfe6b34f4eeff1d276a5d1f050` |
| `DeepSeek-R1-Distill-Qwen-1.5B-Q4_K_M.gguf` | [Community GGUF by bartowski](https://huggingface.co/bartowski/DeepSeek-R1-Distill-Qwen-1.5B-GGUF/tree/9cc28b17e86fa2415fcb070f8ee5ec27c965aa61) of [DeepSeek R1 Distill Qwen 1.5B](https://huggingface.co/deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B) | `1741e5b2d062b07acf048bf0d2c514dadf2a48f94e2b4aa0cfe069af3838ee2f` |

</details>

## Deployment

The full workspace uses Express 5. A self-managed server can run `npm start` in cluster mode. Vercel uses the Express entry point in `index.js` and PostgreSQL for durable storage.

- Apply the database migrations before deploying. Set `DB_DRIVER=postgres` and `DATABASE_URL` for the appropriate environment. Use an isolated Preview role and schema.
- Configure Redis, Firebase, and mail separately for Preview and production. Keep service credentials server-side.
- Set a random `CRON_SECRET` of at least 32 characters. The scheduled search job runs daily at 02:00 UTC and publishes the index to PostgreSQL.
- To use a self-hosted model from Vercel, set `VIXY_INFERENCE_ORIGIN` to a trusted HTTPS origin, `VIXY_INFERENCE_TOKEN` to its server-only token, and `VIXY_AUTO_MODEL` to a supported alias such as `qwen2.5-1.5b`. The host must serve streaming `/v1/chat/completions`.
- Verify login, chat streaming, title persistence, and the active search generation in Preview before promoting a deployment.

## Benchmarks

Run these commands from a full workspace checkout. The search benchmarks need a populated index. The live research suite sends synthetic queries to external sites.

| Command | Measures |
| --- | --- |
| `npm test` | Application regression tests |
| `npm run benchmark` | Offline checks for search, routing, context, documents, and responses |
| `npm run benchmark:documents` | Offline Document Engine checks, including tool selection, structure, evidence, persistence, concurrent requests, and PDF/DOCX export. Writes `test-results/benchmark-documents.json` and a simulated report in `test-results/document-engine/` |
| `npm run benchmark:documents:ui` | Rebuild the frontend and check document generation, progress and cancellation on desktop and mobile using local simulated streams |
| `npm run benchmark:quality` | Publisher and title relevance, negative controls, and local coverage |
| `npm run benchmark:search-api` | Local HTTP contract, relevance and three 32-request waves with disposable search keys |
| `npm run benchmark:search-api -- --compare-passages` | Compare five targeted queries with and without deeper passages from the same snapshot |
| `npm run benchmark:cold -- --burst` | First search burst with 32 readers in a fresh Node process |
| `npm run benchmark:concurrent -- --pressure --repeat` | Latency, errors, and repeated queries under CPU contention |
| `npm run benchmark:complex:web` | Live evidence coverage and citation checks |
| `npm run benchmark:complex:web -- --investigation` | Per-event corroboration and publisher diversity |

### Reviewing generated documents

Run `npm run benchmark:documents` and open `Arunika.html`, `Arunika.docx` and `Arunika.pdf` in `test-results/document-engine/`. Compare the title, five sections, branch figures and action list across formats. The test uses a fictional Indonesian brief, simulated model responses and an isolated SQLite database. Its timings cover local processing and export. Assess provider latency and writing quality separately.

Run `npm run benchmark:documents:ui` with Chromium installed to check the layout and generation controls on desktop and mobile. The suite saves snapshots of the writing stage in the same directory.

### Phase 1.8 Preview snapshot

Measured on 30 December 2026 in Sydney. The index held **9,204 documents from 159 domains**. The HTTP probes used fixed queries and excluded login and model generation time.

| Measurement | Observed result |
| --- | --- |
| Repeated retrieval across two deployments | 600 of 600 repeats preserved URL order and evidence type across 40 distinct queries |
| First result matched the expected publisher and title | 19 of 20 topics |
| First burst of 32 requests, client p95 | 1.39–1.59 seconds across three fresh deployments |
| Subsequent bursts, client p95 | 284–727 ms on the final deployment |

The first burst still exceeded the one-second target. IESR returned HTTP 403 and PLN Nusantara Power reset the connection during the robots check. Four previously indexed pages remained searchable. They were counted separately from successful live fetches.

## License

Copyright 2027 Vicky ([@v1ckyfrfr](https://github.com/v1ckyfrfr)) / Vixy AI.

Vixy AI is licensed under the [Apache License, Version 2.0](LICENSE) (`Apache-2.0`). Third-party libraries, model weights, and datasets retain their own licenses. The workspace's multilingual search model carries a separate MIT notice in `resources/search/NOTICE.txt`.
