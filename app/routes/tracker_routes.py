import calendar
import re
from collections import Counter
from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

from app.db import execute, fetch_all, fetch_one, get_db

tracker_bp = Blueprint("tracker", __name__, url_prefix="/tracker")

MEAL_TYPES = (
    "Breakfast",
    "Morning Snack",
    "Lunch",
    "Evening Snack",
    "Dinner",
    "Other",
)
UNITS = (
    ("g", "Grams (g)"),
    ("kg", "Kilograms (kg)"),
    ("ml", "Millilitres (ml)"),
    ("l", "Litres (L)"),
    ("cup", "Cups"),
    ("bowl", "Bowls"),
    ("tbsp", "Tablespoons"),
    ("tsp", "Teaspoons"),
    ("piece", "Pieces"),
    ("serving", "Servings"),
)
NUTRIENTS = (
    ("calories", "Calories", "kcal", "calories_kcal"),
    ("protein", "Protein", "g", "protein_g"),
    ("carbohydrates", "Carbohydrates", "g", "carbohydrates_g"),
    ("fat", "Fat", "g", "fat_g"),
    ("fiber", "Fibre", "g", "fiber_g"),
    ("sugar", "Sugar", "g", "sugar_g"),
)
GOAL_FIELDS = (
    ("calorie_goal_kcal", "calories", "Calories", "kcal"),
    ("protein_goal_g", "protein", "Protein", "g"),
    ("carbohydrates_goal_g", "carbohydrates", "Carbohydrates", "g"),
    ("fat_goal_g", "fat", "Fat", "g"),
    ("fiber_goal_g", "fiber", "Fibre", "g"),
)
MAX_MEAL_ITEMS = 30
FASTING_SCHEDULES = {
    "12:12": {"fasting_start": "20:00", "eating_start": "08:00", "eating_end": "20:00"},
    "14:10": {"fasting_start": "19:00", "eating_start": "09:00", "eating_end": "19:00"},
    "16:8": {"fasting_start": "18:00", "eating_start": "10:00", "eating_end": "18:00"},
}
FASTING_SCHEDULE_NAMES = (*FASTING_SCHEDULES, "Custom", "Normal Eating")


def _decimal(value):
    if value is None or str(value).strip() == "":
        return None
    try:
        result = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None
    if not result.is_finite():
        return None
    return result


