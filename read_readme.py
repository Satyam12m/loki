import argparse
import os
import subprocess
from pathlib import Path

parser = argparse.ArgumentParser(description="Read a file and show numbered keyword matches.")
parser.add_argument("keyword", nargs="?", default="")
parser.add_argument("path", nargs="?", type=Path, default=Path(__file__).with_name("README.md"))
parser.add_argument("--rev", help="Read the file from this commit in the current repository.")
args = parser.parse_args()

source = str(args.path)
try:
    if args.rev is None:
        file_text = args.path.read_text(encoding="utf-8")
    else:
        root = Path(subprocess.check_output(["git", "rev-parse", "--show-toplevel"], text=True).rstrip("\n"))
        path = Path(os.path.abspath(args.path)).relative_to(root)
        revision = subprocess.check_output(
            ["git", "rev-parse", "--verify", "--end-of-options", f"{args.rev}^{{commit}}"], text=True
        ).strip()
        source = f"{revision}:{path}"
        file_text = subprocess.check_output(["git", "cat-file", "blob", source]).decode("utf-8")
except (OSError, ValueError, subprocess.CalledProcessError) as error:
    parser.exit(1, f"Cannot read {source}: {error}\n")

keyword = args.keyword.casefold()
for line_number, line in enumerate(file_text.splitlines(), start=1):
    if not keyword and args.rev is None:
        print(f"{line_number:6}\t{line}")
    elif keyword in line.casefold():
        print(f"{source}:{line_number}: {line}")
