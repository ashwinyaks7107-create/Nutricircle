import csv
import io
import re
import sys
from decimal import Decimal
from pathlib import Path

from dotenv import load_dotenv
from openpyxl import load_workbook


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env", override=True)

from app import create_app
from app.db import fetch_all, fetch_one


WORKBOOK = Path(r"C:\MySQLData\nutitional values.xlsx")
REPORT_PATH = ROOT / "backups" / "supplied_dataset_mapping_report.json"


def sheet_records(workbook, sheet_name):
    sheet = workbook[sheet_name]
    raw_rows = list(sheet.iter_rows(values_only=True))
    if len(raw_rows) == 1 and raw_rows[0] and isinstance(raw_rows[0][0], str) and "\n" in raw_rows[0][0]:
        rows = list(csv.reader(io.StringIO(raw_rows[0][0]), strict=False))
        if not rows:
            return [], []
        headers = [value.strip() for value in rows[0]]
        records = []
        for values in rows[1:]:
            if not any(values):
                continue
            padded = values + [""] * max(0, len(headers) - len(values))
            records.append(dict(zip(headers, padded[:len(headers)])))
        return headers, records

    parsed_rows = []
    for row in sheet.iter_rows(values_only=True):
        values = ["" if value is None else str(value) for value in row]
        line = ",".join(values)
        parsed = next(csv.reader(io.StringIO(line), strict=False), [])
        parsed_rows.append([value.strip() for value in parsed])
    if not parsed_rows:
        return [], []
    headers = parsed_rows[0]
    records = []
    for values in parsed_rows[1:]:
        if not any(values):
            continue
        padded = values + [""] * max(0, len(headers) - len(values))
        records.append(dict(zip(headers, padded[:len(headers)])))
    return headers, records


def decimal_or_none(value):
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        return Decimal(text)
    except Exception:
        return None


def integer_or_none(value):
    number = decimal_or_none(value)
    return int(number) if number is not None else None


def extract_ingredient(text, quantity_value):
    text = text.strip()
    if quantity_value is None:
        return text, None, None, False

    units = (
        "tablespoons", "tablespoon", "tbsp", "teaspoons", "teaspoon", "tsp",
        "cups", "cup", "grams", "gram", "ml", "kg", "kg.", "inch", "cloves",
        "clove", "slices", "slice", "bunch", "bunches", "pieces", "piece",
        "leaves", "leaf", "ball sized", "boxes", "box",
    )
    lowered = text.lower()
    found = next((unit for unit in units if lowered.startswith(unit) or
                  re.search(r"^\s*(?:[\d./¼½¾⅓⅔⅛]+)\s+" + re.escape(unit) + r"\b", lowered)), None)
    if not found:
        match = re.match(
            r"^\s*(?:[\d]+(?:[.-][\d]+)?|[¼½¾⅓⅔⅛])(?:\s*-\s*[\d]+)?(?:\s*/\s*[\d]+)?\s+([A-Za-z]+)\b",
            text,
        )
        found = match.group(1).lower() if match else None
    if found:
        pattern = r"^\s*(?:[\d./¼½¾⅓⅔⅛]+(?:\s*-\s*[\d]+)?(?:\s*/\s*[\d]+)?\s+)(" + re.escape(found) + r")\b\s*"
        remainder = re.sub(pattern, "", text, flags=re.I)
        return remainder.strip(" ,"), found, text[len(text) - len(remainder):].strip() or None, False

    match = re.match(r"^\s*(?:[\d./¼½¾⅓⅔⅛]+(?:\s*-\s*[\d]+)?(?:\s*/\s*[\d]+)?\s+)(.+)$", text)
    if match:
        remainder = match.group(1).strip()
        return remainder, None, None, False
    return text, None, None, False


def execute(db, sql, params=None):
    cursor = db.execute(sql, params)
    cursor.close()


