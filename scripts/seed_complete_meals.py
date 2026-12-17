"""Seed measured, original Indian full-meal recipes into the existing MySQL catalog."""

from app import create_app


STAPLES = (
    {
        "name": "Steamed Rice",
        "ingredients": [("Raw rice", 150, "g"), ("Water", 375, "ml")],
        "method": "Rinse the rice until the water is mostly clear. Add 375 ml water, bring to a boil, cover, and cook on low heat until tender. Rest covered for 10 minutes and fluff.",
        "minutes": 25,
    },
    {
        "name": "Whole-Wheat Chapati",
        "ingredients": [("Whole-wheat flour", 180, "g"), ("Water", 110, "ml"), ("Oil", 5, "ml")],
        "method": "Mix the flour with the water and oil, knead until smooth, cover and rest for 15 minutes. Divide into eight balls, roll thin, and cook on a hot tawa, turning until brown spots appear.",
        "minutes": 30,
    },
    {
        "name": "Foxtail Millet",
        "ingredients": [("Foxtail millet", 150, "g"), ("Water", 360, "ml")],
        "method": "Rinse the millet and drain. Add 360 ml water, bring to a boil, cover and simmer until tender. Rest covered for 10 minutes, then fluff gently.",
        "minutes": 30,
    },
    {
        "name": "Ragi Mudde",
        "ingredients": [("Ragi flour", 150, "g"), ("Water", 420, "ml"), ("Salt", 2, "g")],
        "method": "Bring 400 ml water and the salt to a boil. Mix the ragi flour with the remaining 20 ml water to make a smooth slurry, stir it into the pot, and cook on low while stirring until it forms a thick dough. Cool slightly and shape with a wet spoon.",
        "minutes": 25,
    },
    {
        "name": "Set Dosa",
        "ingredients": [("Dosa batter", 360, "g"), ("Oil", 10, "ml")],
        "method": "Stir the dosa batter. Pour two small, thick rounds onto a lightly oiled hot tawa. Cover and cook on medium-low heat until the tops set and the bases turn golden; do not flip unless needed.",
        "minutes": 20,
    },
)

SIDES = (
    ("Beans Palya", [("Green beans", 180, "g"), ("Grated coconut", 20, "g")]),
    ("Carrot and Peas Palya", [("Carrot", 140, "g"), ("Green peas", 80, "g")]),
    ("Cabbage Poriyal", [("Cabbage", 200, "g"), ("Grated coconut", 20, "g")]),
    ("Beetroot Palya", [("Beetroot", 200, "g"), ("Grated coconut", 15, "g")]),
    ("Okra Stir-Fry", [("Okra", 220, "g"), ("Onion", 60, "g")]),
    ("Pumpkin Curry", [("Pumpkin", 240, "g"), ("Grated coconut", 20, "g")]),
    ("Gourd and Peas Curry", [("Bottle gourd", 180, "g"), ("Green peas", 70, "g")]),
    ("Cauliflower and Carrot Poriyal", [("Cauliflower", 160, "g"), ("Carrot", 80, "g")]),
    ("Spinach Palya", [("Spinach", 220, "g"), ("Onion", 50, "g")]),
    ("Brinjal and Tomato Palya", [("Brinjal", 180, "g"), ("Tomato", 80, "g")]),
)

