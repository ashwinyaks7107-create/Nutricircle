import unittest
from unittest.mock import MagicMock, patch

from flask import Flask, session

from app.routes.user_routes import (
    MEAL_PLAN_SLOTS,
    _generate_seven_day_meal_plan,
    _recipe_matches_user_restrictions,
    _recipe_preference_score,
    _recipe_dietary_type,
    _recipe_is_liquid,
    homemaker_meal_quiz,
)
from app.services.quiz_service import (
    QUESTION_BANK,
    persist_quiz_attempt,
    quiz_analysis_for_user,
    select_quiz_questions,
)
from scripts.seed_complete_meals import _all_ingredients, _meal_recipes, _recipe_steps


def _recipe(recipe_id, recipe_name, category, vegetarian=True):
    return {
        "recipe_id": recipe_id,
        "recipe_name": recipe_name,
        "category": category,
        "meal_category": None,
        "dietary_category": None,
        "is_vegetarian": vegetarian,
    }


def _catalog():
    recipes = [
        _recipe(1, "Idli with Sambar", "South Indian Breakfast"),
        _recipe(2, "Masala Dosa", "South Indian Breakfast"),
        _recipe(3, "Vegetable Upma", "Breakfast"),
        _recipe(4, "Poha", "Breakfast"),
        _recipe(5, "Ragi Dosa", "Breakfast"),
        _recipe(6, "Vegetable Uthappam", "Breakfast"),
        _recipe(7, "Boiled Eggs", "High-Protein", vegetarian=True),
        _recipe(8, "Rice with Dal and Vegetable Curry", "Lunch"),
        _recipe(9, "Rice with Sambar and Vegetable Palya", "Lunch"),
        _recipe(10, "Vegetable Pulao with Curd", "Lunch"),
        _recipe(11, "Ragi Mudde with Soppu Saaru", "Traditional"),
        _recipe(12, "Chole with Rice", "Lunch"),
        _recipe(13, "Rajma with Rice", "Lunch"),
        _recipe(14, "Chicken Curry with Rice", "Lunch", vegetarian=True),
        _recipe(15, "Fish Curry with Rice", "Dinner", vegetarian=True),
        _recipe(16, "Egg Curry with Chapati", "Dinner", vegetarian=True),
        _recipe(17, "Chapati with Dal and Vegetable Curry", "Dinner"),
        _recipe(18, "Vegetable Khichdi with Curd", "Dinner"),
        _recipe(19, "Rice with Sambar and Vegetables", "Dinner"),
        _recipe(20, "Paneer Bhurji with Chapati", "Dinner"),
        _recipe(21, "Vegetable Dosa with Sambar", "Dinner"),
        _recipe(22, "Dal with Rice and Palya", "Dinner"),
        _recipe(23, "Roasted Chana", "Healthy Snacks"),
        _recipe(24, "Sprouts Salad", "Healthy Snacks"),
        _recipe(25, "Sundal", "Healthy Snacks"),
        _recipe(26, "Boiled Corn", "Healthy Snacks"),
        _recipe(27, "Peanut Chaat", "Healthy Snacks"),
        _recipe(28, "Fruit with Nuts", "Healthy Snacks"),
        _recipe(29, "Paneer Cubes", "Healthy Snacks"),
        _recipe(30, "Vegetable Sandwich", "Healthy Snacks"),
        _recipe(31, "Tender Coconut Drink", "Drinks"),
        _recipe(32, "Amla Ginger Juice", "Drinks"),
        _recipe(33, "Beetroot Carrot Juice", "Drinks"),
        _recipe(34, "Jeera Water", "Drinks"),
        _recipe(35, "Turmeric Milk", "Drinks"),
        _recipe(36, "Ragi Malt", "Drinks"),
        _recipe(37, "Fruit Lassi", "Drinks"),
    ]
    return recipes


