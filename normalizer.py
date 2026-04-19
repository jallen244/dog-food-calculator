import sqlite3
import argparse
from pathlib import Path

TARGET_NUTRIENTS = [
    ("protein", "g"),
    ("arginine", "g"),
    ("histidine", "g"),
    ("isoleucine", "g"),
    ("leucine", "g"),
    ("lysine", "g"),
    ("methionine", "g"),
    ("cystine", "g"),
    ("phenylalanine", "g"),
    ("tyrosine", "g"),
    ("threonine", "g"),
    ("tryptophan", "g"),
    ("valine", "g"),
    ("fat", "g"),
    ("linoleic_acid", "g"),
    ("arachidonic_acid", "mg"),
    ("alpha_linolenic_acid", "g"),
    ("epa", "g"),
    ("dha", "g"),
    ("carbohydrate", "g"),
    ("calcium", "g"),
    ("phosphorus", "g"),
    ("potassium", "g"),
    ("sodium", "g"),
    ("chloride", "g"),
    ("magnesium", "g"),
    ("copper", "mg"),
    ("iodine", "mg"),
    ("iron", "mg"),
    ("manganese", "mg"),
    ("selenium_wet", "µg"),
    ("zinc", "mg"),
    ("vitamin_a", "IU"),
    ("vitamin_d", "IU"),
    ("vitamin_e", "IU"),
    ("vitamin_b1", "mg"),
    ("vitamin_b2", "mg"),
    ("vitamin_b5", "mg"),
    ("vitamin_b6", "mg"),
    ("vitamin_b12", "µg"),
    ("vitamin_b3", "mg"),
    ("vitamin_b9", "µg"),
    ("vitamin_b7", "µg"),
    ("choline", "mg"),
    ("vitamin_k", "µg"),
]

MAP = {
    "PROTEIN": "protein",
    "ARGININE": "arginine",
    "HISTIDINE": "histidine",
    "ISOLEUCINE": "isoleucine",
    "LEUCINE": "leucine",
    "LYSINE": "lysine",
    "METHIONINE": "methionine",
    "CYSTINE": "cystine",
    "PHENYLALANINE": "phenylalanine",
    "TYROSINE": "tyrosine",
    "THREONINE": "threonine",
    "TRYPTOPHAN": "tryptophan",
    "VALINE": "valine",
    "FAT (TOTAL LIPIDS)": "fat",
    "CARBOHYDRATE, TOTAL (BY DIFFERENCE)": "carbohydrate",
    "CALCIUM": "calcium",
    "PHOSPHORUS": "phosphorus",
    "POTASSIUM": "potassium",
    "SODIUM": "sodium",
    "MAGNESIUM": "magnesium",
    "COPPER": "copper",
    "IRON": "iron",
    "MANGANESE": "manganese",
    "SELENIUM": "selenium_wet",
    "ZINC": "zinc",
    "THIAMIN": "vitamin_b1",
    "RIBOFLAVIN": "vitamin_b2",
    "NIACIN (NICOTINIC ACID) PREFORMED": "vitamin_b3",
    "PANTOTHENIC ACID": "vitamin_b5",
    "VITAMIN B-6": "vitamin_b6",
    "VITAMIN B-12": "vitamin_b12",
    "TOTAL FOLACIN": "vitamin_b9",
    "BIOTIN": "vitamin_b7",
    "CHOLINE, TOTAL": "choline",
    "VITAMIN K": "vitamin_k",
    "FATTY ACIDS, POLYUNSATURATED, 18:2 C,C N-6,  LINOLEIC, OCTADECADIENOIC": "linoleic_acid",
    "FATTY ACIDS, POLYUNSATURATED, 18:2UNDIFFERENTIATED, LINOLEIC, OCTADECADIENOIC": "linoleic_acid",
    "FATTY ACIDS, POLYUNSATURATED, 20:4 N-6, ARACHIDONIC": "arachidonic_acid",
    "FATTY ACIDS, POLYUNSATURATED, 20:5 N-3, EICOSAPENTAENOIC (EPA)": "epa",
    "FATTY ACIDS, POLYUNSATURATED, 22:6 N-3, DOCOSAHEXAENOIC (DHA)": "dha",
    "FATTY ACIDS, POLYUNSATURATED, 18:3 C,C,C N-3  LINOLENIC, OCTADECATRIENOIC": "alpha_linolenic_acid",
    "FATTY ACIDS, POLYUNSATURATED, 18:3UNDIFFERENTIATED, LINOLENIC, OCTADECATRIENOIC": "alpha_linolenic_acid",
}

BASIS = "per_100g"


def normalize_name(name):
    if name is None:
        return ""
    return str(name).strip().upper()


def clean_number(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)

    s = str(v).strip()
    if s == "" or s.lower() in {"nan", "none", "null", "--"}:
        return None

    s = s.replace(",", "")
    try:
        return float(s)
    except ValueError:
        return None


def smart_round(v, places=6):
    if v is None:
        return None
    v = round(float(v), places)
    if float(v).is_integer():
        return int(v)
    return v


def mg_to_g(v):
    v = clean_number(v)
    return None if v is None else v / 1000.0


def ug_to_IU_A(v):
    v = clean_number(v)
    return None if v is None else v * 3.333333


def ug_to_IU_D(v):
    v = clean_number(v)
    return None if v is None else v * 40.0


def mg_to_IU_E(v):
    v = clean_number(v)
    return None if v is None else v * 1.49


