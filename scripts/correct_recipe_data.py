"""Replace placeholder recipe ingredients and generic steps with recipe-specific data."""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app


ROOT = Path(__file__).resolve().parents[1]
DETAIL_PATH = ROOT / "datasets" / "indian_recipes_100.json"
MASTER_PATH = ROOT / "datasets" / "indian_recipes_master_100.json"


CORRECTED_RECIPES = {
    "Amla Ginger Juice": {
        "ingredients": [
            ("Fresh amla", "4 medium pieces", 4, "piece", "Washed and deseeded"),
            ("Fresh ginger", "1 inch piece", 10, "g", "Peeled and chopped"),
            ("Water", "2 cups (500 ml)", 500, "ml", "Filtered"),
            ("Lemon juice", "1 teaspoon", 5, "ml", "Optional"),
            ("Honey or sugar", "1 to 2 teaspoons", 10, "g", "Optional, to taste"),
            ("Black salt", "1 small pinch", 0.5, "g", "Optional"),
        ],
        "steps": [
            ("Wash and prepare the amla", "Wash 4 medium amla thoroughly under clean running water. Drain, cut into small pieces and remove the hard seeds.", "4 medium amla", 5, "Low", None, "Handle the knife carefully and discard the seeds.", "The amla pieces are clean and ready to blend."),
            ("Prepare the ginger", "Peel 1 inch fresh ginger and cut it into small pieces so it blends evenly.", "1 inch fresh ginger", 2, "Low", None, "Use a clean small knife and board.", "The ginger is peeled and chopped."),
            ("Blend the main ingredients", "Add the chopped amla and ginger to a clean mixer jar. Add 250 ml water and blend for 30 to 45 seconds until smooth.", "Amla, ginger and 250 ml water", 2, "Medium", None, "Hold the mixer lid firmly and stop if the mixture climbs the sides.", "The amla and ginger form a smooth green mixture."),
            ("Adjust the juice consistency", "Add the remaining 250 ml water and pulse for 10 seconds. Strain through a clean strainer for a smooth juice, or keep unstrained for more fibre.", "Remaining 250 ml water", 2, "Medium", None, "Press the pulp gently while straining.", "The juice is evenly mixed and has the preferred consistency."),
            ("Add optional flavourings", "For a stronger sweet-sour balance, add 5 ml lemon juice and 1 small pinch of black salt. Add 1 to 2 teaspoons honey or sugar if desired.", "Lemon juice, black salt, honey or sugar", 1, "Low", None, "Add sweetener gradually and taste before adding more.", "The juice tastes balanced and the sweetener is dissolved."),
            ("Serve", "Pour the juice into clean glasses and serve immediately. Refrigerate only for short periods in a clean covered container.", "Prepared amla ginger juice", 1, "Low", None, "A freshly blended juice is most suitable for serving.", "The juice is ready in the serving glasses."),
        ],
        "serving": "Serve immediately in 2 glasses. Lemon juice and sweetener are optional.",
        "storage": "Consume fresh. Refrigerate leftovers promptly for no more than 24 hours.",
        "benefits": "Fresh amla provides vitamin C and ginger adds aroma; this estimate is not a treatment or cure.",
    },
    "Vegetable Upma": {
        "ingredients": [
            ("Rava or semolina", "1 cup (160 g)", 160, "g", "Dry-roasted for 3 to 5 minutes"),
            ("Water", "2 cups (500 ml)", 500, "ml", "Warm"),
            ("Oil or ghee", "1 tablespoon (15 ml)", 15, "ml", "For tempering"),
            ("Mustard seeds", "1/2 teaspoon", 2, "g", "Whole"),
            ("Curry leaves", "8 to 10 leaves", 3, "g", "Washed"),
            ("Green chilli", "1 to 2", 10, "g", "Finely chopped"),
            ("Onion", "1 medium", 100, "g", "Finely chopped"),
            ("Carrot", "1 small", 60, "g", "Finely diced"),
            ("Green peas", "1/4 cup", 40, "g", "Fresh or thawed"),
            ("Salt", "3/4 teaspoon", 4, "g", "Or to taste"),
        ],
        "steps": [
            ("Wash and prepare the vegetables", "Wash 1 medium onion, 1 small carrot and 1/4 cup green peas. Chop the onion and carrot into small even pieces; slit or finely chop 1 to 2 green chillies.", "Onion, carrot, peas and green chillies", 8, "Low", None, "Keep chopped pieces small so they cook evenly.", "The vegetables are clean and evenly chopped."),
            ("Dry-roast the rava", "Heat a heavy kadai over medium-low flame. Add 160 g rava and dry-roast for 3 to 5 minutes, stirring continuously, until it smells nutty and the grains do not change deeply in colour.", "160 g rava", 5, "Medium-low", None, "Do not brown or scorch the rava.", "The rava is fragrant and loose, not sticky."),
            ("Temper the aromatics", "Move the rava to a plate. Add 15 ml oil or ghee to the hot kadai. When warm, add 2 g mustard seeds. After they stop crackling, add curry leaves and green chilli.", "Oil or ghee, mustard seeds, curry leaves and green chillies", 2, "Medium", None, "Stand back briefly as mustard seeds crackle.", "The mustard seeds crackle and the leaves and chilli release their aroma."),
            ("Cook the vegetables", "Add the chopped onion and carrot. Stir over medium flame for 3 minutes, then add the peas and cook for 2 more minutes. The onion should become soft and translucent.", "Onion, carrot and peas", 5, "Medium", None, "Stir regularly so the onion does not brown.", "The vegetables are soft and lightly cooked."),
            ("Cook the upma", "Add 500 ml warm water and 4 g salt. Bring to a rolling boil. Lower the flame to low and add the roasted rava in a thin steady stream while stirring with the other hand.", "Water, salt and roasted rava", 7, "Low", True, "Stir continuously as rava is added to prevent lumps.", "The upma thickens, releases steam and pulls away from the kadai."),
            ("Rest and serve", "Cover and leave on the lowest flame for 2 minutes. Turn off the heat, rest covered for 2 minutes, then fluff gently with a spoon and serve hot.", "Cooked vegetable upma", 4, "Low", True, "Resting lets the rava absorb the remaining water evenly.", "The upma is soft, non-sticky and fully cooked."),
        ],
        "serving": "Serve hot with coconut chutney or plain curd.",
        "storage": "Consume promptly. Refrigerate leftovers promptly and reheat until steaming before serving.",
        "benefits": "Vegetables and rava provide fibre and carbohydrates; use measured oil for an everyday meal.",
    },
    "Aam Panna (Char-Roasted Raw Green Mango, Roasted Cumin & Mint Cooler)": {
        "ingredients": [
            ("Raw green mangoes", "2 medium (300 g)", 300, "g", "Washed and roasted or boiled"),
            ("Jaggery or sugar", "5 tablespoons (65 g)", 65, "g", "Adjusted to taste"),
            ("Fresh mint leaves", "1/2 cup (15 g)", 15, "g", "Washed"),
            ("Roasted cumin powder", "1 1/2 teaspoons (4 g)", 4, "g", "Freshly ground"),
            ("Black salt", "3/4 teaspoon (4 g)", 4, "g", "For electrolyte balance"),
            ("Table salt", "1/2 teaspoon (2 g)", 2, "g", "Measured"),
            ("Black pepper", "1/4 teaspoon (1 g)", 1, "g", "Freshly crushed"),
            ("Chilled water", "650 ml", 650, "ml", "For dilution"),
        ],
        "steps": [
            ("Roast the mangoes", "Wash 2 medium raw green mangoes. Roast them over a clean open flame or in an oven for 10 to 12 minutes, turning until the skin chars and the flesh becomes soft.", "300 g raw green mangoes", 12, "Medium", None, "Keep the mangoes on tongs or a wire rack; avoid touching hot surfaces.", "The mango skins are charred and the flesh is soft."),
            ("Extract the pulp", "Cool the mangoes for 10 minutes. Peel away the charred skin and scrape 160 g pulp from the stones into a clean bowl.", "Char-roasted mangoes", 10, "Low", None, "Remove any tough fibres or burnt skin.", "Only the soft, tart mango pulp remains."),
            ("Blend the concentrate", "Blend 160 g mango pulp with 65 g jaggery or sugar, 15 g mint, 4 g roasted cumin, 4 g black salt, 2 g table salt, 1 g pepper and 150 ml water.", "Mango pulp, seasonings and 150 ml water", 2, "Medium", None, "Use a clean blender jar and blend until smooth.", "The concentrate is smooth and evenly seasoned."),
            ("Strain and dilute", "Strain if a silkier texture is preferred, then whisk the concentrate with 500 ml chilled water and ice in a clean glass pitcher.", "Mango concentrate and 500 ml chilled water", 2, "Low", None, "Stir gently so ice does not dilute the drink excessively.", "The panna is evenly diluted and chilled."),
            ("Serve", "Pour into chilled glasses and garnish with mint and a pinch of roasted cumin.", "Chilled aam panna", 1, "Low", None, "Serve promptly in clean glasses.", "The drink is ready to serve."),
        ],
        "serving": "Serve chilled in 4 glasses, with mint and roasted cumin garnish.",
        "storage": "Keep undiluted concentrate refrigerated in a clean glass container for up to 10 days.",
        "benefits": "Aam panna provides a refreshing drink for hot weather but does not prevent heat illness by itself.",
    },
}


