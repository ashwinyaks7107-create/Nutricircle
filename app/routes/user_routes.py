import random
import re

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from app.routes.auth_routes import login_required
from app.db import fetch_all, fetch_one
from app.services.quiz_service import (
    DIFFICULTY_LEVELS,
    persist_quiz_attempt,
    quiz_analysis_for_user,
    save_food_preference,
    save_meal_plan,
    select_quiz_questions,
    latest_meal_plan,
)

user_bp = Blueprint("user", __name__)

MEAL_PLAN_DAYS = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)
DIETARY_PREFERENCES = ("Vegetarian", "Non-Vegetarian", "Eggetarian")
MEAL_PLAN_SLOTS = (
    "early_morning",
    "breakfast",
    "mid_morning",
    "lunch",
    "evening_snack",
    "dinner",
)
LIQUID_RECIPE_PATTERN = re.compile(
    r"\b(?:juice|drinks?|beverages?|smoothies?|lassi|buttermilk|milk|malt|water|"
    r"infusion|soups?)\b",
    re.IGNORECASE,
)
MEAT_RECIPE_PATTERN = re.compile(
    r"\b(?:chicken|fish|mutton|lamb|maas|keema|prawn|shrimp|seafood|"
    r"pork|beef|turkey|meat)\b",
    re.IGNORECASE,
)
EGG_RECIPE_PATTERN = re.compile(r"\b(?:eggs?|omelettes?|omelets?)\b", re.IGNORECASE)
BREAKFAST_RECIPE_PATTERN = re.compile(
    r"\b(?:idli|dosa|upma|poha|pongal|uttapam|uthappam|paratha|chapati|roti|"
    r"thepla|puttu|appam|pesarattu|chilla|pancakes?|porridge|oats|"
    r"ragi (?:dosa|idli|upma|roti|pancakes?|porridge|banana bowl)|"
    r"sevai|vermicelli|omelettes?|omelets?|boiled eggs?|egg bhurji|bread|"
    r"akki rotti|khichdi)\b",
    re.IGNORECASE,
)
SUBSTANTIAL_RECIPE_PATTERN = re.compile(
    r"\b(?:rice|chawal|chapati|roti|dal|lentils?|pulses?|sambar|rasam|saar|"
    r"palya|poriyal|thoran|kootu|khichdi|khichadi|biryani|pulao|paratha|"
    r"dosa|idli|pongal|mudde|upma|poha|uttapam|chilla|wrap|bowl|stew|"
    r"curry|sabzi|tikka|paneer|chicken|fish|egg|beans?)\b",
    re.IGNORECASE,
)
MEAL_STAPLE_PATTERN = re.compile(
    r"\b(?:rice|chawal|chapati|roti|mudde|millet|jowar|bajra|ragi|quinoa|"
    r"wheat|pulao|biryani|khichdi|khichadi|poha|pongal|upma|pasta|baati|"
    r"bisibele(?:\s+bath)?)\b",
    re.IGNORECASE,
)
MEAL_COMPONENT_PATTERN = re.compile(
    r"\b(?:vegetables?|palya|poriyal|thoran|soppu|spinach|palak|saag|"
    r"dal|lentils?|pulses?|sambar|rasam|saar|kootu|paneer|curd|yogurt|"
    r"raita|chana|chole|chickpeas?|rajma|beans?|sprouts?|egg|chicken|fish|"
    r"tofu|soya|soy|khichdi|khichadi|pongal|bisibele)\b",
    re.IGNORECASE,
)
MEAL_PROTEIN_PATTERN = re.compile(
    r"\b(?:dal|lentils?|pulses?|sambar|paneer|curd|yogurt|chana|chole|"
    r"chickpeas?|rajma|beans?|sprouts?|egg|chicken|fish|tofu|soya|soy|"
    r"khichdi|khichadi|bisibele(?:\s+bath)?)\b",
    re.IGNORECASE,
)
MEAL_VEGETABLE_PATTERN = re.compile(
    r"\b(?:vegetables?|palya|poriyal|thoran|soppu|spinach|palak|saag|"
    r"cabbage|carrot|beetroot|tomato|bottle gourd|peas|drumstick|brinjal|"
    r"eggplant|okra|bhindi|cauliflower|potato|onion|cucumber|pumpkin|greens?|"
    r"mushrooms?|bisibele(?:\s+bath)?)\b",
    re.IGNORECASE,
)
PLAIN_STAPLE_PATTERN = re.compile(
    r"\b(?:rice|chawal|chapati|roti|mudde|millet|jowar|bajra|ragi|quinoa|wheat)\b",
    re.IGNORECASE,
)
SNACK_RECIPE_PATTERN = re.compile(
    r"\b(?:snack|salad|chaat|roasted|roast|corn|chana|sundal|cutlets?|"
    r"sandwich|nuts?|fruit|makhana|tikka|raita|dhokla|vada|muthiya)\b",
    re.IGNORECASE,
)
MEAL_SIDE_EXCLUSION_PATTERN = re.compile(
    r"\b(?:wrap|sandwich|chilla|cutlets?|chaat|snacks?|vada|upma|poha|idli|"
    r"dosa|paratha|pancakes?|bowl|biryani|pulao|rice|chapati|roti|mudde|"
    r"khichdi|pongal|pasta|bhurji|omelettes?|omelets?)\b",
    re.IGNORECASE,
)


