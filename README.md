# Domain-Specific RAG Pipeline

Production-oriented MVP of a retrieval-augmented generation service specialized for advertising protocols, inventory rules, regulatory notes, inventory specs, and performance documentation. Other agents can call it as a knowledge layer: send a query, receive ranked chunks with source metadata, or ask a question and receive a grounded answer.

The local default uses hashing embeddings, an in-memory store, and a mock Gemini client so the service and tests run without GCP. Production wiring targets Vertex AI embeddings, Gemini, Cloud SQL for PostgreSQL with pgvector, Secret Manager, and Cloud Run.

## Architecture

1. Ingest markdown or JSON documents.
2. Split them by heading, then by character window with overlap.
3. Embed chunks with Vertex AI `text-embedding-004`, or with the local hashing embedder.
4. Store vectors and metadata in memory locally, or in Cloud SQL / PostgreSQL.
5. Retrieve with hybrid search: cosine similarity + BM25, fused with reciprocal rank fusion, then metadata filters.
6. Format a source-attributed context block under a character budget, with extractive summarization when the budget is exceeded.
7. Generate an answer with Gemini, LiteLLM, or the mock generator. The mock is required to use retrieved chunks.

```
client / agent
    -> POST /retrieve or POST /ask
        -> HybridRetriever
            -> embeddings
            -> ChunkStore (memory or PostgreSQL)
        -> context formatter
        -> Gemini / mock generator
```

## Local setup

```bash
cd domain-rag-pipeline
cp .env.example .env
uv sync --group dev
uv run pytest
uv run uvicorn app.main:app --host 0.0.0.0 --port 8080
```

`GET /health` should report the memory store, mock embeddings, mock Gemini, and the seeded sample corpus.

Optional extras:

```bash
uv sync --extra vertex --extra postgres --extra litellm
```

## Ingestion

Sample documents live in `data/sample_docs/`:

- OpenRTB inventory protocol
- Brand safety inventory rules
- Frequency capping rules
- Consent and regulatory notes
- Viewability and performance documentation
- Private marketplace deal protocol
- Floor price rules
- Sample inventory specifications

The API seeds that directory on startup when `SEED_SAMPLE_DOCS=true`. You can also ingest through the script or the API.

```bash
uv run python scripts/ingest_documents.py --dir data/sample_docs
```

```bash
curl -s http://127.0.0.1:8080/ingest \
  -H 'content-type: application/json' \
  -d '{
    "documents": [
      {
        "id": "custom-pod-rules",
        "title": "Custom Pod Rules",
        "content": "# Custom Pod Rules\n\ndocument_type: rule\nsection: pods\ndate: 2026-08-01\n\n## Separation\n\nCustom pods block two ads from the same advertiser category.",
        "document_type": "rule",
        "section": "pods",
        "source": "custom-pod-rules.md"
      }
    ]
  }'
```

Markdown files may declare `document_type`, `section`, `date`, `domain`, and `source` under the title. Those fields become retrieval filters.

## Example retrieve and ask requests

```bash
curl -s http://127.0.0.1:8080/retrieve \
  -H 'content-type: application/json' \
  -d '{"query":"What is the MRC viewability threshold for display ads?","top_k":5}'
```

```bash
curl -s http://127.0.0.1:8080/ask \
  -H 'content-type: application/json' \
  -d '{"question":"What is the default user frequency cap?","top_k":5}'
```

Filter by document type:

```bash
curl -s http://127.0.0.1:8080/retrieve \
  -H 'content-type: application/json' \
  -d '{"query":"consent string for EEA traffic","filters":{"document_type":"regulatory"}}'
```

`/retrieve` returns chunks, a Gemini-ready context string, source metadata, and latency. `/ask` adds the generated answer and a `grounded` flag. Answers are expected to change when the retrieved context changes. Tests fail if the mock generator ignores retrieved chunks.

## Context engineering