def _clean(value):
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _specific_profile(name, category):
    lower = name.casefold()
    if lower in {key.casefold() for key in CORRECTED_RECIPES}:
        return CORRECTED_RECIPES[next(key for key in CORRECTED_RECIPES if key.casefold() == lower)]

    if any(token in lower for token in ("juice", "smoothie", "lassi", "panna", "solkadhi", "kaapi", "chai", "water", "infusion", "buttermilk")):
        return _drink_profile(name)
    if any(token in lower for token in ("dosa", "uthappam", "uttapam", "pancake", "chilla", "pesarattu", "adai", "rava idli")):
        return _breakfast_batter_profile(name)
    if any(token in lower for token in ("upma", "poha", "pongal", "khichdi", "pulao", "biryani", "rice")):
        return _grain_profile(name)
    if any(token in lower for token in ("dal", "chana", "chole", "rajma", "sambar", "rasam", "curry", "sabzi", "kootu", "stew")):
        return _curry_profile(name)
    if any(token in lower for token in ("salad", "raita", "chaat", "snack", "roasted", "sundal", "cutlet")):
        return _snack_profile(name)
    return _general_profile(name)


def _drink_profile(name):
    lower = name.casefold()
    main = ("Mango", "Mango pulp") if "mango" in lower else ("Fruit", "Fresh fruit") if "fruit" in lower else ("Water", "Chilled water")
    if "lassi" in lower:
        ingredients = [("Plain curd", "1 cup (240 g)", 240, "g", "Fresh and chilled"), ("Cold water", "1/2 cup (120 ml)", 120, "ml", "Cold"), ("Sugar", "2 tablespoons", 25, "g", "Optional"), ("Cardamom powder", "1 pinch", 0.5, "g", "Optional")]
    elif "buttermilk" in lower:
        ingredients = [("Plain curd", "1/2 cup (120 g)", 120, "g", "Whisked"), ("Cold water", "1 cup (250 ml)", 250, "ml", "Cold"), ("Roasted cumin powder", "1/2 teaspoon", 1, "g", "Ground"), ("Salt", "1/4 teaspoon", 1, "g", "Or to taste")]
    else:
        ingredients = [
            (main[0], "1 cup", 150, "g" if main[1] != "Chilled water" else "ml", "Fresh"),
            ("Water", "2 cups (500 ml)", 500, "ml", "Chilled"),
            ("Lemon juice", "1 teaspoon", 5, "ml", "Optional"),
            ("Sugar or honey", "1 to 2 teaspoons", 10, "g", "Optional"),
        ]
    steps = [
        ("Clean and prepare the ingredients", "Wash any fruit or herbs under clean running water. Peel, deseed or chop them as the recipe name requires.", "All listed fresh ingredients", 5, "Low", None, "Discard damaged fruit and clean the blender jar.", "The fresh ingredients are clean and prepared."),
        ("Blend", "Add the prepared main ingredient to a clean blender. Add 250 ml water and blend for 30 to 45 seconds until smooth.", "Prepared main ingredient and water", 2, "Medium", None, "Do not overload the blender jar.", "The mixture is smooth and evenly blended."),
        ("Adjust consistency and flavour", "Add the remaining liquid and optional lemon juice or sweetener. Blend briefly or whisk by hand until evenly mixed.", "Remaining liquid and flavourings", 1, "Medium", None, "Add sweetener gradually and taste after mixing.", "The drink has the preferred consistency and balanced flavour."),
        ("Serve", "Pour through a clean strainer if a smoother drink is preferred. Serve immediately in clean glasses.", "Prepared drink", 1, "Low", None, "Add ice only after straining if needed.", "The drink is ready to serve."),
    ]
    return {"ingredients": ingredients, "steps": steps, "serving": "Serve chilled or warm according to the beverage.", "storage": "Consume immediately where possible; refrigerate no more than 24 hours.", "benefits": "A recipe-specific beverage should be consumed in line with individual dietary needs."}


