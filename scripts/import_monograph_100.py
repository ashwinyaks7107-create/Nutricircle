import json
import os
import re
import sys
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv
from pypdf import PdfReader


ROOT = Path(__file.resolve() if False else Path(__file__).resolve()).parents[1]
load_dotenv(ROOT / ".env", override=True)

MASTER = ROOT / "datasets" / "indian_recipes_master_100.json"
DETAIL = ROOT / "datasets" / "indian_recipes_100.json"
PDF = Path(r"C:\Users\NISARGA\Downloads\Verified Dataset of 100 Authentic Indian Recipes (Complete Monograph IND-001 to IND-100).pdf")
REPORT = ROOT / "backups" / "monograph_import_report.json"
SOURCE_NAME = "Verified Dataset of 100 Authentic Indian Recipes (IND-001 to IND-100)"
SOURCE_URL = "file:///C:/Users/NISARGA/Downloads/Verified%20Dataset%20of%20100%20Authentic%20Indian%20Recipes%20%28Complete%20Monograph%20IND-001%20to%20IND-100%29.pdf"


def env(name, default=None):
    return os.getenv(name, default)


def normalize(value):
    value = (value or "").casefold()
    value = re.sub(r"\b(recipe|dish|curry|with|and|style)\b", " ", value)
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())


def decimal(value):
    if value is None:
        return None
    try:
        number = float(value)
        return number if number >= 0 else None
    except (TypeError, ValueError):
        return None


def diet_fields(diet):
    diet = diet or "Vegetarian"
    if diet == "Vegan":
        return True, "Vegan"
    if diet == "Egg-Based":
        return True, "Eggetarian"
    if diet == "Non-Vegetarian":
        return False, "Non-Vegetarian"
    return True, "Vegetarian"


def meal_category(name, category):
    text = f"{name} {category}".lower()
    if any(token in text for token in ("chai", "kaapi", "lassi", "panna", "solkadhi", "drink", "beverage", "rasam", "kadhi")):
        return "Drinks"
    if "breakfast" in text:
        return "Breakfast"
    if "snack" in text:
        return "Snacks"
    if "dinner" in text:
        return "Dinner"
    if "lunch" in text:
        return "Lunch"
    return "Other"


def food_type(name, category):
    text = f"{name} {category}".lower()
    return "Liquid" if any(token in text for token in (
        "chai", "kaapi", "lassi", "panna", "solkadhi", "drink", "beverage",
        "rasam", "kadhi", "curry", "stew",
    )) else "Solid"


def image_url(name, category):
    text = f"{name} {category}".lower()
    if any(token in text for token in ("chai", "kaapi", "lassi", "panna", "solkadhi", "drink", "beverage")):
        return "/static/images/recipes/drinks.svg"
    if any(token in text for token in ("snack", "vada", "dhokla", "thekua")):
        return "/static/images/recipes/snacks.svg"
    if any(token in text for token in ("breakfast", "dosa", "poha", "paratha")):
        return "/static/images/recipes/breakfast.svg"
    if "dinner" in text:
        return "/static/images/recipes/dinner.svg"
    if "lunch" in text:
        return "/static/images/recipes/light-meal.svg"
    return "/static/images/recipes/vegetarian.svg"


def pdf_blocks(text):
    pattern = re.compile(
        r"Record ID:\s*(IND-\d{3})(.*?)(?=Record ID:\s*IND-\d{3}|$)",
        re.S,
    )
    return {match.group(1): match.group(2) for match in pattern.finditer(text)}


