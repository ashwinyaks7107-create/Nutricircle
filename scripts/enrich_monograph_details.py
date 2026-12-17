import json
import os
import re
import sys
from decimal import Decimal
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env", override=True)
DETAIL = ROOT / "datasets" / "indian_recipes_100.json"
REPORT = ROOT / "backups" / "monograph_detail_enrichment_report.json"


def decimal_or_none(value):
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        number = Decimal(text)
        return number if number >= 0 else None
    except Exception:
        return None


def normalize_whitespace(text):
    return re.sub(r"\s+", " ", text or "").strip()


def split_ingredient_lines(text):
    text = re.sub(r"\nIngredient\s+Exact Quantity\s+Culinary Role & Preparation State\n?", "\n", text)
    text = re.sub(r"\b(Ingredient\s+Exact\s+Quantity)\b", "", text)
    lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
    rows = []
    for line in lines:
        match = re.search(
            r"(?<![A-Za-z])(\d+(?:\.\d+)?)\s*"
            r"(g|kg|ml|l|tsp|tbsp|cups?|pcs?|pieces?|cloves?|leaves?|sprigs?|pinches?|medium|small|large)\b",
            line,
            re.I,
        )
        if not match:
            continue
        name = normalize_whitespace(line[:match.start()].strip(" ,;&"))
        if not name:
            continue
        unit = match.group(2).lower()
        unit = {
            "pcs": "piece",
            "pieces": "piece",
            "cloves": "clove",
            "leaves": "leaf",
            "sprigs": "sprig",
            "pinches": "pinch",
            "cups": "cup",
        }.get(unit, unit)
        value = decimal_or_none(match.group(1))
        quantity = normalize_whitespace(line[match.start():])
        quantity = quantity.split(" (", 1)[0].strip()[:255]
        note = normalize_whitespace(line[match.end():].strip(" ;"))
        rows.append({
            "name": name[:255],
            "quantity": quantity,
            "value": value,
            "unit": unit,
            "preparation_note": note[:255] if note else None,
        })
    return rows


def parse_steps(detail):
    stages = []
    for stage_title, text in (
        ("Preparation instructions", detail.get("prep") or ""),
        ("Step-by-step cooking procedure", detail.get("cook") or ""),
    ):
        if not text:
            continue
        matches = list(re.finditer(r"(?:^|\n)\s*(\d+)\.\s*", text))
        if not matches:
            stages.append({
                "stage": stage_title,
                "title": stage_title,
                "instruction": normalize_whitespace(text),
            })
            continue
        for index, match in enumerate(matches):
            start = match.end()
            end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
            instruction = normalize_whitespace(text[start:end].strip(" \t\r\n."))
            if instruction:
                stages.append({
                    "stage": stage_title,
                    "title": stage_title if len(matches) == 1 else f"{stage_title} {match.group(1)}",
                    "instruction": instruction,
                    "ingredient_quantity": None,
                })
    return stages


def ingredients_in_step(instruction, ingredient_rows):
    used = []
    quantities = []
    instruction_lower = instruction.casefold()
    for ingredient in ingredient_rows:
        name = ingredient["name"].casefold()
        words = [word for word in re.findall(r"[a-z][a-z]+", name) if len(word) >= 4]
        if name in instruction_lower or any(word in instruction_lower for word in words[:2]):
            used.append(ingredient["name"])
            if ingredient["quantity"]:
                quantities.append(f"{ingredient['name']} ({ingredient['quantity']})")
    return (
        "; ".join(dict.fromkeys(used)) or None,
        "; ".join(dict.fromkeys(quantities)) or None,
    )


details = json.loads(DETAIL.read_text(encoding="utf-8"))
connection = mysql.connector.connect(
    host=os.getenv("MYSQL_HOST"),
    port=int(os.getenv("MYSQL_PORT", "3306")),
    user=os.getenv("MYSQL_USER"),
    password=os.getenv("MYSQL_PASSWORD"),
    database=os.getenv("MYSQL_DATABASE"),
    autocommit=False,
)
cursor = connection.cursor(dictionary=True)

