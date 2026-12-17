import os
import sys
from pathlib import Path
import json

import mysql.connector
from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env", override=True)

connection = mysql.connector.connect(
    host=os.getenv("MYSQL_HOST"),
    port=int(os.getenv("MYSQL_PORT", "3306")),
    user=os.getenv("MYSQL_USER"),
    password=os.getenv("MYSQL_PASSWORD"),
    database=os.getenv("MYSQL_DATABASE"),
)
cursor = connection.cursor(dictionary=True)

checks = {}
cursor.execute("SELECT COUNT(*) AS n FROM recipes")
checks["recipes"] = cursor.fetchone()["n"]
cursor.execute("SELECT COUNT(*) AS n FROM recipe_ingredients")
checks["ingredients"] = cursor.fetchone()["n"]
cursor.execute("SELECT COUNT(*) AS n FROM recipe_steps")
checks["steps"] = cursor.fetchone()["n"]
cursor.execute("SELECT COUNT(*) AS n FROM recipe_sources WHERE source_name LIKE %s", ("Verified Dataset of 100 Authentic Indian Recipes%",))
checks["monograph_sources"] = cursor.fetchone()["n"]
cursor.execute("""
    SELECT COUNT(*) AS n
    FROM recipe_ingredients ri
    LEFT JOIN recipes r ON r.recipe_id=ri.recipe_id
    WHERE r.recipe_id IS NULL
""")
checks["orphan_ingredients"] = cursor.fetchone()["n"]
cursor.execute("""
    SELECT COUNT(*) AS n
    FROM recipe_steps rs
    LEFT JOIN recipes r ON r.recipe_id=rs.recipe_id
    WHERE r.recipe_id IS NULL
""")
checks["orphan_steps"] = cursor.fetchone()["n"]
cursor.execute("""
    SELECT COUNT(*) AS n
    FROM recipe_sources rs
    LEFT JOIN recipes r ON r.recipe_id=rs.recipe_id
    WHERE r.recipe_id IS NULL
""")
checks["orphan_sources"] = cursor.fetchone()["n"]
cursor.execute("""
    SELECT recipe_code, COUNT(*) AS n
    FROM recipes
    GROUP BY recipe_code
    HAVING COUNT(*) > 1
""")
checks["duplicate_codes"] = cursor.fetchall()
cursor.execute("""
    SELECT LOWER(TRIM(recipe_name)) AS name, COUNT(*) AS n
    FROM recipes
    GROUP BY LOWER(TRIM(recipe_name))
    HAVING COUNT(*) > 1
""")
checks["duplicate_names"] = cursor.fetchall()
cursor.execute("""
    SELECT r.recipe_code, r.recipe_name,
           COUNT(DISTINCT ri.recipe_ingredient_id) AS ingredients,
           COUNT(DISTINCT rs.recipe_step_id) AS steps
    FROM recipes r
    LEFT JOIN recipe_ingredients ri ON ri.recipe_id=r.recipe_id
    LEFT JOIN recipe_steps rs ON rs.recipe_id=r.recipe_id
    WHERE r.recipe_code LIKE 'IND-%'
    GROUP BY r.recipe_code, r.recipe_name
    HAVING ingredients=0 OR steps=0
    ORDER BY r.recipe_code
""")
checks["monograph_missing_children"] = cursor.fetchall()

cursor.execute("SELECT recipe_id, recipe_code, recipe_name FROM recipes WHERE recipe_code='IND-001'")
aloo = cursor.fetchone()
cursor.execute("SELECT recipe_id, recipe_code, recipe_name FROM recipes WHERE recipe_code='IND-036'")
malabar = cursor.fetchone()
cursor.execute("SELECT recipe_id, recipe_code, recipe_name FROM recipes WHERE recipe_code='IND-005'")
moong = cursor.fetchone()

print("VALIDATION", checks)
print("ALOO_PARATHA", aloo)
print("MALABAR_PAROTTA", malabar)
print("MOONG_DAL_CHILLA", moong)

validation_report = ROOT / "backups" / "monograph_validation_report.json"
validation_report.write_text(json.dumps({
    "database": os.getenv("MYSQL_DATABASE"),
    "checks": checks,
    "aloo_paratha": aloo,
    "malabar_parotta": malabar,
    "moong_dal_chilla": moong,
}, ensure_ascii=False, indent=2), encoding="utf-8")
print("VALIDATION_REPORT", validation_report)

cursor.close()
connection.close()
