"""Add estimated, structured cooking steps to incomplete MySQL recipes."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app
from app.db import fetch_all, get_db


def _ingredient_label(item):
    name = item["ingredient_name"]
    quantity = item.get("quantity")
    if not quantity:
        return f"Quantity not recorded for {name}; confirm it with an Admin before cooking"
    estimate = "Approx. " if item.get("quantity_is_approximate") else ""
    equivalent = item.get("metric_equivalent")
    suffix = f" ({equivalent})" if equivalent else ""
    return f"{estimate}{quantity} {name}{suffix}"


def _step(
    title,
    instruction,
    ingredients,
    minutes,
    heat=None,
    covered=None,
    stirring="No stirring is needed for this step.",
    tip="Use the measured amounts shown for this step; adjust only after checking the result.",
    result="The ingredients are ready for the next step.",
):
    return {
        "title": title,
        "instruction": instruction,
        "ingredient_use": "; ".join(_ingredient_label(item) for item in ingredients) or None,
        "duration_minutes": minutes,
        "duration_is_approximate": True,
        "heat_level": heat,
        "covered": covered,
        "stirring_instruction": stirring,
        "tip": tip,
        "expected_result": result,
    }


def _ingredient_groups(ingredients):
    main_words = (
        "rice", "millet", "flour", "lentil", "dal", "pulse", "bean", "chickpea",
        "oat", "poha", "quinoa", "vermicelli", "semolina", "rava", "paneer",
        "tofu", "chicken", "fish", "egg", "curd", "milk", "sprout", "fruit",
    )
    seasoning_words = (
        "oil", "salt", "spice", "masala", "cumin", "mustard", "turmeric",
        "ginger", "garlic", "chilli", "pepper", "coriander", "curry leaf",
        "herb", "lemon", "seed",
    )
    main = []
    produce = []
    seasoning = []
    for item in ingredients:
        name = item["ingredient_name"].casefold()
        if any(word in name for word in seasoning_words):
            seasoning.append(item)
        elif any(word in name for word in main_words):
            main.append(item)
        else:
            produce.append(item)
    return main, produce, seasoning


def _make_step(title, instruction, ingredients, minutes, **kwargs):
    return _step(title, instruction, ingredients, minutes, **kwargs)


def _include_ingredient_fallback(steps, all_items):
    complete_list = "; ".join(_ingredient_label(item) for item in all_items) or None
    for step in steps:
        if not step["ingredient_use"]:
            step["ingredient_use"] = complete_list
    return steps


def generate_steps(recipe, ingredients):
    """Create recipe-name/category-specific instructions without adding ingredients."""
    title = recipe["recipe_name"].casefold()
    category = (recipe.get("meal_category") or recipe.get("category") or "").casefold()
    all_items = list(ingredients)
    main, produce, seasoning = _ingredient_groups(all_items)
    prep = _make_step(
        "Measure and prepare the ingredients",
        "Read the ingredient list first. Measure each recorded amount, rinse grains, pulses, "
        "fruit and vegetables where appropriate, and chop produce into even pieces. "
        "Quantities marked Approx. are estimates from the existing recipe record. "
        "If an ingredient name offers alternatives such as 'pulses or paneer', confirm which "
        "one applies to this recipe before cooking. "
        "If a required liquid or seasoning is not listed, confirm it with an Admin instead "
        "of guessing.",
        all_items,
        10,
        tip="Keep the measured ingredients separate so they can be added in the order below.",
        result="All listed ingredients are clean, measured and ready to cook.",
    )

    drink = any(word in title or word in category for word in (
        "drink", "beverage", "smoothie", "juice", "lassi", "buttermilk",
        "milkshake", "infusion", "tea",
    ))
    warm_drink = any(
        word in title
        for word in ("turmeric milk", "ragi malt", "jeera water", "cumin coriander water", "ginger lemon infusion")
    )
    oven_or_grill = any(word in title for word in ("baked", "grilled", "roasted"))
    no_cook = any(word in title for word in ("salad", "raita", "chaat", "fruit bowl"))
    dosa = any(word in title for word in (
        "dosa", "idli", "appam", "uttapam", "vada", "dhokla", "idiyappam", "puttu", "pesarattu",
        "chilla", "pancake",
    ))
    bread = any(word in title for word in ("roti", "rotti", "chapati", "paratha", "thepla", "bhakri"))
    wrap_sandwich = any(word in title for word in ("wrap", "sandwich"))
    poha = "poha" in title
    upma = any(word in title for word in (
        "upma", "porridge", "oatmeal", "oats", "ragi malt", "ragi and banana bowl",
        "vermicelli", "sevai", "kheer",
    ))
    rice_dish = any(word in title for word in ("pulao", "pilaf", "biryani", "rice", "khichdi", "pongal"))
    curd_rice = "curd rice" in title
    sweet_cereal = any(
        word in title
        for word in ("ragi and banana bowl", "ragi porridge", "apple oat bowl", "semiya kheer", "dalia porridge")
    )
    grain_bowl = (
        "bowl" in title
        and not sweet_cereal
        and not any(word in title for word in ("rice", "oat"))
    )
    curry = any(word in title for word in (
        "dal", "sambar", "soup", "stew", "curry", "rasam", "saar", "chole", "chana", "rajma",
    ))

    if warm_drink:
        return _include_ingredient_fallback(
            [
                prep,
                _make_step(
                    "Warm the recorded liquid",
                    "Pour the liquid recorded for this recipe into a clean saucepan and warm it "
                    "over low to medium heat. Add the listed spices or herbs. The ingredient "
                    "record may show alternatives; confirm the intended base liquid before heating.",
                    all_items,
                    5,
                    heat="Low",
                    covered=False,
                    stirring="Stir gently while warming, especially if the recorded liquid is milk.",
                    result="The liquid is hot and the listed spices or herbs are mixed through.",
                ),
                _make_step(
                    "Steep or simmer gently",
                    "Keep the mixture at a gentle simmer only if the recipe calls for simmering. "
                    "Turn off the heat before adding any listed citrus ingredient. Do not let milk "
                    "boil over.",
                    seasoning + produce,
                    5,
                    heat="Low",
                    covered=False,
                    stirring="Stir once or twice; watch continuously so the liquid does not boil over.",
                    tip="The database does not record an exact liquid choice for some drinks; confirm it before proceeding.",
                    result="The drink is hot and its flavour has infused without boiling over.",
                ),
                _make_step(
                    "Strain if needed and serve",
                    "Turn off the heat. Strain only if the listed herbs or whole spices leave "
                    "solids that should not be served. Pour carefully into a clean cup and serve warm.",
                    all_items,
                    2,
                    result="The warm drink is ready to serve.",
                ),
            ],
            all_items,
        )

    if oven_or_grill:
        return _include_ingredient_fallback(
            [
                prep,
                _make_step(
                    "Season and prepare the food",
                    "Coat or mix the main ingredient with the listed seasonings. Use only a "
                    "recorded amount of cooking fat or marinade. Rest briefly if the recipe "
                    "ingredients allow it; confirm which item is intended when the ingredient "
                    "record uses alternatives.",
                    all_items,
                    15,
                    stirring="Turn or mix once so the listed seasoning is distributed evenly.",
                    result="The food is evenly coated with the recorded seasoning.",
                ),
                _make_step(
                    "Cook using the verified appliance setting",
                    "Place the food in the oven, grill or roasting pan named by the recipe. No "
                    "temperature or appliance setting is stored for this recipe, so confirm the "
                    "correct setting with an Admin before heating. Cook until the food is fully "
                    "done throughout; check the centre rather than relying on this estimated time.",
                    main + produce,
                    20,
                    covered=False,
                    stirring="Turn once halfway through if the food is cooking directly on a grill or pan.",
                    tip="Do not serve poultry, fish or other animal foods until properly cooked; verify the appropriate food-safety doneness guidance.",
                    result="The food is cooked through and evenly browned without a raw centre.",
                ),
                _make_step(
                    "Rest and serve",
                    "Remove the food carefully and let it rest briefly before serving. Use a clean "
                    "plate and utensils for cooked food.",
                    all_items,
                    5,
                    result="The cooked dish is rested and ready to serve.",
                ),
            ],
            all_items,
        )

    if drink or no_cook:
        if drink:
            steps = [
                prep,
                _make_step(
                    "Blend or steep the mixture",
                    "Place the measured drink ingredients in a clean blender or jug. Blend "
                    "until smooth for a blended drink, or stir and let it steep for a tea or "
                    "infusion. Do not add sweetener or extra liquid unless it is listed.",
                    main + produce,
                    3,
                    stirring="For a jug or tea, stir gently once or twice; a blender does the mixing.",
                    tip="Stop the blender before opening it and check the texture before blending again.",
                    result="The drink is evenly blended or steeped, with no large unprocessed pieces.",
                ),
                _make_step(
                    "Check, chill and serve",
                    "Taste a small amount. If the recipe is intended to be served cold, chill "
                    "it briefly; strain only if its texture requires it. Pour into clean glasses "
                    "and serve promptly.",
                    all_items,
                    5,
                    stirring="Stir once before pouring if the mixture has settled.",
                    tip="Do not store a blended drink at room temperature for an extended period.",
                    result="The drink is ready to serve at the intended temperature.",
                ),
            ]
        else:
            steps = [
                prep,
                _make_step(
                    "Cut and arrange the fresh ingredients",
                    "Cut the washed produce into small, even pieces. Keep soft ingredients "
                    "separate until ready to combine so they do not become crushed.",
                    produce or all_items,
                    8,
                    result="The fresh ingredients are evenly cut and ready to combine.",
                ),
                _make_step(
                    "Combine and season",
                    "Place the prepared ingredients in a clean bowl. Add the listed seasoning "
                    "and measured dressing ingredients, if any, then toss gently until evenly "
                    "distributed. Do not add an unlisted dressing or extra salt.",
                    main + seasoning,
                    3,
                    stirring="Fold gently with a spoon; stop once the seasoning is distributed.",
                    tip="Add delicate leaves or soft fruit last to help keep their shape.",
                    result="The ingredients are evenly mixed without becoming bruised or watery.",
                ),
                _make_step(
                    "Taste and serve",
                    "Taste a small portion and check that the ingredients are fresh and evenly "
                    "seasoned. Serve immediately, or chill briefly if the recipe is normally "
                    "served cold.",
                    all_items,
                    2,
                    result="The no-cook dish is ready to serve.",
                ),
            ]
        return _include_ingredient_fallback(steps, all_items)

    if sweet_cereal:
        cereal_name = "ragi flour" if "ragi" in title else "oats or the listed grain"
        topping = produce + seasoning
        return _include_ingredient_fallback(
            [
                prep,
                _make_step(
                    "Mix the cereal with recorded liquid",
                    f"Place the measured {cereal_name} in a saucepan. Whisk in the recipe's "
                    "recorded liquid while the pan is still cool, if a liquid is listed. If the "
                    "recipe record does not include a liquid amount or uses generic alternatives, "
                    "confirm the correct ingredient and quantity with an Admin before cooking.",
                    main + all_items,
                    5,
                    heat="Low",
                    covered=False,
                    stirring="Whisk continuously while combining so dry lumps do not form.",
                    result="The cereal is evenly mixed with its recorded liquid.",
                ),
                _make_step(
                    "Cook until smooth and tender",
                    "Warm the mixture over low heat, stirring continuously at first and then "
                    "frequently as it thickens. Cook until the grain is tender and no raw flour "
                    "taste remains. Do not leave the pan unattended.",
                    main,
                    10,
                    heat="Low",
                    covered=False,
                    stirring="Stir frequently and scrape the base and corners of the pan.",
                    tip="Lower the heat if the mixture thickens too quickly or begins to stick.",
                    result="The cereal is smooth, hot and cooked through.",
                ),
                _make_step(
                    "Add listed fruit or toppings",
                    "Turn off the heat before folding in the listed fruit, nuts or other toppings. "
                    "Do not add an ingredient that is absent from the recipe record.",
                    topping + all_items,
                    2,
                    stirring="Fold gently so soft fruit keeps its shape.",
                    result="The listed toppings are evenly distributed through the cooked cereal.",
                ),
                _make_step(
                    "Rest and serve",
                    "Let the cereal stand briefly, then transfer it to a clean bowl and serve warm.",
                    all_items,
                    3,
                    result="The warm cereal bowl is ready to serve.",
                ),
            ],
            all_items,
        )

    if dosa:
        fermented_batter = any(
            word in title for word in ("idli", "masala dosa", "set dosa", "appam", "uttapam")
        ) and "rava idli" not in title
        soaked_batter = any(
            word in title for word in ("dosa", "pesarattu", "vada", "adai", "idli", "appam", "uttapam")
        ) or ("chilla" in title and any(word in title for word in ("moong", "sprouted")))
        instant_batter = any(
            word in title for word in (
                "rava dosa", "rava idli", "dhokla", "pancake", "besan chilla",
            )
        )
        steam_flour = any(word in title for word in ("puttu", "idiyappam"))
        if steam_flour:
            soaked_batter = False
            instant_batter = True
        soak_minutes = 240 if soaked_batter and not instant_batter else 10
        steps = [
            prep,
            _make_step(
                "Soak and prepare the batter",
                (
                    "For puttu or idiyappam, combine the listed flour or grain with only the "
                    "recorded liquid to make a workable mixture; do not soak or ferment it. "
                    if steam_flour else
                    "For a soaked-grain recipe, rinse the listed dry grain or pulse, soak it in "
                    "clean water, then drain and grind it with only the recipe's recorded liquid. "
                    if soaked_batter else
                    "For an instant batter, mix the listed ingredients with only the recorded "
                    "liquid and rest only if the recipe calls for it. "
                )
                + (
                    "For a fermented batter, cover loosely and leave in a warm place until "
                    "slightly risen; this estimated time varies with room temperature."
                    if fermented_batter else
                    "Do not ferment this batter unless an Admin's verified recipe instructions say to."
                ),
                main or all_items,
                480 if fermented_batter else soak_minutes,
                covered=fermented_batter,
                tip="The database may use broad ingredient labels; confirm the exact grain or pulse before soaking.",
                result="The ingredients are softened and the batter is smooth or evenly mixed.",
            ),
            _make_step(
                "Heat the cooking surface or steamer",
                "For dosa, chilla, pancakes, uttapam or vada, warm a flat pan over medium heat. "
                "For idli, idiyappam, puttu or dhokla, bring the steamer to a steady simmer and "
                "prepare the steaming surface as appropriate. Use only a recorded amount of oil; "
                "if none is recorded, confirm the amount with an Admin.",
                seasoning,
                5,
                heat="Medium",
                covered=False,
                tip="The pan is ready when a small drop of water sizzles gently; avoid overheating it.",
                result="The pan or steamer is evenly heated and ready for the batter.",
            ),
            _make_step(
                "Cook the batter",
                "Pour or spoon a portion of batter onto the pan or into the steamer moulds. "
                "For pan-cooked batter, cook until the surface looks set and the underside is "
                "lightly browned, then turn once if needed. Steam recipes until the centre is "
                "set when tested with a clean skewer.",
                all_items,
                12,
                heat="Low" if any(word in title for word in ("idli", "dhokla", "puttu", "idiyappam")) else "Medium",
                covered=True if any(word in title for word in ("idli", "dhokla", "puttu", "idiyappam")) else False,
                stirring="Do not stir once batter is on the pan or in the steamer.",
                tip="Cook in batches and check the centre of one piece before removing the batch.",
                result="The pieces are cooked through, set in the centre and lightly browned or steamed.",
            ),
            _make_step(
                "Rest and serve",
                "Remove the cooked pieces carefully and let them rest briefly. Serve warm with "
                "a recorded accompaniment, if one is included in the recipe.",
                all_items,
                3,
                result="The cooked dish is ready to serve warm.",
            ),
        ]
        return _include_ingredient_fallback(steps, all_items)

    if bread:
        steps = [
            prep,
            _make_step(
                "Mix and rest the dough",
                "Combine the listed flour and other dry ingredients. Add only the liquid "
                "recorded for this recipe a little at a time and knead until a soft, workable "
                "dough forms. Cover and rest it briefly. If the recipe has no liquid amount, "
                "confirm it with an Admin before proceeding.",
                main + seasoning,
                20,
                covered=True,
                tip="Add recorded liquid gradually; the dough should hold together without sticking heavily.",
                result="The dough is soft, rested and easy to shape.",
            ),
            _make_step(
                "Shape and cook each portion",
                "Divide the dough into portions and roll each into an even round. Heat a flat "
                "pan over medium heat and cook each portion, turning when small bubbles appear, "
                "until both sides have cooked marks. Use oil or fat only when it is listed.",
                all_items,
                15,
                heat="Medium",
                covered=False,
                stirring="No stirring; turn each flatbread once or as needed.",
                tip="Keep rolled portions covered while cooking the rest so they do not dry out.",
                result="Each flatbread is cooked through with light brown spots and no raw dough.",
            ),
            _make_step(
                "Rest and serve",
                "Stack the cooked flatbreads in a clean covered container and serve warm with "
                "the recipe's recorded accompaniment.",
                all_items,
                3,
                covered=True,
                result="The flatbreads are warm, soft and ready to serve.",
            ),
        ]
        return _include_ingredient_fallback(steps, all_items)

    if wrap_sandwich:
        return _include_ingredient_fallback(
            [
                prep,
                _make_step(
                    "Prepare the filling",
                    "Cut or mash the listed filling ingredients into small, even pieces. If the "
                    "filling needs cooking, warm a non-stick pan and cook the recorded ingredients "
                    "using only the listed cooking fat or liquid. Confirm any missing amount with "
                    "an Admin.",
                    main + produce + seasoning,
                    10,
                    heat="Medium",
                    covered=False,
                    stirring="Stir the filling regularly so it heats evenly.",
                    result="The filling is evenly prepared and, if cooked, hot and tender.",
                ),
                _make_step(
                    "Warm the wrap or bread",
                    "Warm the listed wrap, flatbread or bread briefly on a clean pan. Do not add "
                    "unlisted oil or spreads. If no bread or wrap is present in the ingredient "
                    "record, confirm which base the recipe uses before assembly.",
                    all_items,
                    3,
                    heat="Low",
                    covered=False,
                    stirring="Turn once; do not stir.",
                    result="The bread or wrap is warm and flexible without becoming crisp or burnt.",
                ),
                _make_step(
                    "Fill and fold",
                    "Place the measured filling in the centre of each warm wrap or between bread "
                    "slices. Fold or close it firmly without overfilling.",
                    all_items,
                    3,
                    stirring="No stirring is needed; fold carefully to keep the filling inside.",
                    result="The filling is enclosed evenly and the wrap or sandwich holds together.",
                ),
                _make_step(
                    "Serve",
                    "Cut the wrap or sandwich in half with a clean knife and serve promptly while "
                    "the filling is at a safe serving temperature.",
                    all_items,
                    2,
                    result="The wrap or sandwich is ready to serve.",
                ),
            ],
            all_items,
        )

    if poha:
        steps = [
            prep,
            _make_step(
                "Rinse and drain the poha",
                "Rinse the measured poha briefly under clean water and drain it well. Let it "
                "rest until soft but still holding its shape. Do not soak it for a long time.",
                main or all_items,
                5,
                tip="Press one flake gently; it should soften without turning to paste.",
                result="The poha is soft, separate and drained.",
            ),
            _make_step(
                "Cook the vegetables and seasoning",
                "Warm a pan over medium heat. Add the listed seasoning and vegetables in the "
                "amounts shown. Cook until the vegetables begin to soften, stirring regularly. "
                "If no cooking fat or liquid is recorded, confirm the method with an Admin.",
                produce + seasoning,
                6,
                heat="Medium",
                covered=False,
                stirring="Stir every minute so the ingredients cook evenly and do not catch.",
                result="The vegetables are beginning to soften and the seasoning smells aromatic.",
            ),
            _make_step(
                "Fold in the poha and finish",
                "Add the drained poha and fold gently until evenly mixed. Cover briefly on low "
                "heat only if it needs warming through, then switch off the heat and rest for a "
                "few minutes.",
                all_items,
                5,
                heat="Low",
                covered=True,
                stirring="Fold gently once or twice; avoid crushing the flakes.",
                tip="If the poha looks dry, do not add unmeasured liquid; verify the recipe amount first.",
                result="The poha is hot, soft and still separated into flakes.",
            ),
            _make_step("Serve", "Transfer the finished poha to a serving dish and serve warm.",
                       all_items, 2, result="The dish is ready to eat."),
        ]
        return _include_ingredient_fallback(steps, all_items)

    if upma:
        steps = [
            prep,
            _make_step(
                "Toast the grain if needed",
                "If the listed grain is dry semolina, rava or oats, toast it in a dry pan over "
                "low to medium heat until fragrant, stirring continuously. Skip this step for "
                "ingredients that are already cooked or hydrated.",
                main or all_items,
                4,
                heat="Low",
                covered=False,
                stirring="Stir continuously while toasting so the grain does not brown unevenly.",
                result="The grain smells lightly toasted and remains pale.",
            ),
            _make_step(
                "Soften the listed vegetables and seasoning",
                "Warm a pot over medium heat. Add the listed vegetables and seasoning. If the "
                "recipe records oil, use that amount; otherwise use a non-stick pot and do not "
                "add unlisted ingredients. Stir until the vegetables begin to soften.",
                produce + seasoning,
                5,
                heat="Medium",
                covered=False,
                stirring="Stir every minute and scrape the bottom of the pot.",
                result="The vegetables are slightly softened and evenly seasoned.",
            ),
            _make_step(
                "Add liquid and cook until tender",
                "Add the recorded liquid, if present, and bring it to a gentle simmer. Sprinkle "
                "in the grain slowly while stirring to prevent lumps. Cook on low heat until "
                "thick and tender. If no liquid amount is recorded, confirm it before cooking.",
                all_items,
                10,
                heat="Low",
                covered=False,
                stirring="Stir continuously while adding the grain, then every minute as it thickens.",
                tip="Lower the heat if the mixture bubbles strongly or begins sticking.",
                result="The grain is soft and the mixture has thickened without dry pockets.",
            ),
            _make_step("Rest and serve", "Switch off the heat, rest the dish for a few minutes, "
                       "then serve warm.", all_items, 3, result="The hot cereal is ready to serve."),
        ]
        return _include_ingredient_fallback(steps, all_items)

    if grain_bowl:
        return _include_ingredient_fallback(
            [
                prep,
                _make_step(
                    "Cook the recorded grain and main ingredient",
                    "Rinse the listed grain or pulse and cook it with the recipe's recorded "
                    "liquid until tender. Cook any listed protein separately if its method requires "
                    "it. If the record gives broad alternatives or no cooking liquid, confirm the "
                    "correct ingredient and amount with an Admin.",
                    main,
                    25,
                    heat="Low",
                    covered=True,
                    stirring="Check the pot periodically and stir gently if the grain begins to stick.",
                    tip="Cooking time depends on the specific grain and protein; use tenderness and safe doneness as the check.",
                    result="The grain and main ingredient are cooked through and tender.",
                ),
                _make_step(
                    "Cook the vegetables and seasoning",
                    "Cook the listed vegetables and seasonings in a separate pan or pot until "
                    "tender. Use only a recorded amount of cooking fat or liquid; pause if none is "
                    "listed for the method you need.",
                    produce + seasoning,
                    10,
                    heat="Medium",
                    covered=False,
                    stirring="Stir every minute or two to cook evenly.",
                    result="The vegetables are tender and evenly seasoned.",
                ),
                _make_step(
                    "Assemble the bowl",
                    "Place the cooked grain in a serving bowl and arrange the cooked vegetables "
                    "and other listed ingredients on top. Add only the recorded finishing items.",
                    all_items,
                    3,
                    stirring="Do not mix vigorously; keep the components arranged.",
                    result="The cooked components are arranged evenly in the bowl.",
                ),
                _make_step(
                    "Check and serve",
                    "Check that every cooked component is fully done and serve warm. Use a clean "
                    "serving spoon and do not leave cooked food at room temperature for an extended period.",
                    all_items,
                    2,
                    result="The bowl is ready to serve.",
                ),
            ],
            all_items,
        )

    if rice_dish:
        if curd_rice:
            return _include_ingredient_fallback(
                [
                    prep,
                    _make_step(
                        "Cook the recorded grain",
                        "Rinse the listed grain and cook it with the recipe's recorded liquid "
                        "until very tender. If no cooking liquid is recorded, confirm the amount "
                        "with an Admin; do not guess.",
                        main + all_items,
                        20,
                        heat="Low",
                        covered=True,
                        stirring="Stir once or twice while cooking and check that the base does not catch.",
                        result="The grain is soft and fully cooked.",
                    ),
                    _make_step(
                        "Cool before mixing",
                        "Turn off the heat and let the cooked grain cool until warm, not steaming "
                        "hot. Check that the ingredient record includes curd; if it does not, "
                        "confirm the recipe with an Admin before adding anything.",
                        all_items,
                        10,
                        stirring="No stirring is needed while the grain cools.",
                        result="The cooked grain is warm enough to mix without overheating the curd.",
                    ),
                    _make_step(
                        "Mix and finish",
                        "Fold in the recorded curd and seasonings, if present, until evenly mixed. "
                        "Do not add unlisted quantities. Serve promptly or refrigerate safely.",
                        all_items,
                        3,
                        stirring="Fold gently until the mixture is even.",
                        result="The curd rice is evenly mixed and ready to serve.",
                    ),
                ],
                all_items,
            )
        steps = [
            prep,
            _make_step(
                "Rinse and soak the grain",
                "Rinse the listed rice or grain two or three times until the water is less cloudy. "
                "Drain it and soak for about 15 minutes where the grain type allows; drain again "
                "before cooking.",
                main or all_items,
                15,
                tip="Do not soak flattened rice or a grain that is already cooked.",
                result="The grain is clean, drained and ready for the pot.",
            ),
            _make_step(
                "Soften the vegetables and seasonings",
                "Warm a heavy pot over medium heat. Add the listed seasoning and vegetables. "
                "Use only the measured cooking fat or liquid listed in the recipe. Stir until "
                "the vegetables begin to soften and the spices smell fragrant.",
                produce + seasoning,
                6,
                heat="Medium",
                covered=False,
                stirring="Stir every minute and scrape the base so nothing catches.",
                tip="If the ingredient record does not list a cooking liquid or fat, confirm the needed method with an Admin.",
                result="The vegetables are slightly softened and evenly coated with seasoning.",
            ),
            _make_step(
                "Add the grain and recorded liquid",
                "Add the drained grain and fold gently so it is coated without breaking. Pour in "
                "the recipe's measured liquid. If no liquid amount is recorded, pause and confirm "
                "it rather than guessing. Bring the pot to a gentle simmer.",
                all_items,
                4,
                heat="Medium",
                covered=False,
                stirring="Stir gently once after adding the liquid; avoid repeated stirring.",
                result="The grain and vegetables are evenly distributed in the measured liquid.",
            ),
            _make_step(
                "Cook covered until tender",
                "Cover the pot and reduce the heat to low. Cook until the grain is tender and the "
                "recorded liquid has been absorbed. Check near the end; if the grain is still firm, "
                "continue briefly and recheck rather than increasing the flame.",
                main,
                15,
                heat="Low",
                covered=True,
                stirring="Do not stir while the covered grain is simmering; check once near the end.",
                tip="Cooking time varies with grain type, cookware and soaking, so use tenderness as the final check.",
                result="The grain is tender and the liquid is absorbed without a burnt base.",
            ),
            _make_step(
                "Rest, fluff and serve",
                "Switch off the heat and leave the pot covered for about five minutes. Fluff gently "
                "with a fork or serving spoon and serve warm.",
                all_items,
                5,
                covered=True,
                stirring="Fluff gently after resting; do not mash the grains.",
                result="The grains are tender, separate and ready to serve.",
            ),
        ]
        return _include_ingredient_fallback(steps, all_items)

    if curry:
        pulse_recipe = any(
            word in title
            for word in (
                "dal", "sambar", "chole", "chana", "rajma", "lentil", "chickpea",
                "black-eyed", "green gram", "horse gram",
            )
        )
        long_legume = any(
            word in title for word in (
                "chole", "chana", "rajma", "chickpea", "kidney bean", "black-eyed", "horse gram",
            )
        )
        soak_minutes = 480 if long_legume else 240 if "green gram" in title else 10
        steps = [
            prep,
            _make_step(
                "Prepare the main ingredients",
                "Rinse the listed pulses or grains. If they are whole dried beans or chickpeas, "
                "soak them in clean water until softened; split lentils usually need only rinsing. "
                "Chop the listed vegetables into even pieces.",
                main + produce,
                soak_minutes if pulse_recipe else 10,
                tip=(
                    "Whole dried beans may need several hours of soaking; confirm the exact "
                    "ingredient when the record lists alternatives."
                    if long_legume
                    else "Split lentils usually need rinsing rather than soaking; use the stored ingredient label to confirm."
                ),
                result="The main ingredients are clean, evenly prepared and ready to cook.",
            ),
            _make_step(
                "Cook the main ingredients until soft",
                "Place the pulses, vegetables or other main ingredients in a pot with the recipe's "
                "recorded liquid. Bring to a gentle boil, then lower the heat. Cover partly and "
                "simmer until tender. If the recipe does not record enough liquid for cooking, "
                "confirm the amount with an Admin.",
                main + produce,
                60 if "rajma" in title else 45 if long_legume else 25 if pulse_recipe else 15,
                heat="Low",
                covered=True,
                stirring="Stir every few minutes and check the base so the ingredients do not stick.",
                tip="Tenderness is a better doneness check than the estimated time; whole beans may take longer.",
                result="The main ingredients are soft and cooked through.",
            ),
            _make_step(
                "Add the recorded seasonings",
                "Add the listed spices and seasonings gradually. If oil is included, use its "
                "recorded amount; otherwise do not add an unlisted quantity. Stir and simmer gently "
                "until the flavours are evenly mixed.",
                seasoning,
                5,
                heat="Low",
                covered=False,
                stirring="Stir gently and scrape the bottom of the pot.",
                result="The curry or soup is evenly seasoned and gently simmering.",
            ),
            _make_step(
                "Check consistency and finish",
                "Taste a small spoonful and check that the main ingredients are tender. If the "
                "mixture is too thick or thin, adjust only with a recorded liquid amount or confirm "
                "the adjustment with an Admin. Simmer briefly, then turn off the heat.",
                all_items,
                5,
                heat="Low",
                covered=False,
                stirring="Stir occasionally while it simmers; avoid vigorous stirring that breaks soft ingredients.",
                tip="Do not add extra salt or spices until you have tasted the dish.",
                result="The dish is hot, evenly mixed and cooked through.",
            ),
            _make_step("Rest and serve", "Let the dish stand for a few minutes, then serve warm "
                       "with a recorded accompaniment if available.", all_items, 3,
                       result="The curry or soup is ready to serve."),
        ]
        return _include_ingredient_fallback(steps, all_items)

    steps = [
        prep,
        _make_step(
            "Cook the ingredients gently",
            "Place the listed ingredients in a suitable pan or pot and follow the order shown in "
            "their names and recipe description. Use only recorded quantities. Cook over medium "
            "heat, adding liquid or cooking fat only if it is listed; if a required amount is "
            "missing, confirm it with an Admin.",
            main + produce,
            12,
            heat="Medium",
            covered=False,
            stirring="Stir every minute or two, especially near the base of the pan.",
            result="The ingredients are softened and cooking evenly.",
        ),
        _make_step(
            "Season and check doneness",
            "Add any remaining listed seasonings. Reduce the heat and cook until the ingredients "
            "are tender and evenly heated. Taste carefully and make no unrecorded additions.",
            seasoning + all_items,
            6,
            heat="Low",
            covered=False,
            stirring="Stir gently once or twice and check for sticking.",
            result="The ingredients are tender, hot and evenly seasoned.",
        ),
        _make_step(
            "Rest and serve",
            "Turn off the heat and let the dish stand briefly. Transfer it to a clean serving dish "
            "and serve at a safe, comfortable temperature.",
            all_items,
            3,
            result="The finished dish is ready to serve.",
        ),
    ]
    return _include_ingredient_fallback(steps, all_items)


def _is_complete(step):
    required = (
        "title", "instruction", "ingredient_use", "duration_minutes",
        "stirring_instruction", "tip", "expected_result",
    )
    return all(step.get(field) not in (None, "") for field in required)


def backfill(apply_changes=False):
    app = create_app()
    with app.app_context():
        db = get_db()
        recipes = fetch_all(
            "SELECT recipe_id, recipe_name, category, meal_category FROM recipes ORDER BY recipe_id"
        )
        ingredients = fetch_all(
            """
            SELECT recipe_ingredient_id, recipe_id, ingredient_name, quantity,
                   quantity_value, unit, metric_equivalent, quantity_is_approximate
            FROM recipe_ingredients
            ORDER BY recipe_id, recipe_ingredient_id
            """
        )
        ingredients_by_recipe = {}
        for item in ingredients:
            ingredients_by_recipe.setdefault(item["recipe_id"], []).append(item)

        updates = inserts = skipped = 0
        previews = []
        for recipe in recipes:
            recipe_id = recipe["recipe_id"]
            steps = generate_steps(recipe, ingredients_by_recipe.get(recipe_id, []))
            existing = fetch_all(
                "SELECT * FROM recipe_steps WHERE recipe_id=%s ORDER BY step_number",
                (recipe_id,),
            )
            if not ingredients_by_recipe.get(recipe_id):
                raise ValueError(
                    f"Recipe {recipe_id} ({recipe['recipe_name']}) has no ingredient rows; "
                    "no instructions were written."
                )
            if (
                len(existing) >= len(steps)
                and all(_is_complete(step) for step in existing)
            ):
                skipped += 1
                continue
            previews.append((recipe, steps))
            updates += min(len(existing), len(steps))
            inserts += max(0, len(steps) - len(existing))
            if not apply_changes:
                continue

            for index, step in enumerate(steps, 1):
                if index <= len(existing):
                    db.execute(
                        """
                        UPDATE recipe_steps
                        SET step_number=%s, title=%s, instruction=%s, ingredient_use=%s,
                            duration_minutes=%s, duration_is_approximate=%s, heat_level=%s,
                            covered=%s, stirring_instruction=%s, tip=%s, expected_result=%s
                        WHERE recipe_step_id=%s AND recipe_id=%s
                        """,
                        (
                            index, step["title"], step["instruction"], step["ingredient_use"],
                            step["duration_minutes"], step["duration_is_approximate"],
                            step["heat_level"], step["covered"], step["stirring_instruction"],
                            step["tip"], step["expected_result"],
                            existing[index - 1]["recipe_step_id"], recipe_id,
                        ),
                    ).close()
                else:
                    db.execute(
                        """
                        INSERT INTO recipe_steps (
                            recipe_id, step_number, title, instruction, ingredient_use,
                            duration_minutes, duration_is_approximate, heat_level, covered,
                            stirring_instruction, tip, expected_result
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            recipe_id, index, step["title"], step["instruction"],
                            step["ingredient_use"], step["duration_minutes"],
                            step["duration_is_approximate"], step["heat_level"],
                            step["covered"], step["stirring_instruction"], step["tip"],
                            step["expected_result"],
                        ),
                    ).close()
        if apply_changes:
            db.commit()
        else:
            db.rollback()

        print(
            f"{'Applied' if apply_changes else 'Dry run'}: {len(previews)} incomplete recipes; "
            f"{updates} existing steps updated; {inserts} steps inserted; {skipped} complete recipes skipped."
        )
        for recipe, steps in previews[:5]:
            print(f"\n{recipe['recipe_id']}: {recipe['recipe_name']} - {len(steps)} estimated steps")
            for number, step in enumerate(steps, 1):
                print(f"  {number}. {step['title']} ({step['duration_minutes']} min approx.)")
        return {
            "recipes": len(recipes),
            "incomplete": len(previews),
            "updated_steps": updates,
            "inserted_steps": inserts,
            "skipped": skipped,
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Write generated steps to the configured MySQL database.",
    )
    arguments = parser.parse_args()
    backfill(apply_changes=arguments.apply)