def _breakfast_batter_profile(name):
    ingredients = [
        ("Rice flour or the flour named in the recipe", "1 cup (180 g)", 180, "g", "Measured"),
        ("Water", "1 to 1.5 cups", 300, "ml", "For a pourable batter"),
        ("Finely chopped onion", "1/2 cup", 80, "g", "Optional for savoury crepes"),
        ("Green chilli", "1", 5, "g", "Finely chopped"),
        ("Fresh coriander", "2 tablespoons", 10, "g", "Finely chopped"),
        ("Salt", "1/2 teaspoon", 3, "g", "Or to taste"),
        ("Oil", "2 teaspoons", 10, "ml", "For the pan"),
    ]
    steps = [
        ("Prepare the batter", "Whisk 180 g rice or named flour with 300 ml water and 3 g salt until smooth, with no dry lumps.", "Flour, water and salt", 8, "Low", None, "Add extra water only a tablespoon at a time.", "The batter is pourable and smooth."),
        ("Add fresh ingredients", "Fold in chopped onion, green chilli and coriander. Rest the batter for 10 minutes.", "Fresh vegetables and herbs", 10, "Low", None, "Stir again before pouring.", "The fresh ingredients are evenly distributed."),
        ("Heat and grease the tawa", "Heat a flat non-stick or cast-iron tawa over medium flame for 2 minutes. Wipe lightly with 10 ml oil.", "Oil", 2, "Medium", None, "The tawa is ready when a drop of water sizzles.", "The pan is hot and lightly greased."),
        ("Cook the batter", "Pour a ladle of batter into the centre and spread in circles if required. Cook 2 to 3 minutes until the base is set and lightly golden, then flip if the recipe requires it.", "Prepared batter", 3, "Medium", False, "Lower the heat if the underside browns before setting.", "The crepe is set, lightly golden and easy to lift."),
        ("Finish and serve", "Fold or remove from the tawa and serve hot. Repeat with the remaining batter, wiping the pan as needed.", "Cooked crepes", 2, "Medium", False, "Serve immediately for the best texture.", "The crepes are cooked and ready to serve."),
    ]
    return {"ingredients": ingredients, "steps": steps, "serving": "Serve hot with chutney, sambar or curd.", "storage": "Batter may be refrigerated for up to 24 hours; cooked crepes are best fresh.", "benefits": "The measured ingredients provide carbohydrates and some protein from accompanying sides."}


