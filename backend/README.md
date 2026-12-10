# Run Loki Chat in Codespaces

From the Loki repository root, create a virtual environment and install the backend.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt pytest
```

Start your Ollama server and pull the base model with `ollama pull qwen2.5-coder:1.5b`. Create Loki's pilot persona with `ollama create loki-pilot -f training/Modelfile.loki-pilot`. The default Loki Ollama model is `loki-pilot:latest`; set `OLLAMA_MODEL=qwen2.5-coder:1.5b` to use the base model. The default repository is your local `Satyam12m/loki` checkout. Retrieval indexes its committed HEAD. Work builds the frontend from the current working tree, including local edits.

```bash
export LOKI_REPO=.
export OLLAMA_BASE_URL=http://127.0.0.1:11434
export OLLAMA_MODEL=qwen2.5-coder:1.5b
python -m uvicorn backend.app:app --port 8000
```

In a second terminal run `npm ci --prefix frontend` and `npm --prefix frontend run dev`. Open port 5173 from the Codespaces Ports panel. Keep the forwarded port private for this local demo. The frontend proxies API requests to port 8000. Conversation history is saved in this browser and restored when Loki is reopened. It is scoped to the current provider and repository in the interface. This is local demonstration storage, not durable private account data.

Work saves shared-availability requirement versions in the browser's local storage. Its acceptance check posts to `/api/work/schema-test`, which creates a fresh in-memory SQLite database, applies the selected minimum, and compares SQL results with the frontend rule. This is a local demonstration, not durable server-side project storage.

For the matching demo, select **Repository**, add `aprv10/micro-hax`, and ask **How are team-matching skills scored?** Expand **Retrieved Passages & Verification** to inspect the evidence. A citation opens the exact passage in that turn. Its identity is checked against that turn's retrieved passages. Review the claim against the code to check its meaning. The Context selector overrides automatic routing for ambiguous questions.

`GET /api/health` reports model availability and the indexed Git SHA. `POST /api/chat` accepts a question, optional history with user/assistant roles, and a mode of auto, general or repository. It returns the answer, citations, original passages, gaps and timings. The Ollama latency measures wall time around the provider call, including a capability lookup on the first generation. The backend uses M1's top-three BM25 search. Skill-scoring queries include “points” and “proficiency” in the search terms, which the API returns for inspection.

Run `python -m pytest -q tests` for the mocked endpoint and verification tests and `npm --prefix frontend run build` to check the production bundle.

## Live scoring check

With the backend running, send the demo question through the same endpoint the UI uses.

```bash
curl -fsS http://127.0.0.1:8000/api/chat -H 'Content-Type: application/json' \
  -d '{"repository":"aprv10/micro-hax","question":"How are team-matching skills scored?"}' | python3 -m json.tool
```

On micro-hax revision `365d6c23`, compare the answer with line 53 of `backend/app/matching/optimizer.py`. Each required skill contributes three times its proficiency. Each qualifying preferred skill adds eight points, and a shared interest adds seven.

In two cold CPU runs of this question with `qwen2.5-coder:1.5b`, BM25 ranked lines 31–60 first in 0.77 ms each time. The original prompt used 1,263 input tokens. Ollama took 55.7 seconds and reported that the criteria were missing. The shorter prompt sent each passage's ID, path and code, and asked the model to explain each coefficient. It used 937 input tokens and took 48.2 seconds. The answer reproduced the formula and cited all three terms, though it left the explanation in Python syntax. These are single observations for this question.

## Gemini in Codespaces

With the Codespaces secret `GEMINI_API_KEY` available, start the backend with
`LOKI_PROVIDER=gemini LOKI_REPO=. .venv/bin/python -m uvicorn backend.app:app --port 8000`.
This sends questions, recent chat history, and retrieved passages for repository questions to Google.
The default Gemini model is `gemini-3.5-flash-lite`. Set `GEMINI_MODEL` to select another model.
