from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from app.db import execute, fetch_all, fetch_one
from app.routes.auth_routes import login_required

recipe_bp = Blueprint("recipe", __name__, url_prefix="/recipes")


def _instruction_sections(recipe_name, steps):
    if not steps:
        return []

    recipe_label = recipe_name or "Recipe"

    def section_name(text):
        lower_text = (text or "").lower()
        if "serve" in lower_text or "garnish" in lower_text:
            return "Serving"
        if "dough" in lower_text or "knead" in lower_text:
            return "Preparing the dough"
        if "stuff" in lower_text or "filling" in lower_text:
            return "Preparing the filling"
        if "batter" in lower_text:
            return "Preparing the batter"
        if "soak" in lower_text:
            return "Preparing the ingredients"
        if "temper" in lower_text or "tadka" in lower_text or "splutter" in lower_text:
            return "Preparing the tempering"
        if "chop" in lower_text or "prepare" in lower_text:
            return "Preparing the ingredients"
        return f"Cooking {recipe_label}"

    def simple_sentence(text):
        if not text:
            return ""
        replacements = (
            ("saute", "cook while stirring gently"),
            ("sauté", "cook while stirring gently"),
            ("simmer", "cook on low heat"),
            ("knead until pliable", "knead until the dough is soft and easy to shape"),
            ("temper the spices", "heat the oil and add the spices until they release their aroma"),
            ("temper", "heat the oil and add the spices"),
        )
        result = str(text).strip()
        for old, new in replacements:
            result = result.replace(old, new).replace(old.capitalize(), new.capitalize())
        if not result.endswith((".", "!", "?")):
            result += "."
        return result

    sections = []
    current_title = None
    sentences = []
    for step in steps:
        title = (step.get("title") or "").strip() or section_name(step.get("instruction"))
        if title != current_title:
            if sentences:
                sections.append({"title": current_title, "paragraph": " ".join(sentences)})
            current_title = title
            sentences = []

        sentence = simple_sentence(step.get("instruction"))
        details = []
        if step.get("ingredient_use"):
            details.append(f"Use {step['ingredient_use']}")
        if step.get("ingredient_quantities"):
            details.append(f"Use {step['ingredient_quantities']}")
        if step.get("duration_minutes") is not None:
            prefix = "for approximately" if step.get("duration_is_approximate") else "for"
            details.append(f"{prefix} {step['duration_minutes']} minutes")
        if step.get("heat_level"):
            details.append(f"Use {step['heat_level']} heat")
        if step.get("covered") is not None:
            details.append("keep the vessel covered" if step["covered"] else "leave the vessel uncovered")
        if step.get("stirring_instruction"):
            details.append(step["stirring_instruction"])
        if step.get("utensil"):
            details.append(f"in {step['utensil']}")
        if step.get("tip"):
            details.append(f"Tip: {step['tip']}")
        if step.get("expected_result"):
            details.append(f"Continue until {step['expected_result']}")
        if details:
            detail_text = "; ".join(details)
            if not detail_text.endswith((".", "!", "?")):
                detail_text += "."
            sentence = f"{sentence.rstrip('.')}. {detail_text}"
        sentences.append(sentence)
    if sentences:
        sections.append({"title": current_title, "paragraph": " ".join(sentences)})
    return sections


