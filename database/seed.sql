INSERT IGNORE INTO roles (role_name)
VALUES ('Citizen'), ('Homemaker'), ('Admin');

INSERT IGNORE INTO users (role_id, full_name, email, password_hash)
SELECT role_id, 'Project Administrator', 'admin@nutrition.local', 'scrypt:32768:8:1$SE1J6sphqkSBClTR$c18095089e07ca784d5cad8aedaf67020bf03af952d78e56e1fc7e4c271184efe24e4ed3ec02a301333d8b2b197ffff3287b56fce6b643fc13da5cd4822703b7'
FROM roles
WHERE role_name = 'Admin';

INSERT IGNORE INTO learning_modules (title, category, summary, content, display_order) VALUES
('Understanding Balanced Meals', 'Balanced diet', 'Learn how to combine food groups in everyday meals.', 'A balanced meal can include a serving of grains or millets, protein-rich foods, vegetables or fruit, and an appropriate amount of water. Food needs vary by age, activity and health condition.', 1),
('Reading a Food Label', 'Food labels', 'Understand portions, nutrients and ingredients.', 'Begin with the serving size, compare calories and nutrient amounts, and read the ingredient list. Ingredients are usually ordered by weight; total sugar includes natural and added sugars.', 2),
('Hydration Habits', 'Hydration', 'Build practical and flexible hydration habits.', 'Drink water through the day according to thirst and local conditions. Fruits and vegetables also contribute water. Individual needs vary with climate, activity and health advice.', 3),
('Food Safety Basics', 'Food safety', 'Keep food clean, separated and stored safely.', 'Wash hands and surfaces, keep raw and cooked foods apart, cook foods thoroughly when required, and refrigerate prepared foods promptly.', 4);

INSERT IGNORE INTO awareness_campaigns (title, summary, activity_details, start_date, is_active) VALUES
('Eat a Variety of Foods', 'Explore one additional food from a new group this week.', 'Discuss vegetables, fruits, pulses, grains and local foods with family members. Variety supports broader nutrient intake.', CURRENT_DATE, TRUE),
('Hydration Check', 'Notice water habits during the day.', 'Keep a bottle nearby and reflect on regular drinking habits. Adjust for climate and personal needs.', CURRENT_DATE, TRUE);

INSERT IGNORE INTO quiz_questions (question_text, explanation, difficulty) VALUES
('Which food group mainly provides dietary fibre and many vitamins in a balanced meal?', 'Vegetables and fruits are rich sources of fibre and provide many vitamins and minerals.', 'Easy'),
('What should you check first when reading a packaged food label?', 'The serving size is important because all nutrient numbers on the label refer to that serving.', 'Easy'),
('Which habit is important for food safety?', 'Handwashing and clean preparation surfaces reduce the chance of contamination.', 'Easy'),
('Which nutrient is a main source of energy in foods?', 'Carbohydrates, proteins and fats provide energy, but carbohydrates are a major and common energy source.', 'Medium'),
('Why is variety important in a diet?', 'A variety of foods provides a wider mix of nutrients and practical meal options.', 'Easy'),
('Which mineral is needed for bone and tooth health?', 'Calcium contributes to bone and tooth structure and muscle function.', 'Medium'),
('Where is vitamin B12 commonly found?', 'Vitamin B12 occurs mainly in animal foods and fortified foods.', 'Medium'),
('What is a sensible hydration habit?', 'Regularly drinking water according to thirst and local conditions is a practical everyday habit.', 'Easy'),
('What should be kept separate during food preparation?', 'Raw meat or seafood should be separated from ready-to-eat foods to reduce cross-contamination.', 'Medium'),
('Which statement best describes dietary fibre?', 'Fibre supports bowel function and contributes to feeling satisfied after meals.', 'Easy');

INSERT IGNORE INTO quiz_options (question_id, option_text, is_correct)
SELECT question_id, 'Fruits and vegetables', TRUE FROM quiz_questions WHERE question_text LIKE 'Which food group mainly%';
INSERT IGNORE INTO quiz_options (question_id, option_text, is_correct)
SELECT question_id, 'Fats only', FALSE FROM quiz_questions WHERE question_text LIKE 'Which food group mainly%';
INSERT IGNORE INTO quiz_options (question_id, option_text, is_correct)
SELECT question_id, 'The ingredient brand', FALSE FROM quiz_questions WHERE question_text LIKE 'What should you check first%';
INSERT IGNORE INTO quiz_options (question_id, option_text, is_correct)
SELECT question_id, 'The serving size', TRUE FROM quiz_questions WHERE question_text LIKE 'What should you check first%';
INSERT IGNORE INTO quiz_options (question_id, option_text, is_correct)
SELECT question_id, 'Handwashing and clean surfaces', TRUE FROM quiz_questions WHERE question_text LIKE 'Which habit is important%';
INSERT IGNORE INTO quiz_options (question_id, option_text, is_correct)
SELECT question_id, 'Leaving food at room temperature', FALSE FROM quiz_questions WHERE question_text LIKE 'Which habit is important%';

