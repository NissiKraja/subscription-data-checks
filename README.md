# subscription-data-checks

Checks that stop a faulty subscriptions file before it gets into a report.

Every morning a team gets a CSV file of customer subscriptions that goes straight into a report management reads, and last month a broken file got through twice. This project runs 11 checks on the file first, prints a short report of what passed and failed, and ends with an error code when something is wrong, so a scheduler can stop the load.

## How to run it

All you need is Python 3.10 or newer. There is nothing else to install. It has been tested on Python 3.10 to 3.14.

### 1. Install Python

- **Windows:** download the installer from [python.org](https://www.python.org/downloads/). On the first screen, tick **"Add python.exe to PATH"** before you click Install.
- **Mac:** download the installer from [python.org](https://www.python.org/downloads/).
- **Linux:** Python is usually already installed. Check with `python3 --version`.

The commands below use `python`. On Mac and Linux, use `python3` instead. On Windows, if `python` opens the Microsoft Store or says Python was not found, use `py` instead.

### 2. Get the project

```
git clone https://github.com/NissiKraja/subscription-data-checks.git
cd subscription-data-checks
```

Without git: on the GitHub page click **Code → Download ZIP**, unzip it, and open a terminal inside the unzipped folder (`subscription-data-checks-main`).

Run every command below from inside this folder.

### 3. Generate the sample data (optional)

The sample files are already in the `data` folder, so you can skip this step. To make them again:

```
python generate_data.py
python generate_data.py --clean
```

You should see:

```
Wrote data/subscriptions.csv (203 rows, seed 42)

Planted faults (line numbers, the header is line 1):
  end_after_start          4 rows: 75, 150, 163, 181
  required_fields_filled   4 rows: 12, 91, 139, 147
  price_is_positive        3 rows: 99, 114, 178
  price_matches_plan       4 rows: 20, 92, 136, 176
  dates_are_valid          3 rows: 100, 119, 177
  status_is_known          3 rows: 43, 128, 204
  no_duplicate_customers   3 rows: 189, 198, 202

Saved the same list to data/planted_faults.json
Wrote data/subscriptions_clean.csv (200 rows, seed 42, no faults)
```

The dates in the files are counted back from the day you run the generator, so they change from day to day. The faults always land on the same lines.

### 4. Run the checks

```
python run_checks.py data/subscriptions.csv
```

You should see this, with today's date:

```
Checking data/subscriptions.csv (203 rows, as of 2026-12-12)
Line numbers count the header as line 1.

PASS  columns_match
PASS  row_count_in_range
FAIL  no_duplicate_customers  3 rows: lines 189, 198, 202
      The same subscription being counted twice.
FAIL  required_fields_filled  4 rows: lines 12, 91, 139, 147
      Rows without a customer, plan, price, start date or status.
PASS  plan_is_known
FAIL  status_is_known         3 rows: lines 43, 128, 204
      Status typos like 'actve' or 'ACTIVE ' that a filter on 'active' would miss.
FAIL  price_is_positive       3 rows: lines 99, 114, 178
      Prices that are not a number, zero or negative, which would break the revenue total.
FAIL  price_matches_plan      4 rows: lines 20, 92, 136, 176
      A customer recorded with the wrong price for their plan.
FAIL  dates_are_valid         3 rows: lines 100, 119, 177
      Dates in the wrong format, or dates that don't exist.
FAIL  end_after_start         4 rows: lines 75, 150, 163, 181
      Subscriptions that end before they start.
PASS  status_matches_dates

Result: 7 of 11 checks failed. Do not load this file.
```

The same file without faults passes every check:

```
python run_checks.py data/subscriptions_clean.csv
```

It ends with `Result: all 11 checks passed. The file can be loaded.`

### 5. See the exit code

Right after running the checks, type the command for your terminal:

| Terminal | Command |
|---|---|
| PowerShell (Windows) | `$LASTEXITCODE` |
| Command Prompt (Windows) | `echo %ERRORLEVEL%` |
| Mac or Linux | `echo $?` |

| Exit code | Meaning | Try it with |
|---|---|---|
| `0` | Every check passed, the file can be loaded | `python run_checks.py data/subscriptions_clean.csv` |
| `1` | At least one check failed, don't load the file | `python run_checks.py data/subscriptions.csv` |
| `2` | The file could not be read, so nothing was checked | `python run_checks.py data/missing.csv` |

For exit code 2 the program prints a short message instead of a traceback, for example:

```
Cannot check data/missing.csv: the file does not exist.
Nothing was checked, so do not load this file.
```

### 6. Run the tests

```
python -m unittest discover -s tests
```

It should end with:

```
Ran 10 tests in 0.2s

OK
```

The time will be a bit different on your computer. Add `-v` at the end to see each test by name. The tests check that:

- every planted fault is found on exactly the lines in `data/planted_faults.json`, and nothing else is reported
- the clean file passes every check
- the same is true for 20 other random files made with different seeds
- each of the four checks that have no planted fault catches a tiny hand-made example of its problem
- `run_checks.py` exits with 0, 1 and 2 in the right cases

## The data

Each row of the file is one subscription:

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

### Data rules

These rules were written down before any code (you can see it in the commit history), and every check comes from one of them. The values are in `rules.py`, so the generator and the checks use the same ones.

**Every row**

1. `customer_id`, `plan`, `price`, `start_date` and `status` are filled in (a value with only spaces counts as empty). Only `end_date` can be empty.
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

10. It has exactly the six columns above, with these names, in this order.
11. It has a normal number of rows: between 100 and 10,000. The sample file has about 200. These limits are a guess; for a real team they would come from how big the file usually is.

## The checks

Each check is a small function in `checks.py` that returns the line numbers of the rows that break its rule. `CHECKS` at the bottom of that file gives every check its name and a one-line explanation, and those are what the report prints. Adding a check means writing one function and adding one entry to `CHECKS`.

The table is in the same order as the report. Seven checks are for faults I planted in the sample file. The other four are for problems I didn't plant, but that could easily happen with a real file.

| Check | What it protects against | Rule | Planted? |
|---|---|---|---|
| `columns_match` | A renamed, missing or extra column, which would show up as empty values in the report | 10 | No |
| `row_count_in_range` | An empty or cut-off file being loaded as if it was complete | 11 | No |
| `no_duplicate_customers` | The same subscription being counted twice | 9 | Yes |
| `required_fields_filled` | Rows without a customer, plan, price, start date or status | 1 | Yes |
| `plan_is_known` | Plan names like `premum` that would fall out of every per-plan total | 2 | No |
| `status_is_known` | Status typos like `actve` or `"ACTIVE "` that a filter on `active` would miss | 7 | Yes |
| `price_is_positive` | Prices that are not a number, zero or negative, which would break the revenue total | 3 | Yes |
| `price_matches_plan` | A customer recorded with the wrong price for their plan | 4 | Yes |
| `dates_are_valid` | Dates in the wrong format, or dates that don't exist | 5 | Yes |
| `end_after_start` | Subscriptions that end before they start | 6 | Yes |
| `status_matches_dates` | A status that doesn't fit the dates, like an `active` subscription that already ended | 8 | No |

`columns_match` and `row_count_in_range` are about the whole file, so the report says "whole file" instead of listing rows. If `columns_match` fails, the other checks are not run (they show as `SKIP`), because they all read those columns. The report then shows the expected and the found columns.

## Planted faults

`generate_data.py` makes 200 correct subscriptions, plants 7 kinds of fault in them, and adds 3 duplicated rows, so the file has 203 rows and 24 of them have a fault. Every faulty row has exactly one fault, so each one should make exactly one check fail. `data/planted_faults.json` lists their line numbers, and the report above finds exactly those lines.

| Planted fault | Example from `data/subscriptions.csv` | Rows | Lines | Caught by |
|---|---|---|---|---|
| Missing required value | line 12 has no `plan`; the others miss `price`, `start_date` or `customer_id` | 4 | 12, 91, 139, 147 | `required_fields_filled` |
| Bad price | `9,99`, `0.00`, `-19.99` | 3 | 99, 114, 178 | `price_is_positive` |
| Price of a different plan | `basic` at `19.99`, `premium` at `19.99` | 4 | 20, 92, 136, 176 | `price_matches_plan` |
| Broken date | `2024-02-30`, `19/06/2026`, `2024-13-28` | 3 | 100, 119, 177 | `dates_are_valid` |
| End date before start date | starts `2025-03-10`, ends `2025-01-17` | 4 | 75, 150, 163, 181 | `end_after_start` |
| Status typo | `Active`, `EXPIRED`, `actve` | 3 | 43, 128, 204 | `status_is_known` |
| Duplicated row | `C0148` on line 149 and again on line 189 | 3 | 189, 198, 202 | `no_duplicate_customers` |

The example dates come from the committed file. If you run the generator again on another day, the dates move but the faults stay on the same lines.

## What these checks would not catch

- **A wrong value that still looks valid.** A standard customer recorded as `basic` with the basic price passes every check, because nothing in the file says it's wrong.
- **A customer missing from the file.** Anything between 100 and 10,000 rows passes `row_count_in_range`, so a file with one row (or 100 rows) missing looks fine.
- **The same customer under two different IDs.** `no_duplicate_customers` only compares `customer_id` exactly, so `C0001` and `c0001`, or a customer who was given a new ID, are not seen as the same person.
- **A date that is real but wrong.** `2026-03-01` written instead of `2026-01-03` is a valid date, so it passes.
- **A start date in the future.** No rule says a subscription can't start next year.
- **Yesterday's file being sent again.** The checks only look at one file, so the same file arriving twice looks fine both times.
- **A real price change.** The price list is written in `rules.py`. If a plan's price changes, every row of that plan fails `price_matches_plan` until someone updates the code.
- **An extra value after the last column.** If a row has a seventh value, the checks ignore it.
- **Wrong row limits.** 100 and 10,000 are guesses, not numbers from the team.


## Decisions

- **Python, standard library only.** You only need Python itself, so it runs on any computer without setting anything up.
- **The rules are written once, in `rules.py`.** The columns, plans, prices, statuses and row limits live there, so the generator and the checks can't disagree.
- **One problem, one failing check.** If a value is missing or can't be read, only the check responsible for that problem reports it, and the other checks skip the row. Otherwise one broken date would fail three checks at once and the report would be confusing.
- **The columns are checked first.** Every other check reads the columns, so if they are wrong the rest are skipped instead of crashing or reporting nonsense.
- **Every failed check stops the load.** No warnings for now. If any check fails, the program ends with exit code 1, so a scheduler can stop the file from being loaded. If the file can't be read at all, it ends with exit code 2.
- **Duplicates are defined by `customer_id`.** The report shows the second and later rows of a customer, not the first one, because the first one is the "real" row.
- **Rows are shown by their line number in the file** (the header is line 1), so you can open the file and find the row straight away. The report shows at most 5 line numbers per check, then "and N more".
- **Exact matches for plans and statuses.** `Active` or `"active "` count as wrong, because a report that filters on `active` would miss them.
- **Prices are read as `Decimal`, not `float`.** Floats can't store most decimal amounts exactly, so a correct price could look wrong.
- **Dates are compared with the day the checks run.** That's how rule 8 knows whether an end date has passed.
- **The sample data comes out the same on every run.** `generate_data.py` uses a fixed random seed (42), so the same faults always land on the same lines and the checks will always give the same report. The dates are counted back from the day you run it, so the subscriptions always look current. To get a different random file, run it with `--seed` and another number; running it again without `--seed` brings the original back.

## What I left out

- **Warning levels.** Some problems could warn instead of blocking the load (for example a row count that is a bit low). For now every failure blocks.
- **A config file.** Prices, allowed values and row limits are in `rules.py`, so changing them means changing code.
- **Comparing with earlier files.** The checks only look at one file at a time.
- **Very large files.** The whole file is read into memory, which is fine for 10,000 rows but not for millions.

## What I would do next with more time

- Move the prices, statuses and row limits into a config file, so a price change doesn't need a code change.
- Compare each file with yesterday's, to catch a sudden drop in rows or customers and the same file being sent twice.
- Add JSON output for the scheduler, so it can read which checks failed without parsing the text report.
- Run the tests automatically on every push with GitHub Actions.

## What I added beyond the task

- **`--clean` mode** in the generator. It writes the same 200 rows without faults, to show the checks don't give false alarms.
- **`data/planted_faults.json`,** the line numbers of every planted fault, so you can check the report against it without trusting me.
- **Tests** (`tests/test_checks.py`). They check the planted faults, the clean file, 20 other random files, the four checks that have no planted fault, and the exit codes.
- **Exit code 2** with a plain message when the file is missing or can't be read, so a scheduler can tell "bad file" apart from "no file".
- **`SKIP` in the report** when the columns are wrong, with the expected and found columns.
- **`--seed`** in the generator, to make a different random file.

## How I used AI

## How I used AI

I used Claude (Anthropic's AI assistant) as a support tool during this task, so I want to be exact about where it helped.

- I proposed the step-by-step plan, the data rules, and the list of checks, and used Claude to help refine them.
- I wrote most of the code in `rules.py`, `generate_data.py`, `checks.py`, `run_checks.py`, and `tests/test_checks.py`, asking Claude for assistance when I got stuck on specific parts.
- Claude reviewed my repository after each step and pointed out problems, for example a README bullet that contradicted the code and files missing their final newline. Claude also helped me write the README.

What I did myself: I mapped out and worked through the plan one step at a time, built and ran everything on my own computer, verified the output against the planted faults, made every commit, and made the key design decisions (for example counting the dates back from today instead of using fixed dates). 