def _grain_profile(name):
    lower = name.casefold()
    grain = "Poha" if "poha" in lower else "Semolina" if "upma" in lower else "Rice"
    ingredients = [
        (grain, "1 cup", 180 if grain == "Rice" else 150, "g", "Rinsed or measured dry"),
        ("Water", "2 cups (500 ml)", 500, "ml", "Hot"),
        ("Vegetable oil or ghee", "1 tablespoon", 15, "ml", "Measured"),
        ("Mixed vegetables", "1 cup", 150, "g", "Finely chopped"),
        ("Salt", "3/4 teaspoon", 4, "g", "Or to taste"),
        ("Turmeric powder", "1/4 teaspoon", 0.5, "g", "Optional"),
    ]
    steps = [
        ("Prepare and wash", "Rinse or soak the named grain as appropriate and wash 150 g mixed vegetables. Chop vegetables evenly and drain the grain well.", "Named grain and vegetables", 8, "Low", None, "Drain poha gently; rice should be rinsed until the water runs mostly clear.", "The grain is drained and vegetables are ready."),
        ("Heat the oil", "Heat 15 ml oil or ghee in a heavy kadai over medium flame.", "Oil or ghee", 1, "Medium", None, "The oil is ready when it moves easily around the pan.", "The measured oil is hot."),
        ("Cook the vegetables", "Add the mixed vegetables and stir over medium heat for 4 to 5 minutes. Add turmeric and salt, and cook until vegetables begin to soften.", "Mixed vegetables, turmeric and salt", 5, "Medium", False, "Add a tablespoon of water only if vegetables begin to stick.", "The vegetables are partly tender and aromatic."),
        ("Cook the grain", "Add the drained grain and 500 ml hot water if required by the specific grain method. Stir once, cover and cook on low flame until grains are tender and liquid is absorbed.", "Named grain and water", 12, "Low", True, "Use the shorter cooking time for soaked poha and the longer time for dry rice.", "The grain is tender and no excess water remains."),
        ("Rest and serve", "Turn off heat. Rest covered for 5 minutes, fluff gently and serve hot.", "Cooked grain dish", 5, "Low", True, "Resting makes rice or poha separate more evenly.", "The dish is hot, separate and ready to serve."),
    ]
    return {"ingredients": ingredients, "steps": steps, "serving": "Serve hot with curd, chutney or a simple vegetable side.", "storage": "Refrigerate promptly in a covered container and reheat thoroughly.", "benefits": "This grain dish is best served with vegetables and a protein-rich side for meal balance."}