INSERT IGNORE INTO quiz_options (question_id, option_text, is_correct)
SELECT question_id, 'Carbohydrates', TRUE FROM quiz_questions WHERE question_text LIKE 'Which nutrient is a main source%';
INSERT IGNORE INTO quiz_options (question_id, option_text, is_correct)
SELECT question_id, 'Water only', FALSE FROM quiz_questions WHERE question_text LIKE 'Which nutrient is a main source%';
INSERT IGNORE INTO quiz_options (question_id, option_text, is_correct)
SELECT question_id, 'It provides a wider mix of nutrients', TRUE FROM quiz_questions WHERE question_text LIKE 'Why is variety important%';
INSERT IGNORE INTO quiz_options (question_id, option_text, is_correct)
SELECT question_id, 'It removes the need for meals', FALSE FROM quiz_questions WHERE question_text LIKE 'Why is variety important%';
INSERT IGNORE INTO quiz_options (question_id, option_text, is_correct)
SELECT question_id, 'Calcium', TRUE FROM quiz_questions WHERE question_text LIKE 'Which mineral is needed%';
INSERT IGNORE INTO quiz_options (question_id, option_text, is_correct)
SELECT question_id, 'Vitamin C', FALSE FROM quiz_questions WHERE question_text LIKE 'Which mineral is needed%';
INSERT IGNORE INTO quiz_options (question_id, option_text, is_correct)
SELECT question_id, 'Animal and fortified foods', TRUE FROM quiz_questions WHERE question_text LIKE 'Where is vitamin B12%';
INSERT IGNORE INTO quiz_options (question_id, option_text, is_correct)
SELECT question_id, 'Only fruit juices', FALSE FROM quiz_questions WHERE question_text LIKE 'Where is vitamin B12%';
INSERT IGNORE INTO quiz_options (question_id, option_text, is_correct)
SELECT question_id, 'Drink regularly according to thirst and conditions', TRUE FROM quiz_questions WHERE question_text LIKE 'What is a sensible hydration%';
INSERT IGNORE INTO quiz_options (question_id, option_text, is_correct)
SELECT question_id, 'Avoid all liquids', FALSE FROM quiz_questions WHERE question_text LIKE 'What is a sensible hydration%';
INSERT IGNORE INTO quiz_options (question_id, option_text, is_correct)
SELECT question_id, 'Separate raw and ready-to-eat foods', TRUE FROM quiz_questions WHERE question_text LIKE 'What should be kept separate%';
INSERT IGNORE INTO quiz_options (question_id, option_text, is_correct)
SELECT question_id, 'Mix raw and cooked foods', FALSE FROM quiz_questions WHERE question_text LIKE 'What should be kept separate%';
INSERT IGNORE INTO quiz_options (question_id, option_text, is_correct)
SELECT question_id, 'It supports bowel function and fullness', TRUE FROM quiz_questions WHERE question_text LIKE 'Which statement best describes dietary fibre%';
INSERT IGNORE INTO quiz_options (question_id, option_text, is_correct)
SELECT question_id, 'It is a type of synthetic medicine', FALSE FROM quiz_questions WHERE question_text LIKE 'Which statement best describes dietary fibre%';

INSERT IGNORE INTO recipes
    (recipe_name, category, description, ingredients, preparation_method,
     cooking_variation, substitution, benefits, is_vegetarian, food_type,
     meal_category, dietary_category)
VALUES
('Vegetable Dal', 'Pulses & legumes', 'A simple lentil dish with mixed vegetables.', 'Split lentils, tomato, carrot, spinach, onion, turmeric, cumin and water', 'Wash and cook lentils with vegetables, turmeric and water. Finish with tempered cumin and salt to taste.', 'Use pressure cooking, a pot or any locally available seasonal vegetable.', 'Replace spinach with amaranth leaves or another leafy vegetable.', 'Combines protein-rich pulses with vegetables and fibre.', TRUE, 'Solid', 'Other', 'Vegetarian'),
('Ragi and Banana Bowl', 'Millets', 'A soft breakfast bowl made with ragi and fruit.', 'Ragi flour, banana, milk or fortified plant drink and nuts or seeds', 'Cook ragi flour in milk or plant drink, stir until thick and top with banana and seeds.', 'Serve warm or chilled; adjust thickness with water or milk.', 'Use another soft fruit instead of banana and seeds instead of nuts.', 'Provides whole-grain carbohydrate and a convenient fruit addition.', TRUE, 'Solid', 'Breakfast', 'Vegetarian'),
('Mixed Sprout Salad', 'Pulses & legumes', 'A fresh, crunchy pulse salad.', 'Steamed sprouts, tomato, cucumber, coriander and lemon', 'Steam sprouts until safely cooked, cool them and combine with chopped vegetables and lemon.', 'Add grated carrot or roasted peanuts if suitable.', 'Use cooked chickpeas or beans if sprouts are unavailable.', 'Adds vegetables, pulses and variety to a snack or meal.', TRUE, 'Solid', 'Snacks', 'Vegetarian'),
('Vegetable Poha', 'Grains', 'A quick flattened-rice meal with vegetables.', 'Poha, peas, carrot, onion, mustard seeds, curry leaves and lemon', 'Rinse poha, temper mustard seeds and curry leaves, add vegetables and cooked poha.', 'Use regional grains or available leftover vegetables.', 'Replace poha with cooked rice or coarse flattened millet where available.', 'Provides grains and vegetables in a simple meal.', TRUE, 'Solid', 'Breakfast', 'Vegetarian'),
('Curd and Fruit Bowl', 'Dairy', 'A simple snack or breakfast option.', 'Plain curd, seasonal fruit and a small amount of nuts or seeds', 'Combine plain curd with chopped fruit and a nut or seed topping.', 'Use chilled or room-temperature curd according to preference.', 'Use fortified soy curd if dairy is unavailable and suitable.', 'Provides dairy protein and fruit variety.', TRUE, 'Solid', 'Snacks', 'Vegetarian');