VEGETARIAN_CURRIES = (
    ("Toor Dal Sambar", [("Toor dal", 100, "g"), ("Drumstick", 100, "g"), ("Tomato", 100, "g")], "Soak the toor dal for 20 minutes, rinse, then pressure-cook with 350 ml water until soft. Simmer with the vegetables and 250 ml water until tender."),
    ("Chana Masala", [("Dried chickpeas", 140, "g"), ("Tomato", 140, "g"), ("Onion", 100, "g")], "Soak the chickpeas overnight, drain, and pressure-cook in fresh water until completely tender. Simmer with the tomato-onion masala and 250 ml cooking liquid."),
    ("Rajma Masala", [("Dried kidney beans", 140, "g"), ("Tomato", 140, "g"), ("Onion", 100, "g")], "Soak the kidney beans overnight, drain, and pressure-cook in fresh water until completely tender. Simmer with the tomato-onion masala and 250 ml cooking liquid."),
    ("Palak Paneer", [("Paneer", 160, "g"), ("Spinach", 180, "g"), ("Tomato", 100, "g")], "Blanch the spinach briefly and blend to a coarse puree. Simmer with the tomato masala and 150 ml water, add paneer, and cook gently until hot."),
    ("Mixed Vegetable Kootu", [("Moong dal", 80, "g"), ("Mixed vegetables", 220, "g"), ("Grated coconut", 25, "g")], "Rinse the moong dal and simmer with 300 ml water until nearly soft. Add the vegetables and cook until tender; stir in the ground coconut mixture."),
    ("Soy Chunk Curry", [("Dried soy chunks", 70, "g"), ("Tomato", 140, "g"), ("Onion", 100, "g")], "Soak soy chunks in hot water for 10 minutes, rinse, and squeeze out excess water. Simmer in the tomato-onion masala with 250 ml water until the flavours combine."),
    ("Black-Eyed Pea Curry", [("Dried black-eyed peas", 140, "g"), ("Tomato", 120, "g"), ("Onion", 80, "g")], "Soak the peas for at least 4 hours, drain, and pressure-cook in fresh water until soft. Simmer with the tomato-onion masala and 200 ml cooking liquid."),
    ("Tomato Dal", [("Toor dal", 100, "g"), ("Tomato", 180, "g"), ("Spinach", 60, "g")], "Rinse the toor dal and pressure-cook with the tomatoes and 350 ml water until soft. Mash lightly, add spinach, and simmer until wilted."),
    ("Vegetable Kurma with Chickpeas", [("Cooked chickpeas", 120, "g"), ("Mixed vegetables", 180, "g"), ("Plain yoghurt", 60, "g")], "Simmer the vegetables with 250 ml water until nearly tender. Stir in the chickpeas and ground spice-coconut paste; lower the heat before mixing in yoghurt."),
    ("Paneer and Peas Curry", [("Paneer", 140, "g"), ("Green peas", 100, "g"), ("Tomato", 140, "g")], "Simmer the tomatoes and spices with 200 ml water to make a thick sauce. Add peas and cook until tender, then fold in paneer and warm through."),
)

NONVEGETARIAN_CURRIES = (
    ("Karnataka Chicken Curry", [("Chicken, boneless", 260, "g"), ("Tomato", 120, "g"), ("Onion", 100, "g")], "Add the chicken to the simmering masala with 250 ml water. Cover and cook until the thickest pieces reach 74 C / 165 F on a food thermometer."),
    ("Andhra Chicken Curry", [("Chicken, boneless", 260, "g"), ("Tomato", 140, "g"), ("Onion", 100, "g")], "Add the chicken to the masala with 250 ml water. Cover and simmer, stirring occasionally, until every piece is cooked through and reaches 74 C / 165 F."),
    ("Kerala Fish Curry", [("Firm fish fillet", 260, "g"), ("Tomato", 100, "g"), ("Onion", 60, "g")], "Simmer the masala with 250 ml water for 8 minutes. Add fish pieces and cook gently until opaque and easily flaked; avoid vigorous stirring."),
    ("Bengali Fish Curry", [("Firm fish fillet", 260, "g"), ("Potato", 120, "g"), ("Tomato", 100, "g")], "Simmer potato in the masala with 250 ml water until nearly tender. Add fish and cook gently until opaque and easily flaked."),
    ("Pepper Chicken Curry", [("Chicken, boneless", 260, "g"), ("Onion", 120, "g"), ("Tomato", 100, "g")], "Add chicken and 250 ml water to the pepper masala. Cover and simmer, turning the pieces, until the centre reaches 74 C / 165 F."),
    ("Mutton Saagu", [("Mutton, lean pieces", 280, "g"), ("Tomato", 100, "g"), ("Onion", 100, "g")], "Pressure-cook the mutton with the masala and 300 ml water until tender according to the pressure cooker instructions; check that pieces are fully cooked before serving."),
    ("Prawn Coconut Curry", [("Prawns, peeled", 240, "g"), ("Tomato", 100, "g"), ("Onion", 80, "g"), ("Coconut milk", 100, "ml")], "Simmer the masala with 150 ml water for 8 minutes. Add coconut milk and prawns; cook gently until the prawns turn opaque and are cooked through."),
    ("Chicken and Spinach Curry", [("Chicken, boneless", 240, "g"), ("Spinach", 120, "g"), ("Tomato", 100, "g")], "Add chicken and 250 ml water to the masala; cover and cook until it reaches 74 C / 165 F. Add spinach for the final 3 minutes."),
    ("Fish and Peas Curry", [("Firm fish fillet", 240, "g"), ("Green peas", 100, "g"), ("Tomato", 120, "g")], "Simmer peas and tomato masala with 220 ml water until tender. Add fish and cook gently until opaque and easily flaked."),
    ("Chicken and Chickpea Curry", [("Chicken, boneless", 200, "g"), ("Cooked chickpeas", 100, "g"), ("Tomato", 120, "g")], "Add chicken and 250 ml water to the masala; cover and cook until it reaches 74 C / 165 F. Fold in cooked chickpeas and simmer for 5 minutes."),
)

