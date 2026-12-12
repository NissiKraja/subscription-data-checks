"""Generate a sample subscriptions file with known faults planted in it.

Usage:
    python generate_data.py            # sample file with faults -> data/subscriptions.csv
    python generate_data.py --clean    # same rows, no faults    -> data/subscriptions_clean.csv
    python generate_data.py --seed 7   # a different random file

The same seed always puts the same faults on the same lines. Every fault goes
into a different row, so each planted fault should make exactly one check fail.
The line numbers of the planted faults are saved to data/planted_faults.json.
Dates are counted back from today, so the subscriptions always look current.
"""

import argparse
import csv
import json
import random
from datetime import date, datetime, timedelta
from pathlib import Path

from rules import COLUMNS, DATE_FORMAT, PLAN_PRICES, REQUIRED_FIELDS

DATA_DIR = Path(__file__).resolve().parent / "data"
ROW_COUNT = 200

# How often each plan and status appears in the clean rows.
PLAN_WEIGHTS = {"basic": 50, "standard": 35, "premium": 15}
STATUS_WEIGHTS = {"active": 70, "cancelled": 15, "expired": 15}

# How many rows get each fault, keyed by the check that should catch it.
FAULT_COUNTS = {
    "end_after_start": 4,  # first, because it can only use rows that have an end date
    "required_fields_filled": 4,
    "price_is_positive": 3,
    "price_matches_plan": 4,
    "dates_are_valid": 3,
    "status_is_known": 3,
    "no_duplicate_customers": 3,  # last, because it adds rows and moves the others down
}

# Realistic typos for each status, used for the status_is_known fault.
STATUS_TYPOS = {
    "active": ["actve", "ACTIVE ", "Active"],
    "cancelled": ["canceled", "Cancelled"],
    "expired": ["expird", "EXPIRED"],
}


def parse_date(text):
    return datetime.strptime(text, DATE_FORMAT).date()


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


# One function per kind of fault. Each one changes a single row in place.
# k counts the faulty rows of that kind (0, 1, 2, ...) so each row can get a different variant.

def remove_required_value(row, k):
    """Empty one required field, a different one in each faulty row."""
    row[REQUIRED_FIELDS[k % len(REQUIRED_FIELDS)]] = ""


def break_price(row, k):
    """Make the price zero, negative or not a number."""
    price = row["price"]
    bad_prices = ["0.00", "-" + price, price.replace(".", ",")]
    row["price"] = bad_prices[k % len(bad_prices)]


def use_other_plan_price(row, k):
    """Give the row the price of a different plan."""
    other_prices = [price for plan, price in PLAN_PRICES.items() if plan != row["plan"]]
    row["price"] = str(random.choice(other_prices))


def break_start_date(row, k):
    """Write the start date in the wrong format, or as a date that doesn't exist."""
    start = parse_date(row["start_date"])
    bad_dates = [
        start.strftime("%d/%m/%Y"),  # wrong format
        f"{start.year}-02-30",  # day that doesn't exist
        f"{start.year}-13-{start.day:02d}",  # month that doesn't exist
    ]
    row["start_date"] = bad_dates[k % len(bad_dates)]


def end_before_start(row, k):
    """Move the end date to a few days or weeks before the start date."""
    start = parse_date(row["start_date"])
    row["end_date"] = (start - timedelta(days=random.randint(1, 60))).strftime(DATE_FORMAT)


def misspell_status(row, k):
    """Replace the status with a realistic typo."""
    row["status"] = random.choice(STATUS_TYPOS[row["status"]])


PLANTERS = {
    "end_after_start": end_before_start,
    "required_fields_filled": remove_required_value,
    "price_is_positive": break_price,
    "price_matches_plan": use_other_plan_price,
    "dates_are_valid": break_start_date,
    "status_is_known": misspell_status,
}


def add_duplicate(rows, source):
    """Insert an exact copy of the source row somewhere after it in the file."""
    position = next(i for i, row in enumerate(rows) if row is source)
    duplicate = dict(source)
    duplicate["_fault"] = "no_duplicate_customers"
    rows.insert(random.randint(position + 1, len(rows)), duplicate)


def plant_faults(rows):
    """Plant the faults from FAULT_COUNTS, each one in a different row.

    Every faulty row gets a "_fault" key with the name of the check that should
    catch it. The key is only used for planted_faults.json, not written to the CSV.
    """
    free = list(range(len(rows)))  # rows that don't have a fault yet

    for check, count in FAULT_COUNTS.items():
        if check == "end_after_start":
            # Only rows that already have an end date, so the status still fits the dates.
            candidates = [i for i in free if rows[i]["end_date"]]
        else:
            candidates = free
        chosen = random.sample(candidates, count)
        for i in chosen:
            free.remove(i)

        if check == "no_duplicate_customers":
            for source in [rows[i] for i in chosen]:
                add_duplicate(rows, source)
        else:
            for k, i in enumerate(chosen):
                PLANTERS[check](rows[i], k)
                rows[i]["_fault"] = check


def generate_rows(seed, with_faults=True):
    """Return the sample rows for this seed, with or without the planted faults."""
    random.seed(seed)
    today = date.today()
    rows = [make_clean_row(number, today) for number in range(1, ROW_COUNT + 1)]
    if with_faults:
        plant_faults(rows)
    return rows


def planted_lines(rows):
    """Return {check name: [line numbers]} for the planted faults. The header is line 1."""
    lines = {check: [] for check in FAULT_COUNTS}
    for line, row in enumerate(rows, start=2):
        if "_fault" in row:
            lines[row["_fault"]].append(line)
    return lines


def write_csv(rows, path):
    path.parent.mkdir(exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as file:
        # extrasaction="ignore" leaves out the "_fault" key. "\n" gives the same file on every OS.
        writer = csv.DictWriter(
            file, fieldnames=COLUMNS, extrasaction="ignore", lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(
        description="Generate a sample subscriptions file with planted faults."
    )
    parser.add_argument(
        "--seed", type=int, default=42,
        help="use another number to get a different random file (default: 42)",
    )
    parser.add_argument(
        "--clean", action="store_true",
        help="write the rows without any faults to data/subscriptions_clean.csv",
    )
    args = parser.parse_args()

    if args.clean:
        rows = generate_rows(args.seed, with_faults=False)
        write_csv(rows, DATA_DIR / "subscriptions_clean.csv")
        print(f"Wrote data/subscriptions_clean.csv ({len(rows)} rows, seed {args.seed}, no faults)")
        return

    rows = generate_rows(args.seed)
    write_csv(rows, DATA_DIR / "subscriptions.csv")
    lines = planted_lines(rows)

    manifest = {
        "file": "data/subscriptions.csv",
        "seed": args.seed,
        "rows": len(rows),
        "planted": lines,
    }
    manifest_path = DATA_DIR / "planted_faults.json"
    manifest_text = json.dumps(manifest, indent=2) + "\n"
    manifest_path.write_text(manifest_text, encoding="utf-8", newline="\n")

    print(f"Wrote data/subscriptions.csv ({len(rows)} rows, seed {args.seed})")
    print()
    print("Planted faults (line numbers, the header is line 1):")
    for check, found in lines.items():
        print(f"  {check:<24} {len(found)} rows: {', '.join(str(line) for line in found)}")
    print()
    print("Saved the same list to data/planted_faults.json")


if __name__ == "__main__":
    main()
