import json
import random

from app.db import fetch_all, fetch_one, get_db

QUESTION_COUNT = 12
DIFFICULTY_LEVELS = ("Beginner", "Intermediate", "Advanced")
DIETARY_CHOICES = ("Vegetarian", "Eggetarian", "Non-Vegetarian")
FREQUENCY_OPTIONS = (
    "Every day",
    "Most days",
    "Once or twice a week",
    "Rarely or never",
)
RATING_OPTIONS = (
    "Very confident",
    "Somewhat confident",
    "A little confident",
    "Not sure yet",
)

HABIT_QUESTIONS = (
    ("breakfast_timing", "How often do you eat breakfast within two hours of waking?"),
    ("breakfast_skip", "How often do you skip breakfast?"),
    ("meal_regular", "How often do you eat meals at roughly regular times?"),
    ("late_night", "How often do you eat a meal shortly before going to sleep?"),
    ("fruit_daily", "How often do you include a whole fruit in your day?"),
    ("vegetable_daily", "How often do you include vegetables with a main meal?"),
    ("leafy_vegetables", "How often do you eat green leafy vegetables?"),
    ("pulses", "How often do your meals include dal, beans, peas, or another pulse?"),
    ("whole_grains", "How often do you choose whole grains or millets?"),
    ("protein_source", "How often do you include a protein-rich food in a main meal?"),
    ("water", "How often do you drink water regularly through the day?"),
    ("outside_food", "How often do you eat food prepared outside your home?"),
    ("packaged_snacks", "How often do you eat packaged savoury snacks?"),
    ("sugary_drinks", "How often do you drink sugar-sweetened beverages?"),
    ("fried_food", "How often do you eat deep-fried foods?"),
    ("meal_variety", "How often do you vary the foods in your meals across the week?"),
    ("portion_awareness", "How often do you pause to notice your portion size?"),
    ("snacking", "How often do you snack between your main meals?"),
    ("home_cooking", "How often do you eat a meal prepared at home?"),
    ("curd_dairy", "How often do you include milk, curd, or another dairy food, if suitable for you?"),
    ("nuts_seeds", "How often do you include nuts or seeds, if suitable for you?"),
    ("fish", "How often do you eat fish, if it is part of your diet?"),
    ("eggs", "How often do you eat eggs, if they are part of your diet?"),
    ("meat", "How often do you eat chicken or other meat, if it is part of your diet?"),
    ("salt", "How often do you taste food before adding extra salt?"),
    ("label_check", "How often do you check a packaged food label before buying it?"),
    ("food_safety", "How often do you wash your hands before preparing or eating food?"),
    ("leftovers", "How often do you store cooked leftovers safely and promptly?"),
    ("meal_planning", "How often do you plan meals around seasonal foods?"),
    ("mindful_eating", "How often do you eat without rushing or being distracted?"),
)

