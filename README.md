# subscription-data-checks

Checks that stop a faulty subscriptions file before it gets into a report.

> Work in progress. For now this README describes the rules and the checks I'm going to build. How to run it will be added together with the code.

## The problem

Every morning a team gets a CSV file with customer subscriptions, and the data goes into a report that management reads. Last month a broken file went straight into that report twice. This project checks the file first and stops it if something is wrong.

## The file

Each row is one subscription:

| Column | Example | What it means |
|---|---|---|
| `customer_id` | `C0042` | The customer the subscription belongs to |
| `plan` | `standard` | The plan they pay for |
| `price` | `19.99` | Monthly price in EUR |
| `start_date` | `2026-03-15` | First day of the subscription |
| `end_date` | `2026-09-15` or empty | Last day, empty if it has no end yet |
| `status` | `active` | `active`, `cancelled` or `expired` |

### Plans and prices

| Plan | Price (EUR) |
|---|---|
| basic | 9.99 |
| standard | 19.99 |
| premium | 49.99 |

## Data rules

Before writing any code, I wrote down what a correct file looks like. Every check in this project comes from one of these rules.

**Every row**

1. `customer_id`, `plan`, `price`, `start_date` and `status` are filled in. Only `end_date` can be empty.
2. `plan` is one of the three plans above.
3. `price` is a number bigger than 0.
4. `price` is exactly the price of that plan.
5. Dates are written as `YYYY-MM-DD` and are real dates (`2026-02-30` is not).
6. If there is an `end_date`, it is not before `start_date`.
7. `status` is exactly `active`, `cancelled` or `expired` (lowercase, no spaces around it).
8. Status and dates agree:
   - `active`: no end date, or an end date that hasn't passed yet
   - `cancelled`: has an end date (it can still be in the future if the customer cancelled but already paid until then)
   - `expired`: has an end date that has already passed
9. Each `customer_id` appears only once in the file.

**The whole file**

10. It has exactly the six columns above, with these names.
11. It has a normal number of rows: between 100 and 10,000. My sample file has about 200. I picked these limits myself; for a real team they would come from how big the file usually is.

## Planned checks for now

Each check looks for one kind of problem. Seven of them are for faults I will plant in my sample file. The other four are for problems I'm not planting, but that could easily happen with a real file.

| Check | What it protects against | Planted in sample file? |
|---|---|---|
| `columns_match` | A renamed or missing column, which would show up as empty values in the report | No |
| `row_count_in_range` | An empty or cut-off file being loaded as if it was complete | No |
| `required_fields_filled` | Rows without a customer, plan, price, start date or status | Yes |
| `plan_is_known` | Plan names like `premum` or `gold` that would fall out of every per-plan total | No |
| `price_is_positive` | Prices that are not a number, zero or negative, which would break or pull down the revenue total | Yes |
| `price_matches_plan` | A customer recorded with the wrong price for their plan | Yes |
| `dates_are_valid` | Dates in the wrong format, or dates that don't exist | Yes |
| `end_after_start` | Subscriptions that end before they start | Yes |
| `status_is_known` | Typos like `actve` or `"ACTIVE "` that a filter on `active` would miss | Yes |
| `status_matches_dates` | A status that doesn't fit the dates, like an `active` subscription that already ended | No |
| `no_duplicate_customers` | The same subscription being counted twice | Yes |

## Decisions so far

- **Python, standard library only.** You only need Python 3.10 or newer and nothing else, so it should run on any computer without extra setup.
- **One problem, one failing check.** If a value is missing or can't be read, only the check responsible for that problem reports it, and the other checks skip the row. Otherwise one broken date would fail three checks at once and the report would be confusing.
- **Every failed check stops the load.** No warnings for now. If any check fails, the program ends with an error code, so a scheduler can stop the file from being loaded.
- **Rows are shown by their line number in the file** (the header is line 1), so you can open the file and find the row straight away.
- **Dates are compared with the day the checks run.** That's how rule 8 knows whether an end date has passed.
- **The sample file is the same every time.** `generate_data.py` uses a fixed random seed and fixed dates, so it always writes exactly the same file, and running the checks on it always gives the same report. To get a different random file, run it with `--seed` and another number.
- **The sample data comes out the same on every run.** `generate_data.py` uses a fixed random seed (42), so the same faults always land on the same lines and the checks will always give the same report. The dates are counted back from the day you run it, so the subscriptions always look current. To get a different random file, run it with `--seed` and another number; running it again without `--seed` brings the original back.