def _recipe_label(recipe):
    return " ".join(
        str(recipe.get(field) or "")
        for field in ("recipe_name", "category", "meal_category")
    ).strip()


def _recipe_is_liquid(recipe):
    food_type = str(recipe.get("food_type") or "").strip().casefold()
    if food_type in {"liquid", "beverage", "drink"}:
        return True
    return bool(LIQUID_RECIPE_PATTERN.search(_recipe_label(recipe)))


def _recipe_dietary_type(recipe):
    label = _recipe_label(recipe)
    ingredients = str(recipe.get("ingredients") or "")
    if MEAT_RECIPE_PATTERN.search(f"{label} {ingredients}"):
        return "Non-Vegetarian"
    if EGG_RECIPE_PATTERN.search(f"{label} {ingredients}"):
        return "Eggetarian"

    dietary_category = str(recipe.get("dietary_category") or "").strip().casefold()
    if "non" in dietary_category and "veget" in dietary_category:
        return "Non-Vegetarian"
    if "pescatarian" in dietary_category:
        return "Non-Vegetarian"
    if "eggetarian" in dietary_category:
        return "Eggetarian"
    if "vegetarian" in dietary_category or "vegan" in dietary_category:
        return "Vegetarian"
    if dietary_category:
        return "Unknown"

    vegetarian_value = recipe.get("is_vegetarian")
    if isinstance(vegetarian_value, str):
        value = vegetarian_value.strip().casefold()
        if value in {"1", "true", "yes"}:
            return "Vegetarian"
        if value in {"0", "false", "no"}:
            return "Non-Vegetarian"
        return "Unknown"
    if vegetarian_value is None:
        return "Unknown"
    return "Vegetarian" if bool(vegetarian_value) else "Non-Vegetarian"


def _recipe_animal_kind(recipe):
    label = f"{_recipe_label(recipe)} {recipe.get('ingredients') or ''}"
    if re.search(r"\b(?:chicken|poultry)\b", label, re.IGNORECASE):
        return "chicken"
    if re.search(r"\b(?:fish|prawn|shrimp|seafood)\b", label, re.IGNORECASE):
        return "fish"
    if MEAT_RECIPE_PATTERN.search(label):
        return "meat"
    if EGG_RECIPE_PATTERN.search(label):
        return "egg"
    return "vegetarian"


def _recipe_matches_preference(recipe, dietary_preference):
    recipe_type = _recipe_dietary_type(recipe)
    if dietary_preference == "Vegetarian":
        return recipe_type == "Vegetarian"
    if dietary_preference == "Eggetarian":
        return recipe_type in {"Vegetarian", "Eggetarian"}
    if dietary_preference == "Non-Vegetarian":
        return recipe_type in {"Vegetarian", "Eggetarian", "Non-Vegetarian"}
    return False