PREFERENCE_QUESTIONS = (
    ("staple_preference", "Which staple do you prefer most often?", ("Rice", "Chapati or roti", "Millets", "A mix of these")),
    ("regional_cuisine", "Which regional Indian cuisine would you most like in a meal plan?", ("South Indian", "North Indian", "West Indian", "East or North-East Indian")),
    ("cooking_style", "Which everyday cooking style do you prefer?", ("Steamed or boiled", "Pressure-cooked", "Pan-cooked", "Baked or grilled")),
    ("breakfast_style", "Which breakfast style do you usually prefer?", ("Idli, dosa, or similar", "Poha or upma", "Roti or paratha", "Porridge or oats")),
    ("lunch_style", "Which lunch combination sounds most familiar?", ("Rice with dal and vegetables", "Roti with curry and vegetables", "Millet with pulses and vegetables", "A regional mixed meal")),
    ("dinner_style", "Which dinner style do you prefer?", ("Rice-based meal", "Roti-based meal", "Millet-based meal", "A lighter version of lunch")),
    ("fruit_preference", "Which fruit do you most enjoy when in season?", ("Banana", "Mango", "Guava", "Citrus fruit")),
    ("vegetable_preference", "Which vegetable group would you like more often?", ("Leafy greens", "Beans and peas", "Root vegetables", "Gourds and other seasonal vegetables")),
    ("pulse_preference", "Which pulse or legume do you prefer?", ("Toor or moong dal", "Chickpeas", "Rajma or black-eyed peas", "Sprouts or whole beans")),
    ("flavour_preference", "Which flavour profile do you prefer?", ("Mild", "Moderately spiced", "Tangy", "Herb-forward")),
    ("texture_preference", "Which meal texture do you prefer?", ("Soft and moist", "Crisp sides with a soft staple", "Thick curry with a staple", "Mixed textures")),
    ("meal_temperature", "Do you prefer meals served?", ("Warm", "Room temperature", "Either", "Depends on the dish")),
    ("snack_preference", "Which snack would you most likely choose?", ("Roasted chana", "Fruit", "Steamed snack", "Nuts or seeds")),
    ("curry_preference", "Which curry base do you usually prefer?", ("Dal-based", "Tomato-based", "Coconut-based", "Yoghurt-based")),
    ("grain_variety", "Which grain would you like to use more often?", ("Ragi", "Jowar or bajra", "Brown rice", "Whole wheat")),
    ("protein_choice", "Which plant protein would you choose most often?", ("Dal", "Chickpeas or chana", "Soy or tofu", "Peas or beans")),
    ("dairy_preference", "Which dairy food do you prefer, if you consume dairy?", ("Curd", "Milk", "Paneer", "Buttermilk")),
    ("family_members", "How many people should meals be planned for?", ("1 person", "2 people", "3–4 people", "5 or more people")),
    ("budget_preference", "Which food budget approach should the weekly plan follow?", ("Very economical", "Moderate everyday budget", "Flexible budget", "Use mainly seasonal and local foods")),
    ("egg_preference", "How would you prefer eggs to be prepared, if you eat them?", ("Boiled", "Egg curry", "Bhurji", "I do not eat eggs")),
    ("fish_preference", "Which fish meal style do you prefer, if you eat fish?", ("Fish curry", "Pan-cooked fish", "Fish with rice", "I do not eat fish")),
    ("meat_preference", "Which chicken or meat preparation do you prefer, if you eat it?", ("Curry", "Grilled or roasted", "Stir-cooked", "I do not eat meat")),
    ("oil_preference", "Which cooking oil approach best fits your preference?", ("Use a measured small amount", "Use a moderate amount", "Use the amount the recipe needs", "I would like guidance")),
    ("meal_complexity", "How much time do you prefer to spend preparing a weekday meal?", ("Under 20 minutes", "20–40 minutes", "More than 40 minutes", "Batch cooking is convenient")),
    ("leftover_preference", "Would you like meal plans to reuse prepared components?", ("Yes, often", "Sometimes", "Rarely", "No preference")),
    ("variety_preference", "How much variety do you want across the seven days?", ("A familiar rotation", "Some changes each day", "Different regional dishes", "A balanced mix")),
)

ROUTINE_QUESTIONS = (
    ("wake_time", "When do you usually wake up on a typical day?", ("Before 6 am", "6–8 am", "8–10 am", "It varies")),
    ("sleep_time", "When do you usually go to sleep?", ("Before 10 pm", "10 pm–midnight", "After midnight", "It varies")),
    ("physical_activity", "How often are you physically active for at least 30 minutes?", FREQUENCY_OPTIONS),
    ("exercise", "How often do you do planned exercise or sport?", FREQUENCY_OPTIONS),
    ("water_bottle", "How often do you carry or keep drinking water nearby?", FREQUENCY_OPTIONS),
    ("work_meal", "How often does work or study affect your meal timing?", FREQUENCY_OPTIONS),
    ("breakfast_time", "At what time do you usually eat breakfast?", ("Before 7 am", "7–9 am", "After 9 am", "I often skip it or timing varies")),
    ("lunch_time", "At what time do you usually eat lunch?", ("Before noon", "12–2 pm", "After 2 pm", "Timing varies")),
    ("dinner_time", "At what time do you usually eat dinner?", ("Before 7 pm", "7–9 pm", "After 9 pm", "Timing varies")),
    ("sleep_duration", "How many hours do you usually sleep?", ("Less than 6", "6–7", "7–9", "More than 9 or varies")),
    ("daily_meals", "How many main meals do you usually eat?", ("One", "Two", "Three", "Four or more")),
    ("cook_time", "How often do you cook at home?", ("Most days", "Several days a week", "Once a week", "Rarely")),
    ("commute", "How often does your daily commute affect when you eat?", FREQUENCY_OPTIONS),
    ("weekend_routine", "How often do your meal times change on weekends?", FREQUENCY_OPTIONS),
    ("breakfast_preparation", "How often do you have time to prepare breakfast?", FREQUENCY_OPTIONS),
    ("lunch_preparation", "How often do you prepare or pack lunch ahead of time?", FREQUENCY_OPTIONS),
    ("dinner_preparation", "How often is dinner planned before you become very hungry?", FREQUENCY_OPTIONS),
    ("screen_meals", "How often do you use a screen while eating?", FREQUENCY_OPTIONS),
    ("family_meals", "How often do you eat a meal with family or others?", FREQUENCY_OPTIONS),
    ("seasonal_shopping", "How often do you shop for seasonal produce?", FREQUENCY_OPTIONS),
    ("meal_snacks", "How often do you have a planned snack between meals?", FREQUENCY_OPTIONS),
    ("water_reminders", "How often do you use a reminder to drink water?", FREQUENCY_OPTIONS),
    ("activity_breaks", "How often do you take movement breaks during long sitting periods?", FREQUENCY_OPTIONS),
    ("meal_prep", "How often do you prepare ingredients ahead for later meals?", FREQUENCY_OPTIONS),
    ("food_budget", "How often does food budget affect your meal choices?", FREQUENCY_OPTIONS),
    ("shared_cooking", "How often do you share cooking tasks with someone else?", FREQUENCY_OPTIONS),
    ("travel_meals", "How often do you eat while travelling or away from home?", FREQUENCY_OPTIONS),
    ("food_delivery", "How often do you order meals for delivery?", FREQUENCY_OPTIONS),
    ("meal_schedule", "How often do you follow a planned daily meal schedule?", FREQUENCY_OPTIONS),
    ("rest_day", "How often does fatigue make it difficult to prepare a meal?", FREQUENCY_OPTIONS),
)

