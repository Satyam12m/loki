"""Measure BM25 hits in the top three snippets on a pinned micro-hax snapshot."""
import argparse
import sqlite3
from contextlib import closing
from pathlib import Path
from statistics import median
from time import perf_counter

from loki_search import index_repository, parse_search_args, retrieve

REVISION = "365d6c23ed1f4a105932055e5e1c1101b4f7f22f"
OPTIMIZER = "backend/app/matching/optimizer.py"
TEAM_MATCHING = "backend/app/services/team_matching.py"

# Each label identifies one source line that directly answers the question.
CASES = [
    ("Where is slotLabel formatted?", "apps/client/src/lib/weeklySlots.ts", 17),
    ("Which skill level is labeled Expert?", "apps/client/src/lib/skillLevels.ts", 6),
    ("How is a native join link built?", "apps/client/src/lib/joinCodes.ts", 23),
    ("How long is each availability window?", "apps/client/src/lib/weeklySlots.ts", 11),
    ("How are required skills, preferred skills and shared interests weighted?", OPTIMIZER, 53),
    ("Where does the matcher intersect the schedules of everyone on a team?", OPTIMIZER, 38),
    ("What skill level does a candidate need to qualify for a role?", OPTIMIZER, 44),
    ("What happens if existing members cannot share the required time?", OPTIMIZER, 99),
    ("How does the solver enforce the minimum number of shared slots?", OPTIMIZER, 117),
    ("Why does filling a seat take priority over preference points?", OPTIMIZER, 118),
    ("How does the solver avoid suggesting the same assignment twice?", OPTIMIZER, 140),
    ("What happens when the search exhausts its time budget?", OPTIMIZER, 126),
    ("Do pending invitations count as fixed team members?", TEAM_MATCHING, 33),
    ("Can a request increase the project's minimum shared availability?", TEAM_MATCHING, 37),
    ("How many more people can join a team with existing members?", TEAM_MATCHING, 51),
    ("Where are candidates from different role shortlists interleaved?", TEAM_MATCHING, 43),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    args = parse_search_args(parser)
    with closing(sqlite3.connect(":memory:")) as db:
        index_repository(db, args.repo, REVISION)
        semantic = None
        if args.embedding_model or args.hybrid:
            from semantic_search import SemanticIndex
            semantic = SemanticIndex(db, args.embedding_model or args.hybrid)
        print(f"Indexed micro-hax {REVISION}")
        hits = 0
        query_times = []
        for question, expected_path, expected_line in CASES:
            started = perf_counter()
            results = retrieve(db, question, args, semantic)
            query_times.append((perf_counter() - started) * 1000)
            print(f"\n{question}\n  Expected {expected_path}:{expected_line}")
            found = False
            for rank, (path, start, snippet, _) in enumerate(results, 1):
                end = start + snippet.count("\n")
                match = path == expected_path and start <= expected_line <= end
                found |= match
                marker = " [hit]" if match else ""
                print(f"  {rank}. {path}:{start}-{end}{marker}")
            hits += found
        print(f"\nTop-{args.top_k} hits: {hits}/{len(CASES)}")
        print(f"Median retrieval latency (index already built): {median(query_times):.2f} ms")


if __name__ == "__main__":
    main()
