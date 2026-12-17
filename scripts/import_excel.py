import sys
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from app import create_app
from app.db import get_db

EXCEL_FILE = ROOT / "datasets" / "More_Variety_Nutrition_Dataset.xlsx"

CATEGORY_NORMALIZATION = {
    "Nuts/seeds": "Nuts and seeds",
    "Nuts & seeds": "Nuts and seeds",
    "Pulses": "Pulses and legumes",
    "Pulses & legumes": "Pulses and legumes",
    "Meat/poultry": "Meat and poultry",
    "Meat & poultry": "Meat and poultry",
    "Seafood": "Fish and seafood",
    "Fish/seafood": "Fish and seafood",
    "Grains & breads": "Grains",
    "Grains & pulses": "Grains and pulses",
    "Grains & snacks": "Grains and snacks",
    "Grains & breakfast cereals": "Breakfast cereals",
    "Fruits/dried": "Fruits",
    "Leafy vegetables": "Vegetables",
    "Prepared foods": "Prepared dishes",
}


def optional_number(value):
    if pd.isna(value):
        return None
    if isinstance(value, str) and not value.strip():
        return None
    return float(value)


def get_or_create_category(cursor, source_name):
    source_name = str(source_name).strip()
    normalized_name = CATEGORY_NORMALIZATION.get(source_name, source_name)
    cursor.execute(
        "SELECT category_id FROM food_categories WHERE category_name=%s",
        (source_name,),
    )
    row = cursor.fetchone()
    if row:
        return row[0]

    cursor.execute(
        """
        INSERT INTO food_categories (category_name, normalized_name)
        VALUES (%s, %s)
        """,
        (source_name, normalized_name),
    )
    return cursor.lastrowid


def import_workbook(app=None):
    if not EXCEL_FILE.exists():
        raise FileNotFoundError(f"Workbook not found: {EXCEL_FILE}")

    foods = pd.read_excel(EXCEL_FILE, sheet_name="Food_Nutrition_Data")
    nutrients = pd.read_excel(EXCEL_FILE, sheet_name="Nutrient_Benefits_Guide")

    if app is None:
        app = create_app()
    with app.app_context():
        db = get_db()
        cursor = db.cursor()
        try:
            for _, row in nutrients.iterrows():
                nutrient_name = str(row["Nutrient"]).strip()
                general_role = (
                    None
                    if pd.isna(row["General_Role_or_Benefit"])
                    else str(row["General_Role_or_Benefit"]).strip()
                )
                cursor.execute(
                    "SELECT nutrient_id FROM nutrient_guide WHERE nutrient_name=%s",
                    (nutrient_name,),
                )
                existing = cursor.fetchone()
                if existing:
                    cursor.execute(
                        "UPDATE nutrient_guide SET general_role=%s WHERE nutrient_id=%s",
                        (general_role, existing[0]),
                    )
                else:
                    cursor.execute(
                        """
                        INSERT INTO nutrient_guide (nutrient_name, general_role)
                        VALUES (%s, %s)
                        """,
                        (nutrient_name, general_role),
                    )

            imported = 0
            updated = 0
            for _, row in foods.iterrows():
                food_name = str(row["Food_Name"]).strip()
                category_id = get_or_create_category(cursor, row["Food_Category"])
                values = (
                    category_id,
                    food_name,
                    None if pd.isna(row["Serving_Reference"]) else str(row["Serving_Reference"]).strip(),
                    optional_number(row["Calories_kcal_per_100g"]),
                    optional_number(row["Protein_g_per_100g"]),
                    optional_number(row["Carbohydrates_g_per_100g"]),
                    optional_number(row["Fat_g_per_100g"]),
                    optional_number(row["Fiber_g_per_100g"]),
                    optional_number(row["Sugar_g_per_100g"]),
                    None if pd.isna(row["Vitamin_Types_Present_or_Common"]) else str(row["Vitamin_Types_Present_or_Common"]).strip(),
                    None if pd.isna(row["Minerals_Present_or_Common"]) else str(row["Minerals_Present_or_Common"]).strip(),
                    None if pd.isna(row["Nutrition_Contribution_and_General_Benefit"]) else str(row["Nutrition_Contribution_and_General_Benefit"]).strip(),
                    None if pd.isna(row["Nutrition_Data_Quality"]) else str(row["Nutrition_Data_Quality"]).strip(),
                    str(row["Food_Category"]).strip(),
                )

                cursor.execute("SELECT food_id FROM foods WHERE food_name=%s", (food_name,))
                existing = cursor.fetchone()
                if existing:
                    cursor.execute(
                        """
                        UPDATE foods SET
                            category_id=%s, serving_reference=%s, calories_kcal=%s,
                            protein_g=%s, carbohydrates_g=%s, fat_g=%s, fiber_g=%s,
                            sugar_g=%s, vitamins=%s, minerals=%s, benefit=%s,
                            data_quality=%s, source_category=%s
                        WHERE food_id=%s
                        """,
                        (values[0],) + values[2:] + (existing[0],),
                    )
                    updated += 1
                else:
                    cursor.execute(
                        """
                        INSERT INTO foods
                        (category_id, food_name, serving_reference, calories_kcal,
                         protein_g, carbohydrates_g, fat_g, fiber_g, sugar_g,
                         vitamins, minerals, benefit, data_quality, source_category)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        values,
                    )
                    imported += 1

            db.commit()
            print(f"Workbook import complete: {imported} added, {updated} updated.")
        except Exception:
            db.rollback()
            raise
        finally:
            cursor.close()


if __name__ == "__main__":
    try:
        import_workbook()
    except Exception as error:
        print(f"Import failed: {error}", file=sys.stderr)
        raise
