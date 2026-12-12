"""The checks that decide whether a subscriptions file is safe to load.

Every check is a small function. It gets the column names and the rows of the
file, and returns the line numbers of the rows that break its rule (the header
is line 1). An empty list means the check passed. Checks about the file as a
whole return [1], the header line.

CHECKS at the bottom gives each check a name and a one-line explanation, so
adding a check means writing one function and adding it to CHECKS.

One problem, one failing check: when a value is missing or can't be read, only
the check responsible for that problem reports it. The other checks skip the row.
"""

import csv
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

import rules


def read_file(path):
    """Read the CSV file and return its column names and its rows.

    Each row is a dict of column -> text, plus "line": its line number in the file,
    so the report can point at the exact line.
    """
    # utf-8-sig also reads files saved by Excel, which start with an invisible BOM character.
    # restval="" fills in missing values at the end of a short row, so they count as empty.
    with open(path, newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file, restval="")
        columns = reader.fieldnames or []
        rows = []
        for row in reader:
            row["line"] = reader.line_num
            rows.append(row)
    return columns, rows


def is_blank(text):
    return text.strip() == ""



def parse_price(text):
    """Return the price as a Decimal, or None if it isn't a number."""
    try:
        price = Decimal(text)
    except InvalidOperation:
        return None
    if not price.is_finite():  # Decimal also accepts "NaN" and "Infinity"
        return None
    return price



def parse_date(text):
    """Return the date, or None if it isn't a real date written as YYYY-MM-DD."""
    # strptime alone would also accept "2026-3-5", so the format is checked first.
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
        return None
    try:
        return datetime.strptime(text, rules.DATE_FORMAT).date()
    except ValueError:  # a date that doesn't exist, like 2026-02-30
        return None


# Checks on the whole file

def columns_match(columns, rows):
    # The other checks read these columns, so they only run when this check passes.
    if columns != rules.COLUMNS:
        return [1]
    return []


def row_count_in_range(columns, rows):
    if not rules.MIN_ROWS <= len(rows) <= rules.MAX_ROWS:
        return [1]
    return []


def no_duplicate_customers(columns, rows):
    # Reports the second and later rows of a customer, not the first one.
    seen = set()
    bad = []
    for row in rows:
        customer = row["customer_id"]
        if is_blank(customer):
            continue  # left to required_fields_filled
        if customer in seen:
            bad.append(row["line"])
        seen.add(customer)
    return bad

# Missing and unknown values

def required_fields_filled(columns, rows):
    bad = []
    for row in rows:
        if any(is_blank(row[field]) for field in rules.REQUIRED_FIELDS):
            bad.append(row["line"])
    return bad


def plan_is_known(columns, rows):
    bad = []
    for row in rows:
        plan = row["plan"]
        if not is_blank(plan) and plan not in rules.PLAN_PRICES:
            bad.append(row["line"])
    return bad


def status_is_known(columns, rows):
    # Exact match only: "Active" or "active " would be missed by a filter on "active".
    bad = []
    for row in rows:
        status = row["status"]
        if not is_blank(status) and status not in rules.STATUSES:
            bad.append(row["line"])
    return bad

# Prices

def price_is_positive(columns, rows):
    bad = []
    for row in rows:
        if is_blank(row["price"]):
            continue  # left to required_fields_filled
        price = parse_price(row["price"])
        if price is None or price <= 0:
            bad.append(row["line"])
    return bad


def price_matches_plan(columns, rows):
    bad = []
    for row in rows:
        plan = row["plan"]
        price = parse_price(row["price"])
        if plan not in rules.PLAN_PRICES or price is None or price <= 0:
            continue  # unknown plans and bad prices have their own checks
        if price != rules.PLAN_PRICES[plan]:
            bad.append(row["line"])
    return bad

# Dates

def dates_are_valid(columns, rows):
    bad = []
    for row in rows:
        # A missing start date is left to required_fields_filled, and end_date may be empty.
        dates = [row["start_date"], row["end_date"]]
        if any(not is_blank(text) and parse_date(text) is None for text in dates):
            bad.append(row["line"])
    return bad


def end_after_start(columns, rows):
    bad = []
    for row in rows:
        start = parse_date(row["start_date"])
        end = parse_date(row["end_date"])
        if start and end and end < start:  # missing or broken dates have their own checks
            bad.append(row["line"])
    return bad


def status_matches_dates(columns, rows):
    today = date.today()
    bad = []
    for row in rows:
        status = row["status"]
        end = parse_date(row["end_date"])
        if status not in rules.STATUSES:
            continue  # left to status_is_known
        if not is_blank(row["end_date"]) and end is None:
            continue  # left to dates_are_valid

        if status == "active":
            wrong = end is not None and end < today  # it has already ended
        elif status == "cancelled":
            wrong = end is None  # a cancelled subscription needs an end date
        else:
            wrong = end is None or end >= today  # an expired one must have ended already
        if wrong:
            bad.append(row["line"])
    return bad

CHECKS = [
    ("columns_match",
     "A renamed, missing or extra column, which would show up as empty values in the report.",
     columns_match),
    ("row_count_in_range",
     "An empty or cut-off file being loaded as if it was complete.",
     row_count_in_range),
    ("no_duplicate_customers",
     "The same subscription being counted twice.",
     no_duplicate_customers),
         ("required_fields_filled",
     "Rows without a customer, plan, price, start date or status.",
     required_fields_filled),
    ("plan_is_known",
     "Plan names like 'premum' that would fall out of every per-plan total.",
     plan_is_known),
    ("status_is_known",
     "Status typos like 'actve' or 'ACTIVE ' that a filter on 'active' would miss.",
     status_is_known),
         ("price_is_positive",
     "Prices that are not a number, zero or negative, which would break the revenue total.",
     price_is_positive),
    ("price_matches_plan",
     "A customer recorded with the wrong price for their plan.",
     price_matches_plan),
         ("dates_are_valid",
     "Dates in the wrong format, or dates that don't exist.",
     dates_are_valid),
    ("end_after_start",
     "Subscriptions that end before they start.",
     end_after_start),
    ("status_matches_dates",
     "A status that doesn't fit the dates, like an 'active' subscription that already ended.",
     status_matches_dates),
]