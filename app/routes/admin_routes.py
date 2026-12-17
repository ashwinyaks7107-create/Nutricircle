import math
import re
from decimal import Decimal, InvalidOperation
from urllib.parse import urlparse

from flask import Blueprint, flash, redirect, render_template, request, url_for

from app.routes.auth_routes import login_required, role_required
from app.db import execute, fetch_all, fetch_one

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

INGREDIENT_UNITS = {
    "g", "kg", "ml", "l", "tsp", "tbsp", "cup", "cups", "piece", "pieces",
    "medium", "small", "large", "clove", "cloves", "pinch", "pinches",
    "sprig", "sprigs", "leaf", "leaves", "liter", "litre",
}
FRACTION_VALUES = {
    "½": "0.5", "¼": "0.25", "¾": "0.75", "⅓": "0.3333",
    "⅔": "0.6667", "⅛": "0.125", "⅜": "0.375", "⅝": "0.625",
    "⅞": "0.875",
}


def _recipe_form_data():
    data = {
        "recipe_name": request.form.get("recipe_name", "").strip(),
        "category": request.form.get("category", "").strip() or "General",
        "cuisine_type": request.form.get("cuisine_type", "").strip() or None,
        "meal_category": request.form.get("meal_category", "").strip() or None,
        "dietary_category": request.form.get("dietary_category", "").strip() or None,
        "food_type": request.form.get("food_type", "").strip() or None,
        "description": request.form.get("description", "").strip() or None,
        "cooking_variation": request.form.get("cooking_variation", "").strip() or None,
        "substitution": request.form.get("substitution", "").strip() or None,
        "benefits": request.form.get("benefits", "").strip() or None,
        "image_url": request.form.get("image_url", "").strip() or None,
        "difficulty": request.form.get("difficulty", "Easy").strip(),
        "vegetarian": request.form.get("is_vegetarian", "true").lower(),
        "nutrition_is_estimated": request.form.get("nutrition_is_estimated", "true").lower(),
        "nutrition_notes": request.form.get("nutrition_notes", "").strip() or None,
        "serving_suggestions": request.form.get("serving_suggestions", "").strip() or None,
        "storage_instructions": request.form.get("storage_instructions", "").strip() or None,
        "source_name": request.form.get("source_name", "").strip() or None,
        "source_url": request.form.get("source_url", "").strip() or None,
        "source_notes": request.form.get("source_notes", "").strip() or None,
        "remove_recipe_source": request.form.get("remove_recipe_source") == "true",
    }
    if data["remove_recipe_source"]:
        data["source_name"] = None
        data["source_url"] = None
        data["source_notes"] = None
    errors = []
    if not data["recipe_name"] or len(data["recipe_name"]) > 120:
        errors.append("Recipe name is required and must be 120 characters or fewer.")
    for field, maximum in (
        ("category", 100),
        ("cuisine_type", 100),
        ("meal_category", 50),
        ("dietary_category", 50),
        ("food_type", 10),
        ("description", 2000),
        ("cooking_variation", 2000),
        ("substitution", 2000),
        ("benefits", 2000),
        ("nutrition_notes", 2000),
        ("serving_suggestions", 2000),
        ("storage_instructions", 2000),
        ("source_name", 255),
        ("source_notes", 2000),
        ("image_url", 500),
    ):
        if data[field] and len(data[field]) > maximum:
            errors.append(f"{field.replace('_', ' ').capitalize()} must be {maximum} characters or fewer.")
    if data["source_url"] and (
        len(data["source_url"]) > 1000
        or not _valid_http_url(data["source_url"])
    ):
        errors.append("Recipe source links must be HTTP(S) URLs under 1,000 characters.")
    if any((data["source_url"], data["source_notes"])) and not data["source_name"]:
        errors.append("Enter the source name when adding a recipe source link.")
    if data["difficulty"] not in ("Easy", "Medium", "Hard"):
        errors.append("Select a valid difficulty level.")
    if data["vegetarian"] not in ("true", "false"):
        errors.append("Select a valid recipe type.")
    if data["nutrition_is_estimated"] not in ("true", "false"):
        errors.append("Select whether nutrition values are estimates.")
    meal_category_choices = {"Breakfast", "Lunch", "Dinner", "Snacks", "Drinks", "Other"}
    dietary_choices = {
        "Vegetarian", "Vegan", "Non-vegetarian", "Eggetarian", "Pescatarian", "Other"
    }
    if data["food_type"] not in {"Solid", "Liquid"}:
        errors.append("Select a valid food type.")
    if data["meal_category"] not in meal_category_choices:
        errors.append("Select a valid meal category.")
    if data["dietary_category"] not in dietary_choices:
        errors.append("Select a valid dietary category.")
    else:
        data["vegetarian"] = str(
            data["dietary_category"] in ("Vegetarian", "Vegan", "Eggetarian")
        ).lower()

    for field, minimum, maximum, default in (
        ("preparation_time", 0, 1440, 15),
        ("cooking_time", 0, 1440, 20),
        ("servings", 1, 100, 4),
    ):
        raw_value = request.form.get(field, "").strip()
        try:
            value = int(raw_value) if raw_value else default
            if not minimum <= value <= maximum:
                raise ValueError
            data[field] = value
        except ValueError:
            errors.append(f"{field.replace('_', ' ').capitalize()} must be between {minimum} and {maximum}.")

    for field in ("calories_per_serving", "protein_g", "carbohydrates_g", "fat_g", "fiber_g"):
        raw_value = request.form.get(field, "").strip()
        if not raw_value:
            data[field] = None
            continue
        try:
            value = float(raw_value)
            if not math.isfinite(value) or value < 0 or value > 100000:
                raise ValueError
            data[field] = value
        except ValueError:
            errors.append(f"{field.replace('_', ' ').capitalize()} must be a non-negative number.")

    data["ingredients"] = []
    seen_ingredients = set()
    for line in request.form.get("ingredients", "").splitlines():
        line = line.strip()
        if not line:
            continue
        parts = [part.strip() for part in line.split("|")]
        quantity_value = None
        unit = None
        metric_equivalent = None
        quantity_display = None
        quantity_is_approximate = False
        if len(parts) >= 3:
            if len(parts) > 5:
                errors.append("Ingredient lines may contain at most five | separated fields.")
                continue
            quantity_text, unit_text, ingredient_name = parts[:3]
            metric_equivalent = parts[3] if len(parts) > 3 and parts[3] else None
            approximation = parts[4].lower() if len(parts) > 4 else ""
            if approximation in ("approx", "approximate", "estimated", "true"):
                quantity_is_approximate = True
            elif approximation not in ("", "exact", "verified", "false"):
                errors.append("Use approximate or verified for an ingredient quantity.")
            if quantity_text:
                try:
                    quantity_value = _parse_quantity_decimal(quantity_text)
                except (InvalidOperation, ValueError, ZeroDivisionError):
                    quantity_value = None
                    errors.append("Ingredient quantities must be numeric (decimals or common fractions).")
            unit = unit_text.lower()
            quantity_display = f"{quantity_text} {unit_text}".strip()
        elif len(parts) == 2:
            quantity_display, ingredient_name = parts
            match = re.match(
                r"^\s*([0-9]+(?:\.[0-9]+)?|[0-9]+/[0-9]+|[½¼¾⅓⅔⅛⅜⅝⅞])\s*(.*?)\s*$",
                quantity_display,
            )
            if match:
                try:
                    quantity_value = _parse_quantity_decimal(match.group(1))
                except (InvalidOperation, ValueError, ZeroDivisionError):
                    errors.append("Ingredient quantities must be numeric.")
                unit = match.group(2).lower() or None
        else:
            ingredient_name = parts[0]
        if not ingredient_name or len(ingredient_name) > 255 or len(quantity_display or "") > 255:
            errors.append("Each ingredient needs a name (up to 200 characters) and a valid quantity.")
            break
        if quantity_value is not None and (
            not quantity_value.is_finite() or quantity_value < 0 or quantity_value > 100000
        ):
            errors.append("Ingredient quantities must be between 0 and 100000.")
        if unit and unit not in INGREDIENT_UNITS:
            errors.append(f"Use a supported ingredient unit for {ingredient_name}.")
        if unit and quantity_value is None:
            errors.append(f"Enter a numeric amount for the {unit} measurement of {ingredient_name}.")
        if quantity_value is not None and not unit:
            errors.append(f"Choose a measurement unit for {ingredient_name}.")
        if metric_equivalent and len(metric_equivalent) > 100:
            errors.append("Metric equivalents must be 100 characters or fewer.")
        normalized_name = " ".join(ingredient_name.split()).casefold()
        if normalized_name in seen_ingredients:
            errors.append(f"Ingredient {ingredient_name} appears more than once.")
        seen_ingredients.add(normalized_name)
        data["ingredients"].append(
            {
                "ingredient_name": ingredient_name,
                "quantity": quantity_display,
                "quantity_value": float(quantity_value) if quantity_value is not None else None,
                "unit": unit,
                "metric_equivalent": metric_equivalent,
                "quantity_is_approximate": quantity_is_approximate,
            }
        )
    if not data["ingredients"]:
        errors.append("Add at least one ingredient with its quantity when known.")

    instructions = request.form.getlist("step_instruction")
    if not instructions:
        instructions = [
            line.strip()
            for line in request.form.get("steps", "").splitlines()
            if line.strip()
        ]
    titles = request.form.getlist("step_title")
    ingredient_uses = request.form.getlist("step_ingredient_use")
    durations = request.form.getlist("step_duration")
    duration_approximation_values = request.form.getlist("step_duration_is_approximate")
    heat_levels = request.form.getlist("step_heat_level")
    covered_values = request.form.getlist("step_covered")
    stirring_instructions = request.form.getlist("step_stirring_instruction")
    tips = request.form.getlist("step_tip")
    expected_results = request.form.getlist("step_expected_result")
    step_images = request.form.getlist("step_image_url")
    data["steps"] = []
    for index, instruction in enumerate(instructions):
        instruction = instruction.strip()
        title = titles[index].strip() if index < len(titles) else ""
        ingredient_use = ingredient_uses[index].strip() if index < len(ingredient_uses) else ""
        duration_text = durations[index].strip() if index < len(durations) else ""
        duration_approximation = (
            duration_approximation_values[index].strip().lower()
            if index < len(duration_approximation_values)
            else "true"
        )
        heat_level = heat_levels[index].strip() if index < len(heat_levels) else ""
        covered_text = covered_values[index].strip().lower() if index < len(covered_values) else ""
        stirring_instruction = (
            stirring_instructions[index].strip()
            if index < len(stirring_instructions)
            else ""
        )
        tip = tips[index].strip() if index < len(tips) else ""
        expected_result = expected_results[index].strip() if index < len(expected_results) else ""
        image_url = step_images[index].strip() if index < len(step_images) else ""
        if not instruction and not any((title, ingredient_use, duration_text, tip, expected_result, image_url)):
            continue
        if not instruction:
            errors.append("Each recipe step needs an instruction.")
            continue
        if len(instruction) > 2000 or len(title) > 255:
            errors.append("Step instructions must be 2,000 characters or fewer and titles 255 or fewer.")
        duration = None
        if duration_text:
            try:
                duration = int(duration_text)
                if not 0 <= duration <= 1440:
                    raise ValueError
            except ValueError:
                errors.append("Step time must be between 0 and 1440 minutes.")
        if heat_level not in ("", "Low", "Medium", "High"):
            errors.append("Select Low, Medium or High heat for each step.")
        if duration_approximation not in ("true", "false"):
            errors.append("Select whether each step time is approximate or verified.")
        if covered_text not in ("", "true", "false"):
            errors.append("Select covered, uncovered or not specified for each step.")
        if image_url and not _valid_image_url(image_url):
            errors.append("Step images must use a /static/ path or an HTTP(S) URL.")
        if any(
            len(value) > 2000
            for value in (ingredient_use, stirring_instruction, tip, expected_result)
        ):
            errors.append("Step notes, tips and expected results must be 2,000 characters or fewer.")
        data["steps"].append(
            {
                "title": title or None,
                "instruction": instruction,
                "ingredient_use": ingredient_use or None,
                "duration_minutes": duration,
                "duration_is_approximate": duration_approximation == "true",
                "heat_level": heat_level or None,
                "covered": None if not covered_text else covered_text == "true",
                "stirring_instruction": stirring_instruction or None,
                "tip": tip or None,
                "expected_result": expected_result or None,
                "image_url": image_url or None,
            }
        )
    if not data["steps"] or len(data["steps"]) > 50:
        errors.append("Enter between 1 and 50 cooking steps.")

    if data["image_url"] and not _valid_image_url(data["image_url"]):
        errors.append("Recipe image must use a /static/ path or an HTTP(S) URL.")

    data["substitutions"] = []
    for line in (data["substitution"] or "").splitlines():
        parts = [part.strip() for part in line.split("|")]
        if len(parts) >= 2:
            if any(len(part) > 2000 for part in parts):
                errors.append("Substitution details must be 2,000 characters or fewer.")
                continue
            data["substitutions"].append(
                {
                    "original_ingredient": parts[0],
                    "substitute_ingredient": parts[1],
                    "cooking_effect": parts[2] if len(parts) > 2 else None,
                    "taste_effect": parts[3] if len(parts) > 3 else None,
                    "nutrition_effect": parts[4] if len(parts) > 4 else None,
                }
            )
    return data, errors