def _recipe_matches_slot(recipe, slot):
    if _recipe_is_liquid(recipe):
        return False
    if slot in {"early_morning", "mid_morning", "evening_snack"}:
        slot = "snack"
    label = _recipe_label(recipe).casefold()
    meal_category = str(recipe.get("meal_category") or "").strip().casefold()
    category = str(recipe.get("category") or "").strip().casefold()
    categorized_for = {
        known_slot
        for known_slot in ("breakfast", "lunch", "dinner", "snack")
        if known_slot in meal_category or known_slot in category
    }
    if slot == "breakfast":
        if categorized_for.intersection({"lunch", "dinner", "snack"}):
            return False
        return (
            "breakfast" in meal_category
            or "breakfast" in category
            or bool(BREAKFAST_RECIPE_PATTERN.search(label))
        )
    if slot in {"lunch", "dinner"}:
        if categorized_for.intersection({"breakfast", "snack"}):
            return False
        if meal_category == slot or category == slot:
            return True
        return bool(SUBSTANTIAL_RECIPE_PATTERN.search(label))
    if slot == "snack":
        if categorized_for.intersection({"breakfast", "lunch", "dinner"}):
            return False
        return (
            "snack" in meal_category
            or "snack" in category
            or bool(SNACK_RECIPE_PATTERN.search(label))
        )
    return False


def _slot_category_priority(recipe, slot):
    if slot in {"early_morning", "mid_morning", "evening_snack"}:
        slot = "snack"
    meal_category = str(recipe.get("meal_category") or "").strip().casefold()
    category = str(recipe.get("category") or "").strip().casefold()
    if slot in meal_category or slot in category:
        return 0
    recognized_slots = ("breakfast", "lunch", "dinner", "snack")
    if any(
        other_slot in meal_category or other_slot in category
        for other_slot in recognized_slots
    ):
        return 2
    return 1


def _recipe_preference_score(recipe, answers, slot):
    label = (
        f"{_recipe_label(recipe)} {recipe.get('ingredients') or ''}"
    ).casefold()
    score = 0
    if answers.get("vegetables") in {"A few times a week", "Once or twice a week", "Rarely", "Rarely or never"}:
        score += 4 if any(term in label for term in ("vegetable", "palya", "poriyal", "greens")) else 0
    if answers.get("leafy") in {"Occasionally", "Rarely", "Rarely or never", "Once or twice a week"}:
        score += 3 if any(term in label for term in ("leafy", "spinach", "palak", "soppu", "saag")) else 0
    if answers.get("fruits") in {"Sometimes", "Rarely", "Rarely or never", "Once or twice a week"} and slot in {"snack", "early_morning", "mid_morning", "evening_snack"}:
        score += 3 if any(term in label for term in ("fruit", "banana", "apple", "guava")) else 0
    if answers.get("protein") in {"A few times a week", "Once or twice a week", "Rarely", "Rarely or never"}:
        score += 4 if any(
            term in label
            for term in (
                "dal", "pulse", "chana", "chickpea", "paneer", "egg", "chicken",
                "fish", "rajma", "lentil", "sprout", "bean",
            )
        ) else 0
    if answers.get("whole_grains") in {"Sometimes", "Rarely", "Rarely or never", "Once or twice a week"}:
        score += 3 if any(
            term in label
            for term in ("ragi", "millet", "jowar", "bajra", "brown rice", "oats", "whole wheat")
        ) else 0
    if answers.get("fried_food") in {"Every day", "Most days"}:
        score -= 3 if any(term in label for term in ("fried", "fry", "vada", "cutlet")) else 0
    if answers.get("packaged_snacks") in {"Every day", "Most days"}:
        score += 2 if any(term in label for term in ("traditional", "millet", "dal", "vegetable")) else 0
    staple = str(answers.get("staple_preference") or "").casefold()
    if staple == "rice" and any(term in label for term in ("rice", "chawal")):
        score += 3
    elif staple == "chapati or roti" and any(term in label for term in ("chapati", "roti")):
        score += 3
    elif staple == "millets" and any(term in label for term in ("millet", "ragi", "jowar", "bajra")):
        score += 3
    cuisine = str(recipe.get("cuisine_type") or recipe.get("category") or "").casefold()
    preferred_cuisine = str(answers.get("regional_cuisine") or "").casefold()
    if preferred_cuisine and preferred_cuisine in cuisine:
        score += 3
    likes = str(answers.get("likes") or "").casefold()
    if likes and any(term.strip() and term.strip() in label for term in re.split(r"[,;\n]", likes)):
        score += 5
    dislikes = str(answers.get("dislikes") or "").casefold()
    if dislikes and any(term.strip() and term.strip() in label for term in re.split(r"[,;\n]", dislikes)):
        score -= 20
    allergies = str(answers.get("allergies") or "").casefold()
    if allergies and any(term.strip() and term.strip() in label for term in re.split(r"[,;\n]", allergies)):
        score -= 100
    time_preference = str(answers.get("meal_complexity") or "")
    total_time = int(recipe.get("preparation_time") or 0) + int(recipe.get("cooking_time") or 0)
    if time_preference.startswith("Under 20") and total_time > 20:
        score -= 3
    return score


