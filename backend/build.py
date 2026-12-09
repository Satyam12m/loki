import subprocess
from pathlib import Path
from shutil import make_archive, rmtree
from tempfile import mkdtemp

from fastapi import HTTPException
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

ROOT = Path(__file__).resolve().parents[1]


def build_loki():
    directory = Path(mkdtemp(prefix="loki-build-"))
    try:
        output = directory / "dist"
        result = subprocess.run(
            ["npm", "run", "build", "--", "--outDir", str(output)],
            cwd=ROOT / "frontend", capture_output=True, text=True, timeout=120,
        )
        if result.returncode or not (output / "index.html").is_file():
            raise HTTPException(422, (result.stderr or result.stdout)[-2500:] or "Build produced no index.html.")
        archive = make_archive(str(directory / "loki-frontend"), "zip", output)
        return FileResponse(archive, filename="loki-frontend.zip",
                            background=BackgroundTask(rmtree, directory))
    except BaseException as error:
        rmtree(directory, ignore_errors=True)
        if isinstance(error, subprocess.TimeoutExpired):
            raise HTTPException(504, "The frontend build exceeded two minutes.") from error
        if isinstance(error, FileNotFoundError):
            raise HTTPException(503, "Install npm and the frontend dependencies in the Codespace.") from error
        raise