KNOWLEDGE_QUESTIONS = (
    ("Which food is a useful source of dietary fibre?", ("White sugar", "Whole pulses", "Ghee", "Salt"), 1, "Pulses contain fibre; choose a variety of whole plant foods."),
    ("Which combination can provide a balanced main meal?", ("Rice only", "Rice, dal, vegetables, and curd", "Sweet drink and biscuits", "Fruit juice only"), 1, "A varied meal can include a staple, protein-rich food, and vegetables."),
    ("Which nutrient is the body's main energy source?", ("Carbohydrate", "Vitamin C", "Water", "Iron"), 0, "Carbohydrates are an important energy source; food quality and overall balance also matter."),
    ("Which food is a plant-based protein source?", ("Lentils", "Sugar", "Cucumber water", "Refined salt"), 0, "Lentils and other pulses contribute plant protein."),
    ("What information does a serving size on a food label describe?", ("The portion used for the label's nutrient figures", "The amount everyone must eat", "The product's expiry date", "The food's cooking time"), 0, "Compare the stated serving size with the amount you actually eat."),
    ("Which choice is generally a whole-grain food?", ("Whole wheat", "Refined starch", "Candy", "Table sugar"), 0, "Whole grains retain more of the grain structure than refined grains."),
    ("Which mineral is found in many pulses and leafy vegetables?", ("Iron", "Sodium only", "Fluoride only", "Iodine only"), 0, "Pulses and some leafy vegetables provide iron; absorption varies by food and meal."),
    ("Which food naturally provides vitamin C?", ("Guava", "Cooking oil", "White rice", "Paneer"), 0, "Guava and several other fruits and vegetables contain vitamin C."),
    ("What is a sensible way to compare packaged foods?", ("Compare serving size and nutrients on the label", "Choose by package colour", "Ignore ingredient lists", "Compare only the price"), 0, "Serving size, ingredients, and nutrient values all help compare products."),
    ("Which practice helps reduce cross-contamination?", ("Keep raw foods separate from ready-to-eat foods", "Use one unwashed board for all foods", "Store raw meat above cooked food", "Taste food with the cooking spoon"), 0, "Separate raw and ready-to-eat foods and clean utensils between uses."),
    ("Which food is a source of calcium?", ("Milk or curd", "Sugar syrup", "Cooking oil", "Plain salt"), 0, "Dairy foods can provide calcium; other sources are also available."),
    ("Which option usually adds more fibre?", ("Whole fruit", "Clear fruit drink", "Sweetened syrup", "Refined sugar"), 0, "Whole fruit retains its fibre, unlike many strained drinks."),
    ("What is one role of protein in the body?", ("Building and maintaining body tissues", "Replacing the need for water", "Providing vitamin C", "Making all foods sugar-free"), 0, "Protein contributes to tissue growth and maintenance."),
    ("Which food is a commonly used source of unsaturated fats?", ("Groundnuts", "Sugar candy", "Plain rice", "Salted water"), 0, "Nuts and seeds contain fats, including unsaturated fats."),
    ("What is a practical way to reduce excess salt?", ("Taste first and use measured salt", "Add salt before tasting", "Use salty seasoning in every dish", "Avoid all vegetables"), 0, "Tasting first and measuring salt can help avoid adding more than needed."),
    ("Which statement about hydration is most appropriate?", ("Needs vary with activity, climate, and individual circumstances", "Everyone has exactly the same fluid requirement", "Water is never needed with meals", "Only sweet drinks count as fluids"), 0, "Fluid needs vary; follow thirst and relevant professional guidance."),
    ("Which type of food often contributes dietary fibre?", ("Beans and vegetables", "Oil and ghee", "Salt and sugar", "Clear soda"), 0, "Beans and vegetables are fibre-containing plant foods."),
    ("What does an ingredient list usually show first?", ("Ingredients in descending order by weight", "The healthiest ingredient", "The ingredients with most vitamins", "The cooking method"), 0, "Packaged food ingredient lists generally begin with the largest ingredient by weight."),
    ("Which meal choice is more likely to include varied food groups?", ("Millet, beans, and seasonal vegetables", "Sweetened drink alone", "Refined snack alone", "Plain sugar water"), 0, "A combination of grain, pulses, and vegetables includes more food groups."),
    ("Which is a food safety practice for cooked leftovers?", ("Refrigerate promptly in a clean covered container", "Leave out overnight", "Mix with raw food", "Store uncovered near heat"), 0, "Prompt safe storage helps reduce food-safety risks."),
    ("What does dietary variety help with?", ("Including a wider mix of foods and nutrients", "Removing the need for meals", "Guaranteeing a cure for illness", "Making portion sizes irrelevant"), 0, "Eating a range of foods can broaden nutrient sources."),
    ("Which food is a commonly used source of folate?", ("Green leafy vegetables", "Refined sugar", "Cooking salt", "Clear soda"), 0, "Leafy vegetables can contribute folate as part of a varied diet."),
    ("What is a suitable approach to portion guidance?", ("Consider appetite, activity, age, and context", "Use one fixed portion for everyone", "Skip meals to control portions", "Eat only packaged serving sizes"), 0, "Food needs differ; one portion size is not appropriate for everyone."),
    ("Which choice is usually less processed?", ("Plain roasted chickpeas", "Flavoured packaged chips", "Candy", "Sugary soft drink"), 0, "Plain foods with fewer processing steps are often less processed choices."),
    ("Which nutrient is important for carrying oxygen in blood?", ("Iron", "Vitamin C alone", "Dietary fibre", "Water only"), 0, "Iron is needed for haemoglobin, which carries oxygen."),
    ("Which food group can provide vitamin A precursors?", ("Orange vegetables such as carrots", "Refined sugar", "Table salt", "Plain oil"), 0, "Some orange and dark-green vegetables contain carotenoids that can be converted to vitamin A."),
    ("Which food is a whole pulse?", ("Chickpeas", "White sugar", "Ghee", "Refined salt"), 0, "Chickpeas are pulses and contribute protein and fibre."),
    ("What does 'added sugar' refer to on a label?", ("Sugars added during preparation or processing", "All naturally occurring nutrients", "Only the food's fibre", "The product's total weight"), 0, "Ingredient and nutrition information can help identify added sugars."),
    ("Which cooking approach can limit added fat?", ("Steam or use a measured small amount of oil", "Deep-fry every ingredient", "Add oil without measuring", "Fry until food absorbs oil"), 0, "Steaming or measuring oil can help manage added fat."),
    ("What is a helpful first step when managing a food allergy?", ("Avoid the known allergen and seek qualified guidance", "Assume cooking always removes allergens", "Ignore ingredient labels", "Try a larger amount"), 0, "Known allergies require careful avoidance and appropriate professional advice."),
)