def _recipe_matches_user_restrictions(recipe, answers):
    content = " ".join(
        str(recipe.get(field) or "")
        for field in ("recipe_name", "ingredients", "description")
    ).casefold()
    restriction_stopwords = {
        "a", "about", "and", "am", "are", "avoid", "because", "do", "does",
        "food", "foods", "for", "have", "i", "in", "is", "it", "me", "my",
        "of", "on", "or", "please", "prefer", "should", "the", "this", "to",
        "would", "allergic", "allergy", "allergies", "dislike", "dislikes",
        "like", "not", "no", "known", "none", "nothing", "sure", "maybe",
    }

    def restriction_terms(value):
        normalized = str(value or "").casefold().strip()
        if not normalized or any(
            phrase in normalized
            for phrase in ("none", "no preference", "nothing", "n/a", "not applicable")
        ):
            return set()
        return {
            term for term in re.findall(r"[a-z]+", normalized)
            if term not in restriction_stopwords and len(term) > 1
        }

    allergen_aliases = {
        "gluten": {"wheat", "barley", "rye", "gluten"},
        "celiac": {"wheat", "barley", "rye", "gluten"},
        "wheat": {"wheat", "atta"},
        "dairy": {"milk", "curd", "yoghurt", "yogurt", "paneer", "cheese", "butter", "ghee", "cream"},
        "lactose": {"milk", "curd", "yoghurt", "yogurt", "paneer", "cheese", "butter", "cream"},
        "peanut": {"peanut", "groundnut"},
        "peanuts": {"peanut", "groundnut"},
        "groundnut": {"peanut", "groundnut"},
        "nut": {"almond", "cashew", "pistachio", "walnut", "hazelnut", "peanut", "groundnut"},
        "nuts": {"almond", "cashew", "pistachio", "walnut", "hazelnut", "peanut", "groundnut"},
        "shellfish": {"prawn", "shrimp", "crab", "lobster", "shellfish"},
        "shrimp": {"prawn", "shrimp"},
        "prawn": {"prawn", "shrimp"},
        "soy": {"soy", "soya", "soybean"},
        "soya": {"soy", "soya", "soybean"},
        "egg": {"egg", "eggs"},
        "eggs": {"egg", "eggs"},
        "seafood": {"fish", "prawn", "shrimp", "crab", "lobster"},
        "almonds": {"almond"},
        "cashews": {"cashew"},
        "walnuts": {"walnut"},
        "pistachios": {"pistachio"},
    }

    def contains_word(text, word):
        parts = [re.escape(part) for part in word.split()]
        pattern = r"\b" + r"\s+".join(parts[:-1] + [parts[-1] + "s?"]) + r"\b"
        return re.search(pattern, text) is not None

    allergy_terms = restriction_terms(answers.get("allergies"))
    if allergy_terms and any(
        contains_word(content, alias)
        for term in allergy_terms
        for alias in allergen_aliases.get(term, {term})
    ):
        return False
    dislike_terms = restriction_terms(answers.get("dislikes"))
    if dislike_terms and any(
        contains_word(content, term)
        or (term.endswith("s") and contains_word(content, term[:-1]))
        for term in dislike_terms
    ):
        return False
    return True


def _recipe_identifier(recipe):
    return str(recipe.get("recipe_id") or recipe.get("recipe_name") or "").casefold()


def _is_plain_staple(recipe):
    recipe_name = str(recipe.get("recipe_name") or "")
    return bool(PLAIN_STAPLE_PATTERN.search(recipe_name)) and not bool(
        MEAL_COMPONENT_PATTERN.search(recipe_name)
    )


