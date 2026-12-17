import sys
from pathlib import Path
import json

import mysql.connector
from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env", override=True)


def env(name, default=None):
    import os
    return os.getenv(name, default)


connection = mysql.connector.connect(
    host=env("MYSQL_HOST"),
    port=int(env("MYSQL_PORT", "3306")),
    user=env("MYSQL_USER"),
    password=env("MYSQL_PASSWORD"),
    database=env("MYSQL_DATABASE"),
)
cursor = connection.cursor(dictionary=True)

cursor.execute("SELECT COUNT(*) AS n FROM foods")
print("FOOD_COUNT", cursor.fetchone()["n"])
cursor.execute("SELECT COUNT(*) AS n FROM recipes")
print("RECIPE_COUNT", cursor.fetchone()["n"])
cursor.execute("SELECT COUNT(*) AS n FROM recipe_ingredients")
print("INGREDIENT_COUNT", cursor.fetchone()["n"])
cursor.execute("SELECT COUNT(*) AS n FROM recipe_steps")
print("STEP_COUNT", cursor.fetchone()["n"])

cursor.execute("SELECT COUNT(*) AS n FROM foods WHERE food_code IS NULL")
print("FOODS_WITHOUT_CODE", cursor.fetchone()["n"])
cursor.execute("SELECT COUNT(*) AS n FROM recipes WHERE recipe_code IS NULL")
print("RECIPES_WITHOUT_CODE", cursor.fetchone()["n"])

cursor.execute("SELECT COUNT(*) AS n FROM recipe_ingredients ri LEFT JOIN recipes r ON r.recipe_id=ri.recipe_id WHERE r.recipe_id IS NULL")
print("ORPHAN_INGREDIENTS", cursor.fetchone()["n"])
cursor.execute("SELECT COUNT(*) AS n FROM recipe_steps rs LEFT JOIN recipes r ON r.recipe_id=rs.recipe_id WHERE r.recipe_id IS NULL")
print("ORPHAN_STEPS", cursor.fetchone()["n"])

cursor.execute("""
    SELECT r.recipe_id, r.recipe_code, r.recipe_name,
           COUNT(DISTINCT ri.recipe_ingredient_id) AS ingredients,
           COUNT(DISTINCT rs.recipe_step_id) AS steps
    FROM recipes r
    LEFT JOIN recipe_ingredients ri ON ri.recipe_id=r.recipe_id
    LEFT JOIN recipe_steps rs ON rs.recipe_id=r.recipe_id
    GROUP BY r.recipe_id, r.recipe_code, r.recipe_name
    HAVING ingredients=0 OR steps=0
    ORDER BY r.recipe_code
""")
print("RECIPES_WITHOUT_CHILDREN", cursor.fetchall())

cursor.execute("SELECT COUNT(*) AS n FROM recipe_ingredients WHERE quantity IS NULL AND quantity_value IS NULL")
print("INGREDIENTS_WITHOUT_QUANTITY", cursor.fetchone()["n"])

cursor.execute("""
    SELECT food_code, COUNT(*) AS n
    FROM foods
    GROUP BY food_code
    HAVING COUNT(*) > 1
""")
duplicate_food_codes = cursor.fetchall()
cursor.execute("""
    SELECT LOWER(TRIM(food_name)) AS name, COUNT(*) AS n
    FROM foods
    GROUP BY LOWER(TRIM(food_name))
    HAVING COUNT(*) > 1
""")
duplicate_food_names = cursor.fetchall()
cursor.execute("""
    SELECT recipe_code, COUNT(*) AS n
    FROM recipes
    GROUP BY recipe_code
    HAVING COUNT(*) > 1
""")
duplicate_recipe_codes = cursor.fetchall()
cursor.execute("""
    SELECT LOWER(TRIM(recipe_name)) AS name, COUNT(*) AS n
    FROM recipes
    GROUP BY LOWER(TRIM(recipe_name))
    HAVING COUNT(*) > 1
""")
duplicate_recipe_names = cursor.fetchall()

print("DUPLICATE_FOOD_CODES", duplicate_food_codes)
print("DUPLICATE_FOOD_NAMES", duplicate_food_names)
print("DUPLICATE_RECIPE_CODES", duplicate_recipe_codes)
print("DUPLICATE_RECIPE_NAMES", duplicate_recipe_names)

cursor.execute("SELECT COUNT(*) AS n FROM foods")
food_count = cursor.fetchone()["n"]
cursor.execute("SELECT COUNT(*) AS n FROM recipes")
recipe_count = cursor.fetchone()["n"]
cursor.execute("SELECT COUNT(*) AS n FROM recipe_ingredients")
ingredient_count = cursor.fetchone()["n"]
cursor.execute("SELECT COUNT(*) AS n FROM recipe_steps")
step_count = cursor.fetchone()["n"]

report = {
    "database": env("MYSQL_DATABASE"),
    "supplied": {
        "foods": 150,
        "recipes": 60,
        "ingredients": 812,
        "steps": 818,
    },
    "imported": {
        "foods": food_count,
        "recipes": recipe_count,
        "ingredients": ingredient_count,
        "steps": step_count,
    },
    "duplicates": {
        "food_codes": duplicate_food_codes,
        "food_names": duplicate_food_names,
        "recipe_codes": duplicate_recipe_codes,
        "recipe_names": duplicate_recipe_names,
    },
}
report_path = ROOT / "backups" / "supplied_dataset_validation_report.json"
report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print("VALIDATION_REPORT", report_path)

cursor.close()
connection.close()