def _valid_image_url(value):
    return value.startswith("/static/") or value.startswith("https://") or value.startswith("http://")


def _valid_http_url(value):
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _parse_quantity_decimal(raw_value):
    value = FRACTION_VALUES.get(raw_value, raw_value)
    if "/" in value:
        numerator, denominator = value.split("/", 1)
        if int(denominator) == 0:
            raise ZeroDivisionError
        return Decimal(numerator) / Decimal(denominator)
    return Decimal(value)


def _save_recipe_children(recipe_id, data):
    existing_ingredients = fetch_all(
        """
        SELECT recipe_ingredient_id, ingredient_name
        FROM recipe_ingredients WHERE recipe_id=%s
        ORDER BY recipe_ingredient_id
        """,
        (recipe_id,),
    )
    existing_by_name = {}
    for existing in existing_ingredients:
        key = " ".join(existing["ingredient_name"].split()).casefold()
        existing_by_name.setdefault(key, []).append(existing["recipe_ingredient_id"])
    retained_ids = set()
    for ingredient in data["ingredients"]:
        key = " ".join(ingredient["ingredient_name"].split()).casefold()
        matching_ids = existing_by_name.get(key, [])
        if matching_ids:
            ingredient_id = matching_ids.pop(0)
            retained_ids.add(ingredient_id)
            execute(
                """
                UPDATE recipe_ingredients
                SET ingredient_name=%s, quantity=%s, quantity_value=%s, unit=%s,
                    metric_equivalent=%s, quantity_is_approximate=%s
                WHERE recipe_ingredient_id=%s AND recipe_id=%s
                """,
                (
                    ingredient["ingredient_name"],
                    ingredient["quantity"],
                    ingredient["quantity_value"],
                    ingredient["unit"],
                    ingredient["metric_equivalent"],
                    ingredient["quantity_is_approximate"],
                    ingredient_id,
                    recipe_id,
                ),
            )
        else:
            ingredient_id = execute(
                """
                INSERT INTO recipe_ingredients
                    (recipe_id, ingredient_name, quantity, quantity_value, unit,
                     metric_equivalent, quantity_is_approximate)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    recipe_id,
                    ingredient["ingredient_name"],
                    ingredient["quantity"],
                    ingredient["quantity_value"],
                    ingredient["unit"],
                    ingredient["metric_equivalent"],
                    ingredient["quantity_is_approximate"],
                ),
            )
            retained_ids.add(ingredient_id)
    for existing in existing_ingredients:
        if existing["recipe_ingredient_id"] not in retained_ids:
            execute(
                "DELETE FROM recipe_ingredients WHERE recipe_ingredient_id=%s AND recipe_id=%s",
                (existing["recipe_ingredient_id"], recipe_id),
            )

    execute("DELETE FROM recipe_steps WHERE recipe_id=%s", (recipe_id,))
    for step_number, step in enumerate(data["steps"], 1):
        execute(
            """
            INSERT INTO recipe_steps (
                recipe_id, step_number, instruction, title, ingredient_use,
                duration_minutes, duration_is_approximate, heat_level, covered,
                stirring_instruction, tip, expected_result, image_url
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                recipe_id,
                step_number,
                step["instruction"],
                step["title"],
                step["ingredient_use"],
                step["duration_minutes"],
                step["duration_is_approximate"],
                step["heat_level"],
                step["covered"],
                step["stirring_instruction"],
                step["tip"],
                step["expected_result"],
                step["image_url"],
            ),
        )
    execute("DELETE FROM recipe_substitutions WHERE recipe_id=%s", (recipe_id,))
    for substitution in data["substitutions"]:
        execute(
            """
            INSERT INTO recipe_substitutions (
                recipe_id, original_ingredient, substitute_ingredient,
                cooking_effect, taste_effect, nutrition_effect
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                recipe_id,
                substitution["original_ingredient"],
                substitution["substitute_ingredient"],
                substitution["cooking_effect"],
                substitution["taste_effect"],
                substitution["nutrition_effect"],
            ),
        )
    if data.get("remove_recipe_source") or data.get("source_name"):
        execute(
            "DELETE FROM recipe_sources WHERE recipe_id=%s AND source_role='Recipe source'",
            (recipe_id,),
        )
    if data.get("source_name") and not data.get("remove_recipe_source"):
        execute(
            """
            INSERT INTO recipe_sources
                (recipe_id, source_name, source_url, source_role, source_notes)
            VALUES (%s,%s,%s,'Recipe source',%s)
            """,
            (
                recipe_id,
                data["source_name"],
                data["source_url"],
                data["source_notes"],
            ),
        )
    execute(
        "UPDATE recipes SET ingredients=%s, preparation_method=%s WHERE recipe_id=%s",
        (
            ", ".join(
                f'{ingredient["quantity"]} {ingredient["ingredient_name"]}'.strip()
                if ingredient["quantity"] else ingredient["ingredient_name"]
                for ingredient in data["ingredients"]
            ),
            "\n".join(step["instruction"] for step in data["steps"]),
            recipe_id,
        ),
    )


@admin_bp.route("/")
@login_required
@role_required("Admin")
def dashboard():
    stats = {
        "users": fetch_one("SELECT COUNT(*) AS count FROM users")["count"],
        "foods": fetch_one("SELECT COUNT(*) AS count FROM foods")["count"],
        "recipes": fetch_one("SELECT COUNT(*) AS count FROM recipes")["count"],
        "attempts": fetch_one("SELECT COUNT(*) AS count FROM quiz_attempts")["count"],
    }
    return render_template("admin/dashboard.html", stats=stats)


@admin_bp.route("/foods", methods=["GET", "POST"])
@login_required
@role_required("Admin")
def foods():
    if request.method == "POST":
        food_name = request.form.get("food_name", "").strip()
        category_name = request.form.get("category_name", "").strip()
        if not food_name or not category_name:
            flash("Food name and category are required.", "danger")
        elif fetch_one("SELECT food_id FROM foods WHERE food_name=%s", (food_name,)):
            flash("A food with this name already exists.", "danger")
        else:
            category = fetch_one("SELECT category_id FROM food_categories WHERE category_name=%s", (category_name,))
            if not category:
                execute("INSERT INTO food_categories (category_name, normalized_name) VALUES (%s, %s)", (category_name, category_name))
                category = fetch_one("SELECT category_id FROM food_categories WHERE category_name=%s", (category_name,))
            execute(
                """
                INSERT INTO foods (category_id, food_name, serving_reference, calories_kcal,
                protein_g, carbohydrates_g, fat_g, fiber_g, sugar_g, vitamins, minerals,
                benefit, data_quality, source_category)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    category["category_id"], food_name,
                    request.form.get("serving_reference") or None,
                    request.form.get("calories_kcal", type=float),
                    request.form.get("protein_g", type=float),
                    request.form.get("carbohydrates_g", type=float),
                    request.form.get("fat_g", type=float),
                    request.form.get("fiber_g", type=float),
                    request.form.get("sugar_g", type=float),
                    request.form.get("vitamins") or None,
                    request.form.get("minerals") or None,
                    request.form.get("benefit") or None,
                    request.form.get("data_quality") or None,
                    category_name,
                ),
            )
            flash("Food added.", "success")
            return redirect(url_for("admin.foods"))

    foods = fetch_all("SELECT f.*, fc.category_name FROM foods f JOIN food_categories fc ON fc.category_id=f.category_id ORDER BY f.food_name")
    categories = fetch_all("SELECT category_name FROM food_categories ORDER BY category_name")
    return render_template("admin/foods.html", foods=foods, categories=categories)


