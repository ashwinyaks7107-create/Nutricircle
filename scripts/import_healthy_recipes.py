import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env", override=True)

from app.config import Config

DATASETS = (
    ("healthy_desserts.json", "Healthy Desserts", "Desserts", "Solid"),
    ("healthy_snacks.json", "Healthy Snacks", "Snacks", "Solid"),
    ("healthy_drinks.json", "Healthy Drinks", "Drinks", "Liquid"),
    ("healthy_dinner.json", "Healthy Dinner", "Dinner", "Solid"),
)
NUTRITION_FIELDS = (
    "calories_kcal",
    "protein_g",
    "carbohydrates_g",
    "fat_g",
    "fibre_g",
)


def _decimal(value, field):
    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(f"{field} must be numeric.") from None
    if not number.is_finite() or number < 0:
        raise ValueError(f"{field} must be a finite, non-negative number.")
    return number


def _canonical_name(value):
    value = str(value or "").casefold()
    value = re.sub(r"\([^)]*\)", " ", value)
    value = re.sub(r"[^a-z0-9]+", " ", value).strip()
    return re.sub(r"\s+recipe$", "", value).strip()


def _is_explicitly_omitted(ingredient):
    quantity = _quantity_value(ingredient["quantity"])
    preparation = str(ingredient.get("preparation") or "").casefold()
    return quantity == 0 and "omit" in preparation


def _validate_recipe(recipe, source_name):
    required = (
        "recipe_id",
        "name",
        "alternative_name",
        "region",
        "category",
        "dietary_classification",
        "description",
        "servings",
        "prep_time_min",
        "cook_time_min",
        "total_time_min",
        "difficulty",
        "ingredients",
        "steps",
        "nutrition_per_serving_estimate",
        "recipe_source_name",
        "nutrition_data_source",
        "verification_status",
    )
    missing = [key for key in required if recipe.get(key) in (None, "")]
    if missing:
        raise ValueError(
            f"{source_name}: {recipe.get('recipe_id', 'unknown')} is missing "
            + ", ".join(missing)
        )
    if not isinstance(recipe["ingredients"], list) or not recipe["ingredients"]:
        raise ValueError(f"{source_name}: {recipe['recipe_id']} has no ingredients.")
    for index, ingredient in enumerate(recipe["ingredients"], 1):
        if not isinstance(ingredient, dict):
            raise ValueError(
                f"{source_name}: {recipe['recipe_id']} ingredient {index} is not an object."
            )
        if not str(ingredient.get("name") or "").strip():
            raise ValueError(
                f"{source_name}: {recipe['recipe_id']} ingredient {index} has no name."
            )
        if ingredient.get("quantity") in (None, ""):
            raise ValueError(
                f"{source_name}: {recipe['recipe_id']} ingredient {index} has no quantity."
            )
        if not str(ingredient.get("unit") or "").strip():
            raise ValueError(
                f"{source_name}: {recipe['recipe_id']} ingredient {index} has no unit."
            )
        if len(ingredient["name"]) > 255 or len(str(ingredient["unit"])) > 32:
            raise ValueError(
                f"{source_name}: {recipe['recipe_id']} ingredient {index} exceeds a database field limit."
            )
        quantity_value = _quantity_value(ingredient["quantity"])
        if quantity_value is not None and (
            quantity_value < 0
            or (quantity_value == 0 and not _is_explicitly_omitted(ingredient))
        ):
            raise ValueError(
                f"{source_name}: {recipe['recipe_id']} ingredient {index} has non-positive quantity."
            )

    steps = recipe["steps"]
    if not isinstance(steps, list) or not steps:
        raise ValueError(f"{source_name}: {recipe['recipe_id']} has no cooking steps.")
    step_numbers = []
    for step in steps:
        if not isinstance(step, dict):
            raise ValueError(
                f"{source_name}: {recipe['recipe_id']} contains a malformed step."
            )
        step_numbers.append(step.get("step"))
        for key in ("action", "ingredients", "utensil", "flame", "expected_result"):
            if not str(step.get(key) or "").strip():
                raise ValueError(
                    f"{source_name}: {recipe['recipe_id']} step {step.get('step')} "
                    f"is missing {key}."
                )
        if step.get("duration_min") is None or int(step["duration_min"]) < 0:
            raise ValueError(
                f"{source_name}: {recipe['recipe_id']} step {step.get('step')} has invalid duration."
            )
        if len(str(step["flame"])) > 64 or len(str(step["utensil"])) > 255:
            raise ValueError(
                f"{source_name}: {recipe['recipe_id']} step {step.get('step')} exceeds a database field limit."
            )
    if step_numbers != list(range(1, len(steps) + 1)):
        raise ValueError(
            f"{source_name}: {recipe['recipe_id']} step numbers are not sequential."
        )

    nutrition = recipe["nutrition_per_serving_estimate"]
    for field in NUTRITION_FIELDS:
        if field not in nutrition:
            raise ValueError(
                f"{source_name}: {recipe['recipe_id']} is missing {field}."
            )
        _decimal(nutrition[field], field)

    if int(recipe["servings"]) <= 0:
        raise ValueError(f"{source_name}: {recipe['recipe_id']} has invalid servings.")
    prep = int(recipe["prep_time_min"])
    cook = int(recipe["cook_time_min"])
    total = int(recipe["total_time_min"])
    if min(prep, cook, total) < 0 or prep + cook != total:
        raise ValueError(
            f"{source_name}: {recipe['recipe_id']} has inconsistent preparation times."
        )
    if len(recipe["name"]) > 255 or len(str(recipe["alternative_name"])) > 255:
        raise ValueError(f"{source_name}: {recipe['recipe_id']} name is too long.")
    if len(str(recipe["region"])) > 100:
        raise ValueError(f"{source_name}: {recipe['recipe_id']} region is too long.")
    if len(_allergen_text(recipe.get("allergens"))) > 255:
        raise ValueError(f"{source_name}: {recipe['recipe_id']} allergen list is too long.")
    if len(str(recipe["recipe_source_name"])) > 255:
        raise ValueError(f"{source_name}: {recipe['recipe_id']} source name is too long.")
    if len(str(recipe["nutrition_data_source"])) > 255:
        raise ValueError(f"{source_name}: {recipe['recipe_id']} nutrition source is too long.")


