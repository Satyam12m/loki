"""Search committed source code with SQLite FTS5 BM25. Requires Python 3 and Git."""
import argparse
import posixpath
import re
import sqlite3
import subprocess
from pathlib import Path

SOURCE_TYPES = {".py", ".js", ".jsx", ".ts", ".tsx", ".sql"}
SKIP_DIRS = {"node_modules", "dist", "build", "vendor", ".next"}
STOP_WORDS = set("a an the is are how where does do in on at to of for and my this".split())
DECLARATION = re.compile(
    r"^[ \t]*(?:export\s+)?(?:default\s+)?(?:async\s+)?"
    r"(?:def|function|class)\s+([A-Za-z_][A-Za-z0-9_]*)", re.MULTILINE
)

NAMED_IMPORT = re.compile(
    r"""^[ \t]*import\s*\{([^}]+)\}\s*from\s*['"](\.{1,2}/[^'"]+)['"]""", re.MULTILINE
)
JS_EXTENSIONS = (".ts", ".tsx", ".js", ".jsx")


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def tokens(text):
    # Make camelCase and snake_case identifiers searchable as ordinary words.
    expanded = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    return re.findall(r"[a-z0-9]+", expanded.lower())


def index_repository(db, repo, revision):
    db.execute("CREATE VIRTUAL TABLE chunks USING fts5(words, declarations, path UNINDEXED, start UNINDEXED, snippet UNINDEXED)")
    for entry in git(repo, "ls-tree", "-rz", revision).split(b"\0"):
        if not entry:
            continue
        metadata, filename = entry.split(b"\t", 1)
        mode, _, oid = metadata.split()
        path = Path(filename.decode("utf-8", errors="replace"))
        if mode not in (b"100644", b"100755") or path.suffix not in SOURCE_TYPES:
            continue
        if SKIP_DIRS.intersection(path.parts) or path.name.endswith((".min.js", ".d.ts")):
            continue
        lines = git(repo, "cat-file", "blob", oid.decode()).decode("utf-8", errors="replace").splitlines()
        for start in range(0, len(lines), 30):
            snippet = "\n".join(lines[start:start + 30])
            words = " ".join(tokens(path.stem + " " + snippet))
            declarations = " ".join(tokens(" ".join(DECLARATION.findall(snippet))))
            db.execute("INSERT INTO chunks VALUES (?, ?, ?, ?, ?)", (words, declarations, str(path), start + 1, snippet))


def imported_definition(db, path, snippet):
    """Find a directly imported declaration visible in the leading JS/TS hit."""
    if Path(path).suffix not in JS_EXTENSIONS:
        return None
    for bindings, relative_path in NAMED_IMPORT.findall(snippet):
        module = posixpath.normpath(posixpath.join(posixpath.dirname(path), relative_path))
        candidates = [module] if Path(module).suffix else [
            base + ext for base in (module, module + "/index") for ext in JS_EXTENSIONS
        ]
        names = [binding.strip().split(" as ")[0] for binding in bindings.split(",")]
        names = [re.escape(name) for name in names if name.isidentifier()]
        if not names:
            continue
        declaration = re.compile(r"^\s*export\s+(?:async\s+)?(?:const|let|function|class)\s+(?:"
                                 + "|".join(names) + r")\b", re.MULTILINE)
        for target in candidates:
            for start, code in db.execute("SELECT start, snippet FROM chunks WHERE path = ? ORDER BY start", (target,)):
                if declaration.search(code):
                    return target, start, code, None
    return None


def search_chunks(db, terms, follow_imports=False, top_k=3):
    if not terms:
        return []
    query = " OR ".join(f'"{word}"' for word in terms)
    results = db.execute(
        "SELECT path, start, snippet, bm25(chunks, 1.0, 5.0) AS score FROM chunks WHERE chunks MATCH ? "
        "ORDER BY score, path, start LIMIT ?", (query, top_k)
    ).fetchall()
    if follow_imports and results and top_k > 1:
        path, _, snippet, _ = results[0]
        related = imported_definition(db, path, snippet)
        if related and all(hit[:2] != related[:2] for hit in results):
            results = results[:top_k - 1] + [related]
    return results


def parse_search_args(parser):
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--embedding-model", type=Path, metavar="DIR", help="Use a local Model2Vec model for cosine search.")
    modes.add_argument("--follow-imports", action="store_true", help="Reserve one result for a directly imported JS/TS declaration when available.")
    modes.add_argument("--hybrid", type=Path, metavar="DIR", help="Fuse BM25 and Model2Vec ranks.")
    parser.add_argument("--top-k", type=int, default=3, help="Maximum snippets to return.")
    parser.add_argument("--candidate-k", type=int, help="Candidates per hybrid retriever (default: at least 10).")
    args = parser.parse_args()
    if args.top_k < 1:
        parser.error("--top-k must be positive")
    if args.candidate_k is not None and (not args.hybrid or args.candidate_k < args.top_k):
        parser.error("--candidate-k requires --hybrid and must be at least --top-k")
    return args


def retrieve(db, question, args, semantic):
    if args.embedding_model:
        return semantic.search(question, args.top_k)
    terms = sorted(set(tokens(question)) - STOP_WORDS)
    if not args.hybrid:
        return search_chunks(db, terms, args.follow_imports, args.top_k)

    depth = args.candidate_k or max(10, args.top_k)
    rankings = (search_chunks(db, terms, top_k=depth), semantic.search(question, depth))
    scores = {}
    for ranking in rankings:
        for rank, (path, start, snippet, _) in enumerate(ranking, 1):
            chunk = (path, start, snippet)
            scores[chunk] = scores.get(chunk, 0.0) + 1 / (60 + rank)
    ordered = sorted(scores, key=lambda chunk: (-scores[chunk], chunk[0], chunk[1]))
    return [(*chunk, scores[chunk]) for chunk in ordered[:args.top_k]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("question")
    args = parse_search_args(parser)
    terms = sorted(set(tokens(args.question)) - STOP_WORDS)
    if not terms and not (args.embedding_model or args.hybrid):
        parser.error("Include a keyword or identifier in the question.")
    revision = git(args.repo, "rev-parse", "--verify", "HEAD").decode().strip()
    db = sqlite3.connect(":memory:")
    index_repository(db, args.repo, revision)
    semantic = None
    if args.embedding_model or args.hybrid:
        from semantic_search import SemanticIndex
        semantic = SemanticIndex(db, args.embedding_model or args.hybrid)
    results = retrieve(db, args.question, args, semantic)
    print(f"Indexed commit {revision}")
    if not results:
        print("No matching chunks.")
    for path, start, snippet, score in results:
        end = start + len(snippet.split("\n")) - 1
        reason = "Imported by the first result" if score is None else f"BM25 relevance: {-score:.4f}"
        if args.hybrid:
            reason = f"RRF score: {score:.4f}"
        elif semantic:
            reason = f"Cosine similarity: {score:.4f}"
        print(f"\n{path}:{start}-{end}  {reason}\n{snippet}")
    db.close()


if __name__ == "__main__":
    main()
