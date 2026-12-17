CREATE TABLE IF NOT EXISTS roles (
    role_id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    role_name VARCHAR(50) NOT NULL UNIQUE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS users (
    user_id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    role_id INT NOT NULL DEFAULT 1,
    full_name VARCHAR(200) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_users_roles FOREIGN KEY (role_id) REFERENCES roles(role_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS food_categories (
    category_id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    category_name VARCHAR(150) NOT NULL UNIQUE,
    normalized_name VARCHAR(150) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS foods (
    food_id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    category_id INT NOT NULL,
    food_name VARCHAR(255) NOT NULL UNIQUE,
    serving_reference VARCHAR(255),
    calories_kcal DECIMAL(10,2),
    protein_g DECIMAL(10,2),
    carbohydrates_g DECIMAL(10,2),
    fat_g DECIMAL(10,2),
    fiber_g DECIMAL(10,2),
    sugar_g DECIMAL(10,2),
    vitamins TEXT,
    minerals TEXT,
    benefit TEXT,
    data_quality VARCHAR(255),
    source_category VARCHAR(150),
    CONSTRAINT fk_foods_categories FOREIGN KEY (category_id)
        REFERENCES food_categories(category_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS nutrient_guide (
    nutrient_id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    nutrient_name VARCHAR(150) NOT NULL UNIQUE,
    general_role TEXT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS quiz_questions (
    question_id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    question_key VARCHAR(100),
    question_text TEXT NOT NULL,
    explanation TEXT,
    category VARCHAR(100) NOT NULL DEFAULT 'knowledge',
    question_type VARCHAR(30) NOT NULL DEFAULT 'knowledge',
    is_knowledge BOOLEAN NOT NULL DEFAULT TRUE,
    is_required BOOLEAN NOT NULL DEFAULT FALSE,
    difficulty VARCHAR(20) DEFAULT 'Easy',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    UNIQUE KEY uq_quiz_question_key (question_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS quiz_options (
    option_id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    question_id INT NOT NULL,
    option_text VARCHAR(500) NOT NULL,
    is_correct BOOLEAN NOT NULL DEFAULT FALSE,
    CONSTRAINT fk_quiz_options_questions FOREIGN KEY (question_id)
        REFERENCES quiz_questions(question_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS quiz_attempts (
    attempt_id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    score INT NOT NULL,
    total_questions INT NOT NULL,
    role_name VARCHAR(50),
    difficulty VARCHAR(20),
    score_percent DECIMAL(5,2),
    quiz_type VARCHAR(30) NOT NULL DEFAULT 'personal',
    attempted_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    KEY idx_quiz_attempts_user_time (user_id, attempted_at),
    CONSTRAINT fk_quiz_attempts_users FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS quiz_answers (
    answer_id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    attempt_id INT NOT NULL,
    question_id INT NOT NULL,
    selected_option_id INT,
    response_text TEXT,
    is_correct BOOLEAN NOT NULL DEFAULT FALSE,
    KEY idx_quiz_answers_attempt_question (attempt_id, question_id),
    CONSTRAINT fk_quiz_answers_attempts FOREIGN KEY (attempt_id)
        REFERENCES quiz_attempts(attempt_id) ON DELETE CASCADE,
    CONSTRAINT fk_quiz_answers_questions FOREIGN KEY (question_id)
        REFERENCES quiz_questions(question_id),
    CONSTRAINT fk_quiz_answers_options FOREIGN KEY (selected_option_id)
        REFERENCES quiz_options(option_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS user_food_preferences (
    user_id INT NOT NULL PRIMARY KEY,
    dietary_preference VARCHAR(30) NOT NULL,
    preference_answers LONGTEXT,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_user_food_preferences_users FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS meal_plan_records (
    plan_id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    attempt_id INT NOT NULL,
    dietary_preference VARCHAR(30) NOT NULL,
    plan_json LONGTEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_meal_plan_attempt (attempt_id),
    KEY idx_meal_plan_user_created (user_id, created_at),
    CONSTRAINT fk_meal_plan_records_users FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON DELETE CASCADE,
    CONSTRAINT fk_meal_plan_records_attempts FOREIGN KEY (attempt_id)
        REFERENCES quiz_attempts(attempt_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS meal_records (
    meal_id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    meal_name VARCHAR(200) NOT NULL,
    meal_date DATE NOT NULL,
    meal_time TIME,
    notes TEXT,
    is_favorite BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_meal_records_users FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS tracker_entries (
    entry_id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    meal_id INT NOT NULL,
    food_id INT,
    recipe_id INT,
    food_name VARCHAR(255) NOT NULL,
    category_name VARCHAR(150),
    quantity_reference VARCHAR(255),
    quantity_value DECIMAL(12,3),
    quantity_unit VARCHAR(20),
    quantity_grams DECIMAL(12,3),
    conversion_is_approximate BOOLEAN NOT NULL DEFAULT FALSE,
    conversion_note VARCHAR(255),
    CONSTRAINT fk_tracker_entries_meals FOREIGN KEY (meal_id)
        REFERENCES meal_records(meal_id) ON DELETE CASCADE,
    CONSTRAINT fk_tracker_entries_foods FOREIGN KEY (food_id)
        REFERENCES foods(food_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS nutrition_goals (
    user_id INT PRIMARY KEY,
    calorie_goal_kcal DECIMAL(10,2),
    protein_goal_g DECIMAL(10,2),
    carbohydrates_goal_g DECIMAL(10,2),
    fat_goal_g DECIMAL(10,2),
    fiber_goal_g DECIMAL(10,2),
    sugar_goal_g DECIMAL(10,2),
    water_goal_ml DECIMAL(10,2),
    dietary_preference VARCHAR(30),
    daily_score_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_nutrition_goals_users FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS water_intakes (
    water_id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    water_date DATE NOT NULL,
    quantity_ml DECIMAL(10,2) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    KEY idx_water_user_date (user_id, water_date),
    CONSTRAINT fk_water_intakes_users FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS fasting_preferences (
    user_id INT PRIMARY KEY,
    schedule_name VARCHAR(20) NOT NULL DEFAULT 'Normal Eating',
    fasting_start TIME NOT NULL DEFAULT '20:00:00',
    eating_start TIME NOT NULL DEFAULT '08:00:00',
    eating_end TIME NOT NULL DEFAULT '20:00:00',
    fasting_duration_minutes SMALLINT NOT NULL DEFAULT 720,
    eating_duration_minutes SMALLINT NOT NULL DEFAULT 720,
    reminders_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    reminder_window_open BOOLEAN NOT NULL DEFAULT FALSE,
    reminder_window_close BOOLEAN NOT NULL DEFAULT FALSE,
    reminder_fasting_start BOOLEAN NOT NULL DEFAULT FALSE,
    reminder_fasting_complete BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_fasting_preferences_users FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS fasting_sessions (
    session_id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    started_at TIMESTAMP NOT NULL,
    ended_at TIMESTAMP,
    planned_duration_minutes SMALLINT NOT NULL,
    duration_minutes INT,
    completion_status VARCHAR(20) NOT NULL DEFAULT 'in_progress',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    KEY idx_fasting_user_started (user_id, started_at),
    KEY idx_fasting_user_ended (user_id, ended_at),
    CONSTRAINT fk_fasting_sessions_users FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS recipes (
    recipe_id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    recipe_name VARCHAR(255) NOT NULL,
    category VARCHAR(150),
    description TEXT,
    ingredients TEXT,
    preparation_method TEXT,
    cooking_variation TEXT,
    substitution TEXT,
    benefits TEXT,
    is_vegetarian BOOLEAN NOT NULL DEFAULT TRUE,
    food_type VARCHAR(10),
    preparation_time INT DEFAULT 15,
    cooking_time INT DEFAULT 20,
    servings INT DEFAULT 4,
    calories_per_serving DECIMAL(10,2),
    protein_g DECIMAL(10,2),
    carbohydrates_g DECIMAL(10,2),
    fat_g DECIMAL(10,2),
    fiber_g DECIMAL(10,2),
    recipe_code VARCHAR(20),
    allergens VARCHAR(255),
    image_url VARCHAR(1000),
    difficulty VARCHAR(20) DEFAULT 'Easy',
    cuisine_type VARCHAR(100),
    meal_category VARCHAR(50),
    dietary_category VARCHAR(50),
    nutrition_is_estimated BOOLEAN NOT NULL DEFAULT TRUE,
    nutrition_notes TEXT,
    serving_suggestions TEXT,
    storage_instructions TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_recipes_recipe_code (recipe_code),
    KEY idx_recipes_meal_category (meal_category),
    KEY idx_recipes_dietary_category (dietary_category),
    KEY idx_recipes_food_type (food_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS recipe_ingredients (
    recipe_ingredient_id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    recipe_id INT NOT NULL,
    ingredient_name VARCHAR(255) NOT NULL,
    quantity VARCHAR(255),
    quantity_value DECIMAL(12,4),
    unit VARCHAR(32),
    metric_equivalent VARCHAR(100),
    quantity_is_approximate BOOLEAN NOT NULL DEFAULT FALSE,
    ingredient_order INT,
    numeric_quantity DECIMAL(12,4),
    preparation_note TEXT,
    is_estimated BOOLEAN NOT NULL DEFAULT FALSE,
    CONSTRAINT fk_recipe_ingredients_recipes FOREIGN KEY (recipe_id)
        REFERENCES recipes(recipe_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS recipe_steps (
    recipe_step_id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    recipe_id INT NOT NULL,
    step_number INT NOT NULL,
    instruction TEXT NOT NULL,
    title VARCHAR(255),
    ingredient_use TEXT,
    ingredient_quantities TEXT,
    utensil VARCHAR(255),
    duration_minutes SMALLINT,
    duration_is_approximate BOOLEAN NOT NULL DEFAULT FALSE,
    heat_level VARCHAR(64),
    covered BOOLEAN,
    stirring_instruction TEXT,
    tip TEXT,
    expected_result TEXT,
    image_url VARCHAR(1000),
    UNIQUE (recipe_id, step_number),
    CONSTRAINT fk_recipe_steps_recipes FOREIGN KEY (recipe_id)
        REFERENCES recipes(recipe_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS recipe_substitutions (
    substitution_id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    recipe_id INT NOT NULL,
    original_ingredient VARCHAR(255) NOT NULL,
    substitute_ingredient VARCHAR(255) NOT NULL,
    cooking_effect TEXT,
    taste_effect TEXT,
    nutrition_effect TEXT,
    CONSTRAINT fk_recipe_substitutions_recipes FOREIGN KEY (recipe_id)
        REFERENCES recipes(recipe_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS recipe_sources (
    recipe_source_id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    recipe_id INT NOT NULL,
    source_name VARCHAR(255) NOT NULL,
    source_url VARCHAR(1000),
    source_role VARCHAR(50) NOT NULL,
    source_notes TEXT,
    UNIQUE KEY uq_recipe_source (recipe_id, source_name, source_role),
    CONSTRAINT fk_recipe_sources_recipes FOREIGN KEY (recipe_id)
        REFERENCES recipes(recipe_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS recipe_favorites (
    favorite_id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    recipe_id INT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (user_id, recipe_id),
    CONSTRAINT fk_recipe_favorites_users FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON DELETE CASCADE,
    CONSTRAINT fk_recipe_favorites_recipes FOREIGN KEY (recipe_id)
        REFERENCES recipes(recipe_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS learning_modules (
    module_id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    category VARCHAR(150),
    summary TEXT,
    content TEXT,
    display_order INT DEFAULT 1,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS learning_progress (
    progress_id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    module_id INT NOT NULL,
    completed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (user_id, module_id),
    CONSTRAINT fk_learning_progress_users FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON DELETE CASCADE,
    CONSTRAINT fk_learning_progress_modules FOREIGN KEY (module_id)
        REFERENCES learning_modules(module_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS awareness_campaigns (
    campaign_id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    summary TEXT,
    activity_details TEXT,
    start_date DATE,
    end_date DATE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS feedback (
    feedback_id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    user_id INT,
    name VARCHAR(200),
    email VARCHAR(255),
    rating INT,
    message TEXT NOT NULL,
    submitted_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_feedback_users FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