EGG_CURRIES = (
    ("Egg Curry", [("Eggs", 4, "piece"), ("Tomato", 140, "g"), ("Onion", 100, "g")], "Hard-boil the eggs, cool, and peel. Simmer the tomato-onion masala with 200 ml water, add halved eggs, and warm gently for 5 minutes."),
    ("Egg and Spinach Curry", [("Eggs", 4, "piece"), ("Spinach", 140, "g"), ("Tomato", 100, "g")], "Hard-boil, cool, and peel the eggs. Wilt the spinach in the tomato masala with 150 ml water; add halved eggs and heat gently."),
)

BASE_SPICES = [
    ("Cooking oil", 15, "ml"), ("Onion", 80, "g"), ("Tomato", 100, "g"),
    ("Ginger", 10, "g"), ("Garlic", 8, "g"), ("Cumin seeds", 2, "g"),
    ("Turmeric", 1, "g"), ("Ground coriander", 3, "g"),
    ("Chilli powder", 1, "g"), ("Salt", 3, "g"),
]


def _quantity_text(amount, unit):
    return f"{amount:g} {unit}"


def _meal_recipes():
    for vegetarian, curries in (
        (True, VEGETARIAN_CURRIES),
        (False, NONVEGETARIAN_CURRIES),
    ):
        for staple_index, staple in enumerate(STAPLES):
            for curry_index, (curry, curry_ingredients, curry_method) in enumerate(curries):
                side_name, side_ingredients = SIDES[(staple_index + curry_index) % len(SIDES)]
                yield {
                    "name": f"{staple['name']} with {curry} and {side_name}",
                    "staple": staple,
                    "curry": curry,
                    "curry_ingredients": curry_ingredients,
                    "curry_method": curry_method,
                    "side_name": side_name,
                    "side_ingredients": side_ingredients,
                    "vegetarian": vegetarian,
                    "dietary": "Vegetarian" if vegetarian else "Non-Vegetarian",
                    "category": "Vegetarian Complete Meals" if vegetarian else "Non-Vegetarian Complete Meals",
                }

    for staple_index, staple in enumerate(STAPLES):
        curry, ingredients, method = EGG_CURRIES[staple_index % len(EGG_CURRIES)]
        side_name, side_ingredients = SIDES[(staple_index + 4) % len(SIDES)]
        yield {
            "name": f"{staple['name']} with {curry} and {side_name}",
            "staple": staple,
            "curry": curry,
            "curry_ingredients": ingredients,
            "curry_method": method,
            "side_name": side_name,
            "side_ingredients": side_ingredients,
            "vegetarian": False,
            "dietary": "Eggetarian",
            "category": "Eggetarian Complete Meals",
        }


def _recipe_steps(data):
    return (
        (
            "Prepare and measure",
            "Wash and measure the listed ingredients for two servings. Chop the vegetables, keep raw animal foods separate from ready-to-eat ingredients, and wash hands and utensils after handling them.",
            "Measure the staple, curry, side vegetables, spices, and water separately.",
            10,
            "Low",
            "Set out all measured ingredients before heating the pan.",
        ),
        (
            f"Cook {data['staple']['name']}",
            data["staple"]["method"],
            ", ".join(item[0] for item in data["staple"]["ingredients"]),
            data["staple"]["minutes"],
            "Medium",
            "Keep the staple covered while it rests so it finishes evenly.",
        ),
        (
            "Build the curry base",
            "Heat the measured oil in a heavy pan over medium heat. Add cumin, then onion, ginger, and garlic; cook while stirring until the onion softens. Add tomato, turmeric, coriander, chilli, and salt, and cook until the tomato breaks down.",
            "Use the measured oil, onion, tomato, ginger, garlic, and dry spices.",
            10,
            "Medium",
            "Lower the heat if the spices begin to stick; add a spoonful of water rather than extra oil.",
        ),
        (
            f"Cook {data['curry']}",
            data["curry_method"],
            ", ".join(item[0] for item in data["curry_ingredients"]),
            20,
            "Low",
            "Use the indicated doneness checks for animal foods; do not rely on colour alone for chicken.",
        ),
        (
            f"Cook {data['side_name']}",
            f"Add the measured side vegetables to a second pan with 30 ml water and a pinch of the measured salt. Cover and cook over medium-low heat until tender but not falling apart. Stir in the listed coconut, if present, and cook uncovered for 2 more minutes.",
            ", ".join(item[0] for item in data["side_ingredients"]),
            12,
            "Medium-low",
            "Add a little water if the pan becomes dry; avoid scorching the vegetables.",
        ),
        (
            "Plate the complete meal",
            f"Divide the cooked {data['staple']['name']} between two plates. Serve the {data['curry']} and {data['side_name']} alongside it. Taste and adjust seasoning at the table rather than adding unmeasured salt during cooking.",
            f"{data['staple']['name']}, {data['curry']}, and {data['side_name']}",
            3,
            "Low",
            "Serve hot; refrigerate leftovers promptly in a covered container.",
        ),
    )


