import os
import json
from pathlib import Path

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

cursor.execute(
    """
    SELECT r.recipe_code, r.recipe_name,
           COUNT(DISTINCT ri.recipe_ingredient_id) AS ingredients,
           COUNT(DISTINCT rs.recipe_step_id) AS steps
    FROM recipes r
    LEFT JOIN recipe_ingredients ri ON ri.recipe_id=r.recipe_id
    LEFT JOIN recipe_steps rs ON rs.recipe_id=r.recipe_id
    WHERE r.recipe_code >= 'IND-036' AND r.recipe_code <= 'IND-100'
    GROUP BY r.recipe_code, r.recipe_name
    ORDER BY r.recipe_code
    """
)
rows = cursor.fetchall()

cursor.execute(
    """
    SELECT r.recipe_code, r.recipe_name,
           COUNT(DISTINCT ri.recipe_ingredient_id) AS ingredients,
           COUNT(DISTINCT rs.recipe_step_id) AS steps
    FROM recipes r
    LEFT JOIN recipe_ingredients ri ON ri.recipe_id=r.recipe_id
    LEFT JOIN recipe_steps rs ON rs.recipe_id=r.recipe_id
    WHERE r.recipe_code >= 'IND-036' AND r.recipe_code <= 'IND-100'
      AND (ri.recipe_ingredient_id IS NULL OR rs.recipe_step_id IS NULL)
    GROUP BY r.recipe_code, r.recipe_name
    """
)
missing = cursor.fetchall()

cursor.execute(
    """
    SELECT COUNT(*) AS n
    FROM recipe_steps
    WHERE stage_title IS NULL
      AND recipe_id IN (
          SELECT recipe_id FROM recipes
          WHERE recipe_code >= 'IND-036' AND recipe_code <= 'IND-100'
      )
    """
)
missing_stages = cursor.fetchone()["n"]

cursor.execute(
    """
    SELECT COUNT(*) AS n
    FROM recipe_steps
    WHERE ingredient_quantities IS NULL
      AND recipe_id IN (
          SELECT recipe_id FROM recipes
          WHERE recipe_code >= 'IND-036' AND recipe_code <= 'IND-100'
      )
    """
)
missing_step_quantities = cursor.fetchone()["n"]

report = {
    "detailed_recipe_count": len(rows),
    "ingredients": sum(row["ingredients"] for row in rows),
    "steps": sum(row["steps"] for row in rows),
    "missing_children": missing,
    "missing_stages": missing_stages,
    "steps_without_linked_quantities": missing_step_quantities,
}
report_path = ROOT / "backups" / "monograph_detail_validation_report.json"
report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

print("DETAIL_VALIDATION", report)
print("VALIDATION_REPORT", report_path)

cursor.close()
connection.close()