def ensure_columns(db):
    db.execute("SET FOREIGN_KEY_CHECKS=1").close()

    add_columns = {
        "foods": [
            ("food_code", "VARCHAR(20)"),
            ("regional_name", "VARCHAR(255)"),
            ("botanical_name", "VARCHAR(255)"),
            ("serving_size_g", "DECIMAL(10,2)"),
            ("calories_per_serving", "DECIMAL(10,2)"),
            ("water_content_g", "DECIMAL(10,2)"),
            ("source_name", "VARCHAR(255)"),
            ("source_url", "TEXT"),
            ("verification_status", "VARCHAR(255)"),
            ("usda_fdc_id", "VARCHAR(30)"),
            ("usda_description", "TEXT"),
            ("match_type", "VARCHAR(30)"),
            ("serving_description", "VARCHAR(255)"),
        ],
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
            ("total_calories_kcal", "DECIMAL(10,2)"),
            ("total_protein_g", "DECIMAL(10,2)"),
            ("total_fat_g", "DECIMAL(10,2)"),
            ("total_carb_g", "DECIMAL(10,2)"),
            ("total_fibre_g", "DECIMAL(10,2)"),
            ("nutrition_notes", "TEXT"),
            ("sodium_mg", "DECIMAL(10,2)"),
            ("potassium_mg", "DECIMAL(10,2)"),
            ("vitamin_c_mg", "DECIMAL(10,2)"),
            ("vitamin_a_ug", "DECIMAL(10,2)"),
            ("folate_ug", "DECIMAL(10,2)"),
            ("vitamin_b12_ug", "DECIMAL(10,2)"),
            ("calcium_mg", "DECIMAL(10,2)"),
            ("iron_mg", "DECIMAL(10,2)"),
            ("zinc_mg", "DECIMAL(10,2)"),
        ],
    }
    for table, columns in add_columns.items():
        for name, definition in columns:
            cursor = db.execute(
                "SELECT 1 FROM information_schema.columns "
                "WHERE table_schema=DATABASE() AND table_name=%s AND column_name=%s",
                (table, name),
            )
            exists = cursor.fetchone()
            cursor.close()
            if not exists:
                execute(db, f"ALTER TABLE `{table}` ADD COLUMN `{name}` {definition}")

    cursor = db.execute(
        "SELECT 1 FROM information_schema.statistics "
        "WHERE table_schema=DATABASE() AND table_name='foods' AND index_name='uq_food_code'"
    )
    index_exists = cursor.fetchone()
    cursor.close()
    if not index_exists:
        execute(db, "CREATE UNIQUE INDEX uq_food_code ON foods (food_code)")


