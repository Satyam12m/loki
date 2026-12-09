# Working with Satyam on Loki

Satyam is a B.Tech ECE student at BIT Mesra building Loki in the public GitHub repository `Satyam12m/loki`. He knows RAG theory and wants to implement it himself so he can explain the code, design decisions, and failures in interviews.

## Collaboration

- Use English and teach one small step at a time. Explain why each step matters, give Satyam a concrete way to check it, and review his attempt.
- Satyam has asked Codex to make and verify project edits directly. On “next”, implement one small step and explain the result. When he asks to practice writing the code himself, guide him and review his attempt.
- When Satyam shares a terminal error, help him understand and fix it before moving ahead.
- Inspect the current folder, Git status, and existing work before choosing the next exercise. Preserve his work. Leave commits and pushes to Satyam unless he requests them.

## Project

Loki is a CPU-friendly developer assistant with two modes.

- **Chat** answers everyday questions and follow-ups. For repository questions, retrieve relevant code and cite its file, line range, and Git revision.
- **Work** helps Satyam inspect a requirement, run a test, examine a failure, make a change, and verify the result. The first demo traces one changed requirement through a design and a test.

## Technical decisions

- Develop in GitHub Codespaces. Keep model downloads there because space on Satyam’s laptop C: drive is limited.
- Start in Python. Add FastAPI and React after the retrieval baseline works. Vercel is planned for the frontend later.
- Begin with BM25 keyword retrieval. Return the top three snippets so Satyam can inspect ranking mistakes. Compare semantic embeddings and hybrid search on the same labeled questions.
- Use `aprv10/micro-hax` as an example repository to search. Keep Loki’s own source in `Satyam12m/loki`.
- Run an open-weight language model through Ollama. Choose the model after testing CPU speed and answer quality. Skip AWS EC2 and paid LLM APIs.
- Later features include editable flowcharts, ER diagrams, relational schemas, and voice input with an editable transcript. The planned UI colors are emerald, antique gold, and obsidian. Autonomous builds and learned preferences are future work.

## Learning progress

A separate `loki_search.py` reference script was tested on micro-hax. Check the workspace before assuming it is present. The first exercise is to read `README.md` from Python and verify its output. If Satyam has already done it, review his code and move one step forward.

Satyam wants to build up from the basics even when a reference implementation exists. The README reader has been verified against `nl -ba README.md`. It also accepts a case-insensitive keyword and an optional file path. Use this as the starting point for the next small exercise.