@recipe_bp.route("/")
@login_required
def recipe_list():
    search = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    region = request.args.get("region", "").strip()
    meal_category = request.args.get("meal_category", "").strip()
    dietary_category = request.args.get("dietary_category", "").strip()
    food_type = request.args.get("food_type", "").strip()
    if food_type and food_type not in {"Solid", "Liquid"}:
        flash("Food type must be Solid or Liquid.", "warning")
        food_type = ""
    prep = request.args.get("prep", "").strip()
    nutrition = request.args.get("nutrition", "").strip()
    page = request.args.get("page", 1, type=int)
    page = max(page, 1)
    per_page = 12
    sql = "SELECT * FROM recipes WHERE 1=1"
    params = []
    if search:
        sql += " AND (recipe_name LIKE %s OR regional_name LIKE %s OR ingredients LIKE %s OR category LIKE %s)"
        term = f"%{search}%"
        params = [term, term, term, term]
    if category:
        sql += " AND category=%s"
        params.append(category)
    if region:
        sql += " AND cuisine_type=%s"
        params.append(region)
    if meal_category:
        sql += " AND meal_category=%s"
        params.append(meal_category)
    if dietary_category:
        sql += " AND dietary_category=%s"
        params.append(dietary_category)
    if food_type:
        sql += " AND food_type=%s"
        params.append(food_type)
    if prep:
        if prep == "under30":
            sql += " AND (preparation_time + cooking_time) < 30"
        elif prep == "30to45":
            sql += " AND (preparation_time + cooking_time) BETWEEN 30 AND 45"
        elif prep == "over45":
            sql += " AND (preparation_time + cooking_time) > 45"
    if nutrition:
        if nutrition == "high_protein":
            sql += " AND protein_g >= 15"
        elif nutrition == "low_calorie":
            sql += " AND calories_per_serving <= 300"
        elif nutrition == "high_fibre":
            sql += " AND fiber_g >= 7"
    sql += " ORDER BY recipe_name"
    all_recipes = fetch_all(sql, tuple(params))
    total = len(all_recipes)
    total_pages = max(1, (total + per_page - 1) // per_page)
    page = min(page, total_pages)
    recipes = all_recipes[(page - 1) * per_page:page * per_page]
    categories = fetch_all("SELECT DISTINCT category FROM recipes WHERE category IS NOT NULL ORDER BY category")
    regions = fetch_all("SELECT DISTINCT cuisine_type FROM recipes WHERE cuisine_type IS NOT NULL AND cuisine_type<>'' ORDER BY cuisine_type")
    favorite_ids = {
        row["recipe_id"] for row in fetch_all(
            "SELECT recipe_id FROM recipe_favorites WHERE user_id=%s",
            (session["user_id"],),
        )
    }
    return render_template(
        "citizen/recipes.html",
        recipes=recipes,
        search=search,
        category=category,
        region=region,
        meal_category=meal_category,
        dietary_category=dietary_category,
        food_type=food_type,
        prep=prep,
        nutrition=nutrition,
        categories=categories,
        regions=regions,
        page=page,
        total_pages=total_pages,
        total=total,
        favorite_ids=favorite_ids,
    )


@recipe_bp.route("/<int:recipe_id>")
@login_required
def recipe_detail(recipe_id):
    recipe = fetch_one("SELECT * FROM recipes WHERE recipe_id=%s", (recipe_id,))
    if not recipe:
        return render_template("404.html"), 404
    ingredients = fetch_all(
        "SELECT * FROM recipe_ingredients WHERE recipe_id=%s ORDER BY recipe_ingredient_id",
        (recipe_id,),
    )
    if not ingredients and recipe.get("ingredients"):
        ingredients = [
            {
                "ingredient_name": item.strip(),
                "quantity": None,
                "quantity_value": None,
                "unit": None,
                "metric_equivalent": None,
                "quantity_is_approximate": False,
            }
            for item in recipe["ingredients"].split(",")
            if item.strip()
        ]
    steps = fetch_all(
        """
        SELECT * FROM recipe_steps
        WHERE recipe_id=%s ORDER BY step_number
        """,
        (recipe_id,),
    )
    if not steps and recipe.get("preparation_method"):
        instructions = [
            part.strip(" \t\r\n.;")
            for part in recipe["preparation_method"].splitlines()
            if part.strip(" \t\r\n.;")
        ]
        steps = [
            {
                "step_number": index,
                "title": None,
                "instruction": instruction,
                "ingredient_use": None,
                "duration_minutes": None,
                "duration_is_approximate": False,
                "heat_level": None,
                "covered": None,
                "stirring_instruction": None,
                "tip": None,
                "expected_result": None,
                "image_url": None,
            }
            for index, instruction in enumerate(instructions, 1)
        ]
    substitutions = fetch_all(
        """
        SELECT original_ingredient, substitute_ingredient, cooking_effect,
               taste_effect, nutrition_effect
        FROM recipe_substitutions WHERE recipe_id=%s ORDER BY substitution_id
        """,
        (recipe_id,),
    )
    sources = fetch_all(
        """
        SELECT source_name, source_url, source_role, source_notes
        FROM recipe_sources WHERE recipe_id=%s ORDER BY recipe_source_id
        """,
        (recipe_id,),
    )
    requested_servings = request.args.get("servings", type=int)
    if requested_servings is None:
        requested_servings = recipe.get("servings") or 1
    requested_servings = min(max(requested_servings, 1), 100)
    is_favorite = bool(fetch_one(
        "SELECT favorite_id FROM recipe_favorites WHERE user_id=%s AND recipe_id=%s",
        (session["user_id"], recipe_id),
    ))
    instruction_sections = _instruction_sections(recipe.get("recipe_name"), steps)
    nutrition_items = [
        ("Calories", recipe.get("calories_per_serving"), "kcal"),
        ("Carbohydrates", recipe.get("carbohydrates_g"), "g"),
        ("Protein", recipe.get("protein_g"), "g"),
        ("Total fat", recipe.get("fat_g"), "g"),
        ("Dietary fibre", recipe.get("fiber_g"), "g"),
        ("Sodium", recipe.get("sodium_mg"), "mg"),
        ("Potassium", recipe.get("potassium_mg"), "mg"),
        ("Vitamin A", recipe.get("vitamin_a_ug"), "µg RAE"),
        ("Vitamin C", recipe.get("vitamin_c_mg"), "mg"),
        ("Calcium", recipe.get("calcium_mg"), "mg"),
        ("Iron", recipe.get("iron_mg"), "mg"),
        ("Folate", recipe.get("folate_ug"), "µg"),
        ("Vitamin B12", recipe.get("vitamin_b12_ug"), "µg"),
        ("Zinc", recipe.get("zinc_mg"), "mg"),
    ]
    nutrition_items = [item for item in nutrition_items if item[1] is not None]
    return render_template(
        "citizen/recipe_detail.html",
        recipe=recipe,
        ingredients=ingredients,
        steps=steps,
        instruction_sections=instruction_sections,
        nutrition_items=nutrition_items,
        substitutions=substitutions,
        sources=sources,
        is_favorite=is_favorite,
        user_id=session["user_id"],
        requested_servings=requested_servings,
    )


@recipe_bp.route("/<int:recipe_id>/favorite", methods=["POST"])
@login_required
def toggle_favorite(recipe_id):
    existing = fetch_one(
        "SELECT favorite_id FROM recipe_favorites WHERE user_id=%s AND recipe_id=%s",
        (session["user_id"], recipe_id),
    )
    if existing:
        execute("DELETE FROM recipe_favorites WHERE user_id=%s AND recipe_id=%s", (session["user_id"], recipe_id))
        flash("Recipe removed from favourites.", "success")
    else:
        execute("INSERT INTO recipe_favorites (user_id, recipe_id) VALUES (%s,%s)", (session["user_id"], recipe_id))
        flash("Recipe saved to favourites.", "success")
    return redirect(request.referrer or url_for("recipe.recipe_detail", recipe_id=recipe_id))
