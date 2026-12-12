"""Generate a sample subscriptions file.

Usage:
    python generate_data.py            # 200 clean rows -> data/subscriptions.csv
    python generate_data.py --seed 7   # a different random file

The same seed always gives the same rows.
Dates are counted back from today, so the subscriptions always look current.
"""

import argparse
import csv
import random
from datetime import date, timedelta
from pathlib import Path

from rules import COLUMNS, DATE_FORMAT, PLAN_PRICES

DATA_DIR = Path(__file__).resolve().parent / "data"
ROW_COUNT = 200

# How often each plan and status appears in the clean rows.
PLAN_WEIGHTS = {"basic": 50, "standard": 35, "premium": 15}
STATUS_WEIGHTS = {"active": 70, "cancelled": 15, "expired": 15}


def pick(weights):
    """Pick one key from a {value: weight} dict."""
    return random.choices(list(weights), weights=list(weights.values()))[0]


def make_clean_row(number, today):
    """Return one subscription row that follows every rule in the README."""
    plan = pick(PLAN_WEIGHTS)
    status = pick(STATUS_WEIGHTS)

    if status == "active":
        start = today - timedelta(days=random.randint(10, 1000))
        end = None  # active subscriptions have no end date yet
    elif status == "cancelled":
        start = today - timedelta(days=random.randint(60, 1000))
        end = start + timedelta(days=random.randint(30, 365))  # can be in the future
    else:
        # Started at least 400 days ago and lasted at most 365, so it ended 35+ days ago.
        start = today - timedelta(days=random.randint(400, 1000))
        end = start + timedelta(days=random.randint(30, 365))

    return {
        "customer_id": f"C{number:04d}",
        "plan": plan,
        "price": str(PLAN_PRICES[plan]),
        "start_date": start.strftime(DATE_FORMAT),
        "end_date": end.strftime(DATE_FORMAT) if end else "",
        "status": status,
    }


def generate_rows(seed):
    """Return the clean sample rows for this seed."""
    random.seed(seed)
    today = date.today()
    return [make_clean_row(number, today) for number in range(1, ROW_COUNT + 1)]


def write_csv(rows, path):
    path.parent.mkdir(exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as file:
        # "\n" gives the same file on every OS.
        writer = csv.DictWriter(file, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description="Generate a sample subscriptions file.")
    parser.add_argument(
        "--seed", type=int, default=42,
        help="use another number to get a different random file (default: 42)",
    )
    args = parser.parse_args()

    rows = generate_rows(args.seed)
    write_csv(rows, DATA_DIR / "subscriptions.csv")
    print(f"Wrote data/subscriptions.csv ({len(rows)} rows, seed {args.seed})")


if __name__ == "__main__":
    main()