SHORT_ANSWER_QUESTIONS = (
    ("likes", "Which foods or dishes would you like included more often?"),
    ("dislikes", "Which foods or dishes would you prefer the plan to avoid?"),
    ("allergies", "Are there food allergies or ingredients that must be avoided? (Optional)"),
    ("restrictions", "Are there other dietary restrictions you want considered? (Optional)"),
    ("regional_foods", "Name a regional dish you enjoy."),
    ("meal_timing", "What meal time would work best for you on a typical weekday?"),
    ("cooking_constraints", "What cooking equipment or time constraints should a meal plan respect?"),
    ("food_access", "Which seasonal or locally available foods do you often have?"),
)


def _build_question_bank():
    questions = []

    def add(text, category, question_type, options=(), correct=None, explanation=None, key=None, required=False):
        questions.append({
            "question_text": text,
            "category": category,
            "question_type": question_type,
            "is_knowledge": category == "knowledge",
            "is_required": required,
            "difficulty": DIFFICULTY_LEVELS[len(questions) % len(DIFFICULTY_LEVELS)],
            "question_key": key or f"question_{len(questions) + 1:03d}",
            "explanation": explanation,
            "options": [
                {"option_text": option_text, "is_correct": index == correct}
                for index, option_text in enumerate(options)
            ],
        })

    for key, text in HABIT_QUESTIONS:
        add(text, "daily_habits", "frequency", FREQUENCY_OPTIONS, key=key)
    for key, text, options in PREFERENCE_QUESTIONS:
        add(text, "food_preferences", "choice", options, key=key)
    add(
        "What is your dietary preference for this meal plan?",
        "food_preferences",
        "choice",
        DIETARY_CHOICES,
        key="dietary_preference",
        required=True,
    )
    for key, text, options in ROUTINE_QUESTIONS:
        add(text, "daily_routines", "choice", options, key=key)
    for index, (text, options, correct, explanation) in enumerate(KNOWLEDGE_QUESTIONS, 1):
        add(text, "knowledge", "knowledge", options, correct, explanation, key=f"knowledge_{index:02d}")
    for key, text in SHORT_ANSWER_QUESTIONS:
        add(text, "food_preferences", "short_answer", key=key)
    awareness_prompts = (
        "How confident are you identifying whole-grain foods?",
        "How confident are you identifying foods rich in fibre?",
        "How confident are you identifying plant sources of protein?",
        "How confident are you reading serving sizes on food labels?",
        "How confident are you noticing added sugar in packaged food?",
        "How confident are you comparing sodium on food labels?",
        "How confident are you planning a meal with several food groups?",
        "How confident are you selecting seasonal produce?",
        "How confident are you estimating the amount of water you drink?",
        "How confident are you choosing a pulse or legume for a meal?",
        "How confident are you identifying foods that contain iron?",
        "How confident are you identifying foods that contain calcium?",
        "How confident are you choosing minimally processed snacks?",
        "How confident are you understanding nutrition claims on packages?",
        "How confident are you recognizing an appropriate food safety practice?",
        "How confident are you adapting a recipe to include vegetables?",
        "How confident are you recognizing a source of healthy fats?",
        "How confident are you planning meals with different grains?",
        "How confident are you understanding the difference between whole and refined grains?",
        "How confident are you selecting a balanced breakfast?",
        "How confident are you understanding how food variety supports nutrition?",
        "How confident are you choosing a portion that suits your needs?",
        "How confident are you finding nutrition information from a reliable source?",
        "How confident are you identifying vitamin C-containing foods?",
        "How confident are you identifying vitamin A precursor-containing foods?",
        "How confident are you choosing a safe way to store leftovers?",
        "How confident are you planning meals within your food budget?",
        "How confident are you choosing an alternative for an ingredient you avoid?",
        "How confident are you distinguishing nutrition facts from marketing claims?",
        "How confident are you asking a qualified professional about a nutrition concern?",
    )
    for index, text in enumerate(awareness_prompts, 1):
        add(text, "nutrition_awareness", "rating", RATING_OPTIONS, key=f"awareness_{index:02d}")
    return questions