def _allergen_text(value):
    if isinstance(value, (list, tuple)):
        return ", ".join(str(item).strip() for item in value if str(item).strip())
    return str(value or "").strip()


def load_recipes(data_dir=ROOT / "datasets"):
    recipes = []
    seen_codes = set()
    seen_names = set()
    for filename, category, meal_category, food_type in DATASETS:
        path = Path(data_dir) / filename
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(data, list):
            raise ValueError(f"{path} must contain a JSON array.")
        for recipe in data:
            _validate_recipe(recipe, filename)
            code = str(recipe["recipe_id"]).strip().upper()
            name = _canonical_name(recipe["name"])
            if code in seen_codes:
                raise ValueError(f"Duplicate supplied recipe ID: {code}")
            if name in seen_names:
                raise ValueError(f"Duplicate supplied recipe name: {recipe['name']}")
            seen_codes.add(code)
            seen_names.add(name)
            recipes.append(
                {
                    "data": recipe,
                    "code": code,
                    "category": category,
                    "meal_category": meal_category,
                    "food_type": food_type,
                    "source_file": filename,
                }
            )
    return recipes


def _recipe_text(recipe):
    items = []
    for ingredient in recipe["ingredients"]:
        quantity = str(ingredient["quantity"]).strip()
        unit = str(ingredient["unit"]).strip()
        items.append(f"{quantity} {unit} {ingredient['name']}".strip())
    return "; ".join(items)


def _quantity_value(value):
    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None
    return number if number.is_finite() else None


def _ingredient_quantity(value, unit):
    quantity = str(value).strip()
    if unit and not re.search(r"\b" + re.escape(str(unit)) + r"\b", quantity, re.IGNORECASE):
        quantity += " " + str(unit).strip()
    return quantity


def _is_approximate(ingredient):
    note = str(ingredient.get("preparation") or "").casefold()
    return any(token in note for token in ("estimate", "approx", "adjust", "to taste"))


def _nutrition_notes(recipe):
    return " ".join(
        part
        for part in (
            "Estimated per-serving values from the supplied dataset; not independently verified.",
            str(recipe.get("nutrition_data_source") or "").strip(),
            str(recipe.get("verification_status") or "").strip(),
            "No per-100 g/ml values or original source URL were supplied.",
            "Step-specific ingredient quantities were not supplied; consult the ingredient list.",
        )
        if part
    )


