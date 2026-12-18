import re
from pathlib import Path

import mysql.connector
from flask import g

RECIPE_REQUIRED_COLUMNS = {
    "recipe_id",
    "recipe_code",
    "recipe_name",
    "category",
    "description",
    "ingredients",
    "preparation_method",
    "is_vegetarian",
    "meal_category",
    "dietary_category",
    "food_type",
    "preparation_time",
    "cooking_time",
    "servings",
    "calories_per_serving",
    "protein_g",
    "carbohydrates_g",
    "fat_g",
    "fiber_g",
    "allergens",
    "created_at",
    "updated_at",
}
APPLICATION_REQUIRED_TABLES = {
    "app_migrations",
    "awareness_campaigns",
    "fasting_preferences",
    "fasting_sessions",
    "feedback",
    "food_categories",
    "foods",
    "learning_modules",
    "learning_progress",
    "meal_plan_records",
    "meal_records",
    "nutrient_guide",
    "nutrition_goals",
    "quiz_answers",
    "quiz_attempts",
    "quiz_options",
    "quiz_questions",
    "recipe_favorites",
    "recipe_ingredients",
    "recipe_steps",
    "recipe_sources",
    "recipe_substitutions",
    "recipes",
    "roles",
    "tracker_entries",
    "users",
    "user_food_preferences",
    "water_intakes",
}


class _CursorAdapter:
    def __init__(self, cursor):
        self._cursor = cursor

    def execute(self, sql, params=None):
        self._cursor.execute(sql, params or ())
        return self

    def executemany(self, sql, rows):
        self._cursor.executemany(sql, rows)
        return self

    def fetchone(self):
        return self._cursor.fetchone()

    def fetchall(self):
        return self._cursor.fetchall()

    @property
    def description(self):
        return self._cursor.description

    @property
    def lastrowid(self):
        return self._cursor.lastrowid

    def close(self):
        # Drain unread rows; mysql-connector 9.x raises "Unread result found" otherwise.
        if getattr(self._cursor, "with_rows", False):
            self._cursor.fetchall()
        self._cursor.close()


class _ConnectionAdapter:
    def __init__(self, connection):
        self._connection = connection

    def cursor(self):
        return _CursorAdapter(self._connection.cursor())

    def execute(self, sql, params=None):
        cursor = self.cursor()
        cursor.execute(sql, params)
        return cursor

    def executemany(self, sql, rows):
        cursor = self.cursor()
        cursor.executemany(sql, rows)
        return cursor

    def commit(self):
        self._connection.commit()

    def rollback(self):
        self._connection.rollback()

    def close(self):
        self._connection.close()


def _validate_mysql_config(config):
    required = ("MYSQL_HOST", "MYSQL_USER", "MYSQL_DATABASE")
    missing = [key for key in required if not config.get(key)]
    if missing:
        raise RuntimeError(
            "Set MYSQL_HOST, MYSQL_USER, and MYSQL_DATABASE in the project-root .env file."
        )

    placeholders = {
        "MYSQL_USER": "YOUR_MYSQL_USER",
        "MYSQL_PASSWORD": "YOUR_MYSQL_PASSWORD",
        "MYSQL_DATABASE": "YOUR_EXISTING_DATABASE",
    }
    unresolved = [
        key for key, placeholder in placeholders.items()
        if config.get(key) == placeholder
    ]
    if unresolved:
        raise RuntimeError(
            f"Replace the placeholder value for {', '.join(unresolved)} in the "
            "project-root .env file before connecting."
        )
    if config["MYSQL_DATABASE"].casefold() in {
        "mysql",
        "information_schema",
        "performance_schema",
        "sys",
    }:
        raise RuntimeError(
            "MYSQL_DATABASE must name the NutriCircle application database, not "
            "a MySQL system database."
        )