QUESTION_BANK = _build_question_bank()
assert len(QUESTION_BANK) >= 150


def seed_quiz_question_bank(app):
    with app.app_context():
        db = get_db()
        try:
            existing_rows = fetch_all(
                "SELECT question_id, question_key, question_text FROM quiz_questions"
            )
            by_key = {
                row["question_key"]: row["question_id"]
                for row in existing_rows
                if row["question_key"]
            }
            by_text = {}
            for row in existing_rows:
                by_text.setdefault(row["question_text"], row["question_id"])
            option_pairs = {
                (row["question_id"], row["option_text"])
                for row in fetch_all(
                    "SELECT question_id, option_text FROM quiz_options"
                )
            }
            option_inserts = []
            for question in QUESTION_BANK:
                question_id = by_key.get(question["question_key"])
                legacy_id = by_text.get(question["question_text"])
                if question_id:
                    db.execute(
                        """
                        UPDATE quiz_questions
                        SET question_text=%s, explanation=%s, difficulty=%s,
                            category=%s, question_type=%s, is_knowledge=%s,
                            is_required=%s
                        WHERE question_id=%s
                        """,
                        (
                            question["question_text"], question["explanation"],
                            question["difficulty"], question["category"],
                            question["question_type"], question["is_knowledge"],
                            question["is_required"], question_id,
                        ),
                    ).close()
                elif legacy_id:
                    question_id = legacy_id
                    db.execute(
                        """
                        UPDATE quiz_questions
                        SET question_key=%s, category=%s, question_type=%s,
                            is_knowledge=%s, is_required=%s
                        WHERE question_id=%s
                        """,
                        (
                            question["question_key"], question["category"],
                            question["question_type"], question["is_knowledge"],
                            question["is_required"], question_id,
                        ),
                    ).close()
                else:
                    cursor = db.execute(
                        """
                        INSERT INTO quiz_questions
                            (question_key, question_text, explanation, difficulty,
                             category, question_type, is_knowledge, is_required, is_active)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,TRUE)
                        """,
                        (
                            question["question_key"], question["question_text"],
                            question["explanation"], question["difficulty"],
                            question["category"], question["question_type"],
                            question["is_knowledge"], question["is_required"],
                        ),
                    )
                    question_id = cursor.lastrowid
                    cursor.close()
                    by_key[question["question_key"]] = question_id
                for option in question["options"]:
                    option_pair = (question_id, option["option_text"])
                    if option_pair not in option_pairs:
                        option_inserts.append(
                            (question_id, option["option_text"], option["is_correct"])
                        )
                        option_pairs.add(option_pair)
                    else:
                        db.execute(
                            """
                            UPDATE quiz_options SET is_correct=%s
                            WHERE question_id=%s AND option_text=%s
                            """,
                            (option["is_correct"], question_id, option["option_text"]),
                        ).close()
            if option_inserts:
                db.executemany(
                    """
                    INSERT INTO quiz_options (question_id, option_text, is_correct)
                    VALUES (%s,%s,%s)
                    """,
                    option_inserts,
                ).close()
            db.commit()
        except Exception:
            db.rollback()
            raise