def _recipe_values(item):
    recipe = item["data"]
    nutrition = recipe["nutrition_per_serving_estimate"]
    diet = str(recipe["dietary_classification"]).strip()
    return (
        recipe["name"],
        item["category"],
        recipe["description"],
        _recipe_text(recipe),
        "\n".join(f"{step['step']}. {step['action']}" for step in recipe["steps"]),
        recipe.get("substitutions"),
        recipe.get("benefits"),
        diet in {"Vegan", "Vegetarian"},
        item["food_type"],
        int(recipe["prep_time_min"]),
        int(recipe["cook_time_min"]),
        int(recipe["servings"]),
        _decimal(nutrition["calories_kcal"], "calories_kcal"),
        _decimal(nutrition["protein_g"], "protein_g"),
        _decimal(nutrition["carbohydrates_g"], "carbohydrates_g"),
        _decimal(nutrition["fat_g"], "fat_g"),
        _decimal(nutrition["fibre_g"], "fibre_g"),
        None,
        recipe["difficulty"],
        recipe["region"],
        item["meal_category"],
        diet,
        True,
        _nutrition_notes(recipe),
        recipe.get("serving_suggestions"),
        recipe.get("storage"),
        recipe.get("alternative_name"),
        item["code"],
        _allergen_text(recipe.get("allergens")),
    )


RECIPE_COLUMNS = (
    "recipe_name",
    "category",
    "description",
    "ingredients",
    "preparation_method",
    "substitution",
    "benefits",
    "is_vegetarian",
    "food_type",
    "preparation_time",
    "cooking_time",
    "servings",
    "calories_per_serving",
    "protein_g",
    "carbohydrates_g",
    "fat_g",
    "fiber_g",
    "image_url",
    "difficulty",
    "cuisine_type",
    "meal_category",
    "dietary_category",
    "nutrition_is_estimated",
    "nutrition_notes",
    "serving_suggestions",
    "storage_instructions",
    "regional_name",
    "recipe_code",
    "allergens",
)


def _existing_recipe_maps(cursor):
    cursor.execute("SELECT recipe_id, recipe_name, recipe_code FROM recipes FOR UPDATE")
    rows = cursor.fetchall()
    codes = {str(row["recipe_code"]).upper(): row for row in rows if row["recipe_code"]}
    names = {}
    for row in rows:
        key = _canonical_name(row["recipe_name"])
        if key:
            names.setdefault(key, row)
    return rows, codes, names


def plan_import(recipes, existing_codes, existing_names):
    to_insert = []
    skipped = []
    planned_names = set()
    for item in recipes:
        code = item["code"]
        record = item["data"]
        code_match = existing_codes.get(code)
        if code_match:
            if _canonical_name(code_match["recipe_name"]) not in {
                _canonical_name(record["name"]),
                _canonical_name(record.get("alternative_name")),
            }:
                raise ValueError(
                    f"Recipe code {code} already belongs to a different recipe."
                )
            skipped.append(
                {
                    "code": code,
                    "name": record["name"],
                    "existing_recipe_id": code_match["recipe_id"],
                    "reason": "external recipe ID already imported",
                }
            )
            continue
        name_keys = {
            key
            for key in (
                _canonical_name(record["name"]),
                _canonical_name(record.get("alternative_name")),
            )
            if key
        }
        name_match = next(
            (existing_names[key] for key in name_keys if key in existing_names),
            None,
        )
        if name_match:
            skipped.append(
                {
                    "code": code,
                    "name": record["name"],
                    "existing_recipe_id": name_match["recipe_id"],
                    "reason": "same normalized recipe name already exists",
                }
            )
            continue
        if name_keys.intersection(planned_names):
            skipped.append(
                {
                    "code": code,
                    "name": record["name"],
                    "existing_recipe_id": None,
                    "reason": "name overlaps another supplied recipe",
                }
            )
            continue
        to_insert.append(item)
        planned_names.update(name_keys)
    return to_insert, skipped