def _compose_main_meal(recipe, compatible_recipes, answers, slot, used_recipe_ids):
    recipe_name = str(recipe.get("recipe_name") or "").strip()
    components = [recipe_name]
    has_staple = bool(MEAL_STAPLE_PATTERN.search(recipe_name))
    has_protein = bool(MEAL_PROTEIN_PATTERN.search(recipe_name))
    has_vegetable = bool(MEAL_VEGETABLE_PATTERN.search(recipe_name))

    if not has_staple:
        staple_options = [
            item for item in compatible_recipes
            if _recipe_identifier(item) != _recipe_identifier(recipe)
            and MEAL_STAPLE_PATTERN.search(str(item.get("recipe_name") or ""))
        ]
        if not staple_options:
            raise ValueError(
                f"No suitable rice, roti, or grain recipe is available to complete "
                f"{slot}. Add a solid staple recipe and try again."
            )
        staple_options.sort(
            key=lambda item: (
                not _is_plain_staple(item),
                -_recipe_preference_score(item, answers, slot),
                str(item.get("recipe_name") or "").casefold(),
            )
        )
        unused_staples = [
            item for item in staple_options
            if _recipe_identifier(item) not in used_recipe_ids
        ]
        staple = (unused_staples or staple_options)[0]
        used_recipe_ids.add(_recipe_identifier(staple))
        components.insert(0, str(staple.get("recipe_name") or "").strip())

    for component_pattern, component_present, component_label in (
        (MEAL_PROTEIN_PATTERN, has_protein, "protein"),
        (MEAL_VEGETABLE_PATTERN, has_vegetable, "vegetable"),
    ):
        if component_present:
            continue
        component_options = [
            item for item in compatible_recipes
            if _recipe_identifier(item) != _recipe_identifier(recipe)
            and component_pattern.search(str(item.get("recipe_name") or ""))
            and not MEAL_SIDE_EXCLUSION_PATTERN.search(
                str(item.get("recipe_name") or "")
            )
        ]
        vegetarian_components = [
            item for item in component_options
            if _recipe_dietary_type(item) == "Vegetarian"
        ]
        component_options = vegetarian_components or component_options
        if not component_options:
            raise ValueError(
                f"No suitable {component_label} recipe is available to "
                f"complete {slot}. Add a solid side-dish recipe and try again."
            )
        component_options.sort(
            key=lambda item: (
                _slot_category_priority(item, slot),
                -_recipe_preference_score(item, answers, slot),
                str(item.get("recipe_name") or "").casefold(),
            )
        )
        unused_components = [
            item for item in component_options
            if _recipe_identifier(item) not in used_recipe_ids
        ]
        component = (unused_components or component_options)[0]
        used_recipe_ids.add(_recipe_identifier(component))
        components.append(str(component.get("recipe_name") or "").strip())
        has_protein = has_protein or bool(
            MEAL_PROTEIN_PATTERN.search(str(component.get("recipe_name") or ""))
        )
        has_vegetable = has_vegetable or bool(
            MEAL_VEGETABLE_PATTERN.search(str(component.get("recipe_name") or ""))
        )

    return " + ".join(component for component in components if component)


