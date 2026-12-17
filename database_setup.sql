CREATE DATABASE IF NOT EXISTS nutrition
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE nutrition;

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
    KEY idx_recipes_meal_category (meal_category),
    KEY idx_recipes_dietary_category (dietary_category),
    KEY idx_recipes_food_type (food_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

DELIMITER //
DROP PROCEDURE IF EXISTS nutricircle_ensure_recipe_metadata//
CREATE PROCEDURE nutricircle_ensure_recipe_metadata()
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema=DATABASE()
          AND table_name='recipes'
          AND column_name='food_type'
    ) THEN
        ALTER TABLE recipes ADD COLUMN food_type VARCHAR(10);
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema=DATABASE()
          AND table_name='recipes'
          AND column_name='created_at'
    ) THEN
        ALTER TABLE recipes
            ADD COLUMN created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema=DATABASE()
          AND table_name='recipes'
          AND column_name='updated_at'
    ) THEN
        ALTER TABLE recipes
            ADD COLUMN updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                ON UPDATE CURRENT_TIMESTAMP;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM information_schema.statistics
        WHERE table_schema=DATABASE()
          AND table_name='recipes'
          AND index_name='idx_recipes_meal_category'
    ) THEN
        CREATE INDEX idx_recipes_meal_category ON recipes (meal_category);
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM information_schema.statistics
        WHERE table_schema=DATABASE()
          AND table_name='recipes'
          AND index_name='idx_recipes_dietary_category'
    ) THEN
        CREATE INDEX idx_recipes_dietary_category ON recipes (dietary_category);
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM information_schema.statistics
        WHERE table_schema=DATABASE()
          AND table_name='recipes'
          AND index_name='idx_recipes_food_type'
    ) THEN
        CREATE INDEX idx_recipes_food_type ON recipes (food_type);
    END IF;
END//
CALL nutricircle_ensure_recipe_metadata()//
DROP PROCEDURE nutricircle_ensure_recipe_metadata//
DELIMITER ;

SELECT table_name
FROM information_schema.tables
WHERE table_schema=DATABASE() AND table_type='BASE TABLE'
ORDER BY table_name;

SELECT COALESCE(meal_category, '(unclassified)') AS meal_category,
       COALESCE(category, '(unclassified)') AS category,
       COUNT(*) AS recipe_count
FROM recipes
GROUP BY meal_category, category
ORDER BY meal_category, category;

SELECT recipe_id, recipe_name, category, meal_category, dietary_category,
       is_vegetarian
FROM recipes
ORDER BY recipe_id;

SELECT COUNT(*) AS recipe_count FROM recipes;
