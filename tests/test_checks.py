"""Tests that prove the checks work.

Run them from the project folder with:
    python -m unittest discover -s tests

The planted faults are compared with data/planted_faults.json. The checks that
have no planted fault each get a tiny hand-made CSV, so every check is shown to
catch the problem it was written for.
"""

import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

import generate_data
from checks import (
    CHECKS,
    columns_match,
    plan_is_known,
    read_file,
    row_count_in_range,
    status_matches_dates,
)

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data"

HEADER = "customer_id,plan,price,start_date,end_date,status"
GOOD_ROW = "C0001,basic,9.99,2025-01-15,,active"


def check_csv(check, lines):
    """Write the lines to a temporary CSV file and run one check on it."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "test.csv"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        columns, rows = read_file(path)
    return check(columns, rows)


class TestSampleData(unittest.TestCase):

    def test_every_planted_fault_is_found(self):
        planted_file = DATA_DIR / "planted_faults.json"
        planted = json.loads(planted_file.read_text(encoding="utf-8"))["planted"]
        columns, rows = read_file(DATA_DIR / "subscriptions.csv")
        for name, _, check in CHECKS:
            with self.subTest(check=name):
                # A check with no planted fault must find nothing.
                self.assertEqual(check(columns, rows), planted.get(name, []))

    def test_clean_file_passes_every_check(self):
        columns, rows = read_file(DATA_DIR / "subscriptions_clean.csv")
        for name, _, check in CHECKS:
            with self.subTest(check=name):
                self.assertEqual(check(columns, rows), [])

    def test_planted_faults_are_found_for_other_seeds(self):
        # Not just the committed file: the faults are found wherever they land.
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "subscriptions.csv"
            for seed in range(1, 21):
                rows = generate_data.generate_rows(seed)
                generate_data.write_csv(rows, path)
                planted = generate_data.planted_lines(rows)
                columns, rows_read = read_file(path)
                for name, _, check in CHECKS:
                    with self.subTest(seed=seed, check=name):
                        self.assertEqual(check(columns, rows_read), planted.get(name, []))


class TestChecksWithoutPlantedFaults(unittest.TestCase):
    """The sample file has no fault for these checks, so each one gets a tiny CSV."""

    def test_columns_match_catches_a_missing_column(self):
        header_without_price = "customer_id,plan,start_date,end_date,status"
        self.assertEqual(check_csv(columns_match, [HEADER, GOOD_ROW]), [])
        self.assertEqual(check_csv(columns_match, [header_without_price, GOOD_ROW]), [1])

    def test_row_count_in_range_catches_a_three_row_file(self):
        self.assertEqual(check_csv(row_count_in_range, [HEADER] + [GOOD_ROW] * 100), [])
        self.assertEqual(check_csv(row_count_in_range, [HEADER] + [GOOD_ROW] * 3), [1])

    def test_plan_is_known_catches_an_unknown_plan(self):
        unknown_plan = "C0002,gold,9.99,2025-01-15,,active"
        self.assertEqual(check_csv(plan_is_known, [HEADER, GOOD_ROW, unknown_plan]), [3])

    def test_status_matches_dates_catches_an_active_row_that_ended_last_year(self):
        started = (date.today() - timedelta(days=730)).isoformat()
        ended_last_year = (date.today() - timedelta(days=365)).isoformat()
        ended_but_active = f"C0002,basic,9.99,{started},{ended_last_year},active"
        lines = [HEADER, GOOD_ROW, ended_but_active]
        self.assertEqual(check_csv(status_matches_dates, lines), [3])


class TestExitCodes(unittest.TestCase):
    """run_checks.py must tell a scheduler whether the file can be loaded."""

    def exit_code(self, path):
        command = [sys.executable, str(PROJECT_DIR / "run_checks.py"), str(path)]
        return subprocess.run(command, capture_output=True).returncode

    def test_faulty_file_exits_with_1(self):
        self.assertEqual(self.exit_code(DATA_DIR / "subscriptions.csv"), 1)

    def test_clean_file_exits_with_0(self):
        self.assertEqual(self.exit_code(DATA_DIR / "subscriptions_clean.csv"), 0)

    def test_missing_file_exits_with_2(self):
        self.assertEqual(self.exit_code(DATA_DIR / "does_not_exist.csv"), 2)
