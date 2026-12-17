"""Seed a curated 195-recipe Indian educational collection.

This is an original, locally curated dataset; it does not claim to reproduce a
third-party Kaggle dataset. Nutritional values are estimates for guidance.
"""
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app
from app.db import fetch_one


RECIPES = [
    ("Idli", "South Indian Breakfast"), ("Masala Dosa", "South Indian Breakfast"),
    ("Rava Dosa", "South Indian Breakfast"), ("Pongal", "South Indian Breakfast"),
    ("Pesarattu", "South Indian Breakfast"), ("Neer Dosa", "South Indian Breakfast"),
    ("Akki Rotti", "South Indian Breakfast"), ("Ragi Dosa", "South Indian Breakfast"),
    ("Appam", "South Indian Breakfast"), ("Puttu", "South Indian Breakfast"),
    ("Vegetable Upma", "South Indian Breakfast"), ("Medu Vada", "South Indian Breakfast"),
    ("Sundal", "Healthy Snacks"), ("Poha", "North Indian Breakfast"),
    ("Aloo Paratha", "North Indian Breakfast"), ("Moong Dal Chilla", "High-Protein Recipes"),
    ("Besan Chilla", "High-Protein Recipes"), ("Ragi Mudde", "Traditional Indian Foods"),
    ("Vegetable Sambar", "Lunch"), ("Rasam", "Lunch"),
    ("Vegetable Pulao", "Lunch"), ("Lemon Rice", "Lunch"),
    ("Curd Rice", "Lunch"), ("Bisibele Bath", "Lunch"),
    ("Chapati", "Lunch"), ("Palak Paneer", "Vegetarian Recipes"),
    ("Dal Tadka", "Vegetarian Recipes"), ("Rajma Chawal", "Lunch"),
    ("Chole", "Lunch"), ("Vegetable Khichdi", "Healthy Snacks"),
    ("Millet Khichdi", "Healthy Snacks"), ("Sprouts Salad", "Low-Calorie Recipes"),
    ("Vegetable Soup", "Low-Calorie Recipes"), ("Paneer Bhurji", "High-Protein Recipes"),
    ("Mixed Vegetable Curry", "Dinner"), ("Aloo Gobi", "Vegetarian Recipes"),
    ("Baingan Bharta", "Traditional Indian Foods"), ("Bhindi Masala", "Vegetarian Recipes"),
    ("Karela Fry", "Low-Calorie Recipes"), ("Methi Thepla", "North Indian Breakfast"),
    ("Dal Baati", "Traditional Indian Foods"), ("Gatte Ki Sabzi", "Traditional Indian Foods"),
    ("Laal Maas", "Traditional Indian Foods"), ("Dal Bukhara", "Dinner"),
    ("Paneer Tikka", "High-Protein Recipes"), ("Shahi Paneer", "Dinner"),
    ("Kadai Paneer", "Dinner"), ("Navratan Korma", "Vegetarian Recipes"),
    ("Malai Kofta", "Dinner"), ("Mushroom Masala", "Low-Calorie Recipes"),
    ("Sarson Ka Saag", "Traditional Indian Foods"), ("Makki Roti", "Traditional Indian Foods"),
    ("Chana Masala", "High-Protein Recipes"), ("Masoor Dal", "High-Protein Recipes"),
    ("Dal Palak", "Vegetarian Recipes"), ("Toor Dal", "High-Protein Recipes"),
    ("Cabbage Poriyal", "Low-Calorie Recipes"), ("Beans Poriyal", "Low-Calorie Recipes"),
    ("Avial", "Traditional Indian Foods"), ("Thoran", "Low-Calorie Recipes"),
    ("Kerala Vegetable Stew", "Low-Calorie Recipes"), ("Kootu", "Vegetarian Recipes"),
    ("Tomato Saar", "Low-Calorie Recipes"), ("Kolhapuri Misal", "High-Protein Recipes"),
    ("Batata Vada", "Healthy Snacks"), ("Sabudana Khichdi", "Healthy Snacks"),
    ("Khandvi", "Healthy Snacks"), ("Dhokla", "Healthy Snacks"),
    ("Thepla", "North Indian Breakfast"), ("Handvo", "Healthy Snacks"),
    ("Methi Muthiya", "Healthy Snacks"), ("Corn Upma", "Healthy Snacks"),
    ("Vermicelli Upma", "North Indian Breakfast"), ("Semiya Kheer", "Traditional Indian Foods"),
    ("Oats Khichdi", "Low-Calorie Recipes"), ("Quinoa Vegetable Pulao", "Low-Calorie Recipes"),
    ("Millet Pulihora", "South Indian Breakfast"), ("Foxtail Millet Biryani", "Lunch"),
    ("Barnyard Millet Pongal", "South Indian Breakfast"), ("Ragi Roti", "Traditional Indian Foods"),
    ("Jowar Bhakri", "Traditional Indian Foods"), ("Bajra Roti", "Traditional Indian Foods"),
    ("Dal Handi", "Dinner"), ("Lauki Chana Dal", "Vegetarian Recipes"),
    ("Palak Dal", "Vegetarian Recipes"), ("Masala Buttermilk", "Healthy Drinks and Beverages"),
    ("Lemon Mint Water", "Healthy Drinks and Beverages"), ("Cucumber Jaljeera", "Healthy Drinks and Beverages"),
    ("Tender Coconut Drink", "Healthy Drinks and Beverages"), ("Amla Ginger Juice", "Healthy Drinks and Beverages"),
    ("Beetroot Carrot Juice", "Healthy Drinks and Beverages"), ("Ragi Malt", "Healthy Drinks and Beverages"),
    ("Turmeric Milk", "Healthy Drinks and Beverages"), ("Fruit Lassi", "Healthy Drinks and Beverages"),
    ("Jeera Water", "Healthy Drinks and Beverages"), ("Protein Paneer Wrap", "High-Protein Recipes"),
    ("Chickpea Chaat", "Healthy Snacks"), ("Peanut Poha", "Healthy Snacks"),
    ("Oats Dosa", "South Indian Breakfast"), ("Vegetable Idiyappam", "South Indian Breakfast"),
    ("Brown Rice Vegetable Bowl", "Low-Calorie Recipes"),
    ("Rava Idli", "South Indian Breakfast"),
    ("Kanchipuram Idli", "South Indian Breakfast"),
    ("Set Dosa", "South Indian Breakfast"),
    ("Adai", "South Indian Breakfast"),
    ("Onion Uttapam", "South Indian Breakfast"),
    ("Vegetable Uttapam", "South Indian Breakfast"),
    ("Pesarattu Upma", "South Indian Breakfast"),
    ("Ragi Porridge", "South Indian Breakfast"),
    ("Vegetable Sevai", "South Indian Breakfast"),
    ("Millet Upma", "South Indian Breakfast"),
    ("Kanda Poha", "North Indian Breakfast"),
    ("Dalia Porridge", "North Indian Breakfast"),
    ("Paneer Stuffed Paratha", "North Indian Breakfast"),
    ("Mooli Paratha", "North Indian Breakfast"),
    ("Palak Paratha", "North Indian Breakfast"),
    ("Sprouted Moong Chilla", "High-Protein Recipes"),
    ("Savory Oats Porridge", "North Indian Breakfast"),
    ("Vegetable Besan Pancake", "High-Protein Recipes"),
    ("Steamed Moong Dhokla", "Healthy Snacks"),
    ("Bajra Khichdi", "Traditional Indian Foods"),
    ("Vegetable Biryani", "Lunch"),
    ("Brown Rice Lemon Bowl", "Lunch"),
    ("Tomato Rice", "Lunch"),
    ("Coconut Rice", "Lunch"),
    ("Tamarind Rice", "Lunch"),
    ("Curried Chickpea Rice", "Lunch"),
    ("Spinach Dal Rice", "Lunch"),
    ("Vegetable Millet Bowl", "Lunch"),
    ("Soya Chunk Pulao", "High-Protein Recipes"),
    ("Lentil and Vegetable Stew", "Lunch"),
    ("Chickpea Spinach Curry", "High-Protein Recipes"),
    ("Black-Eyed Pea Curry", "High-Protein Recipes"),
    ("Green Gram Curry", "High-Protein Recipes"),
    ("Horse Gram Soup", "High-Protein Recipes"),
    ("Pumpkin Lentil Curry", "Vegetarian Recipes"),
    ("Bottle Gourd Curry", "Vegetarian Recipes"),
    ("Cabbage Peas Curry", "Vegetarian Recipes"),
    ("Drumstick Sambar", "Vegetarian Recipes"),
    ("Vegetable Kurma", "Vegetarian Recipes"),
    ("Tomato Dal", "Vegetarian Recipes"),
    ("Mushroom Peas Curry", "Dinner"),
    ("Stuffed Bell Peppers", "Dinner"),
    ("Vegetable Jalfrezi", "Dinner"),
    ("Paneer Peas Curry", "Dinner"),
    ("Tofu Vegetable Curry", "Dinner"),
    ("Grilled Tandoori Chicken", "High-Protein Recipes"),
    ("Chicken and Vegetable Stew", "Dinner"),
    ("Fish Curry with Tomato", "Dinner"),
    ("Baked Masala Fish", "High-Protein Recipes"),
    ("Egg Bhurji with Spinach", "High-Protein Recipes"),
    ("Chicken Millet Bowl", "High-Protein Recipes"),
    ("Vegetable Stuffed Roti", "Dinner"),
    ("Lentil Stuffed Paratha", "High-Protein Recipes"),
    ("Roasted Cauliflower Masala", "Dinner"),
    ("Carrot and Peas Poriyal", "Vegetarian Recipes"),
    ("Pumpkin Poriyal", "Vegetarian Recipes"),
    ("Beetroot Thoran", "Vegetarian Recipes"),
    ("Cucumber Raita", "Low-Calorie Recipes"),
    ("Carrot Cucumber Salad", "Low-Calorie Recipes"),
    ("Roasted Chana Snack", "High-Protein Recipes"),
    ("Masala Makhana", "Healthy Snacks"),
    ("Roasted Corn Chaat", "Healthy Snacks"),
    ("Baked Vegetable Cutlets", "Healthy Snacks"),
    ("Steamed Lentil Sundal", "Healthy Snacks"),
    ("Peanut Chaat", "Healthy Snacks"),
    ("Sweet Potato Chaat", "Healthy Snacks"),
    ("Cucumber Mint Raita", "Low-Calorie Recipes"),
    ("Tomato Cucumber Kachumber", "Low-Calorie Recipes"),
    ("Sprouted Chickpea Salad", "High-Protein Recipes"),
    ("Apple Oat Bowl", "Healthy Snacks"),
    ("Fruit and Yogurt Smoothie", "Healthy Drinks and Beverages"),
    ("Mango Lassi", "Healthy Drinks and Beverages"),
    ("Salted Lassi", "Healthy Drinks and Beverages"),
    ("Ginger Lemon Infusion", "Healthy Drinks and Beverages"),
    ("Cumin Coriander Water", "Healthy Drinks and Beverages"),
    ("Carrot Ginger Soup", "Low-Calorie Recipes"),
    ("Tomato Lentil Soup", "Low-Calorie Recipes"),
    ("Spinach Corn Soup", "Low-Calorie Recipes"),
    ("Mixed Vegetable Clear Soup", "Low-Calorie Recipes"),
    ("Ragi Banana Pancakes", "North Indian Breakfast"),
    ("Millet Vegetable Pancakes", "South Indian Breakfast"),
    ("Whole Wheat Vegetable Sandwich", "Healthy Snacks"),
    ("Paneer Tikka Wrap", "High-Protein Recipes"),
    ("Chickpea and Vegetable Wrap", "High-Protein Recipes"),
    ("Lentil Vegetable Pasta", "Lunch"),
    ("Vegetable Oats Bowl", "Low-Calorie Recipes"),
    ("Quinoa Chickpea Salad", "High-Protein Recipes"),
    ("Barley Vegetable Soup", "Low-Calorie Recipes"),
    ("Jowar Vegetable Khichdi", "Traditional Indian Foods"),
    ("Little Millet Curd Rice", "Traditional Indian Foods"),
    ("Foxtail Millet Lemon Rice", "Traditional Indian Foods"),
    ("Vegetable Ragi Mudde Bowl", "Traditional Indian Foods"),
    ("Moong Dal Vegetable Soup", "Low-Calorie Recipes"),
    ("Roasted Eggplant and Tomato", "Traditional Indian Foods"),
]

