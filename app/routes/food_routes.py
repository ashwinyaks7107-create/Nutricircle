from flask import Blueprint, render_template, request

from app.db import fetch_all, fetch_one

food_bp = Blueprint("food", __name__, url_prefix="/foods")


@food_bp.route("/")
def food_list():
    search = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    sort = request.args.get("sort", "name")
    dietary = request.args.get("dietary", "").strip()

    sql = """
        SELECT f.*, fc.category_name
        FROM foods f
        JOIN food_categories fc ON fc.category_id=f.category_id
        WHERE 1=1
    """
    params = []
    if search:
        sql += " AND f.food_name LIKE %s"
        params.append(f"%{search}%")
    if category:
        sql += " AND fc.category_name=%s"
        params.append(category)

    sort_options = {
        "name": "f.food_name ASC",
        "calories": "f.calories_kcal DESC",
        "protein": "f.protein_g DESC",
        "fiber": "f.fiber_g DESC",
    }
    sql += " ORDER BY " + sort_options.get(sort, sort_options["name"])

    foods = fetch_all(sql, tuple(params))
    categories = fetch_all(
        "SELECT category_name FROM food_categories ORDER BY category_name"
    )
    recipe_search = search
    recipe_sql = "SELECT * FROM recipes WHERE 1=1"
    recipe_params = []
    if recipe_search:
        recipe_sql += " AND (recipe_name LIKE %s OR ingredients LIKE %s OR category LIKE %s)"
        recipe_params.extend((f"%{recipe_search}%", f"%{recipe_search}%", f"%{recipe_search}%"))
    if category:
        recipe_sql += " AND (category=%s OR meal_category=%s)"
        recipe_params.extend((category, category))
    if dietary:
        recipe_sql += " AND dietary_category LIKE %s"
        recipe_params.append(f"%{dietary}%")
    recipe_sql += " ORDER BY recipe_name"
    recipes = fetch_all(recipe_sql, tuple(recipe_params))

    return render_template(
        "citizen/foods.html",
        foods=foods,
        recipes=recipes,
        categories=categories,
        search=search,
        category=category,
        sort=sort,
        dietary=dietary,
    )


@food_bp.route("/<int:food_id>")
def food_detail(food_id):
    food = fetch_one(
        """
        SELECT f.*, fc.category_name
        FROM foods f
        JOIN food_categories fc ON fc.category_id=f.category_id
        WHERE f.food_id=%s
        """,
        (food_id,),
    )
    if not food:
        return render_template("404.html"), 404
    return render_template("citizen/food_detail.html", food=food)