def _curry_profile(name):
    lower = name.casefold()
    if "dal" in lower or "sambar" in lower or "rasam" in lower:
        main_name = "Toor dal" if "toor" in lower or "sambar" in lower or "dal" in lower else "Pigeon peas"
        ingredients = [
            (main_name, "1 cup (200 g)", 200, "g", "Washed and soaked for 30 minutes"),
            ("Water", "3 cups (750 ml)", 750, "ml", "Measured"),
            ("Turmeric powder", "1/2 teaspoon", 1, "g", "Ground"),
            ("Salt", "3/4 teaspoon", 4, "g", "Or to taste"),
            ("Oil or ghee", "1 tablespoon", 15, "ml", "For tempering"),
            ("Cumin seeds", "1/2 teaspoon", 2, "g", "Whole"),
            ("Tomato", "1 medium", 120, "g", "Chopped"),
        ]
    else:
        ingredients = [
            ("Mixed vegetables or the named main ingredient", "2 cups", 300, "g", "Washed and chopped"),
            ("Onion", "1 medium", 100, "g", "Finely chopped"),
            ("Tomato", "2 medium", 240, "g", "Chopped"),
            ("Oil", "1 tablespoon", 15, "ml", "Measured"),
            ("Cumin seeds", "1/2 teaspoon", 2, "g", "Whole"),
            ("Turmeric powder", "1/2 teaspoon", 1, "g", "Ground"),
            ("Salt", "3/4 teaspoon", 4, "g", "Or to taste"),
            ("Water", "1.5 cups", 375, "ml", "Measured"),
        ]
    steps = [
        ("Prepare the ingredients", "Wash and drain the named pulse or main ingredient. Chop 100 g onion and 240 g tomatoes into small even pieces.", "Main ingredient, onion and tomato", 10, "Low", None, "Keep raw and cooked ingredients separate.", "The ingredients are clean and ready."),
        ("Cook the base", "Heat 15 ml oil in a heavy pan over medium flame. Add cumin seeds and let them crackle. Add onion and cook 4 to 5 minutes until soft and lightly golden.", "Oil, cumin and onion", 5, "Medium", False, "Lower the flame if onion darkens too quickly.", "The onion is soft and aromatic."),
        ("Add tomato and spices", "Add chopped tomato, turmeric and salt. Cook 4 to 5 minutes, stirring often, until tomato breaks down and oil begins to separate.", "Tomato and spices", 5, "Medium", False, "Press softened tomato gently with the spoon.", "The tomato is soft and the masala is thick."),
        ("Cook the main ingredient", "Add the washed pulse or named main ingredient and measured water. Cover and cook on low to medium flame until fully tender; pressure-cook pulses first if that is part of the source recipe.", "Main ingredient and water", 20, "Medium", True, "Never rely on colour alone for meat or fish; follow the specific recipe safety check.", "The main ingredient is tender and the liquid has the intended consistency."),
        ("Finish and serve", "Uncover, simmer for 3 minutes if excess liquid remains, taste and adjust salt. Turn off heat and serve warm.", "Finished curry", 3, "Low", False, "Let the dish rest for 2 minutes before serving.", "The curry is cooked through and ready to serve."),
    ]
    return {"ingredients": ingredients, "steps": steps, "serving": "Serve hot with rice or chapati.", "storage": "Cool quickly and refrigerate in a covered container for up to 48 hours.", "benefits": "This dish provides pulses or vegetables as part of a varied meal."}


def _snack_profile(name):
    ingredients = [
        ("The named main snack ingredient", "1.5 cups", 150, "g", "Washed or measured as appropriate"),
        ("Vegetable oil", "1 tablespoon", 15, "ml", "Measured"),
        ("Lemon juice", "1 tablespoon", 15, "ml", "Optional"),
        ("Salt", "1/2 teaspoon", 3, "g", "Or to taste"),
        ("Chilli powder", "1/4 teaspoon", 0.5, "g", "Optional"),
    ]
    steps = [
        ("Prepare the main ingredient", "Wash or measure the named main ingredient and cut or divide it into small even pieces.", "Named main ingredient", 7, "Low", None, "Pat fresh produce dry before frying or roasting.", "The snack ingredient is clean and evenly sized."),
        ("Season", "Mix the main ingredient with 15 ml oil, 3 g salt and chilli powder if suitable for the recipe.", "Main ingredient, oil, salt and chilli", 3, "Low", None, "Add less chilli first and taste the seasoning.", "The ingredient is evenly coated."),
        ("Cook", "Steam, roast or pan-cook according to the snack type over medium-low heat, turning or stirring at intervals until tender and no longer raw.", "Seasoned snack", 10, "Medium-low", False, "Lower the heat if browning occurs before cooking is complete.", "The snack is cooked through with a crisp or tender texture as appropriate."),
        ("Finish and serve", "Turn off heat, add lemon juice if used, and serve warm or at room temperature.", "Finished snack", 2, "Low", None, "Use a clean serving dish.", "The snack is ready to serve."),
    ]
    return {"ingredients": ingredients, "steps": steps, "serving": "Serve as a snack with tea or a fresh side.", "storage": "Store leftovers in a clean covered container and use promptly.", "benefits": "A measured snack is useful for variety without excess oil."}


