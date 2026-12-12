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
]