def _generate_seven_day_meal_plan(recipes, answers, dietary_preference):
    if dietary_preference not in DIETARY_PREFERENCES:
        raise ValueError("Select Vegetarian, Non-Vegetarian, or Eggetarian.")

    suitable = [
        recipe for recipe in recipes
        if _recipe_matches_preference(recipe, dietary_preference)
        and not _recipe_is_liquid(recipe)
        and _recipe_matches_user_restrictions(recipe, answers)
    ]
    if not suitable:
        raise ValueError(
            "No solid recipes match this dietary preference yet. Add suitable recipes "
            "to the MySQL recipe catalog before generating a plan."
        )

    pools = {}
    for slot in MEAL_PLAN_SLOTS:
        pool = [recipe for recipe in suitable if _recipe_matches_slot(recipe, slot)]
        if not pool:
            if slot == "snack":
                pool = suitable
            else:
                pool = [
                    recipe for recipe in suitable
                    if SUBSTANTIAL_RECIPE_PATTERN.search(_recipe_label(recipe))
                ]
        if not pool:
            raise ValueError(
                f"No suitable solid-food recipes are available for {slot}. "
                "Add categorized recipes to the MySQL recipe catalog and try again."
            )
        pools[slot] = pool

    animal_targets = {}
    if dietary_preference == "Non-Vegetarian":
        animal_targets = {
            (1, "breakfast"): "egg",
            (2, "lunch"): "chicken",
            (3, "lunch"): "chicken",
            (4, "dinner"): "fish",
            (5, "dinner"): "fish",
        }
    elif dietary_preference == "Eggetarian":
        animal_targets = {
            (1, "breakfast"): "egg",
            (3, "breakfast"): "egg",
            (5, "breakfast"): "egg",
        }

    family_answer = str(answers.get("family_members") or "")
    family_match = re.search(r"\d+", family_answer)
    plan_servings = int(family_match.group()) if family_answer and family_match else 4
    if "5 or more" in family_answer:
        plan_servings = 5

    meal_plan = []
    selected_ids = set()
    for day_index, day_name in enumerate(MEAL_PLAN_DAYS):
        day_plan = {"day": day_name}
        for slot in MEAL_PLAN_SLOTS:
            pool = pools[slot]
            target_type = animal_targets.get((day_index, slot))
            if target_type:
                targeted = [
                    recipe for recipe in pool
                    if _recipe_animal_kind(recipe) == target_type
                ]
                if targeted:
                    pool = targeted
                else:
                    pool = [
                        recipe for recipe in pool
                        if _recipe_dietary_type(recipe) == "Vegetarian"
                    ] or pool
            elif dietary_preference == "Vegetarian":
                pool = [
                    recipe for recipe in pool
                    if _recipe_dietary_type(recipe) == "Vegetarian"
                ] or pool

            random.shuffle(pool)
            ranked = sorted(
                pool,
                key=lambda recipe: (
                    _slot_category_priority(recipe, slot),
                    -_recipe_preference_score(recipe, answers, slot),
                ),
            )
            unseen = [
                recipe for recipe in ranked
                if _recipe_identifier(recipe) not in selected_ids
            ]
            selected = (unseen or ranked)[0]
            selected_ids.add(_recipe_identifier(selected))
            selected = dict(selected)
            selected["plan_meal_category"] = slot.title()
            selected["plan_dietary_type"] = _recipe_dietary_type(selected)
            selected["plan_food_type"] = "Solid"
            selected["plan_meal_name"] = str(selected.get("recipe_name") or "")
            selected["plan_servings"] = plan_servings
            day_plan[slot] = selected
        meal_plan.append(day_plan)
    return meal_plan


@user_bp.route("/dashboard")
@login_required
def dashboard():
    analytics = quiz_analysis_for_user(session["user_id"])
    plan = latest_meal_plan(session["user_id"])
    food_preferences = fetch_one(
        "SELECT dietary_preference FROM user_food_preferences WHERE user_id=%s",
        (session["user_id"],),
    )
    return render_template(
        "citizen/dashboard.html",
        quiz_analytics=analytics,
        meal_plan=plan,
        food_preferences=food_preferences,
    )


@user_bp.route("/homemaker")
@login_required
def homemaker_dashboard():
    modules = fetch_all("SELECT * FROM learning_modules WHERE is_active=TRUE ORDER BY display_order")
    recipes = fetch_all("SELECT * FROM recipes ORDER BY recipe_name LIMIT 6")
    recipe_total = fetch_one("SELECT COUNT(*) AS total FROM recipes")["total"]
    collection_rows = fetch_all(
        """
        SELECT category, COUNT(*) AS recipe_count
        FROM recipes
        WHERE category IN (
            'Healthy Desserts', 'Healthy Snacks',
            'Healthy Drinks', 'Healthy Dinner'
        )
        GROUP BY category
        """
    )
    collection_counts = {
        row["category"]: row["recipe_count"] for row in collection_rows
    }
    recipe_collections = [
        {"category": category, "count": collection_counts.get(category, 0)}
        for category in (
            "Healthy Snacks",
            "Healthy Drinks",
            "Healthy Dinner",
            "Healthy Desserts",
        )
    ]
    campaigns = fetch_all("SELECT * FROM awareness_campaigns WHERE is_active=TRUE")
    meal_plan = latest_meal_plan(session["user_id"])
    quiz_profile = session.get("homemaker_quiz")
    analytics = quiz_analysis_for_user(session["user_id"])
    food_preferences = fetch_one(
        "SELECT dietary_preference FROM user_food_preferences WHERE user_id=%s",
        (session["user_id"],),
    )
    return render_template(
        "homemaker/dashboard.html",
        modules=modules,
        recipes=recipes,
        recipe_total=recipe_total,
        recipe_collections=recipe_collections,
        campaigns=campaigns,
        meal_plan=meal_plan,
        quiz_profile=quiz_profile,
        quiz_analytics=analytics,
        food_preferences=food_preferences,
    )