def select_quiz_questions(user_id, difficulty, draft_ids=None):
    if difficulty not in DIFFICULTY_LEVELS:
        difficulty = "Beginner"
    if draft_ids:
        placeholders = ",".join(["%s"] * len(draft_ids))
        questions = fetch_all(
            f"""
            SELECT question_id, question_key, question_text, explanation,
                   category, question_type, is_knowledge, is_required, difficulty
            FROM quiz_questions
            WHERE is_active=TRUE AND question_id IN ({placeholders})
            """,
            tuple(draft_ids),
        )
        by_id = {row["question_id"]: row for row in questions}
        questions = [by_id[question_id] for question_id in draft_ids if question_id in by_id]
    else:
        questions = fetch_all(
            """
            SELECT question_id, question_key, question_text, explanation,
                   category, question_type, is_knowledge, is_required, difficulty
            FROM quiz_questions
            WHERE is_active=TRUE AND difficulty=%s
            """,
            (difficulty,),
        )
        if len(questions) < QUESTION_COUNT:
            questions = fetch_all(
                """
                SELECT question_id, question_key, question_text, explanation,
                       category, question_type, is_knowledge, is_required, difficulty
                FROM quiz_questions WHERE is_active=TRUE
                """
            )
        used_rows = fetch_all(
            """
            SELECT DISTINCT a.question_id
            FROM quiz_answers a
            JOIN quiz_attempts qa ON qa.attempt_id=a.attempt_id
            WHERE qa.user_id=%s
            """,
            (user_id,),
        )
        used = {row["question_id"] for row in used_rows}
        unseen = [row for row in questions if row["question_id"] not in used]
        random.shuffle(unseen)
        eligible = list(unseen)
        if len(unseen) < QUESTION_COUNT:
            recent_rows = fetch_all(
                """
                SELECT question_id
                FROM quiz_answers
                WHERE attempt_id=(
                    SELECT attempt_id FROM quiz_attempts
                    WHERE user_id=%s ORDER BY attempted_at DESC, attempt_id DESC LIMIT 1
                )
                """,
                (user_id,),
            )
            recent = {row["question_id"] for row in recent_rows}
            fallback = [row for row in questions if row["question_id"] in used - recent]
            random.shuffle(fallback)
            unseen.extend(fallback[:QUESTION_COUNT - len(unseen)])
            eligible = list(unseen)

        chosen = []
        required_question = fetch_one(
            """
            SELECT question_id, question_key, question_text, explanation,
                   category, question_type, is_knowledge, is_required, difficulty
            FROM quiz_questions
            WHERE question_key='dietary_preference' AND is_active=TRUE
            """
        )
        if required_question:
            chosen.append(required_question)
        allergy_question = next(
            (row for row in questions if row["question_key"] == "allergies"),
            None,
        )
        if not allergy_question:
            allergy_question = fetch_one(
                """
                SELECT question_id, question_key, question_text, explanation,
                       category, question_type, is_knowledge, is_required, difficulty
                FROM quiz_questions
                WHERE question_key='allergies' AND is_active=TRUE
                """
            )
        if allergy_question and allergy_question not in chosen:
            chosen.append(allergy_question)
        categories = {}
        for row in eligible:
            categories.setdefault(row["category"], []).append(row)
        category_quotas = {
            "daily_habits": 2,
            "food_preferences": 2,
            "daily_routines": 2,
            "knowledge": 4,
            "nutrition_awareness": 2,
        }
        for category, target in category_quotas.items():
            pool = categories.get(category, [])
            random.shuffle(pool)
            chosen_in_category = sum(
                row["category"] == category for row in chosen
            )
            for row in pool:
                if chosen_in_category >= target:
                    break
                if row not in chosen:
                    chosen.append(row)
                    chosen_in_category += 1
        remaining = [row for row in eligible if row not in chosen]
        random.shuffle(remaining)
        chosen.extend(remaining[:QUESTION_COUNT - len(chosen)])
        questions = chosen[:QUESTION_COUNT]
        if required_question and all(
            row["question_id"] != required_question["question_id"] for row in questions
        ):
            if len(questions) >= QUESTION_COUNT:
                questions[-1] = required_question
            else:
                questions.append(required_question)
        random.shuffle(questions)

    for question in questions:
        question["options"] = fetch_all(
            """
            SELECT option_id, option_text, is_correct
            FROM quiz_options WHERE question_id=%s
            """,
            (question["question_id"],),
        )
        random.shuffle(question["options"])
    return questions


