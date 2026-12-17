import copy
import unittest

from scripts.import_healthy_recipes import (
    _canonical_name,
    _recipe_values,
    _validate_recipe,
    load_recipes,
    plan_import,
)


class HealthyRecipeImportTests(unittest.TestCase):
    def test_all_four_supplied_datasets_validate(self):
        recipes = load_recipes()
        self.assertEqual(len(recipes), 80)
        counts = {}
        for item in recipes:
            counts[item["category"]] = counts.get(item["category"], 0) + 1
        self.assertEqual(
            counts,
            {
                "Healthy Desserts": 20,
                "Healthy Snacks": 20,
                "Healthy Drinks": 20,
                "Healthy Dinner": 20,
            },
        )

    def test_import_plan_skips_existing_recipe_name_overlaps(self):
        recipes = load_recipes()
        existing_names = {
            "oats chilla": {"recipe_id": 436, "recipe_name": "Oats Chilla Recipe"},
            "aam panna": {"recipe_id": 850, "recipe_name": "Aam Panna"},
        }

        to_insert, skipped = plan_import(recipes, {}, existing_names)

        self.assertEqual(len(to_insert), 78)
        self.assertEqual(
            {item["code"] for item in skipped},
            {"SNK011", "DRK002"},
        )

    def test_name_normalization_ignores_recipe_suffix_and_parentheticals(self):
        self.assertEqual(
            _canonical_name("Aam Panna (Raw Mango Cooler)"),
            _canonical_name("Aam Panna Recipe"),
        )

    def test_import_mapping_marks_estimates_and_keeps_external_code(self):
        item = load_recipes()[0]
        values = _recipe_values(item)

        self.assertTrue(values[22])
        self.assertEqual(values[27], item["code"])
        self.assertIn("not independently verified", values[23])
        self.assertIn("Step-specific ingredient quantities were not supplied", values[23])

    def test_recipe_validation_rejects_missing_ingredient_unit(self):
        recipe = copy.deepcopy(load_recipes()[0]["data"])
        recipe["ingredients"][0]["unit"] = ""

        with self.assertRaisesRegex(ValueError, "has no unit"):
            _validate_recipe(recipe, "test.json")

    def test_explicitly_omitted_zero_quantity_is_valid(self):
        recipe = copy.deepcopy(load_recipes()[0]["data"])
        recipe["ingredients"][0]["quantity"] = 0
        recipe["ingredients"][0]["preparation"] = "Omitted in this version."

        _validate_recipe(recipe, "test.json")


if __name__ == "__main__":
    unittest.main()
