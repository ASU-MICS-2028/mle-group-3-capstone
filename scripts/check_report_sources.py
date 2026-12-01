"""List report lines that state a number without a `% src:` comment (E7, #22).

Usage:  python scripts/check_report_sources.py [report_dir]
Exit code 1 if any line needs a source, so it can run before submission.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import ROOT  # noqa: E402
from src.report_check import check_report  # noqa: E402


def main() -> int:
    report_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "reports" / "report"
    results = check_report(report_dir)
    for path, hits in results.items():
        for line_no, line in hits:
            print(f"{path.relative_to(ROOT) if path.is_relative_to(ROOT) else path}:{line_no}: {line.strip()}")
    total = sum(len(h) for h in results.values())
    print(f"{total} line(s) state a number with no '% src:' comment.")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