@user_bp.route("/profile/food-preferences", methods=["POST"])
@login_required
def update_food_preferences():
    preference = request.form.get("dietary_preference", "").strip()
    existing = fetch_one(
        "SELECT preference_answers FROM user_food_preferences WHERE user_id=%s",
        (session["user_id"],),
    )
    if preference not in DIETARY_PREFERENCES:
        flash("Choose Vegetarian, Eggetarian, or Non-Vegetarian.", "danger")
    else:
        import json

        answers = json.loads(existing["preference_answers"]) if existing and existing["preference_answers"] else {}
        save_food_preference(session["user_id"], preference, answers)
        flash("Your meal-planning preference has been updated.", "success")
    dashboard_endpoint = (
        "user.homemaker_dashboard"
        if session.get("role_name") == "Homemaker"
        else "user.dashboard"
    )
    return redirect(url_for(dashboard_endpoint))


@user_bp.route("/homemaker/meal-quiz", methods=["GET", "POST"])
@login_required
def homemaker_meal_quiz():
    if session.get("role_name") != "Homemaker":
        flash("This quiz is for homemaker accounts.", "danger")
        return redirect(url_for("user.dashboard"))
    from app.routes.quiz_routes import _analysis_for_attempt, _answer_snapshot, _save_plan_and_preferences

    draft_key = "homemaker_quiz_draft"
    user_id = session["user_id"]
    if request.method == "POST":
        if request.form.get("action") == "start_new":
            session.pop(draft_key, None)
            return redirect(url_for(
                "user.homemaker_meal_quiz",
                difficulty=request.form.get("difficulty", "Beginner"),
            ))
    draft = session.get(draft_key)
    if not isinstance(draft, dict) or draft.get("user_id") != user_id:
        difficulty = request.values.get("difficulty", "Beginner")
        if difficulty not in DIFFICULTY_LEVELS:
            difficulty = "Beginner"
        questions = select_quiz_questions(user_id, difficulty)
        draft = {
            "user_id": user_id,
            "difficulty": difficulty,
            "question_ids": [question["question_id"] for question in questions],
            "answers": {},
        }
        session[draft_key] = draft
    else:
        questions = select_quiz_questions(
            user_id,
            draft.get("difficulty", "Beginner"),
            draft.get("question_ids"),
        )

    if request.method == "POST":
        if request.form.get("action") == "save_draft":
            draft["answers"] = _answer_snapshot(questions, request.form)
            session[draft_key] = draft
            flash("Your household quiz progress has been saved.", "success")
            return redirect(url_for("user.homemaker_meal_quiz"))
        try:
            result = persist_quiz_attempt(
                user_id,
                "Homemaker",
                draft["difficulty"],
                questions,
                request.form,
                quiz_type="household",
            )
            _save_plan_and_preferences(user_id, result)
        except ValueError as error:
            flash(str(error), "danger")
            saved_answers = _answer_snapshot(questions, request.form)
        else:
            result["analysis"] = _analysis_for_attempt(result)
            session["homemaker_quiz"] = result
            session.pop(draft_key, None)
            flash("Your household quiz and seven-day meal plan are saved.", "success")
            return redirect(url_for("user.homemaker_dashboard"))
    else:
        saved_answers = draft.get("answers", {})

    return render_template(
        "homemaker/quiz.html",
        questions=questions,
        difficulty=draft["difficulty"],
        difficulty_levels=DIFFICULTY_LEVELS,
        saved_answers=saved_answers,
        quiz_mode="household",
        quiz_action=url_for("user.homemaker_meal_quiz"),
    )


@user_bp.route("/feedback", methods=["GET", "POST"])
@login_required
def feedback():
    from flask import flash, request, session
    from app.db import execute

    if request.method == "POST":
        message = request.form.get("message", "").strip()
        rating = request.form.get("rating", type=int)
        if not message:
            flash("Please enter feedback.", "danger")
        else:
            execute(
                "INSERT INTO feedback (user_id, rating, message) VALUES (%s, %s, %s)",
                (session["user_id"], rating, message),
            )
            flash("Thank you for your feedback.", "success")
    return render_template("feedback.html")