def pdf_metadata(block):
    result = {}
    if not block:
        return result

    servings = re.search(r"Servings:\s*(.{0,180}?)(?:\n|$)", block, re.I)
    prep = re.search(r"Prep\s*(?:Time:\s*)?(\d+)\s*(?:min(?:utes)?|hours?)", block, re.I)
    cook = re.search(r"Cook\s*(?:Time:\s*)?(\d+)\s*(?:min(?:utes)?|hours?)", block, re.I)
    total = re.search(r"Total\s*(?:Time:\s*)?(\d+)\s*(?:min(?:utes)?|hours?)", block, re.I)
    nutrition = re.search(
        r"Estimated Nutrition[^:]*:\s*Energy:\s*([\d.]+)\s*kcal\s*\|\s*"
        r"Protein:\s*([\d.]+)\s*g\s*\|\s*Carbohydrates:\s*([\d.]+)\s*g\s*\|\s*"
        r"Total Fat:\s*([\d.]+)\s*g\s*\|\s*Dietary Fibre:\s*([\d.]+)\s*g",
        block,
        re.I,
    )
    storage = re.search(
        r"Serving, Storage & Shelf Life:\s*(.+?)(?=\nEstimated Nutrition|\nAllergens & Substitutions|$)",
        block,
        re.I | re.S,
    )
    allergens = re.search(
        r"Allergens & Substitutions:\s*Allergens:\s*(.+?)(?:\.\s*Substitutions:\s*(.+))?$",
        block,
        re.I | re.S,
    )

    if servings:
        result["servings_text"] = re.sub(r"\s+", " ", servings.group(1)).strip()
    if prep:
        result["prep"] = int(prep.group(1))
    if cook:
        result["cook"] = int(cook.group(1))
    if total:
        result["total"] = int(total.group(1))
    if nutrition:
        result["nutrition"] = [decimal(value) for value in nutrition.groups()]
    if storage:
        result["storage"] = re.sub(r"\s+", " ", storage.group(1)).strip()
    if allergens:
        result["allergens"] = re.sub(r"\s+", " ", allergens.group(1)).strip()
        if allergens.group(2):
            result["substitutions"] = re.sub(r"\s+", " ", allergens.group(2)).strip()
    return result


def parse_ingredients(detail):
    text = (detail or {}).get("ingredients") or ""
    text = re.sub(r"\nIngredient\s+Exact Quantity\s+Culinary Role & Preparation State\n?", "\n", text)
    quantity_pattern = re.compile(
        r"(?<![A-Za-z])(\d+(?:\.\d+)?)\s*(g|kg|ml|l|tsp|tbsp|cups?|pcs?|pieces?|cloves?|leaves?|sprigs?|pinches?|medium|small|large)\b",
        re.I,
    )
    rows = []
    for raw_line in text.splitlines():
        line = re.sub(r"\s+", " ", raw_line).strip()
        if not line:
            continue
        match = quantity_pattern.search(line)
        if not match:
            continue
        name = line[:match.start()].strip(" ,;&")
        if not name:
            continue
        if len(name) > 255:
            name = name[:255]
        value = decimal(match.group(1))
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
        quantity = re.sub(r"\s+", " ", line[match.start():]).strip()
        quantity = quantity.split(" (", 1)[0].strip()
        quantity = quantity[:255]
        preparation_note = line[match.end():].strip(" ;")
        if len(preparation_note) > 255:
            preparation_note = preparation_note[:255]
        rows.append({
            "name": name,
            "quantity": quantity,
            "value": value,
            "unit": unit,
            "note": preparation_note or None,
        })
    return rows


def parse_steps(detail):
    steps = []
    for stage_title, text in (
        ("Preparation instructions", (detail or {}).get("prep") or ""),
        ("Step-by-step cooking procedure", (detail or {}).get("cook") or ""),
    ):
        if not text:
            continue
        matches = list(re.finditer(r"(?:^|\n)\s*(\d+)\.\s*", text))
        if not matches:
            steps.append({"stage": stage_title, "title": stage_title, "instruction": re.sub(r"\s+", " ", text).strip()})
            continue
        for index, match in enumerate(matches):
            start = match.end()
            end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
            instruction = re.sub(r"\s+", " ", text[start:end]).strip(" \t\r\n.")
            if instruction:
                steps.append({
                    "stage": stage_title,
                    "title": stage_title if len(matches) == 1 else f"{stage_title} {match.group(1)}",
                    "instruction": instruction,
                })
    return steps