- Chunks follow markdown headings first, then a sliding window (`CHUNK_SIZE`, `CHUNK_OVERLAP`).
- Each context block carries source filename, title, document type, section, heading, date, and score.
- `CONTEXT_CHAR_BUDGET` caps the prompt context. Oversized context is shortened extractively so leading attributed sentences remain.
- The system prompt tells Gemini to answer only from retrieved context and to cite source filenames.
- LiteLLM can be enabled with `LITELLM_MODEL`. Leave it empty to call Gemini or the mock directly.

## Evaluation

Helpers in `app/evaluation/metrics.py` measure:

- Retrieval relevance: whether the expected document id appears in the retrieved set
- Faithfulness: share of distinctive answer tokens that also appear in retrieved context
- Grounding: whether the answer overlaps retrieved chunks
- Latency: retrieve and ask timings in milliseconds

The pytest suite includes sample-query relevance checks, a faithfulness storyboard, and an end-to-end query → retrieve → generate path.

To expand the suite:

1. Add labeled queries with expected document ids and required facts.
2. Record hit@k, MRR, and faithfulness on a held-out set.
3. Compare hashing embeddings with Vertex embeddings on the same labels.
4. Track p95 retrieve latency separately from generation latency.
5. Add a judge model only after the deterministic grounding checks stay green.

## Configuration and secrets

Copy `.env.example`. Do not commit `.env` or service-account keys.

| Variable | Purpose |
| --- | --- |
| `USE_MOCK_EMBEDDINGS` | Local hashing embeddings when true |
| `USE_MOCK_GEMINI` | Chunk-grounded mock generator when true |
| `GCP_PROJECT_ID` | Vertex AI project |
| `DATABASE_URL` | PostgreSQL URL; empty keeps the in-memory store |
| `SECRET_MANAGER_PROJECT` | When set, missing `DATABASE_URL` and Gemini key are read from Secret Manager |

## GCP deployment

These commands are documentation only. This MVP does not create paid resources.

IAM roles commonly needed by the Cloud Run service account:

- `roles/aiplatform.user` for Vertex AI embeddings and Gemini
- `roles/cloudsql.client` for Cloud SQL
- `roles/secretmanager.secretAccessor` for secrets
- `roles/logging.logWriter`

```bash
# Cloud SQL for PostgreSQL
gcloud sql instances create domain-rag-sql \
  --database-version=POSTGRES_16 \
  --cpu=1 --memory=4GiB \
  --region=us-central1

gcloud sql databases create domain_rag --instance=domain-rag-sql
gcloud sql users create rag_user --instance=domain-rag-sql --password=REPLACE_ME

# Enable pgvector after connecting
# CREATE EXTENSION IF NOT EXISTS vector;

# Secrets
printf '%s' 'postgresql://rag_user:REPLACE_ME@/domain_rag?host=/cloudsql/PROJECT:us-central1:domain-rag-sql' \
  | gcloud secrets create domain-rag-database-url --data-file=-

# Artifact Registry and build
gcloud artifacts repositories create domain-rag --repository-format=docker --location=us-central1
gcloud builds submit --config cloudbuild.yaml
```

Connection patterns:

- Cloud Run: attach the instance with `--add-cloudsql-instances` and use the Unix socket URL in `DATABASE_URL`.
- Local development against Cloud SQL: run the Cloud SQL Auth Proxy and point `DATABASE_URL` at `127.0.0.1:5432`.

If pgvector is unavailable, set `USE_PGVECTOR=false`. The PostgreSQL adapter then stores embeddings as JSONB and ranks in process. That is a practical fallback, with weaker scale characteristics than pgvector.

`cloudbuild.yaml` is an example trigger payload: build the image, push it to Artifact Registry, and deploy Cloud Run. A GitHub Actions workflow can call the same `gcloud builds submit` command after tests pass. Protect `main` and merge through pull requests.

## Tests

```bash
uv run pytest
```

Coverage includes chunking, ingestion, hybrid retrieval, metadata filters, context formatting, API endpoints, mock grounding, and an end-to-end storyboard.

## Contribution workflow

1. Branch from `main` (`feature/chunking-and-ingestion`, `feature/hybrid-retrieval`, `feature/ask-endpoint`, `feature/evaluation`).
2. Use conventional commits.
3. Open a pull request. Do not merge until review and checks pass.
4. Keep `main` as the protected branch.
