"""Run every check on a subscriptions file and print a short report.

Usage:
    python run_checks.py data/subscriptions.csv

The exit code tells a scheduler whether to load the file:
    0  every check passed, the file can be loaded
    1  at least one check failed, do not load the file
    2  the file could not be read, so nothing was checked
"""

import argparse
import csv
import sys
from datetime import date

import rules
from checks import CHECKS, columns_match, read_file

MAX_LINES_SHOWN = 5
NAME_WIDTH = 24
INDENT = " " * 6  # lines the explanation up under the check name


def run_all(columns, rows):
    """Run every check and return (name, explanation, lines) for each one.

    lines is None when the check was not run: the other checks read the columns,
    so they only run when columns_match passes.
    """
    columns_ok = not columns_match(columns, rows)
    results = []
    for name, explanation, check in CHECKS:
        if columns_ok or check is columns_match:
            results.append((name, explanation, check(columns, rows)))
        else:
            results.append((name, explanation, None))
    return results


def describe_lines(lines):
    """Turn [12, 91, 139] into "3 rows: lines 12, 91, 139", showing at most 5 numbers."""
    if lines == [1]:
        return "whole file"  # checks about the whole file point at the header line
    if len(lines) == 1:
        return f"1 row: line {lines[0]}"
    text = f"{len(lines)} rows: lines {', '.join(str(line) for line in lines[:MAX_LINES_SHOWN])}"
    hidden = len(lines) - MAX_LINES_SHOWN
    if hidden > 0:
        text += f" and {hidden} more"
    return text


def print_report(path, columns, rows, results):
    print(f"Checking {path} ({len(rows)} rows, as of {date.today()})")
    print("Line numbers count the header as line 1.")
    print()

    for name, explanation, lines in results:
        if lines is None:
            print(f"SKIP  {name.ljust(NAME_WIDTH)}not run, the columns are wrong")
        elif lines:
            print(f"FAIL  {name.ljust(NAME_WIDTH)}{describe_lines(lines)}")
            print(f"{INDENT}{explanation}")
        else:
            print(f"PASS  {name}")

    failed = sum(1 for _, _, lines in results if lines)
    skipped = sum(1 for _, _, lines in results if lines is None)
    total = len(results)

    if skipped:
        print()
        print("The other checks need the expected columns, so they were not run.")
        print(f"  Expected: {', '.join(rules.COLUMNS)}")
        print(f"  Found:    {', '.join(columns) or '(none)'}")

    print()
    if not failed:
        print(f"Result: all {total} checks passed. The file can be loaded.")
    elif skipped:
        print(f"Result: {failed} of {total} checks failed and {skipped} were not run. "
              "Do not load this file.")
    else:
        print(f"Result: {failed} of {total} checks failed. Do not load this file.")


def read_problem(error):
    """Explain in plain words why the file could not be read."""
    if isinstance(error, FileNotFoundError):
        return "the file does not exist."
    if isinstance(error, UnicodeDecodeError):
        return "the file is not UTF-8 text."
    if isinstance(error, csv.Error):
        return f"the file is not valid CSV ({error})."
    return f"the file cannot be opened ({error.strerror or error})."


def main():
    parser = argparse.ArgumentParser(
        description="Check a subscriptions file before it is loaded into the report.",
        epilog="Exit codes: 0 = all checks passed, 1 = a check failed, "
               "2 = the file could not be read.",
    )
    parser.add_argument("file", help="the CSV file to check, for example data/subscriptions.csv")
    args = parser.parse_args()

    try:
        columns, rows = read_file(args.file)
    except (OSError, UnicodeDecodeError, csv.Error) as error:
        print(f"Cannot check {args.file}: {read_problem(error)}", file=sys.stderr)
        print("Nothing was checked, so do not load this file.", file=sys.stderr)
        return 2

    results = run_all(columns, rows)
    print_report(args.file, columns, rows, results)
    return 1 if any(lines for _, _, lines in results) else 0


if __name__ == "__main__":
    sys.exit(main())
