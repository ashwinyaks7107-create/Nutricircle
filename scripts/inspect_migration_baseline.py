import sys
from pathlib import Path

from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env", override=True)

from app import create_app
from app.db import fetch_all


app = create_app()
with app.app_context():
    print("DATABASES")
    print(fetch_all(
        "SELECT schema_name FROM information_schema.schemata "
        "WHERE schema_name NOT IN ('mysql','information_schema','performance_schema','sys') "
        "ORDER BY schema_name"
    ))
    print("TABLES")
    print(fetch_all(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema=DATABASE() AND table_type='BASE TABLE' "
        "ORDER BY table_name"
    ))
    print("COUNTS")
    print(fetch_all(
        "SELECT 'foods' AS record_type, COUNT(*) AS record_count FROM foods "
        "UNION ALL SELECT 'recipes', COUNT(*) FROM recipes "
        "UNION ALL SELECT 'recipe_ingredients', COUNT(*) FROM recipe_ingredients "
        "UNION ALL SELECT 'recipe_steps', COUNT(*) FROM recipe_steps "
        "UNION ALL SELECT 'recipe_favorites', COUNT(*) FROM recipe_favorites"
    ))
    for table_name in ("foods", "recipes", "recipe_ingredients", "recipe_steps"):
        print(table_name.upper() + "_COLUMNS")
        print(fetch_all(
            "SELECT column_name, column_type, is_nullable "
            "FROM information_schema.columns "
            "WHERE table_schema=DATABASE() AND table_name=%s "
            "ORDER BY ordinal_position",
            (table_name,),
        ))
    print("FOREIGN_KEYS")
    print(fetch_all(
        "SELECT table_name, column_name, constraint_name, "
        "referenced_table_name, referenced_column_name "
        "FROM information_schema.key_column_usage "
        "WHERE table_schema=DATABASE() AND referenced_table_name IS NOT NULL "
        "ORDER BY table_name, constraint_name"
    ))