def get_db():
    if "db" not in g:
        from flask import current_app

        config = current_app.config
        _validate_mysql_config(config)
        try:
            connection = mysql.connector.connect(
                host=config["MYSQL_HOST"],
                port=config["MYSQL_PORT"],
                user=config["MYSQL_USER"],
                password=config.get("MYSQL_PASSWORD", ""),
                database=config["MYSQL_DATABASE"],
                connection_timeout=config.get("MYSQL_CONNECTION_TIMEOUT", 10),
                autocommit=False,
            )
        except mysql.connector.Error:
            current_app.logger.exception("Could not connect to the configured MySQL database.")
            raise
        g.db = _ConnectionAdapter(connection)
    return g.db


def _mysql_schema_statements(schema):
    statements = []
    current = []
    quote = None
    index = 0
    while index < len(schema):
        char = schema[index]
        if quote:
            current.append(char)
            if char == "\\" and index + 1 < len(schema):
                index += 1
                current.append(schema[index])
            elif char == quote:
                if index + 1 < len(schema) and schema[index + 1] == quote:
                    index += 1
                    current.append(schema[index])
                else:
                    quote = None
        elif char in ("'", '"', "`"):
            quote = char
            current.append(char)
        elif char == ";":
            statement = "".join(current).strip()
            if statement:
                statements.append(statement)
            current = []
        else:
            current.append(char)
        index += 1

    if quote:
        raise ValueError("Unterminated quoted value in MySQL SQL script.")
    statement = "".join(current).strip()
    if statement:
        statements.append(statement)
    return statements


def _ensure_mysql_recipe_columns(db):
    _ensure_mysql_columns(
        db,
        "recipes",
        {
            "regional_name": "VARCHAR(255)",
            "recipe_code": "VARCHAR(20)",
            "allergens": "VARCHAR(255)",
            "difficulty": "VARCHAR(20) DEFAULT 'Easy'",
            "cuisine_type": "VARCHAR(100)",
            "meal_category": "VARCHAR(50)",
            "dietary_category": "VARCHAR(50)",
            "food_type": "VARCHAR(10)",
            "created_at": "TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP",
            "updated_at": (
                "TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP "
                "ON UPDATE CURRENT_TIMESTAMP"
            ),
            "nutrition_is_estimated": "BOOLEAN NOT NULL DEFAULT TRUE",
            "nutrition_notes": "TEXT",
            "serving_suggestions": "TEXT",
            "storage_instructions": "TEXT",
            "calories_kcal": "DECIMAL(10,2)",
            "fiber_g": "DECIMAL(10,2)",
            "sodium_mg": "DECIMAL(10,2)",
            "potassium_mg": "DECIMAL(10,2)",
            "vitamin_c_mg": "DECIMAL(10,2)",
            "vitamin_a_ug": "DECIMAL(10,2)",
            "folate_ug": "DECIMAL(10,2)",
            "vitamin_b12_ug": "DECIMAL(10,2)",
            "calcium_mg": "DECIMAL(10,2)",
            "iron_mg": "DECIMAL(10,2)",
            "zinc_mg": "DECIMAL(10,2)",
        },
    )
    for index_name, column_name in (
        ("idx_recipes_meal_category", "meal_category"),
        ("idx_recipes_dietary_category", "dietary_category"),
        ("idx_recipes_food_type", "food_type"),
    ):
        _ensure_mysql_index(db, "recipes", index_name, column_name)
    _ensure_mysql_columns(
        db,
        "recipe_ingredients",
        {
            "quantity_value": "DECIMAL(12,4)",
            "unit": "VARCHAR(32)",
            "metric_equivalent": "VARCHAR(100)",
            "quantity_is_approximate": "BOOLEAN NOT NULL DEFAULT FALSE",
            "ingredient_order": "INT",
            "numeric_quantity": "DECIMAL(12,4)",
            "preparation_note": "TEXT",
            "is_estimated": "BOOLEAN NOT NULL DEFAULT FALSE",
        },
    )
    _ensure_mysql_columns(
        db,
        "recipe_steps",
        {
            "title": "VARCHAR(255)",
            "ingredient_use": "TEXT",
            "ingredient_quantities": "TEXT",
            "utensil": "VARCHAR(255)",
            "duration_minutes": "SMALLINT",
            "duration_is_approximate": "BOOLEAN NOT NULL DEFAULT FALSE",
            "heat_level": "VARCHAR(64)",
            "covered": "BOOLEAN",
            "stirring_instruction": "TEXT",
            "tip": "TEXT",
            "expected_result": "TEXT",
            "image_url": "VARCHAR(1000)",
        },
    )
    cursor = db.execute(
        """
        SELECT character_maximum_length
        FROM information_schema.columns
        WHERE table_schema=DATABASE()
          AND table_name='recipe_steps'
          AND column_name='heat_level'
        """
    )
    heat_level_length = cursor.fetchone()
    cursor.close()
    if heat_level_length:
        heat_level_length = (
            next(iter(heat_level_length.values()))
            if isinstance(heat_level_length, dict)
            else heat_level_length[0]
        )
        if heat_level_length is not None and int(heat_level_length) < 64:
            db.execute(
                "ALTER TABLE `recipe_steps` MODIFY COLUMN `heat_level` VARCHAR(64) NULL"
            ).close()


