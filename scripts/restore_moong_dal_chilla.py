import csv
import io
import os
import re
from decimal import Decimal
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv
from openpyxl import load_workbook


ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env", override=True)
WORKBOOK = Path(r"C:\MySQLData\nutitional values.xlsx")


def sheet_records(workbook, sheet_name):
    sheet = workbook[sheet_name]
    raw = list(sheet.iter_rows(values_only=True))
    if raw and len(raw) > 0 and isinstance(raw[0][0], str) and "\n" in str(raw[0][0]):
        rows = list(csv.reader(io.StringIO(str(raw[0][0])), strict=False))
        headers = [value.strip() for value in rows[0]]
        records = []
        for values in rows[1:]:
            padded = values + [""] * max(0, len(headers) - len(values))
            records.append(dict(zip(headers, padded[:len(headers)])))
        return records

    if raw and len(raw) > 1 and isinstance(raw[0][0], str) and "," in str(raw[0][0]) and "\n" not in str(raw[0][0]):
        text = "\n".join(str(row[0]) for row in raw if row and row[0] is not None)
        rows = list(csv.reader(io.StringIO(text), strict=False))
        if rows and "recipe_id" in rows[0][0]:
            headers = [value.strip() for value in rows[0]]
            records = []
            for values in rows[1:]:
                padded = values + [""] * max(0, len(headers) - len(values))
                records.append(dict(zip(headers, padded[:len(headers)])))
            return records

    headers = [str(value).strip() if value is not None else "" for value in raw[0]]
    records = []
    for row in raw[1:]:
        values = ["" if value is None else str(value).strip() for value in row]
        records.append(dict(zip(headers, values)))
    return records


def decimal_or_none(value):
    if value is None or str(value).strip() == "":
        return None
    try:
        return Decimal(str(value).strip())
    except Exception:
        return None


workbook = load_workbook(WORKBOOK, read_only=True, data_only=True)
ingredients = [
    row for row in sheet_records(workbook, "bf ingredients")
    if str(row.get("recipe_id", "")).strip() == "BRK033"
]
steps = [
    row for row in sheet_records(workbook, "bf cooksteps")
    if str(row.get("recipe_id", "")).strip() == "BRK033"
]

connection = mysql.connector.connect(
    host=os.getenv("MYSQL_HOST"),
    port=int(os.getenv("MYSQL_PORT", "3306")),
    user=os.getenv("MYSQL_USER"),
    password=os.getenv("MYSQL_PASSWORD"),
    database=os.getenv("MYSQL_DATABASE"),
    autocommit=False,
)
cursor = connection.cursor()

try:
    cursor.execute("SELECT recipe_id FROM recipes WHERE recipe_code=%s", ("IND-005",))
    row = cursor.fetchone()
    if not row:
        raise RuntimeError("IND-005 is missing")
    recipe_id = row[0]

    cursor.execute(
        "UPDATE recipes SET recipe_name=%s, calories_per_serving=%s, calories_kcal=%s "
        "WHERE recipe_id=%s",
        ("Moong Dal Chilla", 194.0, 194.0, recipe_id),
    )
    cursor.execute("DELETE FROM recipe_ingredients WHERE recipe_id=%s", (recipe_id,))
    for order, ingredient in enumerate(ingredients, 1):
        text = ingredient["ingredient_text"].strip()
        quantity = decimal_or_none(ingredient["quantity_parsed"])
        match = re.match(r"^\s*([0-9¼½¾⅓⅔⅛]+(?:\s*/\s*[0-9]+)?(?:\s*-\s*[0-9]+)?)(.*)$", text)
        unit = None
        name = text
        if match:
            remainder = match.group(2).strip()
            unit_match = re.match(r"^([A-Za-z]+)\b", remainder)
            if unit_match:
                unit = unit_match.group(1).lower()
                name = remainder[unit_match.end():].strip(" ,")
            else:
                name = remainder or text
        cursor.execute(
            """
            INSERT INTO recipe_ingredients
                (recipe_id, ingredient_name, quantity, quantity_value, unit,
                 quantity_is_approximate, ingredient_order, numeric_quantity,
                 preparation_note, is_estimated)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """,
            (
                recipe_id, name, text, quantity, unit,
                quantity is None, order, quantity, None, quantity is None,
            ),
        )

    cursor.execute("DELETE FROM recipe_steps WHERE recipe_id=%s", (recipe_id,))
    for step in steps:
        cursor.execute(
            """
            INSERT INTO recipe_steps
                (recipe_id, step_number, instruction, title, stage_title)
            VALUES (%s,%s,%s,%s,%s)
            """,
            (
                recipe_id,
                int(step["step_no"]),
                step["instruction"],
                "Cooking procedure",
                "Step-by-step cooking procedure",
            ),
        )

    connection.commit()
    print("RESTORED_MOONG_DAL_CHILLA", recipe_id, len(ingredients), len(steps))
except Exception:
    connection.rollback()
    raise
finally:
    cursor.close()
    connection.close()