BASE_INGREDIENTS = {
    "South Indian Breakfast": ("rice or millet, urad dal, vegetables, curry leaves, mustard seeds", "steam or pan-cook"),
    "North Indian Breakfast": ("whole-wheat flour, vegetables, curd, spices", "roast on a tava"),
    "Lunch": ("rice or chapati, lentils, seasonal vegetables, spices", "cook and combine"),
    "Dinner": ("vegetables or paneer, tomato, onion, spices, oil", "simmer until tender"),
    "Healthy Snacks": ("seasonal vegetables, pulses or millets, herbs, lemon", "steam or lightly roast"),
    "Traditional Indian Foods": ("regional grain or lentil, vegetables, spices, herbs", "prepare using the traditional method"),
    "Vegetarian Recipes": ("mixed vegetables, lentils or paneer, tomato, spices", "cook gently until combined"),
    "High-Protein Recipes": ("pulses or paneer, vegetables, herbs, spices", "cook lightly and season"),
    "Low-Calorie Recipes": ("seasonal vegetables, herbs, lemon, minimal oil", "steam, grill or simmer"),
    "Healthy Drinks and Beverages": ("water or curd, fruit or herbs, spices", "blend or steep and chill"),
}

SEED_MEAT_PATTERN = re.compile(
    r"\b(?:chicken|fish|mutton|lamb|maas|keema|prawn|shrimp|seafood|"
    r"pork|beef|turkey)\b",
    re.IGNORECASE,
)
SEED_EGG_PATTERN = re.compile(r"\b(?:eggs?|omelettes?|omelets?)\b", re.IGNORECASE)
SEED_LIQUID_PATTERN = re.compile(
    r"\b(?:juice|drinks?|beverages?|smoothies?|lassi|buttermilk|milk|malt|"
    r"water|infusion|soups?)\b",
    re.IGNORECASE,
)