def _ensure_mysql_quiz_columns(db):
    _ensure_mysql_columns(
        db,
        "quiz_questions",
        {
            "question_key": "VARCHAR(100)",
            "category": "VARCHAR(100) NOT NULL DEFAULT 'knowledge'",
            "question_type": "VARCHAR(30) NOT NULL DEFAULT 'knowledge'",
            "is_knowledge": "BOOLEAN NOT NULL DEFAULT TRUE",
            "is_required": "BOOLEAN NOT NULL DEFAULT FALSE",
        },
    )
    _ensure_mysql_index(db, "quiz_questions", "uq_quiz_question_key", "question_key", unique=True)
    _ensure_mysql_columns(
        db,
        "quiz_attempts",
        {
            "role_name": "VARCHAR(50)",
            "difficulty": "VARCHAR(20)",
            "score_percent": "DECIMAL(5,2)",
            "quiz_type": "VARCHAR(30) NOT NULL DEFAULT 'personal'",
        },
    )
    _ensure_mysql_index(db, "quiz_attempts", "idx_quiz_attempts_user_time", "user_id")
    _ensure_mysql_columns(
        db,
        "quiz_answers",
        {"response_text": "TEXT"},
    )
    _ensure_mysql_index(db, "quiz_answers", "idx_quiz_answers_attempt_question", "attempt_id")


def _ensure_mysql_tracker_columns(db):
    _ensure_mysql_columns(
        db,
        "tracker_entries",
        {
            "recipe_id": "INT",
            "quantity_value": "DECIMAL(12,3)",
            "quantity_unit": "VARCHAR(20)",
            "quantity_grams": "DECIMAL(12,3)",
            "conversion_is_approximate": "BOOLEAN NOT NULL DEFAULT FALSE",
            "conversion_note": "VARCHAR(255)",
        },
    )
    _ensure_mysql_index(db, "tracker_entries", "idx_tracker_entries_recipe", "recipe_id")
    _ensure_mysql_columns(
        db,
        "nutrition_goals",
        {
            "dietary_preference": "VARCHAR(30)",
            "daily_score_enabled": "BOOLEAN NOT NULL DEFAULT FALSE",
        },
    )
    _ensure_mysql_columns(
        db,
        "meal_records",
        {"is_favorite": "BOOLEAN NOT NULL DEFAULT FALSE"},
    )


def _ensure_mysql_columns(db, table_name, columns_to_add):
    for column_name, column_definition in columns_to_add.items():
        cursor = db.execute(
            """
            SELECT 1
            FROM information_schema.columns
            WHERE table_schema=DATABASE() AND table_name=%s AND column_name=%s
            """,
            (table_name, column_name),
        )
        exists = cursor.fetchone()
        cursor.close()
        if not exists:
            db.execute(
                f"ALTER TABLE `{table_name}` ADD COLUMN `{column_name}` {column_definition}"
            ).close()


