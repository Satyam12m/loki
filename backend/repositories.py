"""Index the default branch of public GitHub repositories for the local preview."""
import os
import re
import sqlite3
import subprocess
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock

from fastapi import HTTPException

from loki_search import index_repository

SLUG = re.compile(r"[a-z0-9][a-z0-9-]{0,38}/[a-z0-9_.-]{1,100}", re.ASCII)
import_lock = Lock()


def repository_id(value):
    slug = value.strip().lower().removeprefix("https://github.com/").rstrip("/").removesuffix(".git")
    if not SLUG.fullmatch(slug) or slug.split("/")[1] in {".", ".."}:
        raise HTTPException(422, "Enter a public GitHub repository URL or owner/repository.")
    return slug


def index_path(root, slug):
    return root / (repository_id(slug).replace("/", "@") + ".sqlite")


def describe(path):
    with closing(sqlite3.connect(path)) as db:
        slug, sha = db.execute("SELECT slug, sha FROM repository").fetchone()
    return {"id": slug, "commit_sha": sha}


def add_repository(root, value):
    slug = repository_id(value)
    path = index_path(root, slug)
    with import_lock:
        if path.exists():
            return describe(path)
        root.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=root) as temp:
            clone = Path(temp) / "repo.git"
            env = {"PATH": os.environ["PATH"], "HOME": temp, "GIT_CONFIG_NOSYSTEM": "1",
                   "GIT_TERMINAL_PROMPT": "0", "GIT_ALLOW_PROTOCOL": "https"}
            try:
                subprocess.run(["git", "-c", "http.followRedirects=false", "clone", "--bare",
                                "--depth=1", "--single-branch", "--no-tags",
                                f"https://github.com/{slug}.git", str(clone)],
                               env=env, capture_output=True, check=True, timeout=90)
                sha = subprocess.check_output(["git", "-C", str(clone), "rev-parse", "--verify", "HEAD"],
                                              env=env, stderr=subprocess.DEVNULL, text=True).strip()
                pending = Path(temp) / "index.sqlite"
                with closing(sqlite3.connect(pending)) as db:
                    index_repository(db, clone, sha)
                    db.execute("CREATE TABLE repository (slug TEXT, sha TEXT)")
                    db.execute("INSERT INTO repository VALUES (?, ?)", (slug, sha))
                    db.commit()
                pending.replace(path)
            except subprocess.TimeoutExpired as exc:
                raise HTTPException(504, "GitHub download timed out. Try a smaller repository.") from exc
            except subprocess.CalledProcessError as exc:
                raise HTTPException(422, "Could not read the public repository. Check its name and that it has a commit.") from exc
    return {"id": slug, "commit_sha": sha}