def canonical_template():
    return {
        nutrient_key: {"value": None, "unit": unit}
        for nutrient_key, unit in TARGET_NUTRIENTS
    }


def apply_conversion(target_key, value):
    v = clean_number(value)

    if target_key in {"calcium", "phosphorus", "potassium", "sodium", "magnesium"}:
        v = mg_to_g(v)
    elif target_key == "arachidonic_acid":
        v = None if v is None else v * 1000.0

    return smart_round(v)


def fetch_source_rows(cur):
    cur.execute(
        """
        SELECT
            i.ingredient_id,
            i.food_code,
            i.display_name,
            n.nutrient_name,
            fn.value,
            fn.original_unit,
            n.unit AS nutrient_unit
        FROM ingredients i
        JOIN food_nutrients fn
            ON fn.food_code = i.food_code
        JOIN nutrients n
            ON n.nutrient_code = fn.nutrient_code
        WHERE i.is_allowed = 1
        ORDER BY i.ingredient_id, n.nutrient_name
        """
    )
    return cur.fetchall()


def build_foods(rows):
    foods = {}
    unmapped = set()

    for row in rows:
        ingredient_id = row["ingredient_id"]
        nutrient_name = normalize_name(row["nutrient_name"])
        value = row["value"]

        if ingredient_id not in foods:
            foods[ingredient_id] = {
                "name": row["display_name"],
                "basis": BASIS,
                "energy_kcal": {"value": None, "unit": "kcal"},
                "nutrients": canonical_template(),
            }

        food = foods[ingredient_id]

        if nutrient_name in MAP:
            target_key = MAP[nutrient_name]
            food["nutrients"][target_key]["value"] = apply_conversion(target_key, value)
            continue

        if nutrient_name == "ENERGY (KILOCALORIES)":
            food["energy_kcal"]["value"] = smart_round(clean_number(value), 3)
            continue

        if nutrient_name == "RETINOL":
            food["nutrients"]["vitamin_a"]["value"] = smart_round(ug_to_IU_A(value), 3)
            continue

        if nutrient_name == "VITAMIN D (D2 + D3)":
            food["nutrients"]["vitamin_d"]["value"] = smart_round(ug_to_IU_D(value), 3)
            continue

        if nutrient_name == "VITAMIN D (INTERNATIONAL UNITS)":
            food["nutrients"]["vitamin_d"]["value"] = smart_round(clean_number(value), 3)
            continue

        if nutrient_name == "ALPHA-TOCOPHEROL":
            food["nutrients"]["vitamin_e"]["value"] = smart_round(mg_to_IU_E(value), 3)
            continue

        unmapped.add(nutrient_name)

    return foods, sorted(unmapped)


def build_insert_rows(foods):
    rows_to_insert = []

    for ingredient_id, food in foods.items():
        rows_to_insert.append((
            ingredient_id,
            "energy_kcal",
            food["energy_kcal"]["value"],
            food["energy_kcal"]["unit"],
            food["basis"],
        ))

        for nutrient_key, nutrient_data in food["nutrients"].items():
            rows_to_insert.append((
                ingredient_id,
                nutrient_key,
                nutrient_data["value"],
                nutrient_data["unit"],
                food["basis"],
            ))

    return rows_to_insert


def rebuild_canonical_layer(db_path="data/ingredients.db"):
    db_path = str(Path(db_path).resolve())
    print(f"Using DB: {db_path}")

    with sqlite3.connect(db_path, timeout=15) as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        cur.execute("PRAGMA busy_timeout = 15000;")

        source_rows = fetch_source_rows(cur)
        print(f"Fetched source rows: {len(source_rows)}")

        foods, unmapped = build_foods(source_rows)
        print(f"Built canonical ingredient set: {len(foods)}")

        rows_to_insert = build_insert_rows(foods)
        print(f"Prepared canonical rows: {len(rows_to_insert)}")

        cur.execute("DELETE FROM ingredient_nutrients_normalized")

        cur.executemany(
            """
            INSERT INTO ingredient_nutrients_normalized
                (ingredient_id, nutrient_key, value, unit, basis)
            VALUES (?, ?, ?, ?, ?)
            """,
            rows_to_insert,
        )

        conn.commit()

        cur.execute("SELECT COUNT(*) FROM ingredient_nutrients_normalized")
        final_count = cur.fetchone()[0]
        print(f"Final row count: {final_count}")

        cur.execute("SELECT COUNT(*) FROM ingredients WHERE is_allowed = 1")
        ingredient_count = cur.fetchone()[0]
        expected = ingredient_count * (1 + len(TARGET_NUTRIENTS))
        print(f"Expected rows if complete: {expected}")

        cur.execute(
            """
            SELECT nutrient_key, COUNT(*) AS filled
            FROM ingredient_nutrients_normalized
            WHERE value IS NOT NULL
            GROUP BY nutrient_key
            ORDER BY filled DESC, nutrient_key
            """
        )
        filled_rows = cur.fetchall()

        print("\nFilled nutrient counts:")
        if filled_rows:
            for row in filled_rows:
                print(f"  {row['nutrient_key']}: {row['filled']}")
        else:
            print("  none")

        if unmapped:
            print("\nUnmapped nutrient names found in source data:")
            for name in unmapped:
                print(f"  - {name}")
        else:
            print("\nNo unmapped nutrient names found.")

        print("\nCanonical nutrient layer rebuilt.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default="data/ingredients.db", help="Path to SQLite database")
    args = parser.parse_args()
    rebuild_canonical_layer(args.db)


if __name__ == "__main__":
    main()