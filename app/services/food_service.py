def normalize_category(category_name):
    aliases = {
        "nuts/seeds": "Nuts and seeds",
        "pulses": "Pulses and legumes",
        "meat/poultry": "Meat and poultry",
        "seafood": "Fish and seafood",
        "leafy vegetables": "Vegetables",
    }
    key = category_name.strip().lower()
    return aliases.get(key, category_name.strip())
