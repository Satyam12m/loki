# Loki

Loki is Satyam’s personal AI assistant for everyday chat and project work. Chat answers follow-ups and grounds repository answers in retrieved evidence. The Work prototype saves versioned shared-availability requirements in the browser, lets the user edit an algorithm and Mermaid diagram, exports the diagram, and compares the JavaScript rule with an in-memory SQLite test. The first demonstration uses a shared-availability requirement to show which candidates remain eligible.

The React Chat demo calls a FastAPI backend and local Ollama server. Repository answers expose the three BM25 passages and resolve citation IDs against the indexed Git revision. Follow the [Chat setup instructions](backend/README.md) to run it in Codespaces. The [project proposal](Loki_Project_Proposal.pdf) describes the planned Work interface and release milestones.

## Retrieval baseline

The Python reference script `loki_search.py` uses SQLite FTS5 and BM25 to rank 30-line chunks from a repository’s current commit. The example repository is `aprv10/micro-hax`. Inspecting the first three results for each question will help identify where keyword search misses relevant code.

To measure the baseline, clone the example alongside Loki and run the 16 labeled questions from the Loki root.

```bash
git clone https://github.com/aprv10/micro-hax.git ../micro-hax
python3 evaluate_search.py ../micro-hax
```

The evaluator reads commit `365d6c23` directly from Git. A question counts as a hit when one of its first three snippets contains the labeled file and line. The current weighted BM25 baseline retrieved the labeled passage for 10 of 16 questions. It found the skill-scoring formula but missed the solver constraint enforcing minimum shared availability. The evaluator also prints median per-question retrieval time on an already-built index.

Four questions were used during early ranking experiments. The other twelve were labeled from the matching implementation before running the expanded benchmark.

The optional CPU embedding search uses Model2Vec with normalized vectors and exact cosine ranking. On the same chunks, questions and Git revision, potion-base-8M found 9/16 labels. It found the minimum shared-slot constraint at rank two. BM25 found 10/16 overall and retrieved the pending-invitations evidence that embeddings missed. Median query times in one Codespace run were 0.37 ms for embeddings and 0.64 ms for BM25, excluding model loading and indexing.

To reproduce this comparison in a Codespace Python environment:

```bash
python3 -m pip install model2vec==0.6.0
hf download minishlab/potion-base-8M --revision bf8b056651a2c21b8d2565580b8569da283cab23 --include config.json tokenizer.json model.safetensors --local-dir /tmp/loki-potion-8M
OPENBLAS_NUM_THREADS=1 python3 evaluate_search.py ../micro-hax --embedding-model /tmp/loki-potion-8M
```

Use the same `--embedding-model` option with `loki_search.py` to view passages and citations for a question. BM25 is the default and runs with Python's standard library.

Both commands accept `--hybrid /tmp/loki-potion-8M --candidate-k 10 --top-k 3` for reciprocal rank fusion. Each retriever supplies ten candidates. A chunk earns `1 / (60 + rank)` from each list where it appears, and the three highest totals are returned. On the pinned 16-question set this configuration found 8 labels, compared with 10 for BM25 and 9 for embeddings.

## First exercise

From the Loki repository root, run `python3 read_readme.py` to print this file with line numbers. Counting blank lines keeps each number aligned with the line you would cite in an editor. Check the output in Bash with this command.

```bash
python3 read_readme.py | diff - <(nl -ba README.md)
```

A successful comparison prints nothing.

## Current modes

- **Chat** answers everyday questions and uses cited code snippets for repository questions.
- **Work** currently demonstrates one versioned requirement through editable algorithm and diagram artifacts, schema validation, and an acceptance check. Requirement versions are stored only in the current browser; the workflow does not yet edit a repository or run its test suite.

## Next development phase: secure deployment

The current app is a private Codespaces demo, not a production deployment. Work through these steps before exposing private data or opening Loki to public users:

1. **Owner authentication:** add GitHub sign-in and protect backend endpoints so only the owner can access conversations, repositories, and Work actions.
2. **Server-side persistence:** replace browser-only conversation and project storage with per-owner durable storage. Keep repository and conversation data isolated, and provide a way to delete it.
3. **Production configuration:** separate frontend and backend deployment settings, configure the production API origin and CORS, and store provider credentials only as server-side secrets.
4. **Provider readiness:** make the hosted provider explicit. Gemini requires a protected API key; Ollama requires an independently hosted, reachable Ollama service with Loki's model installed. The current `loki-pilot` model applies a system prompt; it is not a fine-tuned LoRA.
5. **Deployment verification:** test authenticated and unauthenticated access, persistence across sessions, provider errors, health checks, and the production build before enabling public access.

**First implementation step:** choose the GitHub OAuth callback/hosting origin and persistence backend, then implement and test the owner-authenticated session flow before moving conversation data off the browser. Do not store private conversations or repository data on a public deployment until authentication and access checks are verified.

## Keyword search

Run `python3 read_readme.py 'from pathlib import Path' read_readme.py` to search a file. Each case-insensitive match includes its path, original line number and text. Omit the path to search this README.

From the Loki root, run `python3 read_readme.py --rev HEAD loki README.md` to search the committed README. Each match includes the resolved commit hash, repository-relative path and line number. Local edits remain searchable when you omit `--rev`.

Run the exercise check from the repository root. It uses a temporary five-line README so you can edit this document without changing the expected results.

```bash
bash checks/read_readme.sh
```
