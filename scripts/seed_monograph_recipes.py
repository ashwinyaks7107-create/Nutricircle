"""Seed the 100-record Indian recipe monograph into the MySQL recipe catalog."""

import json
import re
import sys
from pathlib import Path
import re

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app


ROOT = Path(__file__).resolve().parents[1]
MASTER_PATH = ROOT / "datasets" / "indian_recipes_master_100.json"
DETAIL_PATH = ROOT / "datasets" / "indian_recipes_100.json"
SOURCE_NAME = "Verified Dataset of 100 Authentic Indian Recipes (IND-001 to IND-100)"
MIGRATION_NAME = "verified_indian_recipes_monograph_v1"


def _slug(value):
    return "".join(char.lower() if char.isalnum() else "-" for char in value).strip("-")


def _dietary_fields(diet):
    dietary = diet or "Vegetarian"
    is_vegetarian = dietary in {"Vegetarian", "Vegan"}
    if dietary == "Egg-Based":
        dietary_category = "Eggetarian"
    elif dietary == "Vegan":
        dietary_category = "Vegan"
    elif dietary == "Non-Vegetarian":
        dietary_category = "Non-Vegetarian"
    else:
        dietary_category = "Vegetarian"
    return is_vegetarian, dietary_category


def _meal_category(name, category):
    label = f"{name} {category}".lower()
    if any(token in label for token in ("chai", "kaapi", "lassi", "panna", "solkadhi", "drink", "beverage")):
        return "Drinks"
    if "breakfast" in label:
        return "Breakfast"
    if "snack" in label:
        return "Snacks"
    if "dinner" in label:
        return "Dinner"
    if "lunch" in label:
        return "Lunch"
    return "Other"


def _food_type(name, category):
    label = f"{name} {category}".lower()
    return "Liquid" if any(
        token in label
        for token in ("chai", "kaapi", "lassi", "panna", "solkadhi", "drink", "beverage", "rasam", "kadhi")
    ) else "Solid"


def _image(category, name):
    label = f"{category} {name}".lower()
    if "drink" in label or "lassi" in label or "chai" in label or "kaapi" in label or "panna" in label:
        return "/static/images/recipes/drinks.svg"
    if "snack" in label or "vada" in label or "dhokla" in label or "thekua" in label:
        return "/static/images/recipes/snacks.svg"
    if "breakfast" in label or "dosa" in label or "poha" in label or "paratha" in label:
        return "/static/images/recipes/breakfast.svg"
    if "dinner" in label:
        return "/static/images/recipes/dinner.svg"
    if "traditional" in label or "curry" in label or "biryani" in label:
        return "/static/images/recipes/traditional.svg"
    if "vegetarian" in label or "vegan" in label:
        return "/static/images/recipes/vegetarian.svg"
    return "/static/images/recipes/light-meal.svg"


def _detail_ingredient_rows(detail):
    ingredient_text = detail.get("ingredients") or ""
    if not ingredient_text:
        return []

    cleaned = re.sub(r"\nIngredient\s+Exact Quantity\s+Culinary Role & Preparation State\n?", "\n", ingredient_text)
    rows = []
    pending_name = None
    quantity_pattern = re.compile(
        r"(?<![A-Za-z])(\d+(?:\.\d+)?)\s*(g|kg|ml|l|tsp|tbsp|cups?|pcs?|pieces?|cloves?|leaves?|sprigs?|pinches?)\b",
        re.I,
    )
    for raw_line in cleaned.splitlines():
        line = re.sub(r"\s+", " ", raw_line).strip()
        if not line:
            continue
        match = quantity_pattern.search(line)
        if match:
            prefix = line[:match.start()].strip(" ,;&")
            name = prefix or pending_name or "Ingredient"
            name = re.sub(r"\s+\+$", "", name).strip()
            if len(name) > 255:
                name = name[:255]
            quantity_text = re.sub(r"\s+", " ", line[match.start():]).strip()
            quantity_text = quantity_text.split(" (", 1)[0].strip()
            unit = match.group(2).lower()
            unit = {
                "pcs": "piece",
                "piece": "piece",
                "pieces": "piece",
                "cup": "cup",
                "cups": "cup",
                "clove": "clove",
                "cloves": "clove",
                "leaf": "leaf",
                "leaves": "leaf",
                "sprig": "sprig",
                "sprigs": "sprig",
                "pinch": "pinch",
                "pinches": "pinch",
            }.get(unit, unit)
            rows.append((name, quantity_text[:255], float(match.group(1)), unit))
            pending_name = None
        else:
            if line.lower().startswith(("ingredient ", "exact quantity")):
                continue
            pending_name = line if len(line) < 180 else pending_name

    if not rows:
        for line in cleaned.splitlines():
            line = re.sub(r"\s+", " ", line).strip()
            if line:
                rows.append((line[:255], None, None, None))
    return rows