report = {
    "scope": "IND-036 through IND-100",
    "recipes": [],
    "failed": [],
}

try:
    for record_id in sorted(details, key=lambda value: int(value)):
        detail = details[record_id]
        code = f"IND-{int(record_id):03d}"
        cursor.execute(
            "SELECT recipe_id, recipe_name FROM recipes WHERE recipe_code=%s",
            (code,),
        )
        recipe = cursor.fetchone()
        if not recipe:
            report["failed"].append({"code": code, "reason": "Recipe record not found"})
            continue

        recipe_id = recipe["recipe_id"]
        ingredient_rows = split_ingredient_lines(detail.get("ingredients") or "")

        cursor.execute("DELETE FROM recipe_ingredients WHERE recipe_id=%s", (recipe_id,))
        for order, ingredient in enumerate(ingredient_rows, 1):
            cursor.execute(
                """
                INSERT INTO recipe_ingredients
                    (recipe_id, ingredient_name, quantity, quantity_value, unit,
                     metric_equivalent, quantity_is_approximate,
                     ingredient_order, numeric_quantity, preparation_note, is_estimated)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                """,
                (
                    recipe_id, ingredient["name"], ingredient["quantity"],
                    ingredient["value"], ingredient["unit"], None,
                    False, order, ingredient["value"],
                    ingredient["preparation_note"], False,
                ),
            )

        steps = parse_steps(detail)
        cursor.execute("DELETE FROM recipe_steps WHERE recipe_id=%s", (recipe_id,))
        for step_number, step in enumerate(steps, 1):
            ingredient_use, ingredient_quantities = ingredients_in_step(
                step["instruction"], ingredient_rows
            )
            cursor.execute(
                """
                INSERT INTO recipe_steps
                    (recipe_id, step_number, instruction, title,
                     ingredient_use, ingredient_quantities,
                     duration_minutes, duration_is_approximate,
                     heat_level, covered, stirring_instruction, tip,
                     expected_result, image_url, stage_title)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                """,
                (
                    recipe_id, step_number, step["instruction"], step["title"],
                    ingredient_use, ingredient_quantities,
                    None, False, None, None, None, None,
                    None, None, step["stage"],
                ),
            )

        cursor.execute(
            "UPDATE recipes SET ingredients=%s, preparation_method=%s, "
            "serving_suggestions=%s, substitution=%s, "
            "storage_instructions=%s, allergens=%s "
            "WHERE recipe_id=%s",
            (
                detail.get("ingredients"),
                "\n\n".join(
                    f"{step['stage']}:\n{step['instruction']}"
                    for step in steps
                ),
                detail.get("serve"),
                detail.get("allergens"),
                detail.get("serve"),
                (
                    re.search(r"Allergens:\s*([^.]+)", detail.get("allergens") or "", re.I)
                    .group(1).strip()
                    if re.search(r"Allergens:\s*([^.]+)", detail.get("allergens") or "", re.I)
                    else None
                ),
                recipe_id,
            ),
        )

        report["recipes"].append({
            "code": code,
            "recipe_id": recipe_id,
            "name": recipe["recipe_name"],
            "ingredients": len(ingredient_rows),
            "steps": len(steps),
        })

    connection.commit()
except Exception as error:
    connection.rollback()
    report["failed"].append({"reason": type(error).__name__, "message": str(error)})
    raise
finally:
    cursor.close()
    connection.close()

REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print("DETAIL ENRICHMENT COMPLETE")
print(json.dumps({
    "recipes": len(report["recipes"]),
    "ingredients": sum(item["ingredients"] for item in report["recipes"]),
    "steps": sum(item["steps"] for item in report["recipes"]),
    "failed": len(report["failed"]),
    "report": str(REPORT),
}, indent=2))
