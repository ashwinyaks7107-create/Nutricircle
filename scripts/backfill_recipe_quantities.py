"""Backfill approximate quantities on existing MySQL recipe ingredient rows."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app
from app.db import fetch_all, get_db


def _rounded(value, step):
    return round(round(value / step) * step, 2)


def _quantity_text(value, unit):
    shown_unit = unit
    if unit in ("piece", "pieces"):
        shown_unit = "piece" if value == 1 else "pieces"
    elif unit in ("cup", "cups"):
        shown_unit = "cup" if value == 1 else "cups"
    return f"{value:g} {shown_unit}"


def _cups(value):
    return f"Approx. {value:g} {'cup' if value == 1 else 'cups'}"


def _metric_for_grams(grams, ingredient):
    name = ingredient.casefold()
    if any(token in name for token in ("rice", "poha", "oat", "quinoa", "millet", "flour", "dalia", "vermicelli")):
        cup_grams = 180 if "rice" in name else 120 if "flour" in name else 90
        cups = _rounded(grams / cup_grams, 0.25)
        return _cups(cups)
    if any(token in name for token in ("lentil", "dal", "pulse", "chickpea", "bean")):
        cups = _rounded(grams / 190, 0.25)
        return _cups(cups)
    return None


def _estimate(recipe, ingredient_name):
    title = recipe["recipe_name"].casefold()
    category = (recipe.get("category") or "").casefold()
    name = ingredient_name.casefold()
    servings = max(1, int(recipe.get("servings") or 4))

    def grams(per_serving):
        amount = _rounded(per_serving * servings, 5)
        return amount, "g", _metric_for_grams(amount, ingredient_name)

    def millilitres(per_serving, household=None):
        amount = _rounded(per_serving * servings, 5)
        return amount, "ml", household

    def pieces(per_serving, grams_each, label):
        amount = _rounded(per_serving * servings, 0.5)
        equivalent = _rounded(amount * grams_each, 5)
        return amount, "piece", f"Approx. {equivalent:g} g ({label})"

    if "rice or millet" in name or "rice or chapati" in name or "regional grain" in name:
        if any(word in title for word in ("roti", "chapati", "paratha", "thepla", "bhakri")):
            return pieces(1, 40, "about 1 piece per serving")
        per_serving = 70 if any(word in title for word in ("biryani", "pulao", "rice", "khichdi")) else 60
        return grams(per_serving)
    if "whole-wheat flour" in name:
        per_serving = 70 if any(word in title for word in ("paratha", "roti", "thepla", "bhakri")) else 60
        return grams(per_serving)
    if "ragi flour" in name:
        return grams(60)
    if "poha" in name:
        return grams(60)
    if "urad dal" in name:
        return grams(30 if "vada" in title else 20)
    if "split lentil" in name or "lentil" in name or name == "pulses or millets":
        return grams(55 if "soup" not in title else 40)
    if name in ("pulses or paneer", "lentils or paneer"):
        if "paneer" in title:
            return grams(100)
        if "tofu" in title:
            return grams(100)
        if "chicken" in title:
            return grams(125)
        if "fish" in title:
            return grams(125)
        if "egg" in title:
            return pieces(1, 50, "about 1 egg per serving")
        return grams(60 if "soup" not in title else 45)
    if name == "vegetables or paneer":
        return grams(100 if "paneer" in title else 125)
    if "seasonal vegetables" in name or "mixed vegetables" in name or name == "vegetables":
        per_serving = 75 if any(word in title for word in ("salad", "raita", "chaat")) else 125 if "soup" in title else 100
        return grams(per_serving)
    if "tomato" in name:
        return pieces(1, 60, "about 1 medium tomato")
    if "carrot" in name:
        return pieces(0.5, 60, "about 1 medium carrot per 2 servings")
    if "onion" in name:
        return pieces(0.5, 100, "about 1 medium onion per 2 servings")
    if "cucumber" in name:
        return pieces(0.5, 180, "about 1 medium cucumber per 2 servings")
    if "banana" in name:
        return pieces(0.5, 120, "about 1 medium banana per 2 servings")
    if "peas" in name:
        return grams(25)
    if "spinach" in name:
        return grams(50)
    if "steamed sprouts" in name:
        return grams(100)
    if "milk" in name or "plant drink" in name:
        return millilitres(150, _cups(_rounded(servings * 150 / 240, 0.25)))
    if "curd" in name:
        if "drink" in category or "lassi" in title or "smoothie" in title or "buttermilk" in title:
            return millilitres(150, _cups(_rounded(servings * 150 / 240, 0.25)))
        return grams(100)
    if "fruit or herbs" in name:
        fruit_drinks = ("mango", "fruit", "coconut", "amla", "beetroot", "carrot")
        return grams(75 if any(word in title for word in fruit_drinks) else 3)
    if "fruit" in name:
        return grams(100 if "bowl" in title or "smoothie" in title or "lassi" in title else 75)
    if "nuts or seeds" in name:
        return grams(5)
    if "cumin" in name:
        return 0.5 * servings / 4, "tsp", "Approx. 2 g per 4 servings"
    if "mustard seeds" in name:
        return 0.5 * servings / 4, "tsp", "Approx. 2 g per 4 servings"
    if "turmeric" in name:
        return 0.25 * servings / 4, "tsp", "Approx. 1 g per 4 servings"
    if "spice" in name:
        teaspoons = (1.5 if any(word in title for word in ("masala", "spicy", "tikka", "kolhapuri")) else 1) * servings / 4
        return teaspoons, "tsp", "Approximate spice blend; adjust to taste"
    if "herb" in name or "coriander" in name or "curry leaves" in name:
        return grams(2 if "curry leaves" in name else 3)
    if "lemon" in name:
        return pieces(0.25 if "water" in title or "infusion" in title else 0.5, 50, "about 1 lemon per 2-4 servings")
    if "oil" in name:
        per_serving = 2 if "minimal" in name else 4
        amount = _rounded(per_serving * servings, 1)
        return amount, "ml", f"Approx. {_rounded(amount / 15, 0.25):g} tbsp"
    if "water" in name:
        if any(word in title for word in ("soup", "stew", "rasam", "saar", "sambar")):
            return millilitres(250, _cups(_rounded(servings * 250 / 240, 0.25)))
        return millilitres(150, _cups(_rounded(servings * 150 / 240, 0.25)))
    if "herbs" in name or "fruit or herbs" in name:
        return grams(3)

    raise ValueError(f"No approximate quantity rule for {recipe['recipe_name']}: {ingredient_name}")


def _split_components(recipe, ingredient_name):
    key = ingredient_name.casefold()
    title = recipe["recipe_name"].casefold()
    if key == "cumin and water":
        return [("cumin seeds", 0.5 * recipe["servings"] / 4, "tsp", "Approx. 2 g per 4 servings"), ("water", 150 * recipe["servings"], "ml", _cups(_rounded(recipe["servings"] * 150 / 240, 0.25)))]
    if key == "coriander and lemon":
        return [("coriander", 5 * recipe["servings"] / 4, "g", None), ("lemon", max(0.5, recipe["servings"] / 2), "piece", "Approx. 1 lemon per 2 servings")]
    if key == "curry leaves and lemon":
        return [("curry leaves", 3 * recipe["servings"] / 4, "g", "Approx. 10-12 leaves per 4 servings"), ("lemon", max(0.5, recipe["servings"] / 2), "piece", "Approx. 1 lemon per 2 servings")]
    if key == "seasonal fruit and a small amount of nuts or seeds":
        return [("seasonal fruit", 100 * recipe["servings"], "g", None), ("nuts or seeds", 5 * recipe["servings"], "g", None)]
    if key == "milk or fortified plant drink and nuts or seeds":
        beverage = 150 * recipe["servings"]
        return [("milk or fortified plant drink", beverage, "ml", _cups(_rounded(beverage / 240, 0.25))), ("nuts or seeds", 5 * recipe["servings"], "g", None)]
    return None


def backfill(apply_changes=False):
    app = create_app()
    with app.app_context():
        db = get_db()
        rows = fetch_all(
            """
            SELECT ri.recipe_ingredient_id, ri.recipe_id, ri.ingredient_name,
                   ri.quantity, ri.quantity_value, ri.unit, ri.metric_equivalent,
                   r.recipe_name, r.category, r.servings
            FROM recipe_ingredients ri
            JOIN recipes r ON r.recipe_id=ri.recipe_id
            ORDER BY ri.recipe_id, ri.recipe_ingredient_id
            """
        )
        updates = []
        inserts = []
        for row in rows:
            if row["quantity_value"] is not None and row["unit"]:
                continue
            if row["quantity"] and row["quantity"].strip():
                continue
            recipe = {
                "recipe_name": row["recipe_name"],
                "category": row["category"],
                "servings": max(1, int(row["servings"] or 4)),
            }
            split = _split_components(recipe, row["ingredient_name"])
            if split:
                first_name, first_value, first_unit, first_metric = split[0]
                updates.append(
                    (first_name, _quantity_text(first_value, first_unit), first_value, first_unit, first_metric, row["recipe_ingredient_id"])
                )
                for name, value, unit, metric in split[1:]:
                    inserts.append((row["recipe_id"], name, _quantity_text(value, unit), value, unit, metric))
                continue
            value, unit, metric = _estimate(recipe, row["ingredient_name"])
            updates.append(
                (row["ingredient_name"], _quantity_text(value, unit), value, unit, metric, row["recipe_ingredient_id"])
            )

        print(f"Existing recipe ingredient rows: {len(rows)}")
        print(f"Rows to update in place: {len(updates)}")
        print(f"Additional split ingredient rows to insert: {len(inserts)}")
        print("All generated quantities will be marked approximate.")
        for row in updates[:15]:
            print(f"  row {row[5]}: {row[0]} — Approx. {_quantity_text(row[2], row[3])}")
        if not apply_changes:
            print("Dry run only. Re-run with --apply to write these estimates to MySQL.")
            return len(rows), len(updates), len(inserts)

        try:
            for name, quantity, value, unit, metric, ingredient_id in updates:
                db.execute(
                    """
                    UPDATE recipe_ingredients
                    SET ingredient_name=%s, quantity=%s, quantity_value=%s, unit=%s,
                        metric_equivalent=%s, quantity_is_approximate=TRUE
                    WHERE recipe_ingredient_id=%s
                      AND (quantity_value IS NULL OR unit IS NULL)
                      AND (quantity IS NULL OR TRIM(quantity)='')
                    """,
                    (name, quantity, value, unit, metric, ingredient_id),
                ).close()
            for recipe_id, name, quantity, value, unit, metric in inserts:
                exists = fetch_all(
                    """
                    SELECT recipe_ingredient_id FROM recipe_ingredients
                    WHERE recipe_id=%s AND LOWER(TRIM(ingredient_name))=LOWER(TRIM(%s))
                    LIMIT 1
                    """,
                    (recipe_id, name),
                )
                if exists:
                    continue
                db.execute(
                    """
                    INSERT INTO recipe_ingredients
                        (recipe_id, ingredient_name, quantity, quantity_value, unit,
                         metric_equivalent, quantity_is_approximate)
                    VALUES (%s, %s, %s, %s, %s, %s, TRUE)
                    """,
                    (recipe_id, name, quantity, value, unit, metric),
                ).close()
            db.commit()
        except Exception:
            db.rollback()
            raise

        remaining = fetch_all(
            """
            SELECT COUNT(*) AS count FROM recipe_ingredients
            WHERE quantity_value IS NULL OR unit IS NULL
            """
        )[0]["count"]
        print(f"Rows still without numeric quantities and units: {remaining}")
        return len(rows), len(updates), len(inserts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="write estimates to the configured MySQL database")
    args = parser.parse_args()
    backfill(apply_changes=args.apply)


if __name__ == "__main__":
    main()