def _ensure_mysql_index(db, table_name, index_name, column_name, unique=False):
    cursor = db.execute(
        """
        SELECT 1
        FROM information_schema.statistics
        WHERE table_schema=DATABASE() AND table_name=%s AND index_name=%s
        """,
        (table_name, index_name),
    )
    exists = cursor.fetchone()
    cursor.close()
    if not exists:
        unique_sql = "UNIQUE " if unique else ""
        db.execute(
            f"CREATE {unique_sql}INDEX `{index_name}` ON `{table_name}` (`{column_name}`)"
        ).close()


def _migrate_recipe_content(db):
    cursor = db.execute(
        "SELECT recipe_id, preparation_method, ingredients FROM recipes"
    )
    recipes = cursor.fetchall()
    cursor.close()
    for recipe_id, method, ingredient_text in recipes:
        cursor = db.execute(
            "SELECT 1 FROM recipe_steps WHERE recipe_id=%s LIMIT 1", (recipe_id,)
        )
        has_steps = cursor.fetchone()
        cursor.close()
        if not has_steps and method and method.strip():
            steps = [
                part.strip(" \t\r\n.;")
                for part in re.split(r"[\r\n]+|(?<=[.!?])\s+|;\s*", method.strip())
                if part.strip(" \t\r\n.;")
            ]
            for step_number, instruction in enumerate(steps, 1):
                db.execute(
                    """
                    INSERT INTO recipe_steps (recipe_id, step_number, instruction)
                    VALUES (%s, %s, %s)
                    """,
                    (recipe_id, step_number, instruction),
                ).close()

        cursor = db.execute(
            "SELECT 1 FROM recipe_ingredients WHERE recipe_id=%s LIMIT 1",
            (recipe_id,),
        )
        has_ingredients = cursor.fetchone()
        cursor.close()
        if not has_ingredients and ingredient_text:
            for ingredient in ingredient_text.split(","):
                ingredient = ingredient.strip()
                if ingredient:
                    db.execute(
                        """
                        INSERT INTO recipe_ingredients
                            (recipe_id, ingredient_name, quantity)
                        VALUES (%s, %s, NULL)
                        """,
                        (recipe_id, ingredient),
                    ).close()
    db.commit()


def _seed_database(db, seed_sql):
    try:
        for statement in _mysql_schema_statements(seed_sql):
            db.execute(statement).close()
        db.execute(
            """
            INSERT IGNORE INTO app_migrations (migration_name)
            VALUES (%s)
            """,
            ("base_seed_v1",),
        ).close()
        db.commit()
    except Exception:
        db.rollback()
        raise


def _execute_schema_statement(db, statement):
    try:
        db.execute(statement).close()
    except mysql.connector.Error as error:
        if getattr(error, "errno", None) == 1215:
            raise RuntimeError(
                "MySQL rejected this foreign-key schema statement. Verify that both "
                "tables use InnoDB and that the referenced columns have identical types:\n"
                f"{statement}"
            ) from error
        raise


