"""Move root-level solution files into the corresponding judge or BOJ number directory."""

import re
import sys
from pathlib import Path
from shutil import move


JUDGES_BY_PREFIX = {"D": "doj", "J": "jungol"}
SOLUTION_STEM = re.compile(r"([DJ]?)([0-9]+)", re.IGNORECASE)


def parse_solution_stem(stem):
    match = SOLUTION_STEM.fullmatch(stem)
    if match is None:
        return None
    prefix, number = match.groups()
    return JUDGES_BY_PREFIX.get(prefix.upper()), int(number)


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    exit_code = 0

    for source in sorted(root.iterdir()):
        problem = parse_solution_stem(source.stem)
        if problem is None:
            continue
        if source.is_symlink() or not source.is_file():
            continue

        judge_id, number = problem
        directory = judge_id or f"{number // 1000:02d}xxx"
        destination = root / "problems" / directory / source.name
        relative_destination = destination.relative_to(root)

        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            if destination.exists() or destination.is_symlink():
                raise FileExistsError(f"Destination already exists: {relative_destination}")
            move(str(source), str(destination))
        except OSError as error:
            print(f"{source.name}: {error}", file=sys.stderr)
            exit_code = 1
        else:
            print(f"{source.name} -> {relative_destination}")

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
