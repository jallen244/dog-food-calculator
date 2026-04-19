import sqlite3
import re


def slugify(name: str) -> str:
    name = name.lower().strip()
    name = re.sub(r"[^a-z0-9]+", "_", name)
    name = re.sub(r"_+", "_", name).strip("_")
    return name


def make_food_key(display_name: str, ingredient_id: int) -> str:
    return f"{slugify(display_name)}_{ingredient_id}"


def load_foods_from_db(db_path: str) -> dict:
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        cur.execute(
            """
            SELECT
                i.ingredient_id,
                i.display_name,
                inn.nutrient_key,
                inn.value,
                inn.unit,
                inn.basis
            FROM ingredients i
            JOIN ingredient_nutrients_normalized inn
                ON inn.ingredient_id = i.ingredient_id
            WHERE i.is_allowed = 1
            ORDER BY i.ingredient_id, inn.nutrient_key
            """
        )

        rows = cur.fetchall()

    foods = {}

    for row in rows:
        ingredient_id = row["ingredient_id"]
        display_name = row["display_name"]
        food_key = make_food_key(display_name, ingredient_id)

        if food_key not in foods:
            foods[food_key] = {
                "name": display_name,
                "basis": row["basis"] or "per_100g",
                "energy_kcal": {"value": None, "unit": "kcal"},
                "nutrients": {},
            }

        nutrient_key = row["nutrient_key"]
        nutrient_obj = {
            "value": row["value"],
            "unit": row["unit"],
        }

        if nutrient_key == "energy_kcal":
            foods[food_key]["energy_kcal"] = nutrient_obj
        else:
            foods[food_key]["nutrients"][nutrient_key] = nutrient_obj

    return foods