def main():
    workbook = load_workbook(WORKBOOK, read_only=True, data_only=True)
    supplied = {}
    supplied["foods_headers"], supplied["foods"] = sheet_records(workbook, "foods")
    supplied["nutrition_headers"], supplied["nutrition"] = sheet_records(workbook, "rec with nutfac")
    supplied["recipe_headers"], supplied["recipes"] = sheet_records(workbook, "brefast recipes")
    supplied["ingredient_headers"], supplied["ingredients"] = sheet_records(workbook, "bf ingredients")
    supplied["step_headers"], supplied["steps"] = sheet_records(workbook, "bf cooksteps")

    nutrition_by_id = {row["recipe_id"]: row for row in supplied["nutrition"]}
    ingredient_rows = {}
    for row in supplied["ingredients"]:
        ingredient_rows.setdefault(row["recipe_id"], []).append(row)
    step_rows = {}
    for row in supplied["steps"]:
        step_rows.setdefault(row["recipe_id"], []).append(row)

    report = {
        "source": str(WORKBOOK),
        "sheets": {
            "foods": {"records": len(supplied["foods"]), "columns": supplied["foods_headers"]},
            "recipes": {"records": len(supplied["recipes"]), "columns": supplied["recipe_headers"]},
            "ingredients": {"records": len(supplied["ingredients"]), "columns": supplied["ingredient_headers"]},
            "steps": {"records": len(supplied["steps"]), "columns": supplied["step_headers"]},
            "nutrition": {"records": len(supplied["nutrition"]), "columns": supplied["nutrition_headers"]},
        },
        "rejected": [],
        "require_verification": [],
    }

    for row in supplied["foods"]:
        if not row.get("food_id") or not row.get("food_name"):
            report["rejected"].append({"type": "food", "row": row, "reason": "missing food_id or food_name"})
    for row in supplied["recipes"]:
        if not row.get("recipe_id") or not row.get("recipe_name"):
            report["rejected"].append({"type": "recipe", "row": row, "reason": "missing recipe_id or recipe_name"})
        if row["recipe_id"] not in ingredient_rows:
            report["rejected"].append({"type": "recipe", "row": row, "reason": "missing ingredients"})
        if row["recipe_id"] not in step_rows:
            report["rejected"].append({"type": "recipe", "row": row, "reason": "missing cooking steps"})

    app = create_app()
    with app.app_context():
        db = app.extensions["db"] if "db" in app.extensions else None
        from app.db import get_db
        db = get_db()
        ensure_columns(db)

        category_ids = {}
        for category_name in sorted({row["category"] for row in supplied["foods"] if row.get("category")}):
            cursor = db.execute(
                "SELECT category_id FROM food_categories WHERE category_name=%s",
                (category_name,),
            )
            found = cursor.fetchone()
            cursor.close()
            if found:
                category_id = found[0] if not isinstance(found, dict) else found["category_id"]
            else:
                cursor = db.execute(
                    "INSERT INTO food_categories (category_name, normalized_name) VALUES (%s,%s)",
                    (category_name, category_name.lower()),
                )
                category_id = cursor.lastrowid
                cursor.close()
            category_ids[category_name] = category_id

        old_foods = fetch_all("SELECT food_id, food_name FROM foods")
        old_food_by_name = {row["food_name"].casefold(): row["food_id"] for row in old_foods}
        supplied_food_ids = set()
        for row in supplied["foods"]:
            if not row.get("food_id") or not row.get("food_name"):
                continue
            food_id = old_food_by_name.get(row["food_name"].casefold())
            category_id = category_ids[row["category"]]
            params = (
                category_id,
                row["food_name"],
                row.get("regional_name"),
                row.get("botanical_name"),
                decimal_or_none(row.get("serving_size_g")),
                decimal_or_none(row.get("calories_per_serving")),
                decimal_or_none(row.get("energy_kcal_per_100g")),
                decimal_or_none(row.get("protein_g_per_100g")),
                decimal_or_none(row.get("carbohydrate_g_per_100g")),
                decimal_or_none(row.get("total_fat_g_per_100g")),
                decimal_or_none(row.get("fibre_g_per_100g")),
                decimal_or_none(row.get("sugars_g_per_100g")),
                decimal_or_none(row.get("water_g_per_100g")),
                row.get("source_name"),
                row.get("source_url"),
                row.get("data_verification_status"),
                row["food_id"],
            )
            if food_id:
                execute(db,
                    """UPDATE foods SET category_id=%s, food_name=%s, regional_name=%s,
                    botanical_name=%s, serving_size_g=%s, calories_per_serving=%s,
                    calories_kcal=%s, protein_g=%s, carbohydrates_g=%s, fat_g=%s, fiber_g=%s,
                    sugar_g=%s, water_content_g=%s, source_name=%s, source_url=%s,
                    verification_status=%s, food_code=%s, usda_fdc_id=%s,
                    usda_description=%s, match_type=%s, serving_description=%s
                    WHERE food_id=%s""",
                    (params[0], params[1], params[2], params[3], params[4], params[5],
                     params[6], params[7], params[8], params[9], params[10], params[11],
                     params[12], params[13], params[14], params[15], row["food_id"],
                     row.get("usda_fdc_id"), row.get("usda_description"), row.get("match_type"),
                     row.get("serving_description"), food_id),
                )
            else:
                cursor = db.execute(
                    """INSERT INTO foods (food_code, category_id, food_name, regional_name,
                    botanical_name, serving_size_g, calories_per_serving, calories_kcal,
                    protein_g, carbohydrates_g, fat_g, fiber_g, sugar_g, water_content_g,
                    source_name, source_url, verification_status, usda_fdc_id, usda_description,
                    match_type, serving_description)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (row["food_id"], category_id, row["food_name"], row.get("regional_name"),
                     row.get("botanical_name"), decimal_or_none(row.get("serving_size_g")),
                     decimal_or_none(row.get("calories_per_serving")),
                     decimal_or_none(row.get("energy_kcal_per_100g")),
                     decimal_or_none(row.get("protein_g_per_100g")),
                     decimal_or_none(row.get("carbohydrate_g_per_100g")),
                     decimal_or_none(row.get("total_fat_g_per_100g")),
                     decimal_or_none(row.get("fibre_g_per_100g")),
                     decimal_or_none(row.get("sugars_g_per_100g")),
                     decimal_or_none(row.get("water_g_per_100g")),
                     row.get("source_name"), row.get("source_url"),
                     row.get("data_verification_status"), row.get("usda_fdc_id"),
                     row.get("usda_description"), row.get("match_type"),
                     row.get("serving_description")),
                )
                food_id = cursor.lastrowid
                cursor.close()
            supplied_food_ids.add(food_id)

        execute(db, "UPDATE tracker_entries SET food_id=NULL WHERE food_id IS NOT NULL "
                    "AND food_id NOT IN (" + ",".join(["%s"] * len(supplied_food_ids)) + ")",
                    tuple(supplied_food_ids) if supplied_food_ids else ())
        execute(db, "DELETE FROM foods WHERE food_id NOT IN (" +
                    ",".join(["%s"] * len(supplied_food_ids)) + ")",
                    tuple(supplied_food_ids) if supplied_food_ids else ())

        old_recipes = fetch_all("SELECT recipe_id, recipe_name FROM recipes")
        old_recipe_by_name = {row["recipe_name"].casefold(): row["recipe_id"] for row in old_recipes}
        kept_recipe_ids = set()

        for row in supplied["recipes"]:
            recipe_id = old_recipe_by_name.get(row["recipe_name"].casefold())
            nutrition = nutrition_by_id.get(row["recipe_id"], {})
            macro = (
                decimal_or_none(nutrition.get("per_serving_kcal")),
                decimal_or_none(nutrition.get("per_serving_protein_g")),
                decimal_or_none(nutrition.get("per_serving_carb_g")),
                decimal_or_none(nutrition.get("per_serving_fat_g")),
                decimal_or_none(nutrition.get("per_serving_fibre_g")),
            )
            estimated = "estimate" in str(nutrition.get("status", "")).lower() or \
                        "partial" in str(nutrition.get("status", "")).lower() or \
                        not all(value is not None for value in macro)
            notes = nutrition.get("status", "")
            if nutrition.get("excluded_lines"):
                notes = (notes + " | Excluded/unquantified: " + nutrition["excluded_lines"]).strip(" |")
            prep = integer_or_none(row.get("prep_time_min"))
            cook = integer_or_none(row.get("cook_time_min"))
            total = integer_or_none(row.get("total_time_min"))
            params = (
                row["recipe_id"], row["recipe_name"], row.get("description"),
                row["category"], row.get("source_name"), row.get("source_url"),
                integer_or_none(row.get("servings")), prep, cook, total,
                macro[0], macro[1], macro[2], macro[3], macro[4],
                estimated, notes,
            )
            if recipe_id:
                execute(db,
                    """UPDATE recipes SET recipe_code=%s, recipe_name=%s, category=%s,
                    description=%s, regional_name=NULL, region=NULL,
                    ingredients=NULL, preparation_method=NULL, cooking_variation=NULL,
                    substitution=NULL, benefits=NULL, image_url=NULL,
                    dietary_classification='Vegetarian', meal_type=%s, meal_category='Breakfast',
                    dietary_category='Vegetarian', is_vegetarian=TRUE, servings=%s,
                    preparation_time=%s, cooking_time=%s, prep_time_minutes=%s,
                    cook_time_minutes=%s, total_time_minutes=%s, difficulty='Easy',
                    difficulty_level='Easy', calories_per_serving=%s, protein_g=%s,
                    carbohydrates_g=%s, fat_g=%s, fiber_g=%s, calories_kcal=%s,
                    nutrition_is_estimated=%s, nutrition_notes=%s,
                    source_name=%s, source_url=%s, nutrition_source=%s,
                    verification_status=%s
                    WHERE recipe_id=%s""",
                    (params[0], params[1], params[3], params[2], row["category"],
                     params[6], params[7], params[8], params[7], params[8], params[9],
                     params[10], params[11], params[12], params[13], params[14],
                     params[10], params[15], params[16], row.get("source_name"),
                     row.get("source_url"), "rec with nutfac",
                     row.get("verification_status"), recipe_id),
                )
            else:
                cursor = db.execute(
                    """INSERT INTO recipes (recipe_code, recipe_name, category, description,
                    dietary_classification, meal_type, meal_category, dietary_category,
                    is_vegetarian, servings, preparation_time, cooking_time,
                    prep_time_minutes, cook_time_minutes, total_time_minutes,
                    difficulty, difficulty_level, calories_per_serving, protein_g,
                    carbohydrates_g, fat_g, fiber_g, calories_kcal,
                    nutrition_is_estimated, nutrition_notes, source_name, source_url,
                    nutrition_source, verification_status)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (row["recipe_id"], row["recipe_name"], row["category"],
                     row.get("description"), "Vegetarian", row["category"], "Breakfast",
                     "Vegetarian", True, integer_or_none(row.get("servings")),
                     prep, cook, prep, cook, total, "Easy", "Easy",
                     macro[0], macro[1], macro[2], macro[3], macro[4], macro[0],
                     estimated, notes, row.get("source_name"), row.get("source_url"),
                     "rec with nutfac", row.get("verification_status")),
                )
                recipe_id = cursor.lastrowid
                cursor.close()
            kept_recipe_ids.add(recipe_id)

            vitamins_minerals = "; ".join(
                f"{label}: {value}" for label, value in (
                    ("Calcium", nutrition.get("recipe_total_calcium_mg")),
                    ("Iron", nutrition.get("recipe_total_iron_mg")),
                    ("Potassium", nutrition.get("recipe_total_potassium_mg")),
                    ("Sodium", nutrition.get("recipe_total_sodium_mg")),
                    ("Vitamin C", nutrition.get("recipe_total_vitC_mg")),
                    ("Vitamin A", nutrition.get("recipe_total_vitA_ug_RAE")),
                    ("Folate", nutrition.get("recipe_total_folate_ug")),
                    ("Vitamin B12", nutrition.get("recipe_total_vitB12_ug")),
                    ("Zinc", nutrition.get("recipe_total_zinc_mg")),
                )
                if value not in (None, "")
            )
            execute(db,
                """UPDATE recipes SET vitamins_minerals=%s,
                total_calories_kcal=%s, total_protein_g=%s, total_fat_g=%s,
                total_carb_g=%s, total_fibre_g=%s,
                sodium_mg=%s, potassium_mg=%s, vitamin_c_mg=%s,
                vitamin_a_ug=%s, folate_ug=%s, vitamin_b12_ug=%s,
                calcium_mg=%s, iron_mg=%s, zinc_mg=%s
                WHERE recipe_id=%s""",
                (vitamins_minerals or None,
                 decimal_or_none(nutrition.get("recipe_total_kcal")),
                 decimal_or_none(nutrition.get("recipe_total_protein_g")),
                 decimal_or_none(nutrition.get("recipe_total_fat_g")),
                 decimal_or_none(nutrition.get("recipe_total_carb_g")),
                 decimal_or_none(nutrition.get("recipe_total_fibre_g")),
                 decimal_or_none(nutrition.get("per_serving_sodium_mg")),
                 decimal_or_none(nutrition.get("per_serving_potassium_mg")),
                 decimal_or_none(nutrition.get("per_serving_vitC_mg")),
                 decimal_or_none(nutrition.get("per_serving_vitA_ug_RAE")),
                 decimal_or_none(nutrition.get("per_serving_folate_ug")),
                 decimal_or_none(nutrition.get("per_serving_vitB12_ug")),
                 decimal_or_none(nutrition.get("per_serving_calcium_mg")),
                 decimal_or_none(nutrition.get("per_serving_iron_mg")),
                 decimal_or_none(nutrition.get("per_serving_zinc_mg")),
                 recipe_id),
            )

            execute(db, "DELETE FROM recipe_ingredients WHERE recipe_id=%s", (recipe_id,))
            for ingredient in ingredient_rows.get(row["recipe_id"], []):
                quantity_value = decimal_or_none(ingredient.get("quantity_parsed"))
                ingredient_name, unit, preparation_note, approximate = extract_ingredient(
                    ingredient["ingredient_text"], quantity_value
                )
                line_no = integer_or_none(ingredient.get("line_no"))
                execute(db,
                    """INSERT INTO recipe_ingredients
                    (recipe_id, ingredient_name, quantity, quantity_value, unit,
                     metric_equivalent, quantity_is_approximate)
                    VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                    (recipe_id, ingredient_name, ingredient["ingredient_text"],
                     quantity_value, unit, None, approximate or quantity_value is None),
                )

            execute(db, "DELETE FROM recipe_steps WHERE recipe_id=%s", (recipe_id,))
            for step in step_rows.get(row["recipe_id"], []):
                execute(db,
                    """INSERT INTO recipe_steps
                    (recipe_id, step_number, instruction, title, ingredient_use,
                     duration_minutes, duration_is_approximate, heat_level, covered,
                     stirring_instruction, tip, expected_result)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (recipe_id, integer_or_none(step["step_no"]), step["instruction"],
                     None, None, None, False, None, None, None, None, None),
                )

            execute(db, "DELETE FROM recipe_sources WHERE recipe_id=%s", (recipe_id,))
            if row.get("source_name") or row.get("source_url"):
                execute(db,
                    """INSERT INTO recipe_sources
                    (recipe_id, source_name, source_url, source_role, source_notes)
                    VALUES (%s,%s,%s,%s,%s)""",
                    (recipe_id, row.get("source_name") or "Source not recorded",
                     row.get("source_url"), "Primary source",
                     "Imported from the supplied nutrition workbook"),
                )

        if kept_recipe_ids:
            execute(db, "DELETE FROM recipes WHERE recipe_id NOT IN (" +
                        ",".join(["%s"] * len(kept_recipe_ids)) + ")",
                        tuple(kept_recipe_ids))

        db.commit()

    report["imported"] = {
        "foods": len(supplied["foods"]),
        "recipes": len(supplied["recipes"]),
        "ingredients": len(supplied["ingredients"]),
        "steps": len(supplied["steps"]),
    }
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(__import__("json").dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("IMPORT COMPLETE")
    print(f"Report: {REPORT_PATH}")
    print(f"Foods: {len(supplied['foods'])}")
    print(f"Recipes: {len(supplied['recipes'])}")
    print(f"Ingredients: {len(supplied['ingredients'])}")
    print(f"Steps: {len(supplied['steps'])}")


if __name__ == "__main__":
    main()
