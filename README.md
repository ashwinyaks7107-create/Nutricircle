# NutriCircle

NutriCircle is a Flask application for health and nutrition awareness. MySQL with InnoDB is the application's only database backend.

## Requirements

- Windows and Python 3.11 or newer
- MySQL Server 8.0 or newer, running and reachable by this computer
- VS Code (optional)

## Install Python dependencies

From the project directory:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

The database driver is `mysql-connector-python`. The application has no alternate database fallback.

## Select the existing MySQL database

The current project `.env` uses `MYSQL_DATABASE=nutrition`. The application connects
to the database named by this setting; it must not be changed to the MySQL system
database (`mysql`). Keep the existing `.env` credentials and database name when
working with existing project data.

To check or initialize the schema in MySQL Workbench:

1. Connect to the same MySQL server used by the project.
2. Open `database_setup.sql` with **File → Open SQL Script**.
3. Confirm the script targets `nutrition`, then execute it.

The script uses `CREATE DATABASE IF NOT EXISTS` and `CREATE TABLE IF NOT EXISTS`,
does not drop tables, and preserves existing recipe rows. The Flask startup applies
the full `database/schema_mysql.sql` schema and non-destructive missing-column
migrations for the other modules.

If your existing `.env` intentionally points to a different application database,
keep that value and change the `CREATE DATABASE` / `USE` target in
`database_setup.sql` to match before running it. Do not point the application at a
new empty schema if you need records from an existing database.

## Configure `.env`

Only create `.env` from the example when setting up a new local environment. For
this existing installation, keep the current `.env` and its valid credentials.
The example's username and password are placeholders for your own MySQL account:

```text
FLASK_SECRET_KEY=replace-with-a-long-random-secret
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=YOUR_MYSQL_USER
MYSQL_PASSWORD=YOUR_MYSQL_PASSWORD
MYSQL_DATABASE=nutrition
MYSQL_CONNECTION_TIMEOUT=10
```

Use `.env.example` only as a template; do not overwrite a working `.env`. Keep `.env`
private and don't commit it. The application and database-check script read the same
MySQL settings.

## Start and verify

From the activated virtual environment:

```powershell
python scripts\check_mysql_connection.py
python run.py
```

The connection check verifies the selected database, required recipe columns, the
recipe grouping query, and recipe retrieval query. Startup prints the selected
database and recipe count without logging credentials. The app creates missing
tables in dependency order, applies non-destructive missing-column/index additions,
and seeds its educational content once. The DDL uses explicit foreign keys, signed
`INT` identifiers consistently, and InnoDB. It does not drop existing tables or
delete existing rows.

Open `http://127.0.0.1:5000` after startup.

Run the automated tests from the project directory with:

```powershell
python -m unittest discover -s tests
```

## Existing MySQL data and foreign keys

The app's schema uses signed `INT` keys on both sides of each foreign key, creates referenced tables first, and declares all tables as InnoDB. If you already have tables from an older deployment, `CREATE TABLE IF NOT EXISTS` will not rewrite their existing column types, storage engines, or constraints. Back up the database before changing an existing schema. If an old table still causes error 1215, inspect its live definition with `SHOW CREATE TABLE table_name;` and compare the referenced column's exact type and engine with its child table before applying a migration. The application does not drop or silently recreate tables to hide a mismatch.

Existing data remains in place when using the same MySQL database. The application doesn't perform a database export or copy records to another backend.

## Food and recipe maintenance

To refresh the workbook food catalog or ensure curated recipes are seeded manually:

```powershell
python scripts\import_excel.py
python scripts\seed_indian_recipes.py
```

The importer preserves the workbook's nutritional values and does not invent missing nutrition data. Recipe values are approximate and intended for general nutrition awareness.

Recipe-step and ingredient backfills support dry-run previews before writing to MySQL:

```powershell
python scripts\backfill_recipe_quantities.py
python scripts\backfill_recipe_quantities.py --apply
python scripts\backfill_recipe_steps.py
python scripts\backfill_recipe_steps.py --apply
```

Generated quantities and timings are labelled approximate.

## Initial administrator

On a new, empty database, the seed creates:

- Email: `admin@nutrition.local`
- Password: `Admin@123`

Change this password immediately. This seed account does not replace existing accounts.
If an existing database has lost or changed this account, restore it with:

```powershell
python scripts\reset_admin_account.py
```

To set a different password, use `python scripts\reset_admin_account.py --password YOUR_NEW_PASSWORD`.

## Features

- Citizen, Student, Parent, Homemaker, and Admin account roles with login and role protection
- Public food catalog and nutrient guide
- Daily meal tracker with searchable food suggestions, multiple editable meal items, quantity-based nutrition, favourites, previous-day copying, recipe-backed meal ideas, catalog-based food alternatives, optional score, water history, and weekly/monthly reports
- Optional intermittent fasting planner with Normal Eating, 12:12, 14:10, 16:8, custom windows, timer, meal-window notices, session history, and browser reminders
- Randomized, resumable nutrition quizzes with separate self-reported habit answers and knowledge-only scoring
- Account-scoped quiz history, answer comparisons, dietary preferences, and saved seven-day meal plans for Citizens and Homemakers
- 100 measured complete Indian meals (50 vegetarian and 50 non-vegetarian), plus eggetarian meals, detailed cooking steps, and serving-scaled ingredient quantities
- 100-record verified Indian recipe monograph, with regional metadata and ICMR-NIN reference provenance
- Recipes, ingredient substitutions, cooking steps, and homemaker meal planning
- Administrator food, user, recipe, and report views
- Nutrition awareness and food-safety learning content

## JavaScript and data accuracy

Client-side JavaScript provides responsive navigation, quiz feedback, recipe guidance, searchable meal logging and nutrition previews, the fasting timer, and optional in-page reminders. Browser reminders require the tracker page to stay open and notifications to be permitted. Meal nutrition is calculated server-side from the MySQL food catalog; unsupported conversions or missing nutrient values are shown as unavailable. Nutrition and hydration goals are optional and user-defined. Fasting is optional, is not medical advice, and never blocks meal recording. The tracker enhancements reuse existing MySQL tables and columns; no additional SQL migration is required.

The workbook contains approximate educational values. Vitamin and mineral fields are qualitative descriptions rather than quantified nutrient amounts. Newly added complete meals intentionally leave recipe-level nutrition blank until each ingredient is matched to a verified food-composition entry and cooking yield. Do not treat the recipe collection or quiz as clinical nutrition advice; consult a qualified health professional for individual medical needs.

## Quiz and complete-meal content

The quiz bank is seeded idempotently at application startup. Each attempt selects a randomized set of 12 questions, always including dietary preference and an optional allergy response. Habit, preference, routine, and awareness responses are not graded; only designated knowledge questions contribute to the score. Drafts are stored in the signed Flask session, while submitted responses and plan records are stored in MySQL under the logged-in account.

The complete-meal seed adds its rows to the existing `recipes`, `recipe_ingredients`, and `recipe_steps` tables and records provenance in `recipe_sources`. Startup uses a migration marker so the generated collection is inserted once. It does not drop tables, replace existing recipe rows, or delete user records. To run the seed explicitly against the configured MySQL database, use:

```powershell
python scripts\seed_complete_meals.py
```

Recipe serving controls scale recorded ingredient amounts. The source list distinguishes original NutriCircle recipe content from institutional food-composition references; an institutional reference is not evidence that a specific recipe's nutrient values were calculated from that source.