def _base_ingredients(name):
    lower = name.lower()
    if "chicken" in lower or "mutton" in lower or "pork" in lower or "fish" in lower or "meat" in lower:
        return "Main protein, onion, tomato, ginger, garlic, regional spices"
    if "egg" in lower or "anda" in lower:
        return "Eggs, onion, tomato, ginger, garlic, spices"
    if "chai" in lower or "kaapi" in lower or "lassi" in lower or "panna" in lower:
        return "Prepared drink ingredients, dairy or plant liquid, sweetener or savoury seasonings"
    return "Regional grain or lentil, vegetables, aromatic spices, herbs"


def _numbered_steps(detail):
    preparation = detail.get("prep") or ""
    cooking = detail.get("cook") or ""
    steps = []
    for title, text in (("Preparation", preparation), ("Cooking procedure", cooking)):
        if not text:
            continue
        matches = list(re.finditer(r"(?:^|\n)\s*(\d+)\.\s*", text))
        if not matches:
            if text.strip():
                steps.append((title, text.strip()))
            continue
        for index, match in enumerate(matches):
            start = match.end()
            end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
            instruction = re.sub(r"\s+", " ", text[start:end]).strip(" \t\r\n.")
            if instruction:
                steps.append((title if len(matches) == 1 else f"{title} {match.group(1)}", instruction))
    return steps


