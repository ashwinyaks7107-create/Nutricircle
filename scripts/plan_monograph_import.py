import json
import os
import re
import sys
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv
from pypdf import PdfReader


ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env", override=True)
MASTER = ROOT / "datasets" / "indian_recipes_master_100.json"
DETAIL = ROOT / "datasets" / "indian_recipes_100.json"
PDF = Path(r"C:\Users\NISARGA\Downloads\Verified Dataset of 100 Authentic Indian Recipes (Complete Monograph IND-001 to IND-100).pdf")


def normalize(value):
    value = value.casefold()
    value = re.sub(r"\b(recipe|dish|curry|with|and|style)\b", " ", value)
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())


master = json.loads(MASTER.read_text(encoding="utf-8"))
detail = json.loads(DETAIL.read_text(encoding="utf-8"))
reader = PdfReader(str(PDF))
pdf_text = "\n".join((page.extract_text() or "") for page in reader.pages)

connection = mysql.connector.connect(
    host=os.getenv("MYSQL_HOST"),
    port=int(os.getenv("MYSQL_PORT", "3306")),
    user=os.getenv("MYSQL_USER"),
    password=os.getenv("MYSQL_PASSWORD"),
    database=os.getenv("MYSQL_DATABASE"),
)
cursor = connection.cursor(dictionary=True)

cursor.execute("SELECT COUNT(*) AS n FROM recipes")
existing_count = cursor.fetchone()["n"]
cursor.execute("SELECT COUNT(*) AS n FROM recipe_ingredients")
ingredient_count = cursor.fetchone()["n"]
cursor.execute("SELECT COUNT(*) AS n FROM recipe_steps")
step_count = cursor.fetchone()["n"]
cursor.execute("SELECT recipe_id, recipe_code, recipe_name FROM recipes ORDER BY recipe_id")
existing = cursor.fetchall()

cursor.execute("""
    SELECT r.recipe_id, r.recipe_name,
           COUNT(DISTINCT ri.recipe_ingredient_id) AS ingredient_count,
           COUNT(DISTINCT rs.recipe_step_id) AS step_count
    FROM recipes r
    LEFT JOIN recipe_ingredients ri ON ri.recipe_id=r.recipe_id
    LEFT JOIN recipe_steps rs ON rs.recipe_id=r.recipe_id
    GROUP BY r.recipe_id, r.recipe_name
    HAVING ingredient_count=0 OR step_count=0
""")
incomplete = cursor.fetchall()

existing_by_normalized = {}
for row in existing:
    existing_by_normalized.setdefault(normalize(row["recipe_name"]), []).append(row)

new_records = []
updates = []
duplicates = []
uncertain = []
missing_detail = []

for record in master:
    supplied_name = record["name"]
    key = normalize(supplied_name)
    matches = existing_by_normalized.get(key, [])
    if not matches:
        compact = key.replace(" ", "")
        for existing_key, rows in existing_by_normalized.items():
            if compact and compact in existing_key.replace(" ", ""):
                matches.extend(rows)
    if not matches:
        new_records.append(record)
    elif len(matches) == 1:
        if normalize(matches[0]["recipe_name"]) == key:
            duplicates.append((record, matches[0]))
        else:
            uncertain.append((record, matches))
    else:
        uncertain.append((record, matches))

    record_id = record["id"].replace("IND-", "")
    if record_id not in detail:
        missing_detail.append(record["id"] + " " + supplied_name)

cursor.close()
connection.close()

print("SOURCE_PDF", PDF)
print("PDF_PAGES", len(reader.pages))
print("PDF_TEXT_CHARS", len(pdf_text))
print("MASTER_RECORDS", len(master))
print("DETAIL_RECORDS", len(detail))
print("DETAIL_RECORDS_WITHOUT_MASTER_MATCH", len(missing_detail))
print("EXISTING_RECIPES", existing_count)
print("EXISTING_INGREDIENTS", ingredient_count)
print("EXISTING_STEPS", step_count)
print("EXISTING_INCOMPLETE_RECIPES", len(incomplete))
print("PLANNED_ADD", len(new_records))
print("PLANNED_UPDATE_OR_SKIP", len(duplicates))
print("UNCERTAIN_MATCHES", len(uncertain))
print("FIRST_NEW", [record["id"] + " " + record["name"] for record in new_records[:20]])
print("EXACT_MATCHES", [(record["id"] + " " + record["name"], row["recipe_id"], row["recipe_code"], row["recipe_name"]) for record, row in duplicates])
print("UNCERTAIN", [(record["id"] + " " + record["name"], [row["recipe_name"] for row in matches]) for record, matches in uncertain[:20]])
print("MISSING_DETAIL", missing_detail[:20])