@admin_bp.route("/foods/<int:food_id>/delete", methods=["POST"])
@login_required
@role_required("Admin")
def delete_food(food_id):
    execute("DELETE FROM foods WHERE food_id=%s", (food_id,))
    flash("Food deleted.", "success")
    return redirect(url_for("admin.foods"))


@admin_bp.route("/recipes", methods=["GET", "POST"])
@login_required
@role_required("Admin", "Homemaker")
def recipes():
    if request.method == "POST":
        data, errors = _recipe_form_data()
        if errors:
            for error in errors:
                flash(error, "danger")
        else:
            recipe_id = execute(
                """
                INSERT INTO recipes (
                    recipe_name, category, description, ingredients, preparation_method,
                    cooking_variation, substitution, benefits, is_vegetarian,
                    food_type,
                    preparation_time, cooking_time, servings, calories_per_serving,
                    protein_g, carbohydrates_g, fat_g, fiber_g, image_url, difficulty,
                    cuisine_type, meal_category, dietary_category, nutrition_is_estimated,
                    nutrition_notes, serving_suggestions, storage_instructions
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    data["recipe_name"], data["category"], data["description"], None, None,
                    data["cooking_variation"], data["substitution"], data["benefits"],
                    data["vegetarian"] == "true", data["food_type"],
                    data["preparation_time"],
                    data["cooking_time"], data["servings"], data["calories_per_serving"],
                    data["protein_g"], data["carbohydrates_g"], data["fat_g"],
                    data["fiber_g"], data["image_url"], data["difficulty"],
                    data["cuisine_type"], data["meal_category"], data["dietary_category"],
                    data["nutrition_is_estimated"] == "true", data["nutrition_notes"],
                    data["serving_suggestions"], data["storage_instructions"],
                ),
            )
            _save_recipe_children(recipe_id, data)
            flash("Recipe added.", "success")
            return redirect(url_for("admin.recipes"))

    recipes = fetch_all("SELECT * FROM recipes ORDER BY category, recipe_name")
    recipe_steps = fetch_all("SELECT * FROM recipe_steps ORDER BY recipe_id, step_number")
    recipe_ingredients = fetch_all(
        """
        SELECT recipe_id, ingredient_name, quantity, quantity_value, unit,
               metric_equivalent, quantity_is_approximate
        FROM recipe_ingredients
        ORDER BY recipe_id, recipe_ingredient_id
        """
    )
    recipe_sources = fetch_all(
        """
        SELECT recipe_id, source_name, source_url, source_notes
        FROM recipe_sources
        WHERE source_role='Recipe source'
        ORDER BY recipe_source_id
        """
    )
    steps_by_recipe = {}
    for step in recipe_steps:
        steps_by_recipe.setdefault(step["recipe_id"], []).append(step)
    ingredients_by_recipe = {}
    for item in recipe_ingredients:
        ingredients_by_recipe.setdefault(item["recipe_id"], []).append(item)
    sources_by_recipe = {}
    for source in recipe_sources:
        sources_by_recipe.setdefault(source["recipe_id"], source)
    for recipe in recipes:
        recipe_id = recipe["recipe_id"]
        recipe["source_data"] = sources_by_recipe.get(recipe_id, {})
        recipe["steps_data"] = steps_by_recipe.get(recipe_id, [])
        recipe["ingredients_data"] = ingredients_by_recipe.get(recipe_id, [])
        if not recipe["ingredients_data"] and recipe["ingredients"]:
            recipe["ingredients_data"] = [
                {
                    "ingredient_name": name.strip(),
                    "quantity": None,
                    "quantity_value": None,
                    "unit": None,
                    "metric_equivalent": None,
                    "quantity_is_approximate": False,
                }
                for name in recipe["ingredients"].split(",")
                if name.strip()
            ]
        ingredient_lines = []
        for item in recipe["ingredients_data"]:
            if item.get("quantity_value") is not None and item.get("unit"):
                ingredient_lines.append(
                    " | ".join(
                        (
                            format(float(item["quantity_value"]), "g"),
                            item["unit"],
                            item["ingredient_name"],
                            item.get("metric_equivalent") or "",
                            "approximate" if item.get("quantity_is_approximate") else "verified",
                        )
                    )
                )
            elif item.get("quantity"):
                ingredient_lines.append(
                    f'{item["quantity"]} | {item["ingredient_name"]}'
                )
            else:
                ingredient_lines.append(item["ingredient_name"])
        recipe["ingredient_text"] = "\n".join(ingredient_lines)

    return render_template(
        "admin/recipes.html",
        recipes=recipes,
        blank_steps=[{}],
        allowed_units=sorted(INGREDIENT_UNITS),
    )


@admin_bp.route("/recipes/<int:recipe_id>/edit", methods=["POST"])
@login_required
@role_required("Admin", "Homemaker")
def edit_recipe(recipe_id):
    data, errors = _recipe_form_data()
    if errors:
        for error in errors:
            flash(error, "danger")
    elif not fetch_one("SELECT recipe_id FROM recipes WHERE recipe_id=%s", (recipe_id,)):
        return render_template("404.html"), 404
    else:
        execute(
            """
            UPDATE recipes SET recipe_name=%s, category=%s, description=%s,
            cooking_variation=%s, substitution=%s, benefits=%s, is_vegetarian=%s,
            food_type=%s, preparation_time=%s, cooking_time=%s, servings=%s, calories_per_serving=%s,
            protein_g=%s, carbohydrates_g=%s, fat_g=%s, fiber_g=%s, image_url=%s,
            difficulty=%s, cuisine_type=%s, meal_category=%s, dietary_category=%s,
            nutrition_is_estimated=%s, nutrition_notes=%s, serving_suggestions=%s,
            storage_instructions=%s
            WHERE recipe_id=%s
            """,
            (
                data["recipe_name"], data["category"], data["description"],
                data["cooking_variation"], data["substitution"], data["benefits"],
                data["vegetarian"] == "true", data["food_type"],
                data["preparation_time"],
                data["cooking_time"], data["servings"], data["calories_per_serving"],
                data["protein_g"], data["carbohydrates_g"], data["fat_g"],
                data["fiber_g"], data["image_url"], data["difficulty"],
                data["cuisine_type"], data["meal_category"], data["dietary_category"],
                data["nutrition_is_estimated"] == "true", data["nutrition_notes"],
                data["serving_suggestions"], data["storage_instructions"], recipe_id,
            ),
        )
        _save_recipe_children(recipe_id, data)
        flash("Recipe updated.", "success")
    return redirect(url_for("admin.recipes"))


@admin_bp.route("/recipes/<int:recipe_id>/delete", methods=["POST"])
@login_required
@role_required("Admin", "Homemaker")
def delete_recipe(recipe_id):
    execute("DELETE FROM recipes WHERE recipe_id=%s", (recipe_id,))
    flash("Recipe deleted.", "success")
    return redirect(url_for("admin.recipes"))


@admin_bp.route("/users")
@login_required
@role_required("Admin")
def users():
    users = fetch_all("SELECT u.user_id, u.full_name, u.email, u.is_active, u.created_at, r.role_name FROM users u JOIN roles r ON r.role_id=u.role_id ORDER BY u.created_at DESC")
    return render_template("admin/users.html", users=users)


@admin_bp.route("/reports")
@login_required
@role_required("Admin")
def reports():
    attempts = fetch_all("SELECT u.full_name, a.score, a.total_questions, a.score_percent, a.role_name, a.quiz_type, a.attempted_at FROM quiz_attempts a JOIN users u ON u.user_id=a.user_id ORDER BY a.attempted_at DESC LIMIT 50")
    category_counts = fetch_all("SELECT fc.normalized_name AS category, COUNT(*) AS count FROM foods f JOIN food_categories fc ON fc.category_id=f.category_id GROUP BY fc.normalized_name ORDER BY count DESC")
    return render_template("admin/reports.html", attempts=attempts, category_counts=category_counts)