class HomemakerMealPlanningTests(unittest.TestCase):
    def test_quiz_requires_a_family_dietary_preference(self):
        app = Flask(__name__)
        app.secret_key = "test-key"
        question = {
            "question_id": 41,
            "question_key": "dietary_preference",
            "question_text": "Choose a dietary preference",
            "question_type": "choice",
            "is_knowledge": False,
            "is_required": True,
            "options": [
                {"option_id": 11, "option_text": "Vegetarian", "is_correct": False},
            ],
        }
        with app.test_request_context("/homemaker/meal-quiz", method="POST", data={}):
            session["user_id"] = 1
            session["role_name"] = "Homemaker"
            with patch(
                "app.routes.user_routes.select_quiz_questions",
                return_value=[question],
            ), patch(
                "app.routes.user_routes.persist_quiz_attempt",
                side_effect=ValueError("Please answer the required dietary preference question."),
            ), patch(
                "app.routes.user_routes.render_template",
                return_value="quiz form",
            ) as render_template, patch(
                "app.routes.user_routes.url_for",
                return_value="/homemaker/meal-quiz",
            ):
                response = homemaker_meal_quiz()
                flash_message = session["_flashes"][-1][1]
                saved_answers = render_template.call_args.kwargs["saved_answers"]
        self.assertEqual(response, "quiz form")
        self.assertEqual(
            flash_message,
            "Please answer the required dietary preference question.",
        )
        self.assertEqual(saved_answers, {"41": ""})

    def test_required_dietary_preference_is_checked_before_database_write(self):
        question = {
            "question_id": 1,
            "question_key": "dietary_preference",
            "question_text": "Choose a dietary preference",
            "question_type": "choice",
            "is_knowledge": False,
            "is_required": True,
            "options": [{"option_id": 10, "option_text": "Vegetarian", "is_correct": False}],
        }
        with self.assertRaisesRegex(ValueError, "required dietary preference"):
            persist_quiz_attempt(1, "Citizen", "Beginner", [question], {})

    def test_only_knowledge_answers_contribute_to_quiz_score(self):
        questions = [
            {
                "question_id": 1,
                "question_key": "dietary_preference",
                "question_text": "Diet preference",
                "category": "food_preferences",
                "explanation": None,
                "question_type": "choice",
                "is_knowledge": False,
                "is_required": True,
                "options": [
                    {"option_id": 11, "option_text": "Vegetarian", "is_correct": False},
                ],
            },
            {
                "question_id": 2,
                "question_key": "water",
                "question_text": "How often do you drink water?",
                "category": "daily_habits",
                "explanation": None,
                "question_type": "frequency",
                "is_knowledge": False,
                "is_required": False,
                "options": [
                    {"option_id": 21, "option_text": "Rarely", "is_correct": False},
                ],
            },
            {
                "question_id": 3,
                "question_key": "knowledge_01",
                "question_text": "Which food contains fibre?",
                "category": "knowledge",
                "question_type": "knowledge",
                "is_knowledge": True,
                "is_required": False,
                "explanation": "Pulses contain fibre.",
                "options": [
                    {"option_id": 31, "option_text": "Pulses", "is_correct": True},
                    {"option_id": 32, "option_text": "Salt", "is_correct": False},
                ],
            },
            {
                "question_id": 4,
                "question_key": "allergies",
                "question_text": "Any allergies?",
                "category": "food_preferences",
                "explanation": None,
                "question_type": "short_answer",
                "is_knowledge": False,
                "is_required": False,
                "options": [],
            },
        ]
        database = MagicMock()
        database.execute.return_value.lastrowid = 70
        form = {
            "question_1": "11",
            "question_2": "21",
            "question_3": "31",
            "question_4": "No known allergies",
        }
        with patch("app.services.quiz_service.get_db", return_value=database):
            result = persist_quiz_attempt(8, "Citizen", "Beginner", questions, form)
        self.assertEqual((result["score"], result["total"], result["percentage"]), (1, 1, 100))
        inserted_attempt = database.execute.call_args.args[1]
        self.assertEqual(inserted_attempt[:3], (8, 1, 1))
        saved_rows = database.executemany.call_args.args[1]
        self.assertEqual(saved_rows[1][4], False)
        self.assertEqual(saved_rows[2][4], True)

    def test_question_bank_is_diverse_and_includes_required_preference_and_allergies(self):
        self.assertGreaterEqual(len(QUESTION_BANK), 150)
        self.assertEqual(
            sum(question["question_key"] == "dietary_preference" for question in QUESTION_BANK),
            1,
        )
        self.assertTrue(
            any(question["question_key"] == "allergies" for question in QUESTION_BANK)
        )
        self.assertTrue(any(question["question_type"] == "short_answer" for question in QUESTION_BANK))
        self.assertTrue(any(question["category"] == "daily_habits" for question in QUESTION_BANK))
        self.assertTrue(any(question["is_knowledge"] for question in QUESTION_BANK))

    def test_selected_quiz_has_randomized_unique_questions_and_four_knowledge_items(self):
        categories = (
            ["food_preferences"] * 2
            + ["daily_habits"] * 5
            + ["food_preferences"] * 5
            + ["daily_routines"] * 5
            + ["knowledge"] * 10
            + ["nutrition_awareness"] * 5
        )
        rows = []
        for index, category in enumerate(categories, 1):
            key = (
                "dietary_preference" if index == 1
                else "allergies" if index == 2
                else f"{category}_{index}"
            )
            rows.append({
                "question_id": index,
                "question_key": key,
                "question_text": f"Question {index}",
                "explanation": None,
                "category": category,
                "question_type": "knowledge" if category == "knowledge" else "choice",
                "is_knowledge": category == "knowledge",
                "is_required": key == "dietary_preference",
                "difficulty": "Beginner",
            })

        def fake_fetch_all(sql, params=None):
            if "SELECT DISTINCT a.question_id" in sql:
                return []
            if "SELECT option_id, option_text, is_correct" in sql:
                return [
                    {"option_id": 1, "option_text": "Option A", "is_correct": False},
                    {"option_id": 2, "option_text": "Option B", "is_correct": True},
                ]
            return rows

        with patch(
            "app.services.quiz_service.fetch_all",
            side_effect=fake_fetch_all,
        ), patch(
            "app.services.quiz_service.fetch_one",
            return_value=rows[0],
        ):
            selected = select_quiz_questions(18, "Beginner")
        selected_ids = [question["question_id"] for question in selected]
        self.assertEqual(len(selected), 12)
        self.assertEqual(len(selected_ids), len(set(selected_ids)))
        self.assertIn("dietary_preference", {question["question_key"] for question in selected})
        self.assertIn("allergies", {question["question_key"] for question in selected})
        self.assertEqual(sum(question["is_knowledge"] for question in selected), 4)

    def test_quiz_analysis_compares_only_the_requested_accounts_responses(self):
        attempts = [{"attempt_id": 2, "score_percent": 60}]
        responses = [
            {
                "attempt_id": 2,
                "category": "daily_habits",
                "question_key": "fruit_daily",
                "question_text": "How often do you eat fruit?",
                "option_text": "Rarely",
                "response_text": None,
                "attempted_at": "2025-02-02",
            },
            {
                "attempt_id": 1,
                "category": "daily_habits",
                "question_key": "fruit_daily",
                "question_text": "How often do you eat fruit?",
                "option_text": "Every day",
                "response_text": None,
                "attempted_at": "2025-02-01",
            },
        ]
        with patch(
            "app.services.quiz_service.fetch_all",
            side_effect=[attempts, responses],
        ) as fetch:
            analysis = quiz_analysis_for_user(8)
        self.assertEqual(analysis["latest_profile"][0]["answer"], "Rarely")
        self.assertEqual(analysis["changes"][0]["earlier"], "Every day")
        self.assertEqual(analysis["changes"][0]["latest"], "Rarely")
        self.assertEqual(fetch.call_args_list[1].args[1], (8,))
        self.assertIn("WHERE a.user_id=%s", fetch.call_args_list[1].args[0])

    def test_all_preferences_get_seven_complete_solid_days(self):
        for preference in ("Vegetarian", "Non-Vegetarian", "Eggetarian"):
            with self.subTest(preference=preference):
                plan = _generate_seven_day_meal_plan(_catalog(), {}, preference)
                self.assertEqual(len(plan), 7)
                for day in plan:
                    self.assertEqual(len(day), len(MEAL_PLAN_SLOTS) + 1)
                    self.assertTrue(all(slot in day for slot in MEAL_PLAN_SLOTS))
                    for slot in MEAL_PLAN_SLOTS:
                        recipe = day[slot]
                        self.assertFalse(_recipe_is_liquid(recipe))
                        self.assertEqual(recipe["plan_food_type"], "Solid")
                        recipe_type = _recipe_dietary_type(recipe)
                        if preference == "Vegetarian":
                            self.assertEqual(recipe_type, "Vegetarian")
                        elif preference == "Eggetarian":
                            self.assertIn(recipe_type, {"Vegetarian", "Eggetarian"})

    def test_legacy_vegetarian_flags_do_not_allow_meat_in_vegetarian_plan(self):
        plan = _generate_seven_day_meal_plan(
            _catalog(), {}, "Vegetarian"
        )
        selected_names = {
            day[slot]["recipe_name"].casefold()
            for day in plan
            for slot in MEAL_PLAN_SLOTS
        }
        self.assertNotIn("chicken curry with rice", selected_names)
        self.assertNotIn("fish curry with rice", selected_names)
        self.assertNotIn("egg curry with chapati", selected_names)

    def test_animal_foods_are_included_on_selected_non_vegetarian_days(self):
        plan = _generate_seven_day_meal_plan(
            _catalog(), {}, "Non-Vegetarian"
        )
        self.assertEqual(_recipe_dietary_type(plan[1]["breakfast"]), "Eggetarian")
        self.assertEqual(_recipe_dietary_type(plan[3]["lunch"]), "Non-Vegetarian")
        self.assertEqual(_recipe_dietary_type(plan[5]["dinner"]), "Non-Vegetarian")
        self.assertIn("chicken", plan[3]["lunch"]["recipe_name"].casefold())
        self.assertIn("fish", plan[5]["dinner"]["recipe_name"].casefold())

    def test_lunch_and_dinner_link_to_complete_recipe_records(self):
        plan = _generate_seven_day_meal_plan(
            _catalog(), {}, "Vegetarian"
        )
        for day in plan:
            for slot in ("lunch", "dinner"):
                recipe = day[slot]
                self.assertTrue(recipe["recipe_id"])
                self.assertEqual(recipe["plan_meal_name"], recipe["recipe_name"])

    def test_uncategorized_solid_recipes_are_used_as_slot_fallbacks(self):
        recipes = [
            _recipe(1, "Vegetable Pulao", "General"),
            _recipe(2, "Vegetable Dal", "General"),
            _recipe(3, "Roasted Chana", "General"),
        ]
        plan = _generate_seven_day_meal_plan(recipes, {}, "Vegetarian")
        self.assertEqual(len(plan), 7)
        self.assertTrue(all(day["breakfast"]["recipe_name"] for day in plan))
        self.assertTrue(all(day["evening_snack"]["recipe_name"] for day in plan))

    def test_quiz_answers_influence_food_recommendations(self):
        recipes = _catalog()
        low_vegetable_answers = {"vegetables": "Rarely"}
        regular_answers = {"vegetables": "Every day"}
        low_vegetable_plan = _generate_seven_day_meal_plan(
            recipes, low_vegetable_answers, "Vegetarian"
        )
        regular_plan = _generate_seven_day_meal_plan(
            recipes, regular_answers, "Vegetarian"
        )
        vegetable_recipe = _recipe(99, "Vegetable Dal", "Lunch")
        self.assertGreater(
            _recipe_preference_score(vegetable_recipe, low_vegetable_answers, "lunch"),
            _recipe_preference_score(vegetable_recipe, regular_answers, "lunch"),
        )
        self.assertEqual(len(low_vegetable_plan), len(regular_plan))

    def test_allergy_and_natural_language_dislikes_filter_recipes(self):
        peanut_recipe = {
            **_recipe(99, "Vegetable Curry", "Dinner"),
            "ingredients": "Peanuts, tomato, spinach",
        }
        plain_recipe = {
            **_recipe(100, "Vegetable Curry", "Dinner"),
            "ingredients": "Tomato, spinach",
        }
        self.assertFalse(
            _recipe_matches_user_restrictions(
                peanut_recipe,
                {"allergies": "I have a peanut allergy", "dislikes": ""},
            )
        )
        self.assertFalse(
            _recipe_matches_user_restrictions(
                peanut_recipe,
                {"allergies": "", "dislikes": "I would prefer to avoid peanuts"},
            )
        )
        wheat_recipe = {
            **_recipe(101, "Chapati with Vegetables", "Dinner"),
            "ingredients": "Whole-wheat flour, water, spinach",
        }
        self.assertFalse(
            _recipe_matches_user_restrictions(
                wheat_recipe,
                {"allergies": "I have celiac disease and must avoid gluten"},
            )
        )
        self.assertTrue(
            _recipe_matches_user_restrictions(
                plain_recipe,
                {"allergies": "No known allergies", "dislikes": "None"},
            )
        )

    def test_complete_meal_collection_has_50_meals_per_main_diet_type(self):
        recipes = list(_meal_recipes())
        vegetarian = [recipe for recipe in recipes if recipe["dietary"] == "Vegetarian"]
        nonvegetarian = [
            recipe for recipe in recipes if recipe["dietary"] == "Non-Vegetarian"
        ]
        self.assertEqual(len(vegetarian), 50)
        self.assertEqual(len(nonvegetarian), 50)
        self.assertTrue(all(len(_recipe_steps(recipe)) == 6 for recipe in recipes))
        self.assertTrue(all(
            name and amount > 0 and unit
            for recipe in recipes
            for name, amount, unit in _all_ingredients(recipe)
        ))
        self.assertEqual(
            len({recipe["name"] for recipe in recipes}),
            len(recipes),
        )

    def test_empty_catalog_returns_actionable_message(self):
        with self.assertRaisesRegex(ValueError, "No solid recipes match"):
            _generate_seven_day_meal_plan([], {}, "Vegetarian")

    def test_non_vegetarian_preference_excludes_unclassified_recipes(self):
        unknown_recipe = _recipe(1, "Unknown Curry", "Dinner", vegetarian=None)
        self.assertEqual(_recipe_dietary_type(unknown_recipe), "Unknown")
        with self.assertRaisesRegex(ValueError, "No solid recipes match"):
            _generate_seven_day_meal_plan(
                [unknown_recipe], {}, "Non-Vegetarian"
            )

    def test_invalid_dietary_preference_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Select Vegetarian"):
            _generate_seven_day_meal_plan(_catalog(), {}, "Anything")


if __name__ == "__main__":
    unittest.main()