def persist_quiz_attempt(user_id, role_name, difficulty, questions, form, quiz_type="personal"):
    answer_reviews = []
    saved_answers = []
    knowledge_correct = 0
    knowledge_count = 0
    for question in questions:
        question_id = question["question_id"]
        response_text = form.get(f"question_{question_id}", "").strip()
        selected_id = None
        selected_text = response_text
        is_correct = False
        if question["question_type"] != "short_answer" and response_text:
            try:
                selected_id = int(response_text)
            except ValueError as error:
                raise ValueError("One or more selected answers are invalid.") from error
            selected = next(
                (option for option in question["options"] if option["option_id"] == selected_id),
                None,
            )
            if not selected:
                raise ValueError("One or more selected answers are invalid.")
            selected_text = selected["option_text"]
            is_correct = bool(selected["is_correct"]) if question["is_knowledge"] else False
            response_text = ""
        if len(response_text) > 500:
            raise ValueError("Short answers must be 500 characters or fewer.")
        if question["is_required"] and not (response_text or selected_id):
            raise ValueError("Please answer the required dietary preference question.")
        if question["is_knowledge"]:
            knowledge_count += 1
            knowledge_correct += int(is_correct)
        answer_reviews.append({
            "question": question["question_text"],
            "question_key": question["question_key"],
            "category": question["category"],
            "selected": selected_text or "Skipped",
            "correct": next(
                (option["option_text"] for option in question["options"] if option["is_correct"]),
                None,
            ),
            "is_knowledge": bool(question["is_knowledge"]),
            "is_correct": is_correct,
            "explanation": question["explanation"],
        })
        saved_answers.append((question_id, selected_id, response_text or None, is_correct))

    score_percent = round(knowledge_correct * 100 / knowledge_count) if knowledge_count else None
    db = get_db()
    try:
        cursor = db.execute(
            """
            INSERT INTO quiz_attempts
                (user_id, score, total_questions, role_name, difficulty,
                 score_percent, quiz_type)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
            """,
            (
                user_id, knowledge_correct, knowledge_count, role_name,
                difficulty, score_percent, quiz_type,
            ),
        )
        attempt_id = cursor.lastrowid
        cursor.close()
        db.executemany(
            """
            INSERT INTO quiz_answers
                (attempt_id, question_id, selected_option_id, response_text, is_correct)
            VALUES (%s,%s,%s,%s,%s)
            """,
            [
                (attempt_id, question_id, selected_id, response_text, correct)
                for question_id, selected_id, response_text, correct in saved_answers
            ],
        ).close()
        db.commit()
    except Exception:
        db.rollback()
        raise

    preference_question = next(
        (question for question in questions if question["question_key"] == "dietary_preference"),
        None,
    )
    preference_answer = None
    if preference_question:
        pref_review = next(
            (item for item in answer_reviews if item["question"] == preference_question["question_text"]),
            None,
        )
        preference_answer = pref_review["selected"] if pref_review else None
    answer_by_question = {
        question["question_key"]: answer_reviews[index]["selected"]
        for index, question in enumerate(questions)
    }
    return {
        "attempt_id": attempt_id,
        "score": knowledge_correct,
        "total": knowledge_count,
        "percentage": score_percent or 0,
        "review": answer_reviews,
        "dietary_preference": preference_answer,
        "answers": answer_by_question,
    }