def _all_ingredients(data):
    unique = []
    indices = {}
    for item in (
        data["staple"]["ingredients"]
        + BASE_SPICES
        + data["curry_ingredients"]
        + data["side_ingredients"]
    ):
        key = (item[0].casefold(), item[2])
        if key in indices:
            index = indices[key]
            name, amount, unit = unique[index]
            unique[index] = (name, amount + item[1], unit)
            continue
        indices[key] = len(unique)
        unique.append(item)
    return unique


def seed_complete_meals(app=None):
    if app is None:
        app = create_app()

    from app.db import fetch_one, get_db

    with app.app_context():
        db = get_db()
        if fetch_one(
            "SELECT migration_name FROM app_migrations WHERE migration_name=%s",
            ("complete_meals_seed_v1",),
        ):
            existing = fetch_one(
                """
                SELECT COUNT(*) AS total FROM recipe_sources
                WHERE source_name='NutriCircle original recipe collection'
                  AND source_role='Original recipe'
                """
            )
            return existing["total"] if existing else 0
        inserted = 0
        for data in _meal_recipes():
            if fetch_one("SELECT recipe_id FROM recipes WHERE recipe_name=%s", (data["name"],)):
                continue
            ingredients = _all_ingredients(data)
            ingredient_text = ", ".join(
                f"{name} ({_quantity_text(amount, unit)})"
                for name, amount, unit in ingredients
            )
            prep_method = " ".join(
                f"{step[0]}: {step[1]}" for step in _recipe_steps(data)
            )
            cursor = db.execute(
                """
                INSERT INTO recipes (
                    recipe_name, category, description, ingredients,
                    preparation_method, is_vegetarian, food_type,
                    preparation_time, cooking_time, servings,
                    calories_per_serving, protein_g, carbohydrates_g,
                    fat_g, fiber_g, nutrition_is_estimated, nutrition_notes,
                    difficulty, cuisine_type, meal_category, dietary_category,
                    serving_suggestions, storage_instructions
                )
                VALUES (%s,%s,%s,%s,%s,%s,'solid',10,70,2,
                        NULL,NULL,NULL,NULL,NULL,TRUE,%s,'Medium',
                        'Indian', 'lunch,dinner', %s,%s,%s)
                """,
                (
                    data["name"],
                    data["category"],
                    f"A measured two-serving Indian full meal: {data['staple']['name']}, {data['curry']}, and {data['side_name']}.",
                    ingredient_text,
                    prep_method,
                    data["vegetarian"],
                    "Nutrition has not been calculated. Recipe ingredient quantities are provided for cooking, but nutrient values are left blank until each ingredient is matched to a verified food-composition entry and cooking yield.",
                    data["dietary"],
                    "Serve the staple with the curry and vegetable side; adjust spice to preference.",
                    "Refrigerate leftovers promptly in a clean, covered container and reheat thoroughly.",
                ),
            )
            recipe_id = cursor.lastrowid
            cursor.close()
            ingredient_rows = [
                (
                    recipe_id, name, _quantity_text(amount, unit), amount,
                    unit, None, False,
                )
                for name, amount, unit in ingredients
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
            step_rows = [
                (
                    recipe_id, number, instruction, title, ingredient_use,
                    duration, False, heat, None, None, tip, None,
                )
                for number, (title, instruction, ingredient_use, duration, heat, tip)
                in enumerate(_recipe_steps(data), 1)
            ]
            db.executemany(
                """
                INSERT INTO recipe_steps
                    (recipe_id, step_number, instruction, title, ingredient_use,
                     duration_minutes, duration_is_approximate, heat_level,
                     covered, stirring_instruction, tip, expected_result)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                """,
                step_rows,
            ).close()
            db.executemany(
                """
                INSERT INTO recipe_sources
                    (recipe_id, source_name, source_url, source_role, source_notes)
                VALUES (%s,%s,%s,%s,%s)
                """,
                [
                    (
                        recipe_id,
                        "NutriCircle original recipe collection",
                        None,
                        "Original recipe",
                        "Recipe name, ingredient amounts, and cooking steps were authored for this project; they are not imported from an external recipe dataset.",
                    ),
                    (
                        recipe_id,
                        "ICMR-NIN Indian Food Composition Tables 2017",
                        "https://www.nin.res.in/",
                        "Nutrition reference",
                        "Institution reference only. No nutrient values were copied or calculated from this source for this recipe; recipe-level nutrition remains blank pending verified ingredient matching and yield data.",
                    ),
                ],
            ).close()
            inserted += 1
        db.execute(
            "INSERT INTO app_migrations (migration_name) VALUES (%s)",
            ("complete_meals_seed_v1",),
        ).close()
        db.commit()
        return inserted


if __name__ == "__main__":
    print(f"Added {seed_complete_meals()} complete meals.")
