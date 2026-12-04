# RAG Work Context

## Current repository state

- Branch: `develop`
- Latest commit observed: `2d69107` — `Improve RAG chunking and document extraction`
- The working tree has untracked local work: `.vscode/`, `backend/data/rag_eval/`,
  `backend/docs/RAG Docs/`, `backend/scripts/evaluate_rag.py`, and
  `backend/tests/test_rag_eval_dataset.py`. Preserve these files; review and stage
  them deliberately before committing.
- Do not add `backend/.env` or generated evaluation reports to Git.

## Implemented RAG and document processing

- PostgreSQL/pgvector stores document chunks, embeddings, source metadata, and
  document/version identifiers for API-managed files.
- Retrieval filters API-managed chunks to published, current versions. Published
  documents are public to all chatbot users, including guests; drafts and deleted
  documents are excluded.
- Default embedding model: `nomic-embed-text-v2-moe`, a multilingual model
  supporting French. The integration uses `search_document:` and `search_query:`
  prefixes. Ollama must have the model installed, and `RAG_EMBEDDING_MODEL` in
  `.env` can override the code default.
- Chunking prefers paragraph and sentence boundaries, keeps Markdown headings
  with their following text, uses a 600-character limit, and overlaps by up to
  90 characters.
- PDF extraction preserves page numbers and stops with an explicit error if a
  page contains no selectable text, including potentially scanned pages.
- DOCX extraction preserves Word heading styles and tables. Supported upload
  types include PDF, DOCX, Markdown, and UTF-8 text.
- Focused tests passed for chunking, embeddings, extraction, and published
  document retrieval. The actual corpus was re-ingested with the multilingual
  model; a French retrieval check ranked the expected curriculum first.

## Tunisian / Arabizi understanding (2026-12-04, uncommitted)

Professor's priority: the model must understand Tunisian/Arabizi and use the
RAG; replying in the same dialect is optional.

- `app/agents/query_rewriter.py`: the LLM rewrites the message (+ recent history)
  into a standalone French question before retrieval. Skipped for a French
  question with no history. Falls back to the raw message on error or when a
  model emits reasoning instead of a query (qwen3:4b does). `RAG_QUERY_REWRITE`.
- `retrieve()` accepts several queries and fuses their rankings (reciprocal rank
  fusion): raw message + rewrite.
- Chunks are embedded with their document's main heading prepended (stored
  content unchanged). Requires re-ingestion (`python -m scripts.ingest_knowledge`).
- Replies to Tunisian/Arabizi are in French by default; `LLM_REPLY_IN_DIALECT=true`
  lets a capable model answer in the student's language. No more "rephrase in French".
- `chat_service._clean_reply` drops invented URLs and echoed source-metadata lines.
- Measured: French retrieval eval Hit@4 97% → 100%, MRR 0.905 → 0.919, precision
  42% → 50%. On 24 Arabizi/Tunisian questions, Hit@4: raw message 67%,
  with rewrite gemma3:4b 96%, mistral 92%, qwen3:8b 88% (~0.8–0.9 s per rewrite).
  `RAG_REWRITE_MODEL` can pick a separate rewrite model (default: LLM_MODEL).
- Language detector fix: 28/46 ordinary French eval questions were "unknown"
  (old behaviour: bot asked them to rephrase). All 46 are now "fr".
- Full chat eval (46 FR questions, rewrite + answer on the same model):
  mistral → facts 71 %, exact 65 %, false refusals 5 %, 9/9 out-of-base handled
  correctly by manual reading, ~3 s/question (was 52–55 % / 46–49 % / 16 % on
  2026-11-29). gemma3:4b → facts 73 %, exact 70 %, false refusals 3 %, but it
  repeatedly claims the ISB private-law licence has "no tuition fees" (misreads the
  exchange-programme line): a critical wrong official fact. Decision: mistral for
  answers and rewrites. `RAG_REWRITE_MODEL` exists but a second model on an 8 GB
  GPU forces Ollama to reload models every question.
- `scripts/evaluate_rag.py`: more abstention phrasings recognised.
- Neighbour chunks (`RAG_NEIGHBOR_CHUNKS=1`): each hit is sent with the chunk before
  and after it; touching hits of one document are merged. Fixed lists cut between
  chunks (Génie Informatique licences, Big Data débouchés). Ollama context set
  explicitly (`LLM_NUM_CTX=8192`). Mistral chat eval: facts 71 % → 91 %, exact
  65 % → 86 %, false refusals 5 % → 0 %, out-of-base 9/9 correct by manual reading.
- English is detected ("en") and answered in English; the reply-language instruction
  is now the last part of the system prompt.
- Models are preloaded at API startup and kept loaded (`LLM_KEEP_ALIVE=30m`).
- Frontend: an expired guest session now silently starts a new chat instead of
  showing "Impossible de restaurer la conversation".
- Pre-existing, not fixed: `tests/test_auth_rbac.py` imports functions missing from
  `app/core/security.py`; `test_claim_flow` expects `PERMISSION_DENIED` but gets
  `FORBIDDEN`. The lost SA-23 fixtures were restored in `tests/conftest.py`.

## RAG evaluation work in progress

- `README.md` in this directory documents the question set and evaluation
  commands.
- `questions.json`, `scripts/evaluate_rag.py`, and
  `tests/test_rag_eval_dataset.py` are currently untracked local work. Inspect
  and preserve them; they were not part of the last committed implementation.
- No evaluation result was verified in this handoff. Run the dataset test, then
  retrieval evaluation before deciding whether to tune the chunking or
  retrieval settings:

  ```powershell
  cd C:\Projects\SmartCampus\backend
  .venv\Scripts\python.exe -m pytest tests\test_rag_eval_dataset.py -q
  .venv\Scripts\python.exe -m scripts.evaluate_rag --mode retrieval
  ```

- The evaluation README describes a slower full-chat run. Start the API first
  and consider running only a small, representative set of IDs before the full
  46-question evaluation.

## Useful references

- Evaluation instructions and metric definitions: `backend/data/rag_eval/README.md`
- RAG ingestion and retrieval: `backend/app/services/rag_service.py`
- Embedding client: `backend/app/services/embedding_service.py`
- Runtime defaults: `backend/app/core/config.py`
- Document upload and storage validation: `backend/app/services/document_storage.py`
- Extraction and published-document retrieval tests:
  `backend/tests/test_rag_service.py` and `backend/tests/test_documents.py`