def quiz_analysis_for_user(user_id):
    attempts = fetch_all(
        """
        SELECT attempt_id, score, total_questions, score_percent, attempted_at,
               role_name, difficulty
        FROM quiz_attempts
        WHERE user_id=%s
        ORDER BY attempted_at DESC, attempt_id DESC
        LIMIT 20
        """,
        (user_id,),
    )
    responses = fetch_all(
        """
        SELECT a.attempt_id, q.category, q.question_key, q.question_text,
               qa.selected_option_id, qa.response_text, o.option_text,
               qa.is_correct, a.attempted_at
        FROM quiz_answers qa
        JOIN quiz_attempts a ON a.attempt_id=qa.attempt_id
        JOIN quiz_questions q ON q.question_id=qa.question_id
        LEFT JOIN quiz_options o ON o.option_id=qa.selected_option_id
        WHERE a.user_id=%s
        ORDER BY a.attempted_at DESC, qa.answer_id DESC
        LIMIT 300
        """,
        (user_id,),
    )
    latest_profile = {}
    prior_by_question = {}
    changes = []
    compared_questions = set()
    latest_attempt_id = attempts[0]["attempt_id"] if attempts else None
    for row in responses:
        answer = row["option_text"] or row["response_text"] or ""
        key = row["question_key"]
        if (
            row["attempt_id"] == latest_attempt_id
            and row["category"] != "knowledge"
            and key not in latest_profile
        ):
            latest_profile[key] = {
                "category": row["category"],
                "question": row["question_text"],
                "answer": answer or "Skipped",
            }
        if answer:
            previous = prior_by_question.setdefault(key, [])
            if len(previous) < 2:
                previous.append((row, answer))
            if (
                len(previous) == 2
                and key not in compared_questions
                and previous[0][1] != previous[1][1]
            ):
                changes.append({
                    "question": row["question_text"],
                    "earlier": previous[1][1],
                    "latest": previous[0][1],
                    "category": row["category"],
                })
                compared_questions.add(key)
    return {
        "attempts": attempts,
        "responses": responses,
        "latest": attempts[0] if attempts else None,
        "latest_profile": list(latest_profile.values()),
        "changes": changes[:8],
    }


def save_food_preference(user_id, dietary_preference, answers):
    if dietary_preference not in DIETARY_CHOICES:
        raise ValueError("Select Vegetarian, Eggetarian, or Non-Vegetarian.")
    db = get_db()
    db.execute(
        """
        INSERT INTO user_food_preferences
            (user_id, dietary_preference, preference_answers)
        VALUES (%s,%s,%s)
        ON DUPLICATE KEY UPDATE
            dietary_preference=VALUES(dietary_preference),
            preference_answers=VALUES(preference_answers)
        """,
        (user_id, dietary_preference, json.dumps(answers, ensure_ascii=False)),
    ).close()
    db.commit()


def save_meal_plan(user_id, attempt_id, dietary_preference, plan):
    db = get_db()
    try:
        db.execute(
            """
            INSERT INTO meal_plan_records
                (user_id, attempt_id, dietary_preference, plan_json)
            VALUES (%s,%s,%s,%s)
            """,
            (
                user_id,
                attempt_id,
                dietary_preference,
                json.dumps(plan, ensure_ascii=False, default=str),
            ),
        ).close()
        db.commit()
    except Exception:
        db.rollback()
        raise


def latest_meal_plan(user_id):
    row = fetch_one(
        """
        SELECT plan_id, attempt_id, dietary_preference, plan_json, created_at
        FROM meal_plan_records
        WHERE user_id=%s
        ORDER BY created_at DESC, plan_id DESC
        LIMIT 1
        """,
        (user_id,),
    )
    if not row:
        return None
    return {
        **row,
        "days": json.loads(row["plan_json"]),
    }