def slug(name):
    return "".join(c.lower() if c.isalnum() else "-" for c in name).strip("-")


def recipe_classification(name, category, ingredients=""):
    label = f"{name} {category}".strip()
    collection = category.casefold()
    if "drink" in collection or "beverage" in collection:
        meal_category = "Drinks"
    elif "breakfast" in collection:
        meal_category = "Breakfast"
    elif "snack" in collection:
        meal_category = "Snacks"
    elif "lunch" in collection:
        meal_category = "Lunch"
    elif "dinner" in collection:
        meal_category = "Dinner"
    else:
        meal_category = "Other"

    food_type = (
        "Liquid"
        if "drink" in collection
        or "beverage" in collection
        or SEED_LIQUID_PATTERN.search(label)
        else "Solid"
    )
    dietary_label = f"{name} {ingredients}".strip()
    if SEED_MEAT_PATTERN.search(dietary_label):
        return meal_category, "Non-vegetarian", False, food_type
    if SEED_EGG_PATTERN.search(dietary_label):
        return meal_category, "Eggetarian", True, food_type
    return meal_category, "Vegetarian", True, food_type


def category_image(category):
    if "Breakfast" in category:
        return "/static/images/recipes/breakfast.svg"
    if "Snack" in category:
        return "/static/images/recipes/snacks.svg"
    if "Drink" in category or "Beverage" in category:
        return "/static/images/recipes/drinks.svg"
    if "Protein" in category:
        return "/static/images/recipes/protein.svg"
    if "Low-Calorie" in category:
        return "/static/images/recipes/light-meal.svg"
    if "Traditional" in category:
        return "/static/images/recipes/traditional.svg"
    if "Dinner" in category:
        return "/static/images/recipes/dinner.svg"
    return "/static/images/recipes/vegetarian.svg"


