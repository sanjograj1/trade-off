"""Turns the City of Toronto's 10-year capital plan into the small CSV the app uses.

Download "2026-2035-capital-budget-and-plan-details.xlsx" from
https://open.toronto.ca/dataset/budget-capital-budget-plan-by-ward-10-yr-approved/ and run:

    uv run --with openpyxl python scripts/prepare_data.py <file.xlsx>
"""

from __future__ import annotations

import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

import openpyxl

OUT = Path(__file__).resolve().parents[1] / "src/trade_off/data/toronto_2026_2035.csv"
# These are paid for by their own fees, so cutting them would not free money for anything else.
OWN_FEES = {"Water Program", "Wastewater Program", "Solid Waste Management Services", "Toronto Parking Authority"}


def main() -> None:
    sheet = openpyxl.load_workbook(sys.argv[1], read_only=True, data_only=True).active
    rows = sheet.iter_rows(values_only=True)
    header = next(rows)
    years = [str(y) for y in header[3:13]]
    totals: dict[tuple, list[int]] = defaultdict(lambda: [0] * 10)
    categories: dict[tuple, Counter] = defaultdict(Counter)
    wards: dict[str, str] = {}
    for row in rows:
        program, project, ward = (" ".join(str(row[i]).split()) for i in (0, 1, 14))
        if program in OWN_FEES:
            continue
        key = (program, project, ward)
        wards[ward] = str(row[15]).strip()
        totals[key] = [a + int(b or 0) for a, b in zip(totals[key], row[3:13], strict=True)]
        categories[key][str(row[16]).rsplit(" ", 1)[0]] += abs(int(row[13] or 0))
    with OUT.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "program", "project", "ward", "ward_name", "category", *years])
        kept = sorted(k for k, v in totals.items() if any(v))
        for i, key in enumerate(kept, start=1):
            w.writerow([i, *key, wards[key[2]], categories[key].most_common(1)[0][0], *totals[key]])
    print(f"{len(kept)} projects written to {OUT}")


if __name__ == "__main__":
    main()