def ensure_columns(connection):
    cursor = connection.cursor()
    columns = {
        "recipes": [
            ("recipe_code", "VARCHAR(20)"),
            ("regional_name", "VARCHAR(255)"),
            ("region", "VARCHAR(100)"),
            ("dietary_classification", "VARCHAR(50)"),
            ("meal_type", "VARCHAR(100)"),
            ("prep_time_minutes", "INT"),
            ("cook_time_minutes", "INT"),
            ("total_time_minutes", "INT"),
            ("difficulty_level", "VARCHAR(30)"),
            ("calories_kcal", "DECIMAL(10,2)"),
            ("fiber_g", "DECIMAL(10,2)"),
            ("vitamins_minerals", "TEXT"),
            ("allergens", "VARCHAR(255)"),
            ("source_name", "VARCHAR(255)"),
            ("source_url", "TEXT"),
            ("nutrition_source", "VARCHAR(255)"),
            ("verification_status", "VARCHAR(255)"),
        ],
        "recipe_ingredients": [
            ("ingredient_order", "INT"),
            ("numeric_quantity", "DECIMAL(12,4)"),
            ("preparation_note", "TEXT"),
            ("is_estimated", "BOOLEAN NOT NULL DEFAULT FALSE"),
        ],
        "recipe_steps": [
            ("stage_title", "VARCHAR(255)"),
            ("ingredient_quantities", "TEXT"),
        ],
    }
    for table, table_columns in columns.items():
        for name, definition in table_columns:
            cursor.execute(
                "SELECT 1 FROM information_schema.columns "
                "WHERE table_schema=DATABASE() AND table_name=%s AND column_name=%s",
                (table, name),
            )
            if cursor.fetchone() is None:
                cursor.execute(f"ALTER TABLE `{table}` ADD COLUMN `{name}` {definition}")
    cursor.execute(
        "SELECT 1 FROM information_schema.statistics "
        "WHERE table_schema=DATABASE() AND table_name='recipes' AND index_name='uq_recipe_code'"
    )
    if cursor.fetchone() is None:
        cursor.execute("CREATE UNIQUE INDEX uq_recipe_code ON recipes (recipe_code)")
    cursor.close()