def seed_recipes(app=None):
    if app is None:
        app = create_app()

    with app.app_context():
        from app.db import get_db

        db = get_db()
        cursor = db.cursor()
        added = 0
        for index, (name, category) in enumerate(RECIPES, 1):
            existing = fetch_one("SELECT recipe_id FROM recipes WHERE recipe_name=%s", (name,))
            if existing:
                continue
            ingredients, action = BASE_INGREDIENTS[category]
            calories = 220 if "Low-Calorie" in category else 280 if "Drinks" in category else 320
            protein = 18 if "High-Protein" in category else 10
            carbs = 24 if "Low-Calorie" in category else 42
            fat = 6 if "Low-Calorie" in category else 10
            fibre = 7 if category in ("Low-Calorie Recipes", "Traditional Indian Foods") else 5
            description = f"A nutritious, regionally inspired {name.lower()} preparation suitable for balanced everyday meals."
            method = (
                f"Prepare the ingredients, wash and chop the vegetables, and {action}. "
                f"Season to taste and serve the {name.lower()} warm."
            )
            benefits = "Provides a balanced mix of carbohydrate, protein and vegetables; use whole and fresh ingredients where possible."
            image = category_image(category)
            meal_category, dietary_category, is_vegetarian, food_type = recipe_classification(
                name, category
            )
            cursor.execute(
                """
                INSERT INTO recipes
                (recipe_name, category, description, ingredients, preparation_method,
                 cooking_variation, substitution, benefits, is_vegetarian,
                 food_type, meal_category, dietary_category,
                 preparation_time, cooking_time, servings, calories_per_serving,
                 protein_g, carbohydrates_g, fat_g, fiber_g, image_url)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,4,%s,%s,%s,%s,%s,%s)
                """,
                (name, category, description, ingredients, method,
                 "Adjust spices and liquid to taste.", "Use available seasonal vegetables or a suitable local grain.",
                 benefits, is_vegetarian, food_type, meal_category, dietary_category,
                 15 + index % 20, 20 + index % 25, calories, protein, carbs, fat, fibre, image),
            )
            recipe_id = cursor.lastrowid
            for step_number, instruction in enumerate(
                [part.strip().rstrip(".") for part in method.split(". ") if part.strip()],
                1,
            ):
                cursor.execute(
                    """
                    INSERT INTO recipe_steps (recipe_id, step_number, instruction)
                    VALUES (%s, %s, %s)
                    """,
                    (recipe_id, step_number, instruction),
                )
            for ingredient in ingredients.split(","):
                ingredient = ingredient.strip()
                if ingredient:
                    cursor.execute(
                        """
                        INSERT INTO recipe_ingredients
                            (recipe_id, ingredient_name, quantity)
                        VALUES (%s, %s, NULL)
                        """,
                        (recipe_id, ingredient),
                    )
            added += 1

        cursor.execute(
            """
            SELECT recipe_id, recipe_name, category, ingredients, meal_category,
                   dietary_category, is_vegetarian, food_type
            FROM recipes
            """
        )
        metadata_updated = 0
        for (
            recipe_id,
            name,
            category,
            ingredients,
            existing_meal_category,
            existing_dietary_category,
            existing_is_vegetarian,
            existing_food_type,
        ) in cursor.fetchall():
            meal_category, dietary_category, is_vegetarian, food_type = (
                recipe_classification(name or "", category or "", ingredients or "")
            )
            if (
                existing_meal_category == meal_category
                and existing_dietary_category == dietary_category
                and bool(existing_is_vegetarian) == is_vegetarian
                and existing_food_type == food_type
            ):
                continue
            cursor.execute(
                """
                UPDATE recipes
                SET meal_category=%s, dietary_category=%s, is_vegetarian=%s,
                    food_type=%s
                WHERE recipe_id=%s
                """,
                (meal_category, dietary_category, is_vegetarian, food_type, recipe_id),
            )
            metadata_updated += 1
        db.commit()
        cursor.close()
        print(
            f"Recipe seed complete: {added} added, {metadata_updated} classifications "
            f"updated; {len(RECIPES)} curated recipes available."
        )


if __name__ == "__main__":
    seed_recipes()