def _insert_recipe(cursor, item):
    placeholders = ", ".join(["%s"] * len(RECIPE_COLUMNS))
    columns = ", ".join(f"`{column}`" for column in RECIPE_COLUMNS)
    cursor.execute(
        f"INSERT INTO recipes ({columns}) VALUES ({placeholders})",
        _recipe_values(item),
    )
    recipe_id = cursor.lastrowid
    recipe = item["data"]

    ingredient_sql = """
        INSERT INTO recipe_ingredients
            (recipe_id, ingredient_name, quantity, quantity_value, unit,
             quantity_is_approximate, ingredient_order, numeric_quantity,
             preparation_note, is_estimated)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """
    ingredient_order = 0
    for ingredient in recipe["ingredients"]:
        if _is_explicitly_omitted(ingredient):
            continue
        ingredient_order += 1
        quantity_value = _quantity_value(ingredient["quantity"])
        approximate = _is_approximate(ingredient) or quantity_value is None
        cursor.execute(
            ingredient_sql,
            (
                recipe_id,
                ingredient["name"].strip(),
                _ingredient_quantity(ingredient["quantity"], ingredient["unit"]),
                quantity_value,
                str(ingredient["unit"]).strip(),
                approximate,
                ingredient_order,
                quantity_value,
                ingredient.get("preparation"),
                approximate,
            ),
        )

    step_sql = """
        INSERT INTO recipe_steps
            (recipe_id, step_number, instruction, ingredient_use,
             duration_minutes, duration_is_approximate, heat_level,
             expected_result, ingredient_quantities, utensil)
        VALUES (%s, %s, %s, %s, %s, TRUE, %s, %s, %s, %s)
    """
    for step in recipe["steps"]:
        cursor.execute(
            step_sql,
            (
                recipe_id,
                int(step["step"]),
                step["action"].strip(),
                step["ingredients"].strip(),
                int(step["duration_min"]),
                step["flame"].strip(),
                step["expected_result"].strip(),
                step.get("ingredient_quantities"),
                step["utensil"].strip(),
            ),
        )

    source_sql = """
        INSERT INTO recipe_sources
            (recipe_id, source_name, source_url, source_role, source_notes)
        VALUES (%s, %s, %s, %s, %s)
    """
    cursor.execute(
        source_sql,
        (
            recipe_id,
            recipe["recipe_source_name"].strip(),
            recipe.get("original_source_url"),
            "Recipe",
            "Original source URL was not supplied in the provided dataset.",
        ),
    )
    cursor.execute(
        source_sql,
        (
            recipe_id,
            recipe["nutrition_data_source"].strip(),
            None,
            "Nutrition",
            "Per-serving values are estimates. " + recipe["verification_status"].strip(),
        ),
    )
    return recipe_id


def main():
    parser = argparse.ArgumentParser(
        description="Preview or import the supplied healthy recipe datasets."
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Insert eligible recipes. Without this flag the command is read-only.",
    )
    parser.add_argument(
        "--backup",
        type=Path,
        help="Verified full database backup required with --apply.",
    )
    parser.add_argument(
        "--expected-existing-count",
        type=int,
        help="Abort if the recipes table count differs from this value.",
    )
    args = parser.parse_args()
    if args.apply and (not args.backup or not args.backup.is_file() or args.backup.stat().st_size == 0):
        parser.error("--apply requires the path to a verified, non-empty --backup.")

    recipes = load_recipes()
    connection = mysql.connector.connect(
        host=Config.MYSQL_HOST,
        port=Config.MYSQL_PORT,
        user=Config.MYSQL_USER,
        password=Config.MYSQL_PASSWORD,
        database=Config.MYSQL_DATABASE,
        connection_timeout=Config.MYSQL_CONNECTION_TIMEOUT,
        autocommit=False,
    )
    try:
        connection.start_transaction(isolation_level="REPEATABLE READ")
        cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT DATABASE() AS selected_database")
        selected = cursor.fetchone()["selected_database"]
        if selected != Config.MYSQL_DATABASE:
            raise RuntimeError("The connected database does not match project configuration.")
        existing, codes, names = _existing_recipe_maps(cursor)
        if args.expected_existing_count is not None and len(existing) != args.expected_existing_count:
            raise RuntimeError(
                f"Expected {args.expected_existing_count} recipes, found {len(existing)}; no import performed."
            )
        to_insert, skipped = plan_import(recipes, codes, names)
        category_counts = {}
        for item in to_insert:
            category_counts[item["category"]] = category_counts.get(item["category"], 0) + 1
        report = {
            "database": selected,
            "existing_recipe_count": len(existing),
            "supplied_recipe_count": len(recipes),
            "eligible_for_import": len(to_insert),
            "skipped_as_duplicates_or_already_imported": skipped,
            "eligible_by_category": category_counts,
            "mode": "apply" if args.apply else "dry-run",
        }
        if not args.apply:
            connection.rollback()
            print(json.dumps(report, ensure_ascii=True, indent=2))
            return

        inserted = []
        for item in to_insert:
            inserted.append(
                {
                    "recipe_id": _insert_recipe(cursor, item),
                    "recipe_code": item["code"],
                    "name": item["data"]["name"],
                    "category": item["category"],
                    "ingredients": sum(
                        not _is_explicitly_omitted(ingredient)
                        for ingredient in item["data"]["ingredients"]
                    ),
                    "steps": len(item["data"]["steps"]),
                }
            )
        connection.commit()
        report["inserted_count"] = len(inserted)
        report["inserted_by_category"] = category_counts
        report["inserted_recipes"] = inserted
        print(json.dumps(report, ensure_ascii=True, indent=2))
        cursor.close()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


if __name__ == "__main__":
    main()