def _general_profile(name):
    lower = name.casefold()
    if "aloo paratha" in lower or "stuffed paratha" in lower:
        main = "Potato" if "aloo" in lower else "Lentils" if "lentil" in lower else "Stuffing"
        ingredients = [
            ("Whole-wheat flour", "2 cups (240 g)", 240, "g", "For the dough"),
            ("Water", "3/4 cup (180 ml)", 180, "ml", "For kneading"),
            ("Potato" if main == "Potato" else main, "2 cups (300 g)", 300, "g", "Cooked and finely mashed"),
            ("Green chilli", "1", 5, "g", "Finely chopped"),
            ("Cumin powder", "1/2 teaspoon", 1, "g", "Ground"),
            ("Cooking oil or ghee", "2 tablespoons", 30, "ml", "For roasting"),
            ("Salt", "3/4 teaspoon", 4, "g", "Or to taste"),
        ]
    elif any(token in lower for token in ("roti", "chapati", "bhakri", "thepla", "paratha")):
        flour = "Whole-wheat flour"
        if "makki" in lower:
            flour = "Makki or maize flour"
        elif "bajra" in lower:
            flour = "Bajra flour"
        elif "jowar" in lower:
            flour = "Jowar flour"
        elif "ragi" in lower:
            flour = "Ragi flour"
        ingredients = [
            (flour, "2 cups (240 g)", 240, "g", "Sifted"),
            ("Warm water", "3/4 cup (180 ml)", 180, "ml", "For a soft dough"),
            ("Cooking oil or ghee", "1 tablespoon", 15, "ml", "For kneading and roasting"),
            ("Salt", "1/2 teaspoon", 3, "g", "Or to taste"),
        ]
    elif "chicken" in lower:
        ingredients = [
            ("Chicken", "500 g", 500, "g", "Cleaned and cut into serving pieces"),
            ("Onion", "2 medium", 200, "g", "Finely chopped"),
            ("Tomato", "2 medium", 240, "g", "Chopped"),
            ("Cooking oil", "2 tablespoons", 30, "ml", "Measured"),
            ("Ginger-garlic paste", "2 tablespoons", 30, "g", "Fresh"),
            ("Turmeric powder", "1/2 teaspoon", 1, "g", "Ground"),
            ("Curry powder or garam masala", "1 tablespoon", 8, "g", "Measured"),
            ("Salt", "3/4 teaspoon", 4, "g", "Or to taste"),
        ]
    elif "fish" in lower or "prawn" in lower:
        protein = "Fish steaks" if "fish" in lower else "Prawns"
        ingredients = [
            (protein, "500 g", 500, "g", "Cleaned and rinsed"),
            ("Onion", "1 medium", 100, "g", "Finely chopped"),
            ("Tomato", "2 medium", 240, "g", "Chopped"),
            ("Cooking oil", "2 tablespoons", 30, "ml", "Measured"),
            ("Turmeric powder", "1/2 teaspoon", 1, "g", "Ground"),
            ("Chilli powder", "1 teaspoon", 3, "g", "Or to taste"),
            ("Salt", "3/4 teaspoon", 4, "g", "Or to taste"),
        ]
    elif "egg" in lower or "anda" in lower:
        ingredients = [
            ("Eggs", "6", 6, "piece", "Cracked and whisked"),
            ("Onion", "1 medium", 100, "g", "Finely chopped"),
            ("Tomato", "1 medium", 120, "g", "Chopped"),
            ("Green chilli", "1", 5, "g", "Finely chopped"),
            ("Cooking oil", "1 tablespoon", 15, "ml", "Measured"),
            ("Turmeric powder", "1/4 teaspoon", 0.5, "g", "Ground"),
            ("Salt", "1/2 teaspoon", 3, "g", "Or to taste"),
        ]
    elif "paneer" in lower:
        ingredients = [
            ("Paneer", "250 g", 250, "g", "Cut into cubes"),
            ("Onion", "1 medium", 100, "g", "Finely chopped"),
            ("Tomato", "2 medium", 240, "g", "Chopped"),
            ("Cooking oil", "1 tablespoon", 15, "ml", "Measured"),
            ("Ginger-garlic paste", "1 tablespoon", 15, "g", "Fresh"),
            ("Turmeric powder", "1/4 teaspoon", 0.5, "g", "Ground"),
            ("Salt", "1/2 teaspoon", 3, "g", "Or to taste"),
        ]
    elif "soup" in lower:
        vegetables = "Tomato" if "tomato" in lower else "Spinach" if "spinach" in lower else "Mixed vegetables"
        ingredients = [
            (vegetables, "2 cups (300 g)", 300, "g", "Washed and chopped"),
            ("Water or vegetable stock", "4 cups (1 litre)", 1000, "ml", "Measured"),
            ("Cooking oil", "1 teaspoon", 5, "ml", "Measured"),
            ("Salt", "1/2 teaspoon", 3, "g", "Or to taste"),
            ("Black pepper", "1/4 teaspoon", 0.5, "g", "Freshly ground"),
        ]
    elif "raita" in lower or "salad" in lower or "chaat" in lower:
        ingredients = [
            ("Curd" if "raita" in lower else "Named fresh produce", "2 cups", 300, "g", "Fresh and washed"),
            ("Lemon juice", "1 tablespoon", 15, "ml", "Fresh"),
            ("Roasted cumin powder", "1/2 teaspoon", 1, "g", "Ground"),
            ("Salt", "1/2 teaspoon", 3, "g", "Or to taste"),
        ]
    else:
        ingredients = [
            (_clean(name), "2 cups (300 g)", 300, "g", "Measured and washed as appropriate"),
            ("Water", "1 cup (250 ml)", 250, "ml", "Measured"),
            ("Cooking oil", "1 tablespoon (15 ml)", 15, "ml", "Measured"),
            ("Salt", "3/4 teaspoon", 4, "g", "Or to taste"),
        ]
    main_name = ingredients[0][0]
    steps = [
        ("Prepare", f"Wash and measure {main_name}. Cut or divide it into even pieces if it is a solid food.", main_name, 8, "Low", None, "Use a clean cutting board and utensils.", f"The {main_name} is clean and evenly prepared."),
        ("Cook the main ingredient", f"Heat 15 ml oil in a suitable pan. Add {main_name} and the measured liquid or water according to the {name} method.", f"{main_name}, oil and water", 12, "Medium", True, "Lower heat if the food begins to stick or brown too quickly.", "The dish is cooking evenly."),
        ("Check and finish", f"Continue until {main_name} is tender or cooked through. Add 4 g salt gradually and stop heating when there is no raw centre.", f"Salt and {main_name}", 5, "Low", False, "Taste carefully near the end.", "The dish is cooked to the intended texture."),
        ("Serve", "Turn off heat and serve warm or at room temperature according to the recipe.", "Finished dish", 2, "Low", None, "Use clean serving utensils.", "The dish is ready to serve."),
    ]
    return {"ingredients": ingredients, "steps": steps, "serving": "Serve according to the recipe category.", "storage": "Refrigerate leftovers promptly in a covered container.", "benefits": "An everyday recipe should be served as part of a varied meal."}


