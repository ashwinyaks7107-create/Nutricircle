import unittest
from datetime import date, datetime, time
from decimal import Decimal
from unittest.mock import MagicMock, patch

from flask import Flask
from werkzeug.datastructures import MultiDict
from app.routes.tracker_routes import (
    _add_water,
    _average_daily_nutrition,
    _catalog_alternatives,
    _copy_meals_to_date,
    _meal_copy_signature,
    _recommendations,
    _clock_minutes,
    _fasting_meal_message,
    _fasting_session_for_display,
    _minutes_between,
    _nutrition_for,
    _quantity_to_grams,
    _save_meal,
    _summarize_items,
    tracker_bp,
    _validate_meal_form,
)


class TrackerCalculationTests(unittest.TestCase):
    def setUp(self):
        self.food = {
            "serving_reference": "100 g edible portion (approx.)",
            "calories_kcal": Decimal("130"),
            "protein_g": Decimal("2.7"),
            "carbohydrates_g": Decimal("28.2"),
            "fat_g": Decimal("0.3"),
            "fiber_g": Decimal("0.4"),
            "sugar_g": Decimal("0.1"),
        }

    def test_weight_units_convert_directly_and_serving_reference_is_approximate(self):
        self.assertEqual(
            _quantity_to_grams(self.food, Decimal("150"), "g")[0],
            Decimal("150"),
        )
        self.assertEqual(
            _quantity_to_grams(self.food, Decimal("0.2"), "kg")[0],
            Decimal("200.0"),
        )
        serving_grams, approximate, _note = _quantity_to_grams(
            self.food, Decimal("2"), "serving"
        )
        self.assertEqual(serving_grams, Decimal("200"))
        self.assertTrue(approximate)

    def test_unsupported_household_unit_does_not_invent_weight(self):
        grams, _approximate, note = _quantity_to_grams(
            self.food, Decimal("1"), "cup"
        )
        self.assertIsNone(grams)
        self.assertIn("No food-specific conversion", note)

    def test_nutrition_scales_from_food_database_values_per_100_grams(self):
        result = _nutrition_for(self.food, Decimal("150"))
        self.assertEqual(result["calories"], Decimal("195.0"))
        self.assertEqual(result["protein"], Decimal("4.050000"))
        self.assertEqual(result["fiber"], Decimal("0.6"))

    def test_missing_nutrient_data_is_unavailable_without_hiding_known_values(self):
        incomplete_food = dict(self.food, sugar_g=None)
        nutrition = _nutrition_for(incomplete_food, Decimal("100"))
        self.assertEqual(nutrition["calories"], Decimal("130.000000"))
        self.assertIsNone(nutrition["sugar"])

    def test_summary_marks_totals_partial_when_an_item_is_unavailable(self):
        nutrition = _nutrition_for(self.food, Decimal("100"))
        summary = _summarize_items(
            [{"nutrition": nutrition}, {"nutrition": None}]
        )
        self.assertEqual(summary["status"], "partial")
        self.assertEqual(summary["values"]["calories"], Decimal("130.0"))
        self.assertFalse(summary["complete"])

    def test_food_recommendations_respect_saved_dietary_preference(self):
        foods = [
            {"food_id": 1, "food_name": "Apple", "category_name": "Fruits", "fiber_g": 2, "protein_g": 1},
            {"food_id": 2, "food_name": "Millet", "category_name": "Millets", "fiber_g": 8, "protein_g": 7},
            {"food_id": 3, "food_name": "Lentils", "category_name": "Pulses", "fiber_g": 5, "protein_g": 24},
            {"food_id": 4, "food_name": "Spinach", "category_name": "Leafy vegetables", "fiber_g": 2, "protein_g": 3},
            {"food_id": 5, "food_name": "Milk", "category_name": "Dairy", "fiber_g": 0, "protein_g": 3},
            {"food_id": 6, "food_name": "Chicken", "category_name": "Meat & poultry", "fiber_g": 0, "protein_g": 25},
        ]
        recommendations = _recommendations(foods, {"fruit"}, {"protein"}, "Vegan")
        recommendation_foods = [
            item for recommendation in recommendations for item in recommendation["foods"]
        ]
        self.assertIn("Apple", recommendation_foods)
        self.assertNotIn("Milk", recommendation_foods)
        self.assertNotIn("Chicken", recommendation_foods)
        self.assertTrue(any(" + " in item for item in recommendation_foods))

    def test_iron_recommendations_only_use_catalog_mineral_notes(self):
        foods = [
            {
                "food_id": 1,
                "food_name": "Catalog food",
                "category_name": "Pulses",
                "minerals": "Iron mentioned; amount not quantified",
            },
            {
                "food_id": 2,
                "food_name": "Unverified food",
                "category_name": "Pulses",
                "minerals": None,
            },
        ]
        recommendations = _recommendations(foods, set(), set())
        iron_ideas = next(
            item for item in recommendations
            if item["title"] == "Foods with iron mentioned in the catalog"
        )
        self.assertEqual(iron_ideas["foods"], ["Catalog food"])
        self.assertIn("not provide quantified iron amounts", iron_ideas["reason"])

    def test_meal_copy_signature_normalizes_time_and_missing_quantity_label(self):
        meal = {
            "meal_name": "Breakfast",
            "meal_time": "08:30:00",
            "notes": "",
            "items": [
                {
                    "food_id": 4,
                    "food_name": "Oats",
                    "category_name": "Grains",
                    "quantity_reference": None,
                    "quantity_value": Decimal("50.000"),
                    "quantity_unit": "g",
                }
            ],
        }
        copied = dict(
            meal,
            meal_time="08:30",
            items=[
                dict(meal["items"][0], quantity_reference="50 g")
            ],
        )
        self.assertEqual(_meal_copy_signature(meal), _meal_copy_signature(copied))

    def test_copy_previous_day_copies_all_items_to_the_same_citizen(self):
        source_rows = [
            {
                "meal_id": 11,
                "meal_name": "Breakfast",
                "meal_time": time(8, 30),
                "notes": "Usual breakfast",
                "food_id": food_id,
                "food_name": food_name,
                "category_name": category,
                "quantity_reference": f"{amount} g",
                "quantity_value": Decimal(amount),
                "quantity_unit": "g",
                "quantity_grams": Decimal(amount),
                "conversion_is_approximate": False,
                "conversion_note": "Calculated from the entered weight.",
            }
            for food_id, food_name, category, amount in (
                (1, "Oats", "Grains", "50"),
                (2, "Milk", "Dairy", "200"),
            )
        ]
        app = Flask(__name__)
        db = MagicMock()
        db.execute.return_value.lastrowid = 99
        with app.app_context(), patch(
            "app.routes.tracker_routes.fetch_all",
            side_effect=[source_rows, []],
        ), patch("app.routes.tracker_routes.get_db", return_value=db):
            copied = _copy_meals_to_date(
                7, date(2026, 12, 8), date(2026, 12, 9)
            )
        self.assertEqual(copied, 1)
        item_inserts = [
            call for call in db.execute.call_args_list
            if "INSERT INTO tracker_entries" in call.args[0]
        ]
        self.assertEqual(len(item_inserts), 2)
        self.assertEqual(item_inserts[0].args[1][0], 99)
        db.commit.assert_called_once()

    def test_report_averages_ignore_days_without_values_and_report_sample_size(self):
        days = {
            "first": {
                "values": {
                    "calories": Decimal("100"),
                    "protein": Decimal("10"),
                    "carbohydrates": Decimal("20"),
                    "fat": None,
                    "fiber": Decimal("3"),
                }
            },
            "second": {
                "values": {
                    "calories": Decimal("200"),
                    "protein": None,
                    "carbohydrates": Decimal("30"),
                    "fat": Decimal("5"),
                    "fiber": Decimal("7"),
                }
            },
            "empty": {
                "values": {
                    "calories": None,
                    "protein": None,
                    "carbohydrates": None,
                    "fat": None,
                    "fiber": None,
                }
            },
        }
        averages = {item["key"]: item for item in _average_daily_nutrition(days)}
        self.assertEqual(averages["calories"]["value"], Decimal("150.0"))
        self.assertEqual(averages["calories"]["days"], 2)
        self.assertEqual(averages["protein"]["value"], Decimal("10.0"))
        self.assertEqual(averages["protein"]["days"], 1)
        self.assertEqual(averages["fat"]["value"], Decimal("5.0"))
        self.assertEqual(averages["fat"]["days"], 1)

    def test_food_alternatives_require_complete_same_category_catalog_values(self):
        foods = [
            {
                "food_name": "Rice",
                "category_name": "Grains",
                "protein_g": Decimal("2"),
                "fiber_g": Decimal("0.2"),
                "sugar_g": Decimal("0.1"),
            },
            {
                "food_name": "Millet",
                "category_name": "Grains",
                "protein_g": Decimal("7"),
                "fiber_g": Decimal("8"),
                "sugar_g": Decimal("0.1"),
            },
            {
                "food_name": "Incomplete grain",
                "category_name": "Grains",
                "protein_g": None,
                "fiber_g": Decimal("9"),
                "sugar_g": Decimal("0"),
            },
            {
                "food_name": "Spinach",
                "category_name": "Vegetables",
                "protein_g": Decimal("3"),
                "fiber_g": Decimal("3"),
                "sugar_g": Decimal("0"),
            },
        ]
        alternatives = _catalog_alternatives([{"name": "Rice", "count": 3}], foods)
        self.assertEqual(
            [food["name"] for food in alternatives[0]["alternatives"]],
            ["Millet"],
        )
        self.assertEqual(alternatives[0]["alternatives"][0]["fiber"], Decimal("8"))

    def test_water_litre_input_is_stored_as_millilitres(self):
        app = Flask(__name__)
        db = MagicMock()
        with app.test_request_context(
            "/tracker/",
            method="POST",
            data={
                "quantity_ml": "1.5",
                "water_unit": "l",
                "water_date": "2026-12-09",
            },
        ), patch("app.routes.tracker_routes.get_db", return_value=db):
            self.assertIsNone(_add_water(42))
        params = db.execute.call_args.args[1]
        self.assertEqual(params, (42, datetime(2026, 12, 9).date(), Decimal("1500.0")))
        db.commit.assert_called_once()

    def test_food_search_text_must_match_a_database_suggestion(self):
        app = Flask(__name__)
        form = {
            "meal_name": "Breakfast",
            "meal_date": "2026-12-09",
            "meal_time": "08:00",
            "food_id": "",
            "food_search": "Food not in the database",
            "quantity_value": "100",
            "quantity_unit": "g",
        }
        with app.test_request_context("/tracker/", method="POST", data=form), patch(
            "app.routes.tracker_routes.fetch_all", return_value=[]
        ):
            _data, errors = _validate_meal_form()
        self.assertTrue(
            any("select a food suggestion" in error for error in errors)
        )

    def test_saving_a_meal_persists_multiple_food_items(self):
        app = Flask(__name__)
        foods = [
            {
                "food_id": 1,
                "food_name": "Cooked rice",
                "serving_reference": "100 g",
                "category_name": "Grains",
            },
            {
                "food_id": 2,
                "food_name": "Lentils",
                "serving_reference": "100 g",
                "category_name": "Pulses",
            },
        ]
        form = MultiDict(
            [
                ("meal_name", "Lunch"),
                ("meal_date", "2026-12-09"),
                ("meal_time", "13:00"),
                ("food_id", "1"),
                ("food_id", "2"),
                ("food_search", "Cooked rice · Grains"),
                ("food_search", "Lentils · Pulses"),
                ("quantity_value", "100"),
                ("quantity_value", "50"),
                ("quantity_unit", "g"),
                ("quantity_unit", "g"),
                ("custom_food_name", ""),
                ("custom_food_name", ""),
                ("custom_category", ""),
                ("custom_category", ""),
                ("legacy_quantity_reference", ""),
                ("legacy_quantity_reference", ""),
            ]
        )
        with app.test_request_context("/tracker/", method="POST", data=form), patch(
            "app.routes.tracker_routes.fetch_all", return_value=foods
        ):
            meal_data, errors = _validate_meal_form()
        self.assertEqual(errors, [])
        self.assertEqual(len(meal_data["items"]), 2)

        db = MagicMock()
        db.execute.return_value.lastrowid = 123
        with patch("app.routes.tracker_routes.get_db", return_value=db):
            self.assertEqual(_save_meal(7, None, meal_data), 123)
        item_inserts = [
            call for call in db.execute.call_args_list
            if "INSERT INTO tracker_entries" in call.args[0]
        ]
        self.assertEqual(len(item_inserts), 2)
        db.commit.assert_called_once()

    def test_editing_a_meal_replaces_entries_only_for_the_owner(self):
        app = Flask(__name__)
        db = MagicMock()
        meal_data = {
            "meal_name": "Breakfast",
            "meal_date": date(2026, 12, 9),
            "meal_time": "08:00",
            "notes": "Updated",
            "items": [
                {
                    "food_id": 1,
                    "food_name": "Oats",
                    "category_name": "Grains",
                    "quantity_reference": "50 g",
                    "quantity_value": Decimal("50"),
                    "quantity_unit": "g",
                    "quantity_grams": Decimal("50"),
                    "conversion_is_approximate": False,
                    "conversion_note": "Calculated from the entered weight.",
                }
            ],
        }
        with app.app_context(), patch(
            "app.routes.tracker_routes.get_db", return_value=db
        ), patch(
            "app.routes.tracker_routes.fetch_one", return_value={"meal_id": 31}
        ):
            self.assertEqual(_save_meal(7, 31, meal_data), 31)
        update_call = next(
            call for call in db.execute.call_args_list
            if "UPDATE meal_records" in call.args[0]
        )
        self.assertEqual(update_call.args[1][-2:], (31, 7))
        self.assertTrue(
            any("DELETE FROM tracker_entries" in call.args[0] for call in db.execute.call_args_list)
        )
        db.commit.assert_called_once()

    def test_delete_meal_route_scopes_delete_to_signed_in_citizen(self):
        app = Flask(__name__)
        app.secret_key = "test"
        app.register_blueprint(tracker_bp)
        with app.test_client() as client:
            with client.session_transaction() as user_session:
                user_session["user_id"] = 7
            with patch(
                "app.routes.tracker_routes.fetch_one",
                return_value={"meal_id": 31, "meal_date": date(2026, 12, 9)},
            ), patch("app.routes.tracker_routes.execute") as execute:
                response = client.post(
                    "/tracker/31/delete",
                    data={"selected_date": "2026-12-09"},
                )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(execute.call_args.args[1], (31, 7))

    def test_favorite_toggle_route_scopes_update_to_signed_in_citizen(self):
        app = Flask(__name__)
        app.secret_key = "test"
        app.register_blueprint(tracker_bp)
        with app.test_client() as client:
            with client.session_transaction() as user_session:
                user_session["user_id"] = 7
            with patch(
                "app.routes.tracker_routes.fetch_one",
                return_value={"is_favorite": False, "meal_date": date(2026, 12, 9)},
            ), patch("app.routes.tracker_routes.execute") as execute:
                response = client.post(
                    "/tracker/31/favorite",
                    data={"selected_date": "2026-12-09"},
                )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(execute.call_args.args[1], (True, 31, 7))

    def test_water_edit_and_delete_routes_scope_records_to_signed_in_citizen(self):
        app = Flask(__name__)
        app.secret_key = "test"
        app.register_blueprint(tracker_bp)
        with app.test_client() as client:
            with client.session_transaction() as user_session:
                user_session["user_id"] = 7
            with patch(
                "app.routes.tracker_routes.fetch_one",
                return_value={"water_id": 8},
            ), patch("app.routes.tracker_routes.execute") as execute:
                edit_response = client.post(
                    "/tracker/water/8/edit",
                    data={"quantity_ml": "350", "selected_date": "2026-12-09"},
                )
                delete_response = client.post(
                    "/tracker/water/8/delete",
                    data={"selected_date": "2026-12-09"},
                )
        self.assertEqual(edit_response.status_code, 302)
        self.assertEqual(delete_response.status_code, 302)
        self.assertEqual(execute.call_args_list[0].args[1], (Decimal("350"), 8, 7))
        self.assertEqual(execute.call_args_list[1].args[1], (8, 7))

    def test_fasting_windows_calculate_across_midnight(self):
        self.assertEqual(_minutes_between("20:00", "08:00"), 720)
        self.assertEqual(_minutes_between("19:00", "09:00"), 840)
        self.assertEqual(_minutes_between("08:00", "20:00"), 720)
        self.assertEqual(_clock_minutes("10:30"), 630)
        self.assertEqual(_minutes_between("08:00", "08:00"), 0)

    def test_fasting_session_timer_uses_planned_duration_and_stored_status(self):
        started = datetime(2026, 12, 6, 20, 0)
        now = datetime(2026, 12, 7, 4, 0)
        active = _fasting_session_for_display(
            {
                "session_id": 1,
                "started_at": started,
                "ended_at": None,
                "planned_duration_minutes": 720,
                "duration_minutes": None,
                "completion_status": "in_progress",
            },
            now,
        )
        self.assertEqual(active["elapsed_minutes"], 480)
        self.assertEqual(active["remaining_minutes"], 240)
        self.assertEqual(active["expected_end"], datetime(2026, 12, 7, 8, 0))
        self.assertEqual(active["status_label"], "Fasting in Progress")

        interrupted = _fasting_session_for_display(
            {
                "session_id": 2,
                "started_at": started,
                "ended_at": datetime(2026, 12, 7, 8, 0),
                "planned_duration_minutes": 720,
                "duration_minutes": 720,
                "completion_status": "interrupted",
            },
            now,
        )
        self.assertEqual(interrupted["status_label"], "Interrupted")

    @patch("app.routes.tracker_routes.fetch_one", return_value=None)
    def test_meal_is_kept_and_compared_with_the_selected_eating_window(self, _fetch_one):
        preferences = {
            "schedule_name": "16:8",
            "eating_start": "10:00",
            "eating_duration_minutes": 480,
        }
        meal_day = datetime(2026, 12, 6).date()
        self.assertIn(
            "within your eating window",
            _fasting_meal_message(7, meal_day, "12:30", preferences),
        )
        self.assertIn(
            "saved as logged",
            _fasting_meal_message(7, meal_day, "20:30", preferences),
        )
        self.assertIn(
            "Normal Eating",
            _fasting_meal_message(7, meal_day, "20:30", {"schedule_name": "Normal Eating"}),
        )


if __name__ == "__main__":
    unittest.main()
