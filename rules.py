"""The data rules from the README, kept in one place so every script uses the same values."""

from decimal import Decimal

# The columns the file must have, in this order.
COLUMNS = ["customer_id", "plan", "price", "start_date", "end_date", "status"]

# Every column except end_date must be filled in.
REQUIRED_FIELDS = ["customer_id", "plan", "price", "start_date", "status"]

# Monthly price in EUR for each plan. Decimal instead of float, so 19.99 stays exactly 19.99.
PLAN_PRICES = {
    "basic": Decimal("9.99"),
    "standard": Decimal("19.99"),
    "premium": Decimal("49.99"),
}

STATUSES = ["active", "cancelled", "expired"]

# Dates are written as YYYY-MM-DD.
DATE_FORMAT = "%Y-%m-%d"

# A normal file has between this many rows (header not counted).
MIN_ROWS = 100
MAX_ROWS = 10_000