def main():
    master = json.loads(MASTER.read_text(encoding="utf-8"))
    details = json.loads(DETAIL.read_text(encoding="utf-8"))
    reader = PdfReader(str(PDF))
    pdf_text = "\n".join((page.extract_text() or "") for page in reader.pages)
    blocks = pdf_blocks(pdf_text)

    connection = mysql.connector.connect(
        host=env("MYSQL_HOST"),
        port=int(env("MYSQL_PORT", "3306")),
        user=env("MYSQL_USER"),
        password=env("MYSQL_PASSWORD"),
        database=env("MYSQL_DATABASE"),
        autocommit=False,
    )
    cursor = connection.cursor(dictionary=True)

    cursor.execute("SELECT COUNT(*) AS n FROM recipes")
    before_recipes = cursor.fetchone()["n"]
    cursor.execute("SELECT COUNT(*) AS n FROM recipe_ingredients")
    before_ingredients = cursor.fetchone()["n"]
    cursor.execute("SELECT COUNT(*) AS n FROM recipe_steps")
    before_steps = cursor.fetchone()["n"]
    cursor.execute("SELECT recipe_id, recipe_code, recipe_name FROM recipes")
    existing_rows = cursor.fetchall()

    existing_by_name = {}
    for row in existing_rows:
        existing_by_name.setdefault(normalize(row["recipe_name"]), []).append(row)

    report = {
        "source_pdf": str(PDF),
        "before": {
            "recipes": before_recipes,
            "ingredients": before_ingredients,
            "steps": before_steps,
        },
        "supplied": len(master),
        "new": [],
        "updated": [],
        "skipped": [],
        "uncertain": [],
        "failed": [],
        "missing_information": [],
    }

    try:
        ensure_columns(connection)
        cursor.execute("""
            CREATE TEMPORARY TABLE monograph_import_stage (
                record_id VARCHAR(20) PRIMARY KEY,
                recipe_name VARCHAR(255),
                action_name VARCHAR(20),
                recipe_id INT NULL
            )
        """)

        for record in master:
            record_id = record["id"]
            name = record["name"]
            detail = details.get(record_id.replace("IND-", ""), {})
            pdf_meta = pdf_metadata(blocks.get(record_id))
            nutrition = detail.get("nutrition") or pdf_meta.get("nutrition")
            calories = decimal(nutrition[0]) if nutrition else decimal(record["kcal"])
            protein = decimal(nutrition[1]) if nutrition else None
            carbohydrates = decimal(nutrition[2]) if nutrition else None
            fat = decimal(nutrition[3]) if nutrition else None
            fibre = decimal(nutrition[4]) if nutrition else None

            matches = existing_by_name.get(normalize(name), [])
            if len(matches) > 1:
                report["uncertain"].append({"id": record_id, "name": name, "matches": matches})
                continue
            if matches:
                recipe_id = matches[0]["recipe_id"]
                action = "updated"
                report["updated"].append({"id": record_id, "recipe_id": recipe_id, "name": name})
            else:
                action = "new"
                cursor.execute(
                    """
                    INSERT INTO recipes (recipe_name) VALUES (%s)
                    """,
                    (name,),
                )
                recipe_id = cursor.lastrowid
                report["new"].append({"id": record_id, "recipe_id": recipe_id, "name": name})

            is_vegetarian, dietary_category = diet_fields(record["diet"])
            meal_category_value = meal_category(name, record["category"])
            food_type_value = food_type(name, record["category"])
            prep = pdf_meta.get("prep")
            cook = pdf_meta.get("cook")
            total = pdf_meta.get("total")
            servings_text = pdf_meta.get("servings_text")
            serving_count_match = re.search(r"(\d+)\s+servings?", servings_text or "", re.I)
            if not serving_count_match:
                serving_count_match = re.search(r"(\d+)\s+servings?", detail.get("servings") or "", re.I)
            servings = int(serving_count_match.group(1)) if serving_count_match else None
            description = f"Verified {record['zone']} Indian recipe {record_id}."
            if detail.get("serve"):
                serving_suggestions = re.sub(r"\s+", " ", detail["serve"]).strip()
            else:
                serving_suggestions = None
            storage = pdf_meta.get("storage")
            if not storage and servings_text:
                storage = None
            allergens = pdf_meta.get("allergens")
            substitutions = pdf_meta.get("substitutions")
            substitution_text = (
                f"Allergens: {allergens}. Substitutions: {substitutions}"
                if allergens and substitutions
                else (f"Allergens: {allergens}" if allergens else substitutions)
            )
            nutrition_notes = (
                "Estimated via ICMR-NIN IFCT; supplied monograph nutrition values."
                if nutrition
                else "Nutrition values are missing in the supplied master record."
            )

            cursor.execute(
                """
                UPDATE recipes SET
                    recipe_code=%s, category=%s, regional_name=%s, region=%s,
                    description=%s, cuisine_type=%s, meal_category=%s,
                    dietary_category=%s, dietary_classification=%s,
                    meal_type=%s, is_vegetarian=%s, food_type=%s,
                    preparation_time=%s, cooking_time=%s,
                    prep_time_minutes=%s, cook_time_minutes=%s,
                    total_time_minutes=%s, servings=%s,
                    calories_per_serving=%s, calories_kcal=%s,
                    protein_g=%s, carbohydrates_g=%s, fat_g=%s, fiber_g=%s,
                    nutrition_is_estimated=TRUE, nutrition_notes=%s,
                    serving_suggestions=%s, storage_instructions=%s,
                    allergens=%s, substitution=%s,
                    source_name=%s, source_url=%s, nutrition_source=%s,
                    verification_status=%s, image_url=%s,
                    difficulty='Easy', difficulty_level='Easy'
                WHERE recipe_id=%s
                """,
                (
                    record_id, record["category"], record["zone"], record["zone"],
                    description, record["zone"], meal_category_value,
                    dietary_category, dietary_category, record["category"],
                    is_vegetarian, food_type_value,
                    prep, cook, prep, cook, total, servings,
                    calories, calories, protein, carbohydrates, fat, fibre,
                    nutrition_notes, serving_suggestions, storage,
                    allergens, substitution_text,
                    SOURCE_NAME, SOURCE_URL,
                    "ICMR-NIN IFCT",
                    "Verified monograph - estimated nutrition where indicated",
                    image_url(name, record["category"]), recipe_id,
                ),
            )

            cursor.execute("DELETE FROM recipe_ingredients WHERE recipe_id=%s", (recipe_id,))
            ingredient_rows = parse_ingredients(detail)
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
                        ingredient["note"], False,
                    ),
                )

            cursor.execute("DELETE FROM recipe_steps WHERE recipe_id=%s", (recipe_id,))
            steps = parse_steps(detail)
            for step_number, step in enumerate(steps, 1):
                cursor.execute(
                    """
                    INSERT INTO recipe_steps
                        (recipe_id, step_number, instruction, title,
                         ingredient_use, duration_minutes,
                         duration_is_approximate, heat_level, covered,
                         stirring_instruction, tip, expected_result,
                         image_url, stage_title)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    """,
                    (
                        recipe_id, step_number, step["instruction"], step["title"],
                        None, None, False, None, None, None, None, None,
                        None, step["stage"],
                    ),
                )

            cursor.execute("DELETE FROM recipe_sources WHERE recipe_id=%s", (recipe_id,))
            cursor.execute(
                """
                INSERT INTO recipe_sources
                    (recipe_id, source_name, source_url, source_role, source_notes)
                VALUES (%s,%s,%s,%s,%s)
                """,
                (
                    recipe_id, SOURCE_NAME, SOURCE_URL,
                    "Verified monograph",
                    f"{record_id} | Reference standard: ICMR-NIN Indian Food Composition Tables (IFCT)",
                ),
            )

            missing = []
            if not detail:
                missing.append("complete ingredient list")
                missing.append("preparation and cooking instructions")
                missing.append("serving and storage details")
            if not nutrition:
                missing.append("complete nutrition values")
            if missing:
                report["missing_information"].append({
                    "id": record_id,
                    "name": name,
                    "missing": missing,
                })

            cursor.execute(
                "INSERT INTO monograph_import_stage (record_id, recipe_name, action_name, recipe_id) "
                "VALUES (%s,%s,%s,%s)",
                (record_id, name, action, recipe_id),
            )

        connection.commit()
        cursor.execute("SELECT COUNT(*) AS n FROM monograph_import_stage")
        staged = cursor.fetchone()["n"]

        cursor.execute("SELECT COUNT(*) AS n FROM recipes")
        report["after"] = {"recipes": cursor.fetchone()["n"]}
        cursor.execute("SELECT COUNT(*) AS n FROM recipe_ingredients")
        report["after"]["ingredients"] = cursor.fetchone()["n"]
        cursor.execute("SELECT COUNT(*) AS n FROM recipe_steps")
        report["after"]["steps"] = cursor.fetchone()["n"]
        cursor.execute("SELECT COUNT(*) AS n FROM recipe_sources WHERE source_name=%s", (SOURCE_NAME,))
        report["after"]["monograph_sources"] = cursor.fetchone()["n"]
        report["staged_records"] = staged
        report["failed"] = []
    except Exception as error:
        connection.rollback()
        report["failed"].append({"error": type(error).__name__, "message": str(error)})
        raise
    finally:
        cursor.close()
        connection.close()

    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("MONOGRAPH IMPORT COMPLETE")
    print(json.dumps({
        "before": report["before"],
        "after": report["after"],
        "supplied": report["supplied"],
        "new": len(report["new"]),
        "updated": len(report["updated"]),
        "uncertain": len(report["uncertain"]),
        "missing_information": len(report["missing_information"]),
        "failed": len(report["failed"]),
        "report": str(REPORT),
    }, indent=2))


if __name__ == "__main__":
    main()