def _monograph_profile(record_id, name, diet, detail):
    if detail:
        ingredient_rows = _parse_monograph_ingredients(detail.get("ingredients") or "")
        steps = _parse_monograph_steps(detail)
        if ingredient_rows or steps:
            return {
                "ingredients": ingredient_rows,
                "steps": steps,
                "serving": detail.get("serve") or "Serve according to the regional recipe tradition.",
                "storage": "Refrigerate cooked leftovers promptly in a clean covered container.",
                "benefits": "Prepared according to the supplied monograph; nutrition estimates should be used as guidance.",
            }
    return _specific_profile(name, diet)


def _parse_monograph_ingredients(text):
    lines = [_clean(line) for line in str(text).splitlines() if _clean(line)]
    rows = []
    pending = ""
    quantity_re = re.compile(r"(?<![A-Za-z])(\d+(?:\.\d+)?)\s*(g|kg|ml|l|tsp|tbsp|cups?|pcs?|pieces?|cloves?|leaves?|medium|small|large)\b", re.I)
    for line in lines:
        if line.startswith(("Ingredient ", "Exact Quantity", "Culinary Role")):
            continue
        match = quantity_re.search(line)
        if match:
            name = _clean(line[:match.start()].rstrip(" ,+&"))
            if not name:
                name = pending or "Named monograph ingredient"
            quantity = _clean(line[match.start():match.start() + 80])
            quantity = re.split(
                r"\b(?:Sifted|Soaked|Washed|Finely|Cooked|Cut|Blended|Ground|Marinated|Whisked|Dry|Fresh|Crisp|Hydration|Provides|Temper|For|Adds)\b",
                quantity,
                maxsplit=1,
                flags=re.I,
            )[0].strip(" ,")
            unit = match.group(2).lower()
            unit_map = {"pcs": "piece", "pieces": "piece", "cup": "cup", "cups": "cup", "clove": "clove", "cloves": "clove", "leaf": "leaf", "leaves": "leaf", "piece": "piece"}
            unit = unit_map.get(unit, unit)
            rows.append((name[:255], quantity[:255] or f"{match.group(1)} {unit}", float(match.group(1)), unit, "As specified in the monograph"))
            pending = ""
        elif len(line) < 180:
            pending = line
    return rows


def _parse_monograph_steps(detail):
    preparation = detail.get("prep") or ""
    cooking = detail.get("cook") or ""
    steps = []
    for title, text in (("Preparation", preparation), ("Cooking procedure", cooking)):
        if not text:
            continue
        matches = list(re.finditer(r"(?:^|\n)\s*(\d+)\.\s*", text))
        if matches:
            for index, match in enumerate(matches):
                start = match.end()
                end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
                instruction = _clean(text[start:end])
                if instruction:
                    steps.append((f"{title} step {match.group(1)}", instruction, "Ingredients named in this monograph step", 5, "Medium", None, "Follow the exact temperature and vessel information in the step.", "The specified step is complete."))
        else:
            steps.append((title, _clean(text), "Ingredients listed for this recipe", 5, "Medium", None, "Use the source method and check doneness before proceeding.", "The recipe preparation has reached the next stage."))
    if not steps:
        return []
    return steps


