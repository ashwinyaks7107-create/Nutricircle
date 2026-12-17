import sys
from pathlib import Path

from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env", override=True)

from app import create_app
from app.db import fetch_all, fetch_one


app = create_app({"TESTING": True})
with app.test_client() as client:
    response = client.get("/foods/?category=Fruit")
    print("FOOD_FILTER_STATUS", response.status_code)
    print("FRUIT_PAGE", "Apple" in response.get_data(as_text=True))

    food = fetch_one("SELECT food_id FROM foods WHERE food_name=%s", ("Apple",))
    if food:
        response = client.get(f"/foods/{food['food_id']}")
        print("FOOD_DETAIL_STATUS", response.status_code)
        print("APPLE_DETAIL", "Apple" in response.get_data(as_text=True))

    user = fetch_one("SELECT user_id FROM users ORDER BY user_id LIMIT 1")
    if user:
        with client.session_transaction() as session:
            session["user_id"] = user["user_id"]

    response = client.get("/recipes/")
    print("RECIPE_LIST_STATUS", response.status_code)
    print("RECIPE_COUNT_TEXT", "60" in response.get_data(as_text=True))

    recipe = fetch_one(
        "SELECT recipe_id, recipe_name FROM recipes WHERE recipe_code=%s",
        ("BRK001",),
    )
    if recipe:
        response = client.get(f"/recipes/{recipe['recipe_id']}")
        text = response.get_data(as_text=True)
        print("RECIPE_DETAIL_STATUS", response.status_code)
        print("BRK001_DETAIL", "Instant Oats Dosa Recipe" in text)
        print("INGREDIENT_VISIBLE", "oats" in text.lower())
        print("COOKING_VISIBLE", "rest the batter" in text.lower())
        print("CONTINUOUS_INSTRUCTIONS", "INSTRUCTIONS" in text)
        print("OLD_NEXT_BUTTON", "Next Step" not in text)
        print("OLD_PROGRESS_UI", "Step 1 of" not in text)

    aloo_gobi = fetch_one(
        "SELECT recipe_id, recipe_name FROM recipes WHERE recipe_code=%s",
        ("BRK037",),
    )
    if aloo_gobi:
        response = client.get(f"/recipes/{aloo_gobi['recipe_id']}")
        text = response.get_data(as_text=True)
        print("ALOO_GOBI_DETAIL", "Aloo Gobi Paratha" in text)
        print("ALOO_GOBI_STEPS_VISIBLE", "pinch a ball sized wheat dough" in text.lower())

    monograph_aloo = fetch_one(
        "SELECT recipe_id, recipe_name FROM recipes WHERE recipe_code=%s",
        ("IND-001",),
    )
    if monograph_aloo:
        response = client.get(f"/recipes/{monograph_aloo['recipe_id']}")
        text = response.get_data(as_text=True)
        print("MONOGRAPH_ALOO_DETAIL", "Aloo Paratha" in text)
        print("MONOGRAPH_INSTRUCTIONS_PRESENT", "INSTRUCTIONS" in text)

    malabar = fetch_one(
        "SELECT recipe_id, recipe_name FROM recipes WHERE recipe_code=%s",
        ("IND-036",),
    )
    if malabar:
        response = client.get(f"/recipes/{malabar['recipe_id']}")
        text = response.get_data(as_text=True)
        print("MALABAR_PAROTTA_DETAIL", "Malabar Parotta" in text)
        print("MALABAR_QUANTITY_VISIBLE", "300 g" in text)

    puttu = fetch_one(
        "SELECT recipe_id, recipe_name FROM recipes WHERE recipe_code=%s",
        ("IND-037",),
    )
    if puttu:
        response = client.get(f"/recipes/{puttu['recipe_id']}")
        text = response.get_data(as_text=True)
        print("PUTTU_DETAIL", "Puttu and Kadala Curry" in text)
        print("PUTTU_PREPARATION_VISIBLE", "PREPARATION INSTRUCTIONS" in text.upper())
        print("PUTTU_QUANTITY_VISIBLE", "220 g" in text)

    panna = fetch_one(
        "SELECT recipe_id, recipe_name FROM recipes WHERE recipe_code=%s",
        ("IND-100",),
    )
    if panna:
        response = client.get(f"/recipes/{panna['recipe_id']}")
        text = response.get_data(as_text=True)
        print("AAM_PANNA_DETAIL", "Aam Panna" in text)
        print("AAM_PANNA_QUANTITY_VISIBLE", "300 g" in text)

with app.app_context():
    for category in ("Fruit", "Vegetable", "Nut", "Seed"):
        count = fetch_one(
            "SELECT COUNT(*) AS n FROM foods f JOIN food_categories fc "
            "ON fc.category_id=f.category_id WHERE fc.category_name=%s",
            (category,),
        )
        print(category.upper() + "_COUNT", count["n"])