def init_db(app):
    schema_dir = Path(app.root_path).parent / "database"
    schema_path = schema_dir / "schema_mysql.sql"
    seed_path = schema_dir / "seed.sql"

    with app.app_context():
        db = get_db()
        schema = schema_path.read_text(encoding="utf-8")
        try:
            for statement in _mysql_schema_statements(schema):
                _execute_schema_statement(db, statement)
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS app_migrations (
                    migration_name VARCHAR(100) PRIMARY KEY,
                    applied_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """
            ).close()
            _ensure_mysql_recipe_columns(db)
            _ensure_mysql_quiz_columns(db)
            _ensure_mysql_tracker_columns(db)

            cursor = db.execute(
                "SELECT 1 FROM app_migrations WHERE migration_name=%s",
                ("base_seed_v1",),
            )
            seed_applied = cursor.fetchone()
            cursor.close()
            if seed_applied is None:
                _seed_database(db, seed_path.read_text(encoding="utf-8"))
            _migrate_recipe_content(db)
        except Exception:
            db.rollback()
            raise


def validate_mysql_database(app):
    with app.app_context():
        from flask import current_app

        configured_database = current_app.config["MYSQL_DATABASE"]
        selected = fetch_one("SELECT DATABASE() AS selected_database")
        selected_database = selected["selected_database"] if selected else None
        if not selected_database:
            raise RuntimeError("MySQL connected without selecting an application database.")
        if selected_database.casefold() in {
            "mysql",
            "information_schema",
            "performance_schema",
            "sys",
        }:
            raise RuntimeError(
                f"MySQL selected the system database '{selected_database}'. "
                "Set MYSQL_DATABASE to the NutriCircle application database."
            )
        if selected_database != configured_database:
            raise RuntimeError(
                f"MySQL selected '{selected_database}', but MYSQL_DATABASE is "
                f"configured as '{configured_database}'."
            )

        tables = fetch_all(
            """
            SELECT table_name AS table_name
            FROM information_schema.tables
            WHERE table_schema=DATABASE() AND table_type='BASE TABLE'
            """
        )
        existing_tables = {row["table_name"] for row in tables}
        missing_tables = sorted(APPLICATION_REQUIRED_TABLES - existing_tables)
        if missing_tables:
            raise RuntimeError(
                "The application database is missing tables: "
                + ", ".join(missing_tables)
            )

        table = fetch_one(
            """
            SELECT 1 AS table_exists
            FROM information_schema.tables
            WHERE table_schema=DATABASE() AND table_name=%s
            """,
            ("recipes",),
        )
        if not table:
            raise RuntimeError(
                f"The recipes table does not exist in '{selected_database}'. "
                "Run the MySQL schema initialization before starting the application."
            )

        columns = fetch_all(
            """
            SELECT column_name AS column_name
            FROM information_schema.columns
            WHERE table_schema=DATABASE() AND table_name=%s
            """,
            ("recipes",),
        )
        existing_columns = {row["column_name"] for row in columns}
        missing_columns = sorted(RECIPE_REQUIRED_COLUMNS - existing_columns)
        if missing_columns:
            raise RuntimeError(
                "The recipes table is missing required columns: "
                + ", ".join(missing_columns)
            )

        fetch_all(
            """
            SELECT COALESCE(meal_category, '(unclassified)') AS meal_category,
                   COALESCE(category, '(unclassified)') AS category,
                   COUNT(*) AS recipe_count
            FROM recipes
            GROUP BY meal_category, category
            ORDER BY meal_category, category
            """
        )
        recipes = fetch_all(
            """
            SELECT recipe_id, recipe_name, category, meal_category,
                   dietary_category, is_vegetarian
            FROM recipes
            ORDER BY recipe_id
            """
        )

        print("MYSQL CONNECTION: SUCCESS")
        print(f"DATABASE SELECTED: {selected_database}")
        print("APPLICATION TABLES: VERIFIED")
        print("RECIPES TABLE: EXISTS")
        print("REQUIRED COLUMNS: VERIFIED")
        print("RECIPE QUERIES: SUCCESSFUL")
        if recipes:
            print(f"RECIPE RECORDS: {len(recipes)}")
        else:
            print("RECIPE RECORDS: 0 (recipe data must be imported)")
        return {
            "database": selected_database,
            "recipe_count": len(recipes),
        }


def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def _rows_as_dicts(cursor, rows):
    if not rows:
        return []
    if isinstance(rows[0], dict):
        return [dict(row) for row in rows]
    columns = [
        column.name if hasattr(column, "name") else column[0]
        for column in cursor.description
    ]
    return [dict(zip(columns, row)) for row in rows]


def fetch_all(sql, params=None):
    cursor = get_db().execute(sql, params)
    try:
        return _rows_as_dicts(cursor, cursor.fetchall())
    finally:
        cursor.close()


def fetch_one(sql, params=None):
    cursor = get_db().execute(sql, params)
    try:
        row = cursor.fetchone()
        return _rows_as_dicts(cursor, [row])[0] if row is not None else None
    finally:
        cursor.close()


def execute(sql, params=None):
    db = get_db()
    cursor = db.execute(sql, params)
    try:
        if cursor.description:
            row = cursor.fetchone()
            result = next(iter(row.values())) if isinstance(row, dict) else row[0]
        else:
            result = cursor.lastrowid or None
        db.commit()
        return result
    except Exception:
        db.rollback()
        raise
    finally:
        cursor.close()