def _date_value(value, fallback):
    try:
        return datetime.strptime(str(value), "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return fallback


def _time_label(value):
    if isinstance(value, time):
        return value.strftime("%H:%M")
    if isinstance(value, timedelta):
        seconds = int(value.total_seconds()) % (24 * 60 * 60)
        return f"{seconds // 3600:02d}:{(seconds % 3600) // 60:02d}"
    if value is None:
        return ""
    return str(value)[:5]


def _clock_minutes(value):
    label = _time_label(value)
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", label):
        return None
    hours, minutes = (int(part) for part in label.split(":"))
    return hours * 60 + minutes


def _minutes_between(start, end):
    start_minutes = _clock_minutes(start)
    end_minutes = _clock_minutes(end)
    if start_minutes is None or end_minutes is None:
        return 0
    return (end_minutes - start_minutes) % (24 * 60)


def _format_duration(minutes):
    hours, remaining_minutes = divmod(max(0, int(minutes)), 60)
    return f"{hours}h {remaining_minutes:02d}m"


def _time_window_progress(now, start, duration):
    elapsed = (now.hour * 60 + now.minute - _clock_minutes(start)) % (24 * 60)
    if elapsed < duration:
        return True, elapsed
    return False, 0


def _fasting_preferences(user_id):
    preferences = fetch_one(
        "SELECT * FROM fasting_preferences WHERE user_id=%s", (user_id,)
    )
    if preferences:
        preferences["fasting_start"] = _time_label(preferences["fasting_start"])
        preferences["eating_start"] = _time_label(preferences["eating_start"])
        preferences["eating_end"] = _time_label(preferences["eating_end"])
        return preferences
    return {
        "user_id": user_id,
        "schedule_name": "Normal Eating",
        "fasting_start": "20:00",
        "eating_start": "08:00",
        "eating_end": "20:00",
        "fasting_duration_minutes": 720,
        "eating_duration_minutes": 720,
        "reminders_enabled": False,
        "reminder_window_open": False,
        "reminder_window_close": False,
        "reminder_fasting_start": False,
        "reminder_fasting_complete": False,
    }


def _fasting_meal_message(user_id, meal_date, meal_time, preferences):
    if preferences["schedule_name"] == "Normal Eating":
        return "Meal recorded. Normal Eating has no restricted window."
    eating_duration = int(preferences["eating_duration_minutes"])
    meal_minutes = _clock_minutes(meal_time)
    start_minutes = _clock_minutes(preferences["eating_start"])
    inside_window = (meal_minutes - start_minutes) % (24 * 60) < eating_duration
    latest = fetch_one(
        """
        SELECT ended_at FROM fasting_sessions
        WHERE user_id=%s AND completion_status='completed' AND ended_at IS NOT NULL
        ORDER BY ended_at DESC LIMIT 1
        """,
        (user_id,),
    )
    meal_datetime = datetime.combine(meal_date, datetime.strptime(meal_time, "%H:%M").time())
    recently_completed = bool(
        latest
        and latest["ended_at"] <= meal_datetime
        and meal_datetime - latest["ended_at"] <= timedelta(hours=2)
    )
    if recently_completed:
        window_message = "within" if inside_window else "outside"
        return f"Fasting period completed. Meal recorded {window_message} your eating window."
    if inside_window:
        return "Meal recorded within your eating window."
    return (
        "Meal recorded outside your eating window. It has been saved as logged; "
        "you can change or stop your schedule at any time."
    )


def _fasting_session_for_display(row, now):
    started_at = row["started_at"]
    ended_at = row["ended_at"]
    elapsed = (
        max(0, int(((ended_at or now) - started_at).total_seconds() // 60))
        if started_at
        else 0
    )
    planned = int(row["planned_duration_minutes"])
    return {
        **row,
        "elapsed_minutes": elapsed,
        "remaining_minutes": max(0, planned - elapsed),
        "expected_end": started_at + timedelta(minutes=planned),
        "duration_label": _format_duration(elapsed),
        "planned_label": _format_duration(planned),
        "status_label": (
            "Fasting Completed"
            if row["completion_status"] == "completed"
            or (ended_at is None and elapsed >= planned)
            else "Fasting in Progress"
            if ended_at is None
            else "Interrupted"
        ),
    }


def _fasting_context(user_id, selected_date):
    preferences = _fasting_preferences(user_id)
    now = datetime.now().replace(second=0, microsecond=0)
    active = fetch_one(
        """
        SELECT session_id, started_at, ended_at, planned_duration_minutes,
               duration_minutes, completion_status
        FROM fasting_sessions
        WHERE user_id=%s AND ended_at IS NULL
        """,
        (user_id,),
    )
    if active:
        active = _fasting_session_for_display(active, now)

    history_start = selected_date - timedelta(days=29)
    history_end = selected_date + timedelta(days=1)
    sessions = fetch_all(
        """
        SELECT session_id, started_at, ended_at, planned_duration_minutes,
               duration_minutes, completion_status
        FROM fasting_sessions
        WHERE user_id=%s
          AND (
              (started_at >= %s AND started_at < %s)
              OR (ended_at >= %s AND ended_at < %s)
          )
        ORDER BY started_at DESC, session_id DESC
        """,
        (user_id, history_start, history_end, history_start, history_end),
    )
    sessions = [_fasting_session_for_display(row, now) for row in sessions]

    week_start = selected_date - timedelta(days=6)
    week_sessions = [
        row for row in sessions
        if row["ended_at"]
        and week_start <= row["ended_at"].date() <= selected_date
    ]
    completed = [row for row in week_sessions if row["completion_status"] == "completed"]
    durations = [int(row["duration_minutes"] or 0) for row in week_sessions]
    fasting_minutes_today = sum(
        int(row["duration_minutes"] or 0)
        for row in sessions
        if row["ended_at"] and row["ended_at"].date() == selected_date
    )
    if active and selected_date == now.date():
        fasting_minutes_today += active["elapsed_minutes"]

    planned_fast = int(preferences["fasting_duration_minutes"])
    planned_eating = int(preferences["eating_duration_minutes"])
    normal_eating = preferences["schedule_name"] == "Normal Eating"
    if normal_eating:
        status = "Normal Eating"
        fasting_progress = eating_progress = 0
    elif selected_date == now.date():
        in_eating, eating_elapsed = _time_window_progress(
            now, preferences["eating_start"], planned_eating
        )
        in_fasting, fasting_elapsed = _time_window_progress(
            now, preferences["fasting_start"], planned_fast
        )
        completed_today = any(
            row["ended_at"] and row["ended_at"].date() == selected_date
            and row["completion_status"] == "completed"
            for row in sessions
        )
        if active:
            status = active["status_label"]
        elif in_eating:
            status = "Fasting Completed" if completed_today else "Eating Window"
        elif in_fasting:
            status = "Fasting not started"
        else:
            status = "Schedule boundary"
        if active:
            fasting_progress = min(
                100, round(active["elapsed_minutes"] * 100 / max(1, planned_fast))
            )
        elif in_fasting:
            fasting_progress = min(100, round(fasting_elapsed * 100 / max(1, planned_fast)))
        else:
            fasting_progress = 100 if in_eating else 0
        eating_progress = (
            min(100, round(eating_elapsed * 100 / max(1, planned_eating)))
            if in_eating
            else 0
        )
    else:
        status = active["status_label"] if active else "No active fasting session"
        fasting_progress = min(
            100, round(fasting_minutes_today * 100 / max(1, planned_fast))
        )
        eating_progress = 0

    planned_daily_fast = 0 if normal_eating else planned_fast
    fasting_progress = min(100, max(fasting_progress, min(
        100, round(fasting_minutes_today * 100 / max(1, planned_fast))
    )))
    week_days = {row["ended_at"].date() for row in completed}
    average_minutes = (
        round(sum(durations) / len(durations)) if durations else None
    )
    return {
        "preferences": preferences,
        "active_session": active,
        "sessions": sessions,
        "weekly_sessions": week_sessions,
        "weekly_completed": len(completed),
        "weekly_interrupted": sum(
            1 for row in week_sessions if row["completion_status"] == "interrupted"
        ),
        "weekly_consistency": round(len(week_days) * 100 / 7),
        "weekly_average_minutes": average_minutes,
        "weekly_average_label": _format_duration(average_minutes) if average_minutes is not None else "—",
        "fasting_minutes_today": fasting_minutes_today,
        "fasting_duration_label": _format_duration(planned_fast),
        "eating_duration_label": _format_duration(planned_eating),
        "planned_daily_fast": planned_daily_fast,
        "fasting_progress": fasting_progress,
        "eating_progress": eating_progress,
        "status": status,
        "now": now,
        "normal_eating": normal_eating,
        "selected_date": selected_date,
    }


def _quantity_label(amount, unit):
    if amount is None or not unit:
        return ""
    normalized = amount.normalize()
    amount_text = format(normalized, "f")
    labels = {
        "g": "g",
        "kg": "kg",
        "ml": "ml",
        "l": "L",
        "cup": "cup",
        "bowl": "bowl",
        "tbsp": "tbsp",
        "tsp": "tsp",
        "piece": "piece",
        "serving": "serving",
    }
    unit_text = labels[unit]
    if amount != 1 and unit in {"cup", "bowl", "tbsp", "tsp", "piece", "serving"}:
        unit_text += "s"
    return f"{amount_text} {unit_text}"


def _parse_legacy_quantity(value):
    if not value:
        return None, None
    match = re.fullmatch(
        r"\s*(\d+(?:\.\d+)?)\s*(g|kg|ml|l|cups?|bowls?|tbsp|tablespoons?|tsp|teaspoons?|pieces?|servings?)\s*",
        str(value),
        re.IGNORECASE,
    )
    if not match:
        return None, None
    unit_text = match.group(2).casefold()
    aliases = {
        "tablespoon": "tbsp",
        "tablespoons": "tbsp",
        "teaspoon": "tsp",
        "teaspoons": "tsp",
        "cups": "cup",
        "bowls": "bowl",
        "pieces": "piece",
        "servings": "serving",
    }
    return Decimal(match.group(1)), aliases.get(unit_text, unit_text.rstrip("s"))


def _reference_grams(food, unit):
    reference = str(food.get("serving_reference") or "").casefold()
    approximate = "approx" in reference or "estimate" in reference
    patterns = {
        "ml": r"ml|millilit(?:re|er)s?",
        "l": r"l|lit(?:re|er)s?",
        "cup": r"cups?",
        "bowl": r"bowls?",
        "tbsp": r"tbsp|tablespoons?",
        "tsp": r"tsp|teaspoons?",
        "piece": r"pieces?",
    }
    if unit == "serving":
        match = re.search(r"(\d+(?:\.\d+)?)\s*g\b", reference)
        if match and ("serving" in reference or "edible portion" in reference):
            return Decimal(match.group(1)), True
        return None, False
    unit_pattern = patterns.get(unit)
    if not unit_pattern:
        return None, False
    match = re.search(
        rf"(\d+(?:\.\d+)?)\s*(?:{unit_pattern})\b[^.;]*?(\d+(?:\.\d+)?)\s*g\b",
        reference,
    )
    if not match:
        return None, False
    reference_amount = Decimal(match.group(1))
    reference_grams = Decimal(match.group(2))
    if reference_amount <= 0:
        return None, False
    return reference_grams / reference_amount, approximate


def _quantity_to_grams(food, amount, unit):
    if amount is None or amount <= 0:
        return None, False, "Enter a quantity greater than zero."
    if unit == "g":
        return amount, False, "Calculated from the entered weight."
    if unit == "kg":
        return amount * Decimal(1000), False, "Calculated from the entered weight."
    grams_per_unit, approximate = _reference_grams(food, unit)
    if grams_per_unit is None:
        return None, False, (
            "No food-specific conversion is available. Enter this food in grams "
            "to calculate nutrition."
        )
    note = "Converted using the food serving reference."
    if approximate:
        note = "Approximate conversion using the food serving reference."
    return amount * grams_per_unit, approximate, note


def _nutrition_for(food, quantity_grams):
    if not food or quantity_grams is None or quantity_grams <= 0:
        return None
    values = {}
    for key, _label, _unit, field in NUTRIENTS:
        amount_per_100g = _decimal(food.get(field))
        values[key] = (
            (amount_per_100g * quantity_grams / Decimal(100)).quantize(
                Decimal("0.000001"), rounding=ROUND_HALF_UP
            )
            if amount_per_100g is not None
            else None
        )
    return values if any(value is not None for value in values.values()) else None


def _nutrition_for_recipe(recipe, servings):
    if not recipe or servings is None or servings <= 0:
        return None
    fields = (
        ("calories", "calories_per_serving"),
        ("protein", "protein_g"),
        ("carbohydrates", "carbohydrates_g"),
        ("fat", "fat_g"),
        ("fiber", "fiber_g"),
    )
    values = {}
    for key, field in fields:
        amount_per_serving = _decimal(recipe.get(field))
        values[key] = (
            (amount_per_serving * servings).quantize(
                Decimal("0.000001"), rounding=ROUND_HALF_UP
            )
            if amount_per_serving is not None
            else None
        )
    return values if any(value is not None for value in values.values()) else None


def _summarize_items(items):
    summaries = {}
    has_any_data = False
    complete = bool(items)
    for key, _label, _unit, _field in NUTRIENTS:
        values = [
            item["nutrition"][key]
            for item in items
            if item.get("nutrition") is not None
            and item["nutrition"].get(key) is not None
        ]
        has_any_data = has_any_data or bool(values)
        complete = complete and len(values) == len(items)
        summaries[key] = sum(values, Decimal(0)) if values else None
    return {
        "values": summaries,
        "has_data": has_any_data,
        "complete": complete,
        "status": "complete" if complete else ("partial" if has_any_data else "unavailable"),
    }


def _present_entry(row):
    amount = _decimal(row.get("quantity_value"))
    unit = row.get("quantity_unit")
    if amount is None or not unit:
        amount, unit = _parse_legacy_quantity(row.get("quantity_reference"))
    grams = _decimal(row.get("quantity_grams"))
    approximate = bool(row.get("conversion_is_approximate"))
    note = row.get("conversion_note") or ""
    if grams is None and amount is not None and unit:
        grams, approximate, note = _quantity_to_grams(row, amount, unit)
    if not note and grams is None:
        note = "Nutrition data unavailable for this quantity."
    recipe = row if row.get("recipe_id") is not None else None
    food = row if row.get("food_id") is not None else None
    if recipe:
        recipe_values = {
            "calories_per_serving": row.get("calories_per_serving"),
            "protein_g": row.get("recipe_protein_g"),
            "carbohydrates_g": row.get("recipe_carbohydrates_g"),
            "fat_g": row.get("recipe_fat_g"),
            "fiber_g": row.get("recipe_fiber_g"),
        }
        nutrition = _nutrition_for_recipe(recipe_values, amount) if unit == "serving" else None
    else:
        nutrition = _nutrition_for(food, grams)
    return {
        "entry_id": row.get("entry_id"),
        "food_id": row.get("food_id"),
        "food_name": row.get("food_name") or "Food",
        "category_name": row.get("category_name") or "",
        "quantity_value": amount,
        "quantity_unit": unit,
        "quantity_reference": row.get("quantity_reference") or (
            _quantity_label(amount, unit) if amount is not None and unit else ""
        ),
        "quantity_grams": grams,
        "conversion_is_approximate": approximate,
        "conversion_note": note,
        "serving_reference": row.get("serving_reference") or "",
        "data_quality": row.get("data_quality") or "",
        "nutrition": nutrition,
        "vitamins": row.get("vitamins") or "",
        "minerals": row.get("minerals") or "",
    }


def _meal_select_sql():
    return """
        SELECT m.meal_id, m.meal_name, m.meal_date, m.meal_time, m.notes,
               m.is_favorite,
               t.entry_id, t.food_id, t.recipe_id, t.food_name, t.category_name,
               t.quantity_reference, t.quantity_value, t.quantity_unit,
               t.quantity_grams, t.conversion_is_approximate, t.conversion_note,
               f.serving_reference, f.calories_kcal, f.protein_g,
               f.carbohydrates_g, f.fat_g, f.fiber_g, f.sugar_g,
               f.vitamins, f.minerals, f.data_quality,
               r.calories_per_serving, r.protein_g AS recipe_protein_g,
               r.carbohydrates_g AS recipe_carbohydrates_g,
               r.fat_g AS recipe_fat_g, r.fiber_g AS recipe_fiber_g
        FROM meal_records m
        LEFT JOIN tracker_entries t ON t.meal_id=m.meal_id
        LEFT JOIN foods f ON f.food_id=t.food_id
        LEFT JOIN recipes r ON r.recipe_id=t.recipe_id
        WHERE m.user_id=%s
    """


def _load_meals(user_id, start_date=None, end_date=None, search="", favorites_only=False):
    sql = _meal_select_sql()
    params = [user_id]
    if favorites_only:
        sql += " AND m.is_favorite=TRUE"
    if start_date:
        sql += " AND m.meal_date >= %s"
        params.append(start_date)
    if end_date:
        sql += " AND m.meal_date <= %s"
        params.append(end_date)
    if search:
        sql += """
            AND EXISTS (
                SELECT 1 FROM tracker_entries sx
                WHERE sx.meal_id=m.meal_id
                  AND (sx.food_name LIKE %s OR sx.category_name LIKE %s)
            )
        """
        params.extend((f"%{search}%", f"%{search}%"))
    sql += " ORDER BY m.meal_date DESC, m.meal_time DESC, m.meal_id DESC, t.entry_id"
    rows = fetch_all(sql, tuple(params))
    grouped = {}
    for row in rows:
        meal_id = row["meal_id"]
        if meal_id not in grouped:
            grouped[meal_id] = {
                "meal_id": meal_id,
                "meal_name": row["meal_name"],
                "meal_date": row["meal_date"],
                "meal_time": _time_label(row["meal_time"]),
                "notes": row["notes"] or "",
                "is_favorite": bool(row.get("is_favorite")),
                "items": [],
            }
        if row.get("entry_id") is not None:
            grouped[meal_id]["items"].append(_present_entry(row))
    meals = list(grouped.values())
    for meal in meals:
        meal["nutrition_summary"] = _summarize_items(meal["items"])
    return meals


def _daily_summary(meals):
    items = [item for meal in meals for item in meal["items"]]
    return _summarize_items(items)


def _average_daily_nutrition(daily_summaries):
    averages = []
    for key, label, unit, _field in NUTRIENTS[:5]:
        values = [
            summary["values"][key]
            for summary in daily_summaries.values()
            if summary["values"][key] is not None
        ]
        averages.append(
            {
                "key": key,
                "label": label,
                "unit": unit,
                "value": (
                    (sum(values, Decimal(0)) / len(values)).quantize(
                        Decimal("0.1"), rounding=ROUND_HALF_UP
                    )
                    if values
                    else None
                ),
                "days": len(values),
            }
        )
    return averages


def _catalog_alternatives(frequent_foods, foods):
    foods_by_name = {
        str(food.get("food_name") or "").casefold(): food
        for food in foods
    }
    alternatives = []
    for frequent in frequent_foods[:5]:
        original = foods_by_name.get(frequent["name"].casefold())
        if not original:
            continue
        original_category = str(original.get("category_name") or "").casefold()
        original_values = {
            key: _decimal(original.get(field))
            for key, field in (
                ("protein", "protein_g"),
                ("fiber", "fiber_g"),
                ("sugar", "sugar_g"),
            )
        }
        if not original_category or any(value is None for value in original_values.values()):
            continue
        candidates = []
        for food in foods:
            values = {
                key: _decimal(food.get(field))
                for key, field in (
                    ("protein", "protein_g"),
                    ("fiber", "fiber_g"),
                    ("sugar", "sugar_g"),
                )
            }
            if (
                str(food.get("food_name") or "").casefold() == frequent["name"].casefold()
                or str(food.get("category_name") or "").casefold() != original_category
                or any(value is None for value in values.values())
                or values["sugar"] > original_values["sugar"]
                or not (
                    values["protein"] > original_values["protein"]
                    or values["fiber"] > original_values["fiber"]
                )
            ):
                continue
            candidates.append((food, values))
        candidates.sort(
            key=lambda candidate: (
                candidate[1]["fiber"] > original_values["fiber"],
                candidate[1]["protein"] > original_values["protein"],
                candidate[1]["fiber"],
                candidate[1]["protein"],
            ),
            reverse=True,
        )
        if candidates:
            alternatives.append(
                {
                    "original": original["food_name"],
                    "original_values": original_values,
                    "alternatives": [
                        {
                            "name": food["food_name"],
                            "protein": values["protein"],
                            "fiber": values["fiber"],
                            "sugar": values["sugar"],
                        }
                        for food, values in candidates[:2]
                    ],
                }
            )
    return alternatives


def _daily_meal_score(meals, water_total):
    items = [item for meal in meals for item in meal["items"]]
    meal_types_logged = {
        meal["meal_name"]
        for meal in meals
        if meal["meal_name"] in {"Breakfast", "Lunch", "Dinner", "Morning Snack", "Evening Snack"}
    }
    food_names = {item["food_name"].casefold() for item in items if item.get("food_name")}
    categories = {
        str(item.get("category_name") or "").casefold()
        for item in items
        if item.get("category_name")
    }
    nutrition = _daily_summary(meals)["values"]
    components = [
        {"label": "Meal logging", "score": min(20, len(meal_types_logged) * 5), "maximum": 20},
        {"label": "Food variety", "score": min(20, len(food_names) * 4), "maximum": 20},
        {
            "label": "Fruit and vegetable variety",
            "score": (10 if any("fruit" in category for category in categories) else 0)
            + (10 if any("vegetable" in category or "leafy" in category for category in categories) else 0),
            "maximum": 20,
        },
        {"label": "Protein data recorded", "score": 15 if nutrition["protein"] is not None and nutrition["protein"] > 0 else 0, "maximum": 15},
        {"label": "Fibre data recorded", "score": 15 if nutrition["fiber"] is not None and nutrition["fiber"] > 0 else 0, "maximum": 15},
        {"label": "Water log", "score": 10 if water_total > 0 else 0, "maximum": 10},
    ]
    return {"score": sum(component["score"] for component in components), "components": components}


def _meal_form_items():
    food_ids = request.form.getlist("food_id")
    recipe_ids = request.form.getlist("recipe_id")
    quantities = request.form.getlist("quantity_value")
    units = request.form.getlist("quantity_unit")
    custom_names = request.form.getlist("custom_food_name")
    custom_categories = request.form.getlist("custom_category")
    food_searches = request.form.getlist("food_search")
    legacy_references = request.form.getlist("legacy_quantity_reference")
    count = max(
        len(food_ids),
        len(recipe_ids),
        len(quantities),
        len(units),
        len(custom_names),
        len(custom_categories),
        len(food_searches),
        len(legacy_references),
    )
    return [
        {
            "food_id": food_ids[index] if index < len(food_ids) else "",
            "recipe_id": recipe_ids[index] if index < len(recipe_ids) else "",
            "quantity_value": quantities[index] if index < len(quantities) else "",
            "quantity_unit": units[index] if index < len(units) else "",
            "custom_food_name": custom_names[index] if index < len(custom_names) else "",
            "custom_category": custom_categories[index] if index < len(custom_categories) else "",
            "food_search": food_searches[index] if index < len(food_searches) else "",
            "legacy_quantity_reference": (
                legacy_references[index] if index < len(legacy_references) else ""
            ),
        }
        for index in range(count)
    ]


def _validate_meal_form():
    errors = []
    meal_name = request.form.get("meal_name", "").strip()
    meal_date = _date_value(request.form.get("meal_date"), None)
    meal_time = request.form.get("meal_time", "").strip()
    notes = request.form.get("notes", "").strip()
    if meal_name not in MEAL_TYPES:
        errors.append("Choose a valid meal type.")
    if meal_date is None:
        errors.append("Enter a valid meal date.")
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", meal_time):
        errors.append("Enter a valid meal time.")
    if len(notes) > 2000:
        errors.append("Personal notes must be 2,000 characters or fewer.")

    foods = fetch_all(
        """
        SELECT f.food_id, f.food_name, f.serving_reference, f.calories_kcal,
               f.protein_g, f.carbohydrates_g, f.fat_g, f.fiber_g, f.sugar_g,
               f.data_quality, fc.category_name
        FROM foods f
        JOIN food_categories fc ON fc.category_id=f.category_id
        ORDER BY f.food_name
        """
    )
    recipes = fetch_all(
        """
        SELECT recipe_id, recipe_name, category, meal_category,
               dietary_category, is_vegetarian, image_url,
               calories_per_serving, protein_g, carbohydrates_g, fat_g,
               fiber_g, servings
        FROM recipes
        WHERE recipe_name IS NOT NULL AND TRIM(recipe_name) <> ''
        ORDER BY recipe_name
        """
    )
    foods_by_id = {str(food["food_id"]): food for food in foods}
    recipes_by_id = {str(recipe["recipe_id"]): recipe for recipe in recipes}
    submitted = _meal_form_items()
    items = []
    allowed_units = {unit for unit, _label in UNITS}

    for index, raw in enumerate(submitted, start=1):
        selected_food = raw["food_id"].strip()
        selected_recipe = raw.get("recipe_id", "").strip()
        amount_text = raw["quantity_value"].strip()
        unit = raw["quantity_unit"].strip()
        custom_name = raw["custom_food_name"].strip()
        custom_category = raw["custom_category"].strip()
        food_search = raw["food_search"].strip()
        legacy_reference = raw["legacy_quantity_reference"].strip()
        if not any((selected_food, amount_text, custom_name, custom_category, food_search, legacy_reference)):
            continue
        if not selected_food and not selected_recipe:
            errors.append(
                f"Food item {index}: select a food or recipe from the dropdown."
            )
            continue
        is_recipe = False
        if selected_recipe.startswith("recipe:"):
            recipe_id_value = selected_recipe.split(":", 1)[1]
            recipe = recipes_by_id.get(recipe_id_value)
            if not recipe:
                errors.append(f"Food item {index}: select a valid recipe.")
                continue
            food_id = None
            recipe_id = recipe["recipe_id"]
            food_name = recipe["recipe_name"]
            category_name = recipe["category"] or recipe["meal_category"] or "Recipe"
            food = recipe
            is_recipe = True
        elif selected_food == "custom":
            if not custom_name or len(custom_name) > 255:
                errors.append(f"Food item {index}: enter a food name (up to 255 characters).")
                continue
            if not custom_category or len(custom_category) > 150:
                errors.append(f"Food item {index}: enter a category (up to 150 characters).")
                continue
            food_id = None
            recipe_id = None
            food_name = custom_name
            category_name = custom_category
            food = None
        else:
            food = foods_by_id.get(selected_food)
            if not food:
                errors.append(f"Food item {index}: select a food from the food database.")
                continue
            food_id = food["food_id"]
            recipe_id = None
            food_name = food["food_name"]
            category_name = food["category_name"]

        amount = _decimal(amount_text)
        if amount is None and legacy_reference:
            amount, unit = _parse_legacy_quantity(legacy_reference)
        if amount is None:
            if legacy_reference:
                items.append(
                    {
                        "food_id": food_id,
                        "recipe_id": recipe_id,
                        "food_name": food_name,
                        "category_name": category_name,
                        "quantity_value": None,
                        "quantity_unit": None,
                        "quantity_grams": None,
                        "conversion_is_approximate": False,
                        "conversion_note": "Legacy quantity retained; conversion is unavailable.",
                        "quantity_reference": legacy_reference,
                    }
                )
                continue
            errors.append(f"Food item {index}: enter a quantity greater than zero.")
            continue
        if amount <= 0:
            errors.append(f"Food item {index}: enter a quantity greater than zero.")
            continue
        if unit not in allowed_units:
            errors.append(f"Food item {index}: choose a valid measurement unit.")
            continue
        if amount > Decimal("1000000"):
            errors.append(f"Food item {index}: quantity is too large.")
            continue
        if is_recipe:
            if unit != "serving":
                errors.append(
                    f"Food item {index}: recipe nutrition is available per serving; "
                    "choose Servings."
                )
                continue
            grams = None
            approximate = False
            conversion_note = "Calculated from the recipe's per-serving nutrition."
        else:
            grams, approximate, conversion_note = _quantity_to_grams(food, amount, unit)
        items.append(
            {
                "food_id": food_id,
                "recipe_id": recipe_id,
                "food_name": food_name,
                "category_name": category_name,
                "quantity_value": amount,
                "quantity_unit": unit,
                "quantity_grams": grams,
                "conversion_is_approximate": approximate,
                "conversion_note": conversion_note,
                "quantity_reference": _quantity_label(amount, unit),
            }
        )

    if not submitted or not items:
        errors.append("Add at least one food item to the meal.")
    if len(items) > MAX_MEAL_ITEMS:
        errors.append(f"A meal can contain no more than {MAX_MEAL_ITEMS} food items.")
    return {
        "meal_name": meal_name,
        "meal_date": meal_date,
        "meal_time": meal_time,
        "notes": notes,
        "items": items,
    }, errors


def _save_meal(user_id, meal_id, data):
    db = get_db()
    try:
        if meal_id:
            existing = fetch_one(
                "SELECT meal_id FROM meal_records WHERE meal_id=%s AND user_id=%s",
                (meal_id, user_id),
            )
            if not existing:
                abort(404)
            db.execute(
                """
                UPDATE meal_records
                SET meal_name=%s, meal_date=%s, meal_time=%s, notes=%s
                WHERE meal_id=%s AND user_id=%s
                """,
                (
                    data["meal_name"],
                    data["meal_date"],
                    data["meal_time"],
                    data["notes"] or None,
                    meal_id,
                    user_id,
                ),
            ).close()
            db.execute("DELETE FROM tracker_entries WHERE meal_id=%s", (meal_id,)).close()
        else:
            cursor = db.execute(
                """
                INSERT INTO meal_records (user_id, meal_name, meal_date, meal_time, notes)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    user_id,
                    data["meal_name"],
                    data["meal_date"],
                    data["meal_time"],
                    data["notes"] or None,
                ),
            )
            meal_id = cursor.lastrowid
            cursor.close()
        for item in data["items"]:
            db.execute(
                """
                INSERT INTO tracker_entries (
                    meal_id, food_id, recipe_id, food_name, category_name, quantity_reference,
                    quantity_value, quantity_unit, quantity_grams,
                    conversion_is_approximate, conversion_note
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    meal_id,
                    item["food_id"],
                    item["recipe_id"],
                    item["food_name"],
                    item["category_name"] or None,
                    item["quantity_reference"] or None,
                    item["quantity_value"],
                    item["quantity_unit"],
                    item["quantity_grams"],
                    item["conversion_is_approximate"],
                    item["conversion_note"],
                ),
            ).close()
        db.commit()
        return meal_id
    except Exception:
        db.rollback()
        raise


def _meal_copy_signature(meal):
    items = tuple(
        sorted(
            (
                str(item.get("food_id") or ""),
                item.get("food_name") or "",
                item.get("category_name") or "",
                item.get("quantity_reference") or _quantity_label(
                    _decimal(item.get("quantity_value")),
                    item.get("quantity_unit"),
                ) or "",
                str(item.get("quantity_value") or ""),
                item.get("quantity_unit") or "",
            )
            for item in meal["items"]
        )
    )
    return (
        meal["meal_name"],
        _time_label(meal["meal_time"]),
        meal.get("notes") or "",
        items,
    )


def _copy_meals_to_date(user_id, source_date, target_date):
    rows = fetch_all(
        """
        SELECT m.meal_id, m.meal_name, m.meal_time, m.notes,
               t.food_id, t.food_name, t.category_name, t.quantity_reference,
               t.quantity_value, t.quantity_unit, t.quantity_grams,
               t.conversion_is_approximate, t.conversion_note
        FROM meal_records m
        JOIN tracker_entries t ON t.meal_id=m.meal_id
        WHERE m.user_id=%s AND m.meal_date=%s
        ORDER BY m.meal_time, m.meal_id, t.entry_id
        """,
        (user_id, source_date),
    )
    if not rows:
        return 0

    source_meals = {}
    for row in rows:
        meal = source_meals.setdefault(
            row["meal_id"],
            {
                "meal_id": row["meal_id"],
                "meal_name": row["meal_name"],
                "meal_time": row["meal_time"],
                "notes": row["notes"] or "",
                "items": [],
            },
        )
        meal["items"].append(row)

    existing = _load_meals(user_id, target_date, target_date)
    existing_signatures = {_meal_copy_signature(meal) for meal in existing}
    db = get_db()
    copied = 0
    try:
        for meal in source_meals.values():
            signature = _meal_copy_signature(meal)
            if signature in existing_signatures:
                continue
            cursor = db.execute(
                """
                INSERT INTO meal_records (user_id, meal_name, meal_date, meal_time, notes)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    user_id,
                    meal["meal_name"],
                    target_date,
                    meal["meal_time"],
                    meal["notes"] or None,
                ),
            )
            new_meal_id = cursor.lastrowid
            cursor.close()
            for item in meal["items"]:
                db.execute(
                    """
                    INSERT INTO tracker_entries (
                        meal_id, food_id, food_name, category_name, quantity_reference,
                        quantity_value, quantity_unit, quantity_grams,
                        conversion_is_approximate, conversion_note
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        new_meal_id,
                        item["food_id"],
                        item["food_name"],
                        item["category_name"],
                        item["quantity_reference"],
                        item["quantity_value"],
                        item["quantity_unit"],
                        item["quantity_grams"],
                        item["conversion_is_approximate"],
                        item["conversion_note"],
                    ),
                ).close()
            existing_signatures.add(signature)
            copied += 1
        db.commit()
    except Exception:
        db.rollback()
        raise
    return copied


def _save_fasting_preferences(user_id):
    schedule_name = request.form.get("schedule_name", "").strip()
    if schedule_name not in FASTING_SCHEDULE_NAMES:
        return "Choose a valid fasting schedule."
    if schedule_name in FASTING_SCHEDULES:
        times = FASTING_SCHEDULES[schedule_name]
    elif schedule_name == "Custom":
        fasting_start = request.form.get("fasting_start", "").strip()
        eating_start = request.form.get("eating_start", "").strip()
        eating_end = request.form.get("eating_end", "").strip()
        if not all(_clock_minutes(value) is not None for value in (fasting_start, eating_start, eating_end)):
            return "Enter valid fasting and eating window times."
        if fasting_start != eating_end:
            return "Fasting must start when the eating window ends."
        eating_minutes = _minutes_between(eating_start, eating_end)
        fasting_minutes = _minutes_between(fasting_start, eating_start)
        if not eating_minutes or not fasting_minutes or eating_minutes + fasting_minutes != 24 * 60:
            return "The fasting and eating windows must each be between 1 minute and 23 hours 59 minutes."
        times = {
            "fasting_start": fasting_start,
            "eating_start": eating_start,
            "eating_end": eating_end,
        }
    else:
        times = FASTING_SCHEDULES["12:12"]

    eating_duration = _minutes_between(times["eating_start"], times["eating_end"])
    fasting_duration = _minutes_between(times["fasting_start"], times["eating_start"])
    if schedule_name == "Normal Eating":
        eating_duration = fasting_duration = 12 * 60

    reminders_enabled = (
        request.form.get("reminders_enabled") == "on"
        and schedule_name != "Normal Eating"
    )
    reminder_fields = {
        "reminder_window_open": request.form.get("reminder_window_open") == "on",
        "reminder_window_close": request.form.get("reminder_window_close") == "on",
        "reminder_fasting_start": request.form.get("reminder_fasting_start") == "on",
        "reminder_fasting_complete": request.form.get("reminder_fasting_complete") == "on",
    }
    if not reminders_enabled:
        reminder_fields = {key: False for key in reminder_fields}
    execute(
        """
        INSERT INTO fasting_preferences (
            user_id, schedule_name, fasting_start, eating_start, eating_end,
            fasting_duration_minutes, eating_duration_minutes, reminders_enabled,
            reminder_window_open, reminder_window_close, reminder_fasting_start,
            reminder_fasting_complete
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
            schedule_name=VALUES(schedule_name),
            fasting_start=VALUES(fasting_start),
            eating_start=VALUES(eating_start),
            eating_end=VALUES(eating_end),
            fasting_duration_minutes=VALUES(fasting_duration_minutes),
            eating_duration_minutes=VALUES(eating_duration_minutes),
            reminders_enabled=VALUES(reminders_enabled),
            reminder_window_open=VALUES(reminder_window_open),
            reminder_window_close=VALUES(reminder_window_close),
            reminder_fasting_start=VALUES(reminder_fasting_start),
            reminder_fasting_complete=VALUES(reminder_fasting_complete),
            updated_at=CURRENT_TIMESTAMP
        """,
        (
            user_id,
            schedule_name,
            times["fasting_start"],
            times["eating_start"],
            times["eating_end"],
            fasting_duration,
            eating_duration,
            reminders_enabled,
            reminder_fields["reminder_window_open"],
            reminder_fields["reminder_window_close"],
            reminder_fields["reminder_fasting_start"],
            reminder_fields["reminder_fasting_complete"],
        ),
    )
    return None


def _start_fasting_session(user_id, preferences):
    if preferences["schedule_name"] == "Normal Eating":
        return "Select a fasting schedule before starting a fasting session."
    db = get_db()
    lock_cursor = db.execute(
        "SELECT user_id FROM users WHERE user_id=%s FOR UPDATE", (user_id,)
    )
    lock_cursor.fetchone()
    lock_cursor.close()
    active = fetch_one(
        "SELECT session_id FROM fasting_sessions WHERE user_id=%s AND ended_at IS NULL",
        (user_id,),
    )
    if active:
        db.rollback()
        return "A fasting session is already active. End it before starting another."
    started_at = datetime.now().replace(second=0, microsecond=0)
    db.execute(
        """
        INSERT INTO fasting_sessions (
            user_id, started_at, planned_duration_minutes, completion_status
        )
        VALUES (%s, %s, %s, 'in_progress')
        """,
        (user_id, started_at, int(preferences["fasting_duration_minutes"])),
    ).close()
    db.commit()
    return None


def _end_fasting_session(user_id):
    active = fetch_one(
        """
        SELECT session_id, started_at, planned_duration_minutes
        FROM fasting_sessions
        WHERE user_id=%s AND ended_at IS NULL
        """,
        (user_id,),
    )
    if not active:
        return "There is no active fasting session to end."
    ended_at = datetime.now().replace(second=0, microsecond=0)
    duration = max(0, int((ended_at - active["started_at"]).total_seconds() // 60))
    status = (
        "completed"
        if duration >= int(active["planned_duration_minutes"])
        else "interrupted"
    )
    execute(
        """
        UPDATE fasting_sessions
        SET ended_at=%s, duration_minutes=%s, completion_status=%s
        WHERE session_id=%s AND user_id=%s AND ended_at IS NULL
        """,
        (ended_at, duration, status, active["session_id"], user_id),
    )
    return "Fasting period completed." if status == "completed" else "Fasting session ended and saved as interrupted."


def _save_goals(user_id):
    fields = (
        ("calorie_goal_kcal", "Daily calorie goal"),
        ("protein_goal_g", "Daily protein goal"),
        ("carbohydrates_goal_g", "Daily carbohydrate goal"),
        ("fat_goal_g", "Daily fat goal"),
        ("fiber_goal_g", "Daily fibre goal"),
        ("sugar_goal_g", "Optional sugar reference"),
        ("water_goal_ml", "Personal water goal"),
    )
    values = {}
    errors = []
    daily_score_enabled = request.form.get("daily_score_enabled") == "on"
    dietary_preference = request.form.get("dietary_preference", "").strip()
    dietary_choices = {"", "No preference", "Vegetarian", "Vegan", "Eggetarian", "Pescatarian"}
    if dietary_preference not in dietary_choices:
        errors.append("Choose a supported dietary preference.")
    dietary_preference = dietary_preference or None
    for field, label in fields:
        raw = request.form.get(field, "").strip()
        value = _decimal(raw)
        if raw and (value is None or value <= 0 or value > Decimal("1000000")):
            errors.append(f"{label} must be a positive number.")
        values[field] = value
    if errors:
        return errors
    db = get_db()
    try:
        db.execute(
            """
            INSERT INTO nutrition_goals (
                user_id, calorie_goal_kcal, protein_goal_g, carbohydrates_goal_g,
                fat_goal_g, fiber_goal_g, sugar_goal_g, water_goal_ml,
                dietary_preference, daily_score_enabled
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                calorie_goal_kcal=VALUES(calorie_goal_kcal),
                protein_goal_g=VALUES(protein_goal_g),
                carbohydrates_goal_g=VALUES(carbohydrates_goal_g),
                fat_goal_g=VALUES(fat_goal_g),
                fiber_goal_g=VALUES(fiber_goal_g),
                sugar_goal_g=VALUES(sugar_goal_g),
                water_goal_ml=VALUES(water_goal_ml),
                dietary_preference=VALUES(dietary_preference),
                daily_score_enabled=VALUES(daily_score_enabled),
                updated_at=CURRENT_TIMESTAMP
            """,
            (
                user_id,
                values["calorie_goal_kcal"],
                values["protein_goal_g"],
                values["carbohydrates_goal_g"],
                values["fat_goal_g"],
                values["fiber_goal_g"],
                values["sugar_goal_g"],
                values["water_goal_ml"],
                dietary_preference,
                daily_score_enabled,
            ),
        ).close()
        db.commit()
    except Exception:
        db.rollback()
        raise
    return []


def _add_water(user_id):
    amount = _decimal(request.form.get("quantity_ml"))
    unit = request.form.get("water_unit", "ml").strip()
    water_date = _date_value(request.form.get("water_date"), None)
    if unit not in {"ml", "l"}:
        return "Choose millilitres or litres for the water quantity."
    if amount is not None and unit == "l":
        amount *= Decimal(1000)
    if amount is None or amount <= 0 or amount > Decimal("10000"):
        return "Enter a water quantity between 0 and 10,000 ml."
    if water_date is None:
        return "Enter a valid water intake date."
    db = get_db()
    try:
        db.execute(
            "INSERT INTO water_intakes (user_id, water_date, quantity_ml) VALUES (%s, %s, %s)",
            (user_id, water_date, amount),
        ).close()
        db.commit()
    except Exception:
        db.rollback()
        raise
    return None


def _form_values_for_meal(meal_id, user_id):
    meal = fetch_one(
        """
        SELECT meal_id, meal_name, meal_date, meal_time, notes
        FROM meal_records WHERE meal_id=%s AND user_id=%s
        """,
        (meal_id, user_id),
    )
    if not meal:
        abort(404)
    rows = fetch_all(
        """
        SELECT entry_id, food_id, recipe_id, food_name, category_name, quantity_reference,
               quantity_value, quantity_unit
        FROM tracker_entries WHERE meal_id=%s ORDER BY entry_id
        """,
        (meal_id,),
    )
    items = []
    for row in rows:
        amount = _decimal(row.get("quantity_value"))
        unit = row.get("quantity_unit")
        if amount is None or not unit:
            amount, unit = _parse_legacy_quantity(row.get("quantity_reference"))
        is_custom = row.get("food_id") is None and row.get("recipe_id") is None
        recipe_id = row.get("recipe_id")
        items.append(
            {
                "food_id": "custom" if is_custom else ("" if recipe_id else str(row["food_id"])),
                "recipe_id": f"recipe:{recipe_id}" if recipe_id else "",
                "quantity_value": str(amount) if amount is not None else "",
                "quantity_unit": unit or "g",
                "custom_food_name": row["food_name"] if is_custom else "",
                "custom_category": row["category_name"] if is_custom else "",
                "legacy_quantity_reference": (
                    row.get("quantity_reference") or ""
                    if amount is None or not unit
                    else ""
                ),
            }
        )
    return {
        "meal_id": meal["meal_id"],
        "meal_name": meal["meal_name"],
        "meal_date": meal["meal_date"].isoformat(),
        "meal_time": _time_label(meal["meal_time"]),
        "notes": meal["notes"] or "",
        "items": items or [{"food_id": "", "quantity_value": "", "quantity_unit": "g"}],
    }


def _recommendations(foods, missing_categories, gaps, dietary_preference=None):
    recommendations = []
    used = set()
    recommendation_topics = ("fruit", "vegetable", "protein", "fibre")
    reasons = {
        "fruit": "No fruit item is in today's log; if your log is complete, consider adding seasonal fruit.",
        "vegetable": "No vegetable item is in today's log; if your log is complete, consider adding a vegetable.",
        "protein": "Your recorded protein is below the personal goal you set.",
        "fibre": "Your recorded fibre is below the personal goal you set.",
    }
    preference = str(dietary_preference or "").casefold()

    def is_compatible(food):
        category = str(food.get("category_name") or "").casefold()
        meat_categories = {
            "meat & poultry",
            "meat/poultry",
        }
        fish_categories = {
            "fish/seafood",
            "seafood",
        }
        contains_eggs = category == "eggs"
        contains_dairy = category == "dairy"
        if preference in {"vegetarian", "vegan", "eggetarian", "pescatarian"} and category in meat_categories:
            return False
        if preference in {"vegetarian", "vegan", "eggetarian"} and category in fish_categories:
            return False
        if preference == "vegan" and (contains_eggs or contains_dairy):
            return False
        if preference == "vegetarian" and contains_eggs:
            return False
        return True

    def matches_topic(category, topic):
        if topic == "fruit":
            return category.startswith("fruit")
        if topic == "vegetable":
            return "vegetable" in category or "leafy" in category
        if topic == "protein":
            return any(term in category for term in ("pulse", "legume", "plant protein", "dairy", "egg", "nut"))
        return any(term in category for term in ("grain", "millet", "pulse", "legume", "fruit", "vegetable", "nut"))

    for topic in recommendation_topics:
        relevant = topic in missing_categories or topic in gaps
        if not relevant:
            continue
        candidates = [
            food
            for food in foods
            if matches_topic(str(food.get("category_name") or "").casefold(), topic)
            and is_compatible(food)
            and _decimal(food.get("protein_g" if topic == "protein" else "fiber_g")) is not None
        ]
        sort_field = "protein_g" if topic == "protein" else "fiber_g"
        candidates.sort(key=lambda food: _decimal(food.get(sort_field)) or Decimal(0), reverse=True)
        options = []
        for food in candidates:
            if food["food_id"] in used:
                continue
            used.add(food["food_id"])
            options.append(food["food_name"])
            if len(options) == 3:
                break
        recommendations.append(
            {
                "title": topic.title(),
                "reason": reasons[topic],
                "foods": options,
            }
        )
    if missing_categories or gaps:
        grains = [
            food for food in foods
            if any(term in str(food.get("category_name") or "").casefold() for term in ("grain", "millet"))
            and is_compatible(food)
        ]
        pulses = [
            food for food in foods
            if any(term in str(food.get("category_name") or "").casefold() for term in ("pulse", "legume", "plant protein"))
            and is_compatible(food)
        ]
        vegetables = [
            food for food in foods
            if any(term in str(food.get("category_name") or "").casefold() for term in ("vegetable", "leafy"))
            and is_compatible(food)
        ]
        if grains and pulses and vegetables:
            recommendations.append(
                {
                    "title": "Flexible meal combination",
                    "reason": "A general idea using foods already in the catalog; choose portions and ingredients that suit you.",
                    "foods": [
                        f"{grains[0]['food_name']} + {pulses[0]['food_name']} + {vegetables[0]['food_name']}"
                    ],
                }
            )
    iron_mentions = [
        food["food_name"]
        for food in foods
        if "iron" in str(food.get("minerals") or "").casefold()
        and is_compatible(food)
    ][:3]
    if iron_mentions:
        recommendations.append(
            {
                "title": "Foods with iron mentioned in the catalog",
                "reason": (
                    "These foods' qualitative mineral notes mention iron. The catalog "
                    "does not provide quantified iron amounts, so no iron intake or "
                    "deficiency comparison is available."
                ),
                "foods": iron_mentions,
            }
        )
    return recommendations


def _render_tracker(form_values=None, selected_date=None):
    user_id = session["user_id"]
    today = date.today()
    selected_date = selected_date or _date_value(request.args.get("date"), today)
    if selected_date is None:
        selected_date = today
    fasting = _fasting_context(user_id, selected_date)

    foods = fetch_all(
        """
        SELECT f.food_id, f.food_name, f.serving_reference, f.calories_kcal,
               f.protein_g, f.carbohydrates_g, f.fat_g, f.fiber_g, f.sugar_g,
               f.vitamins, f.minerals, f.data_quality, fc.category_name
        FROM foods f
        JOIN food_categories fc ON fc.category_id=f.category_id
        ORDER BY f.food_name
        """
    )
    recipes = fetch_all(
        """
        SELECT recipe_id, recipe_name, category, meal_category,
               dietary_category, is_vegetarian, image_url,
               calories_per_serving, protein_g, carbohydrates_g, fat_g,
               fiber_g, servings
        FROM recipes
        WHERE recipe_name IS NOT NULL AND TRIM(recipe_name) <> ''
        ORDER BY recipe_name
        """
    )
    goals = fetch_one("SELECT * FROM nutrition_goals WHERE user_id=%s", (user_id,)) or {}

    today_meals = _load_meals(user_id, selected_date, selected_date)
    daily_totals = _daily_summary(today_meals)
    daily_nutrition = [
        {
            "key": key,
            "label": label,
            "unit": unit,
            "value": daily_totals["values"][key],
            "status": daily_totals["status"],
        }
        for key, label, unit, _field in NUTRIENTS
    ]
    meal_breakdown = []
    for meal_type in MEAL_TYPES[:-1]:
        meal_items = [
            item for meal in today_meals if meal["meal_name"] == meal_type for item in meal["items"]
        ]
        summary = _summarize_items(meal_items)
        meal_breakdown.append(
            {
                "name": meal_type,
                "meal_count": sum(1 for meal in today_meals if meal["meal_name"] == meal_type),
                "summary": summary,
                "nutrients": [
                    {
                        "key": key,
                        "label": label,
                        "unit": unit,
                        "value": summary["values"][key],
                    }
                    for key, label, unit, _field in NUTRIENTS
                ],
            }
        )

    default_history_from = selected_date - timedelta(days=29)
    history_from = _date_value(request.args.get("from_date"), default_history_from)
    history_to = _date_value(request.args.get("to_date"), selected_date)
    if history_from > history_to:
        history_from, history_to = history_to, history_from
    search = request.args.get("search", "").strip()[:100]
    history = _load_meals(user_id, history_from, history_to, search)[:200]

    analytics_range = request.args.get("range", "week")
    if analytics_range not in {"week", "month"}:
        analytics_range = "week"
    anchor_date = _date_value(request.args.get("anchor_date"), selected_date)
    if analytics_range == "week":
        analytics_from = anchor_date - timedelta(days=6)
        analytics_to = anchor_date
    else:
        analytics_from = anchor_date.replace(day=1)
        analytics_to = anchor_date.replace(
            day=calendar.monthrange(anchor_date.year, anchor_date.month)[1]
        )
    analytics_meals = _load_meals(user_id, analytics_from, analytics_to)
    meals_by_date = {}
    food_counts = Counter()
    for meal in analytics_meals:
        meals_by_date.setdefault(meal["meal_date"], []).append(meal)
        for item in meal["items"]:
            food_counts[item["food_name"]] += 1
    analytics_dates = []
    current_day = analytics_from
    while current_day <= analytics_to:
        analytics_dates.append(current_day)
        current_day += timedelta(days=1)
    daily_chart_summaries = {
        day: _daily_summary(meals_by_date.get(day, [])) for day in analytics_dates
    }
    analytics_water_rows = fetch_all(
        """
        SELECT water_date, SUM(quantity_ml) AS total_ml
        FROM water_intakes
        WHERE user_id=%s AND water_date BETWEEN %s AND %s
        GROUP BY water_date
        """,
        (user_id, analytics_from, analytics_to),
    )
    water_by_date = {
        row["water_date"]: _decimal(row["total_ml"]) or Decimal(0)
        for row in analytics_water_rows
    }
    charts = []
    for key, label, unit, _field in NUTRIENTS[:5]:
        points = []
        values = [
            summary["values"][key]
            for summary in daily_chart_summaries.values()
            if summary["values"][key] is not None
        ]
        maximum = max(values) if values else Decimal(0)
        for day in analytics_dates:
            summary = daily_chart_summaries[day]
            value = summary["values"][key]
            height = int((value / maximum) * 100) if value is not None and maximum else 0
            points.append(
                {
                    "date": day,
                    "value": value,
                    "height": max(4, height) if value is not None else 0,
                    "partial": summary["status"] == "partial",
                }
            )
        charts.append({"key": key, "label": label, "unit": unit, "points": points})
    water_values = [value for value in water_by_date.values()]
    water_maximum = max(water_values) if water_values else Decimal(0)
    charts.append(
        {
            "key": "water",
            "label": "Water intake",
            "unit": "ml",
            "points": [
                {
                    "date": day,
                    "value": water_by_date.get(day),
                    "height": (
                        max(4, int(water_by_date[day] / water_maximum * 100))
                        if day in water_by_date and water_maximum
                        else 0
                    ),
                    "partial": False,
                }
                for day in analytics_dates
            ],
        }
    )
    average_nutrition = _average_daily_nutrition(daily_chart_summaries)
    days_with_meals = sum(1 for day in analytics_dates if meals_by_date.get(day))
    meal_consistency = round(days_with_meals * 100 / len(analytics_dates)) if analytics_dates else 0
    frequent_foods = [
        {"name": name, "count": count} for name, count in food_counts.most_common(10)
    ]
    food_alternatives = _catalog_alternatives(frequent_foods, foods)
    comparison = []
    for meal_type in MEAL_TYPES[:-1]:
        meals = [meal for meal in analytics_meals if meal["meal_name"] == meal_type]
        summary = _daily_summary(meals)
        comparison.append(
            {
                "name": meal_type,
                "count": len(meals),
                "calories": summary["values"]["calories"],
                "status": summary["status"],
            }
        )

    water_entries = fetch_all(
        """
        SELECT water_id, water_date, quantity_ml, created_at
        FROM water_intakes
        WHERE user_id=%s AND water_date=%s
        ORDER BY created_at, water_id
        """,
        (user_id, selected_date),
    )
    water_total = sum((_decimal(row["quantity_ml"]) or Decimal(0) for row in water_entries), Decimal(0))
    water_history_start = selected_date - timedelta(days=13)
    water_history = fetch_all(
        """
        SELECT water_date, SUM(quantity_ml) AS total_ml, COUNT(*) AS entry_count
        FROM water_intakes
        WHERE user_id=%s AND water_date BETWEEN %s AND %s
        GROUP BY water_date
        ORDER BY water_date DESC
        """,
        (user_id, water_history_start, selected_date),
    )
    daily_nutrition.append(
        {
            "key": "water",
            "label": "Water intake",
            "unit": "ml",
            "value": water_total,
            "status": "complete",
        }
    )
    daily_score = (
        _daily_meal_score(today_meals, water_total)
        if goals.get("daily_score_enabled")
        else None
    )

    goal_progress = []
    for field, key, label, unit in GOAL_FIELDS:
        goal = _decimal(goals.get(field))
        value = daily_totals["values"][key]
        percent = min(100, round(float(value / goal * 100))) if goal and value is not None else 0
        goal_progress.append(
            {
                "field": field,
                "label": label,
                "unit": unit,
                "goal": goal,
                "value": value,
                "percent": percent,
                "remaining": (
                    max(Decimal(0), goal - value)
                    if goal is not None and value is not None
                    else None
                ),
                "partial": daily_totals["status"] == "partial",
            }
        )
    sugar_goal = _decimal(goals.get("sugar_goal_g"))
    sugar_value = daily_totals["values"]["sugar"]
    goal_progress.append(
        {
            "field": "sugar_goal_g",
            "label": "Sugar upper reference",
            "unit": "g",
            "goal": sugar_goal,
            "value": sugar_value,
            "percent": (
                min(100, round(float(sugar_value / sugar_goal * 100)))
                if sugar_goal and sugar_value is not None
                else 0
            ),
            "remaining": (
                max(Decimal(0), sugar_goal - sugar_value)
                if sugar_goal is not None and sugar_value is not None
                else None
            ),
            "partial": daily_totals["status"] == "partial",
        }
    )
    water_goal = _decimal(goals.get("water_goal_ml"))
    water_progress = min(100, round(float(water_total / water_goal * 100))) if water_goal else 0

    recorded_categories = {
        item["category_name"].casefold()
        for meal in today_meals
        for item in meal["items"]
        if item["category_name"]
    }
    missing_categories = set()
    if today_meals:
        if not any("fruit" in value for value in recorded_categories):
            missing_categories.add("fruit")
        if not any("vegetable" in value or "leafy" in value or "green" in value for value in recorded_categories):
            missing_categories.add("vegetable")
    gaps = set()
    suggestions = []
    if today_meals and daily_totals["complete"]:
        for field, key, label, _unit in GOAL_FIELDS:
            goal = _decimal(goals.get(field))
            value = daily_totals["values"][key]
            if goal and value is not None and value < goal:
                suggestions.append(
                    f"Your recorded {label.lower()} is below the personal goal you set; "
                    "consider foods you enjoy that contribute to it."
                )
                if key in {"protein", "fiber"}:
                    gaps.add(key)
        sugar_goal = _decimal(goals.get("sugar_goal_g"))
        sugar = daily_totals["values"]["sugar"]
        if sugar_goal and sugar is not None and sugar > sugar_goal:
            suggestions.append(
                "Recorded sugar is above the optional reference you set; you could review "
                "sweetened drinks and sweets without treating any food as forbidden."
            )
    elif today_meals:
        suggestions.append(
            "Some recorded items do not have a supported quantity conversion or complete "
            "nutrition data, so nutrient comparisons may be incomplete."
        )
    if missing_categories:
        if "fruit" in missing_categories:
            suggestions.append(
                "No fruit is in today's log; if the log is complete, consider adding a "
                "locally available seasonal fruit."
            )
        if "vegetable" in missing_categories:
            suggestions.append(
                "No vegetable is in today's log; if the log is complete, consider adding "
                "a vegetable you enjoy."
            )
    if not suggestions:
        suggestions.append(
            "Keep recording meals to build a clearer picture of your food habits. "
            "These observations are informational, not medical advice."
        )
    recommendations = _recommendations(
        foods, missing_categories, gaps, goals.get("dietary_preference")
    )
    favorite_meals = _load_meals(user_id, favorites_only=True)

    if form_values is None:
        form_values = {
            "meal_id": "",
            "meal_name": "Breakfast",
            "meal_date": selected_date.isoformat(),
            "meal_time": datetime.now().strftime("%H:%M"),
            "notes": "",
            "items": [{"food_id": "", "quantity_value": "", "quantity_unit": "g"}],
        }

    return render_template(
        "citizen/tracker.html",
        foods=foods,
        recipes=recipes,
        meal_types=MEAL_TYPES,
        units=UNITS,
        selected_date=selected_date,
        today=today,
        previous_date=selected_date - timedelta(days=1),
        next_date=selected_date + timedelta(days=1),
        today_meals=today_meals,
        daily_nutrition=daily_nutrition,
        daily_totals=daily_totals,
        daily_score=daily_score,
        meal_breakdown=meal_breakdown,
        goals=goals,
        goal_progress=goal_progress,
        water_entries=water_entries,
        water_total=water_total,
        water_goal=water_goal,
        water_progress=water_progress,
        water_history=water_history,
        favorite_meals=favorite_meals,
        history=history,
        history_from=history_from,
        history_to=history_to,
        search=search,
        analytics_range=analytics_range,
        anchor_date=anchor_date,
        analytics_from=analytics_from,
        analytics_to=analytics_to,
        charts=charts,
        average_nutrition=average_nutrition,
        days_with_meals=days_with_meals,
        analytics_days=len(analytics_dates),
        meal_consistency=meal_consistency,
        frequent_foods=frequent_foods,
        food_alternatives=food_alternatives,
        comparison=comparison,
        suggestions=suggestions,
        recommendations=recommendations,
        form_values=form_values,
        nutrient_definitions=NUTRIENTS,
        fasting=fasting,
        fasting_schedule_names=FASTING_SCHEDULE_NAMES,
    )


def _handle_post():
    user_id = session["user_id"]
    action = request.form.get("action", "")
    selected_date = _date_value(request.form.get("selected_date"), date.today())
    if action == "save_meal":
        data, errors = _validate_meal_form()
        meal_id = request.form.get("meal_id", "").strip()
        if meal_id and not meal_id.isdigit():
            errors.append("Invalid meal record.")
        if errors:
            for error in errors:
                flash(error, "error")
            form_values = {
                "meal_id": meal_id,
                "meal_name": request.form.get("meal_name", ""),
                "meal_date": request.form.get("meal_date", selected_date.isoformat()),
                "meal_time": request.form.get("meal_time", ""),
                "notes": request.form.get("notes", ""),
                "items": _meal_form_items()
                or [{"food_id": "", "quantity_value": "", "quantity_unit": "g"}],
            }
            return _render_tracker(form_values, selected_date)
        _save_meal(user_id, int(meal_id) if meal_id else None, data)
        flash("Meal saved successfully. " + _fasting_meal_message(
            user_id,
            data["meal_date"],
            data["meal_time"],
            _fasting_preferences(user_id),
        ), "success")
        return redirect(url_for("tracker.tracker", date=data["meal_date"].isoformat()))
    if action == "copy_previous_day":
        source_date = selected_date - timedelta(days=1)
        copied = _copy_meals_to_date(user_id, source_date, selected_date)
        if copied:
            flash(
                f"Copied {copied} meal{'s' if copied != 1 else ''} from "
                f"{source_date.isoformat()}. Existing matching meals were left unchanged.",
                "success",
            )
        else:
            flash(
                "There were no new meals to copy from the previous day. "
                "Matching meals already on this date were left unchanged.",
                "warning",
            )
        return redirect(url_for("tracker.tracker", date=selected_date.isoformat()))
    if action == "save_fasting_preferences":
        error = _save_fasting_preferences(user_id)
        if error:
            flash(error, "error")
        else:
            flash("Your intermittent fasting planner settings have been saved.", "success")
        return redirect(url_for("tracker.tracker", date=selected_date.isoformat()))
    if action == "start_fasting":
        error = _start_fasting_session(user_id, _fasting_preferences(user_id))
        if error:
            flash(error, "error")
        else:
            flash("Fasting session started. You can end it or change your schedule at any time.", "success")
        return redirect(url_for("tracker.tracker", date=selected_date.isoformat()))
    if action == "end_fasting":
        message = _end_fasting_session(user_id)
        flash(message, "error" if message.startswith("There is no active") else "success")
        return redirect(url_for("tracker.tracker", date=selected_date.isoformat()))
    if action == "save_goals":
        errors = _save_goals(user_id)
        if errors:
            for error in errors:
                flash(error, "error")
        else:
            flash("Your personal goals have been saved.", "success")
        return redirect(url_for("tracker.tracker", date=selected_date.isoformat()))
    if action == "add_water":
        error = _add_water(user_id)
        if error:
            flash(error, "error")
        else:
            flash("Water intake recorded.", "success")
        water_date = _date_value(request.form.get("water_date"), selected_date)
        return redirect(url_for("tracker.tracker", date=water_date.isoformat()))
    flash("Choose a valid tracker action.", "error")
    return redirect(url_for("tracker.tracker", date=selected_date.isoformat()))


@tracker_bp.route("/", methods=["GET", "POST"])
def tracker():
    if "user_id" not in session:
        flash("Please log in to use the daily food tracker.", "error")
        return redirect(url_for("auth.login"))
    if request.method == "POST":
        return _handle_post()
    return _render_tracker()


@tracker_bp.route("/<int:meal_id>/edit")
def edit_meal(meal_id):
    if "user_id" not in session:
        flash("Please log in to edit meal records.", "error")
        return redirect(url_for("auth.login"))
    form_values = _form_values_for_meal(meal_id, session["user_id"])
    return _render_tracker(form_values, _date_value(form_values["meal_date"], date.today()))


@tracker_bp.route("/<int:meal_id>/delete", methods=["POST"])
def delete_meal(meal_id):
    if "user_id" not in session:
        flash("Please log in to delete meal records.", "error")
        return redirect(url_for("auth.login"))
    existing = fetch_one(
        "SELECT meal_id, meal_date FROM meal_records WHERE meal_id=%s AND user_id=%s",
        (meal_id, session["user_id"]),
    )
    if existing:
        execute(
            "DELETE FROM meal_records WHERE meal_id=%s AND user_id=%s",
            (meal_id, session["user_id"]),
        )
        flash("Meal record deleted.", "success")
    else:
        flash("Meal record not found.", "error")
    selected_date = _date_value(request.form.get("selected_date"), date.today())
    return redirect(url_for("tracker.tracker", date=selected_date.isoformat()))


@tracker_bp.route("/<int:meal_id>/favorite", methods=["POST"])
def toggle_meal_favorite(meal_id):
    if "user_id" not in session:
        flash("Please log in to save meal favourites.", "error")
        return redirect(url_for("auth.login"))
    user_id = session["user_id"]
    meal = fetch_one(
        "SELECT is_favorite, meal_date FROM meal_records WHERE meal_id=%s AND user_id=%s",
        (meal_id, user_id),
    )
    if not meal:
        abort(404)
    is_favorite = not bool(meal["is_favorite"])
    execute(
        "UPDATE meal_records SET is_favorite=%s WHERE meal_id=%s AND user_id=%s",
        (is_favorite, meal_id, user_id),
    )
    flash(
        "Meal added to favourites." if is_favorite else "Meal removed from favourites.",
        "success",
    )
    selected_date = _date_value(
        request.form.get("selected_date"), meal["meal_date"]
    )
    return redirect(url_for("tracker.tracker", date=selected_date.isoformat()))


@tracker_bp.route("/fasting/<int:fasting_id>/edit", methods=["POST"])
def edit_fasting_session(fasting_id):
    if "user_id" not in session:
        flash("Please log in to edit fasting history.", "error")
        return redirect(url_for("auth.login"))
    started_text = request.form.get("started_at", "").strip()
    ended_text = request.form.get("ended_at", "").strip()
    status = request.form.get("completion_status", "").strip()
    try:
        started_at = datetime.strptime(started_text, "%Y-%m-%dT%H:%M")
        ended_at = datetime.strptime(ended_text, "%Y-%m-%dT%H:%M")
    except ValueError:
        flash("Enter valid start and end times for the fasting record.", "error")
        return redirect(url_for("tracker.tracker"))
    if ended_at <= started_at or status not in {"completed", "interrupted"}:
        flash("The end time must follow the start time and the status must be valid.", "error")
        return redirect(url_for("tracker.tracker", date=started_at.date().isoformat()))
    duration = int((ended_at - started_at).total_seconds() // 60)
    if duration > 24 * 60 - 1:
        flash("A fasting record cannot be longer than 23 hours and 59 minutes.", "error")
        return redirect(url_for("tracker.tracker", date=started_at.date().isoformat()))
    existing = fetch_one(
        """
        SELECT session_id FROM fasting_sessions
        WHERE session_id=%s AND user_id=%s AND ended_at IS NOT NULL
        """,
        (fasting_id, session["user_id"]),
    )
    if not existing:
        abort(404)
    execute(
        """
        UPDATE fasting_sessions
        SET started_at=%s, ended_at=%s, duration_minutes=%s, completion_status=%s
        WHERE session_id=%s AND user_id=%s
        """,
        (started_at, ended_at, duration, status, fasting_id, session["user_id"]),
    )
    flash("Fasting history record updated.", "success")
    return redirect(url_for("tracker.tracker", date=started_at.date().isoformat()))


@tracker_bp.route("/fasting/<int:fasting_id>/delete", methods=["POST"])
def delete_fasting_session(fasting_id):
    if "user_id" not in session:
        flash("Please log in to delete fasting history.", "error")
        return redirect(url_for("auth.login"))
    existing = fetch_one(
        """
        SELECT started_at FROM fasting_sessions
        WHERE session_id=%s AND user_id=%s AND ended_at IS NOT NULL
        """,
        (fasting_id, session["user_id"]),
    )
    if not existing:
        abort(404)
    execute(
        "DELETE FROM fasting_sessions WHERE session_id=%s AND user_id=%s",
        (fasting_id, session["user_id"]),
    )
    flash("Fasting history record deleted.", "success")
    selected_date = _date_value(request.form.get("selected_date"), date.today())
    return redirect(url_for("tracker.tracker", date=selected_date.isoformat()))


@tracker_bp.route("/water/<int:water_id>/edit", methods=["POST"])
def edit_water(water_id):
    if "user_id" not in session:
        flash("Please log in to edit water records.", "error")
        return redirect(url_for("auth.login"))
    amount = _decimal(request.form.get("quantity_ml"))
    if amount is None or amount <= 0 or amount > Decimal("10000"):
        flash("Enter a water quantity between 0 and 10,000 ml.", "error")
        return redirect(url_for("tracker.tracker"))
    existing = fetch_one(
        "SELECT water_id FROM water_intakes WHERE water_id=%s AND user_id=%s",
        (water_id, session["user_id"]),
    )
    if not existing:
        abort(404)
    execute(
        "UPDATE water_intakes SET quantity_ml=%s WHERE water_id=%s AND user_id=%s",
        (amount, water_id, session["user_id"]),
    )
    flash("Water entry updated.", "success")
    selected_date = _date_value(request.form.get("selected_date"), date.today())
    return redirect(url_for("tracker.tracker", date=selected_date.isoformat()))


@tracker_bp.route("/water/<int:water_id>/delete", methods=["POST"])
def delete_water(water_id):
    if "user_id" not in session:
        flash("Please log in to delete water records.", "error")
        return redirect(url_for("auth.login"))
    existing = fetch_one(
        "SELECT water_id FROM water_intakes WHERE water_id=%s AND user_id=%s",
        (water_id, session["user_id"]),
    )
    if not existing:
        abort(404)
    execute(
        "DELETE FROM water_intakes WHERE water_id=%s AND user_id=%s",
        (water_id, session["user_id"]),
    )
    flash("Water entry deleted.", "success")
    selected_date = _date_value(request.form.get("selected_date"), date.today())
    return redirect(url_for("tracker.tracker", date=selected_date.isoformat()))