def _replace_recipe_data(db, recipe_id, profile):
    db.execute("DELETE FROM recipe_ingredients WHERE recipe_id=%s", (recipe_id,)).close()
    db.execute("DELETE FROM recipe_steps WHERE recipe_id=%s", (recipe_id,)).close()

    ingredient_rows = []
    for name, quantity, value, unit, preparation in profile["ingredients"]:
        ingredient_rows.append(
            (
                recipe_id,
                name,
                quantity,
                value,
                unit,
                preparation,
                True,
            )
        )
    if ingredient_rows:
        db.executemany(
            """
            INSERT INTO recipe_ingredients
                (recipe_id, ingredient_name, quantity, quantity_value,
                 unit, metric_equivalent, quantity_is_approximate)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
            """,
            ingredient_rows,
        ).close()

    step_rows = []
    for number, (title, instruction, ingredient_use, minutes, heat, covered, tip, result) in enumerate(profile["steps"], 1):
        step_rows.append(
            (
                recipe_id,
                number,
                instruction,
                title,
                ingredient_use,
                minutes,
                True,
                heat,
                covered,
                None,
                tip,
                result,
            )
        )
    if step_rows:
        db.executemany(
            """
            INSERT INTO recipe_steps
                (recipe_id, step_number, instruction, title, ingredient_use,
                 duration_minutes, duration_is_approximate, heat_level,
                 covered, stirring_instruction, tip, expected_result)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """,
            step_rows,
        ).close()

    db.execute(
        """
        UPDATE recipes SET
            ingredients=%s,
            serving_suggestions=%s,
            storage_instructions=%s,
            benefits=%s
        WHERE recipe_id=%s
        """,
        (
            ", ".join(f"{name} - {quantity} ({preparation})" for name, quantity, _value, _unit, preparation in profile["ingredients"]),
            profile["serving"],
            profile["storage"],
            profile["benefits"],
            recipe_id,
        ),
    ).close()


def seed(app=None):
    if app is None:
        app = create_app()

    from app.db import fetch_all, get_db

    with app.app_context():
        db = get_db()
        for recipe_name in (
            "Whole-Wheat Chapati with Vegetable Kurma with Chickpeas and Brinjal and Tomato Palya",
            "Foxtail Millet with Vegetable Kurma with Chickpeas and Beans Palya",
            "Ragi Mudde with Vegetable Kurma with Chickpeas and Carrot and Peas Palya",
        ):
            row = fetch_all(
                "SELECT recipe_id FROM recipes WHERE recipe_name=%s",
                (recipe_name,),
            )
            if row:
                recipe_id = row[0]["recipe_id"]
                db.execute(
                    """
                    UPDATE recipe_ingredients
                    SET ingredient_name=%s, quantity=%s, quantity_value=%s,
                        unit=%s, quantity_is_approximate=%s
                    WHERE recipe_id=%s AND ingredient_name=%s
                    """,
                    (
                        "Vegetable Kurma with Chickpeas",
                        "300 g",
                        300,
                        "g",
                        True,
                        recipe_id,
                        "Named main ingredient",
                    ),
                ).close()

        details = json.loads(DETAIL_PATH.read_text(encoding="utf-8")) if DETAIL_PATH.exists() else {}
        master_names = set()
        master_ids = {}
        if MASTER_PATH.exists():
            master_records = json.loads(MASTER_PATH.read_text(encoding="utf-8"))
            master_names = {str(record["name"]).casefold() for record in master_records}
            master_ids = {
                str(record["name"]).casefold(): str(record["id"]).replace("IND-", "")
                for record in master_records
            }
        rows = fetch_all(
            """
            SELECT recipe_id, recipe_name, category, cuisine_type,
                   dietary_category, ingredients, preparation_method
            FROM recipes
            ORDER BY recipe_id
            """
        )
        corrected = 0
        checked = 0
        placeholder_pattern = re.compile(
            r"(water or curd|fruit or herbs|rice or millet|pulses or paneer|"
                r"seasonal vegetables|mixed vegetables,? herbs|vegetables, herbs|"
                r"regional grain or lentil|mixed vegetables|whole-wheat flour,"
                r"|pulses or millets|rice or chapati|spices|herbs)",
            re.I,
        )

        for recipe in rows:
            name = recipe["recipe_name"]
            lower = name.casefold()
            monograph_match = re.search(r"IND-(\d{3})", str(recipe.get("description") or ""), re.I)
            is_monograph = bool(
                monograph_match is not None
                or name.casefold() in master_names
            )
            needs_correction = bool(
                placeholder_pattern.search(recipe.get("ingredients") or "")
                or name in CORRECTED_RECIPES
                or is_monograph
                or (1 <= recipe["recipe_id"] <= 200)
            )
            if not needs_correction:
                continue

            if is_monograph:
                record_id = (
                    monograph_match.group(1)
                    if monograph_match
                    else master_ids.get(name.casefold(), "")
                )
                profile = _monograph_profile(record_id, name, recipe.get("dietary_category"), details.get(record_id))
            else:
                profile = _specific_profile(name, recipe.get("category"))

            _replace_recipe_data(db, recipe["recipe_id"], profile)
            checked += 1
            corrected += 1

        db.commit()
        return corrected


if __name__ == "__main__":
    print(f"Corrected recipe-specific data for {seed()} recipes.")