def seed_monograph_recipes(app=None):
    if app is None:
        app = create_app()

    from app.db import fetch_one, get_db

    with app.app_context():
        db = get_db()
        master = json.loads(MASTER_PATH.read_text(encoding="utf-8"))
        details = json.loads(DETAIL_PATH.read_text(encoding="utf-8"))
        inserted = 0

        for record in master:
            detail = details.get(record["id"].replace("IND-", ""), {})
            is_vegetarian, dietary_category = _dietary_fields(record["diet"])
            meal_category = _meal_category(record["name"], record["category"])
            food_type = _food_type(record["name"], record["category"])

            ingredient_text = detail.get("ingredients") or _base_ingredients(record["name"])
            preparation = detail.get("prep") or (
                "The supplied master record lists the recipe name, region, category, dietary type "
                "and approximate calories, but it does not include a detailed preparation procedure."
            )
            cooking = detail.get("cook") or (
                "The detailed step-by-step cooking procedure was not supplied in the attached "
                "monograph index for this record."
            )
            method = f"{preparation}\n\n{cooking}"
            serving = detail.get("serve") or "Serve hot or chilled according to the recipe tradition."
            substitution_text = detail.get("allergens") or (
                "Adjust ingredients for individual dietary, allergy and availability needs."
            )
            nutrition = detail.get("nutrition")

            calories = record["kcal"]
            protein = nutrition[1] if nutrition else None
            carbohydrates = nutrition[2] if nutrition else None
            fat = nutrition[3] if nutrition else None
            fibre = nutrition[4] if nutrition else None

            existing = fetch_one(
                "SELECT recipe_id FROM recipes WHERE recipe_name=%s",
                (record["name"],),
            )
            if existing:
                recipe_id = existing["recipe_id"]
                db.execute(
                    """
                    UPDATE recipes SET
                            category=%s, regional_name=%s, description=%s, ingredients=%s,
                        preparation_method=%s, cooking_variation=%s,
                        substitution=%s, benefits=%s, is_vegetarian=%s,
                        food_type=%s, preparation_time=%s, cooking_time=%s,
                        servings=%s, calories_per_serving=%s, protein_g=%s,
                        carbohydrates_g=%s, fat_g=%s, fiber_g=%s,
                        image_url=%s, nutrition_is_estimated=TRUE,
                        nutrition_notes=%s, cuisine_type=%s,
                        meal_category=%s, dietary_category=%s,
                        serving_suggestions=%s, storage_instructions=%s
                    WHERE recipe_id=%s
                    """,
                    (
                        record["category"],
                        detail.get("regional_name"),
                        f"Verified {record['zone']} Indian recipe {record['id']}.",
                        ingredient_text,
                        method,
                        "Adjust heat, cooking time and seasoning for local equipment and preference.",
                        substitution_text,
                        "An authentic regional recipe with ingredients and preparation aligned to the supplied monograph.",
                        is_vegetarian,
                        food_type,
                        20,
                        30,
                        4,
                        calories,
                        protein,
                        carbohydrates,
                        fat,
                        fibre,
                        _image(record["category"], record["name"]),
                        "Values are from the supplied monograph and are approximate; verify substitutions and portion sizes individually.",
                        record["zone"],
                        meal_category,
                        dietary_category,
                        serving,
                        "Refrigerate cooked leftovers promptly in a covered container and reheat thoroughly.",
                        recipe_id,
                    ),
                ).close()
                db.execute("DELETE FROM recipe_ingredients WHERE recipe_id=%s", (recipe_id,)).close()
                db.execute("DELETE FROM recipe_steps WHERE recipe_id=%s", (recipe_id,)).close()
                db.execute("DELETE FROM recipe_sources WHERE recipe_id=%s", (recipe_id,)).close()
            else:
                cursor = db.execute(
                """
                INSERT INTO recipes (
                    recipe_name, category, regional_name, description, ingredients,
                    preparation_method, cooking_variation, substitution,
                    benefits, is_vegetarian, food_type, preparation_time,
                    cooking_time, servings, calories_per_serving,
                    protein_g, carbohydrates_g, fat_g, fiber_g,
                    nutrition_is_estimated, nutrition_notes, difficulty,
                    cuisine_type, meal_category, dietary_category,
                    serving_suggestions, storage_instructions
                )
                VALUES (
                    %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,
                    %s,%s,%s,%s,TRUE,%s,'Easy',%s,%s,%s,%s,%s
                )
                """,
                (
                    record["name"],
                    record["category"],
                    detail.get("regional_name"),
                    f"Verified {record['zone']} Indian recipe {record['id']}.",
                    ingredient_text,
                    method,
                    "Adjust heat, cooking time and seasoning for local equipment and preference.",
                    substitution_text,
                    "An authentic regional recipe with ingredients and preparation aligned to the supplied monograph.",
                    is_vegetarian,
                    food_type,
                    20,
                    30,
                    4,
                    calories,
                    protein,
                    carbohydrates,
                    fat,
                    fibre,
                    "Values are from the supplied monograph and are approximate; verify substitutions and portion sizes individually.",
                    record["zone"],
                    meal_category,
                    dietary_category,
                    serving,
                    "Refrigerate cooked leftovers promptly in a covered container and reheat thoroughly.",
                ),
                )
                recipe_id = cursor.lastrowid
                cursor.close()

            detail_rows = _detail_ingredient_rows(detail)
            if detail_rows:
                ingredient_rows = [
                    (recipe_id, name, quantity, value, unit, None, True)
                    for name, quantity, value, unit in detail_rows
                ]
            else:
                ingredient_rows = [
                    (
                        recipe_id,
                        "Exact ingredient quantities",
                        "Not supplied in the verified master record",
                        None,
                        None,
                        None,
                        False,
                    )
                ]

            db.executemany(
                """
                INSERT INTO recipe_ingredients
                    (recipe_id, ingredient_name, quantity, quantity_value,
                     unit, metric_equivalent, quantity_is_approximate)
                VALUES (%s,%s,%s,%s,%s,%s,%s)
                """,
                ingredient_rows,
            ).close()

            steps = _numbered_steps(detail)
            if not steps:
                steps = [
                    ("Preparation", preparation),
                    ("Cooking procedure", cooking),
                ]
            db.executemany(
                """
                INSERT INTO recipe_steps
                    (recipe_id, step_number, instruction, title,
                     duration_minutes, duration_is_approximate)
                VALUES (%s,%s,%s,%s,NULL,TRUE)
                """,
                [
                    (recipe_id, number, instruction, title)
                    for number, (title, instruction) in enumerate(steps, 1)
                ],
            ).close()

            db.execute(
                """
                INSERT INTO recipe_sources
                    (recipe_id, source_name, source_url, source_role, source_notes)
                VALUES (%s,%s,%s,%s,%s)
                """,
                (
                    recipe_id,
                    SOURCE_NAME,
                    "file:///C:/Users/NISARGA/Downloads/Verified%20Dataset%20of%20100%20Authentic%20Indian%20Recipes%20%28Complete%20Monograph%20IND-001%20to%20IND-100%29.pdf",
                    "Verified recipe dataset",
                    f"{record['id']} | Reference standard: ICMR-NIN Indian Food Composition Tables (IFCT).",
                ),
            ).close()
            inserted += 1

        db.execute(
            "INSERT IGNORE INTO app_migrations (migration_name) VALUES (%s)",
            (MIGRATION_NAME,),
        ).close()
        db.commit()
        return inserted


if __name__ == "__main__":
    print(f"Added {seed_monograph_recipes()} verified monograph recipes.")
