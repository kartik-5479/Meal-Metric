import csv
import json
import math
import os
import re
import shutil
import sqlite3
import time
from datetime import datetime, timedelta
from difflib import get_close_matches
from urllib import error as url_error
from urllib import request as url_request

import flask
from werkzeug.security import check_password_hash, generate_password_hash

app = flask.Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "mealmetric-dev-secret-key")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
if os.environ.get("VERCEL") or os.environ.get("FLASK_ENV") == "production":
    app.config["SESSION_COOKIE_SECURE"] = True

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SOURCE_DB_PATH = os.path.join(BASE_DIR, "database.db")
CSV_PATH = os.path.join(BASE_DIR, "food_data.csv")

MAX_FAILED_ATTEMPTS = 5
LOCKOUT_SECONDS = 300
FAILED_LOGIN_TRACKER = {}


def resolve_db_path():
    if os.environ.get("VERCEL"):
        tmp_db = "/tmp/database.db"
        if not os.path.exists(tmp_db) and os.path.exists(SOURCE_DB_PATH):
            try:
                shutil.copy2(SOURCE_DB_PATH, tmp_db)
            except OSError:
                pass
        return tmp_db
    return SOURCE_DB_PATH


DB_PATH = resolve_db_path()

CLOUDFLARE_ACCOUNT_ID = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
CLOUDFLARE_API_TOKEN = os.environ.get("CLOUDFLARE_API_TOKEN", "").strip()
CLOUDFLARE_MODEL = os.environ.get(
    "CLOUDFLARE_MODEL", "@cf/meta/llama-3.3-70b-instruct-fp8-fast"
).strip()

COMMON_INGREDIENTS = {
    "apple": {"Food": "Apple", "Serving": "1 medium apple (182 g)", "Calories": 95},
    "banana": {"Food": "Banana", "Serving": "1 medium banana (118 g)", "Calories": 105},
    "egg": {"Food": "Egg", "Serving": "1 large egg (50 g)", "Calories": 78},
    "eggs": {"Food": "Egg", "Serving": "1 large egg (50 g)", "Calories": 78},
    "milk": {"Food": "Milk", "Serving": "1 cup (244 ml)", "Calories": 122},
    "curd": {"Food": "Curd", "Serving": "1/2 cup (122 g)", "Calories": 98},
    "yogurt": {"Food": "Yogurt", "Serving": "1 cup (245 g)", "Calories": 149},
    "oats": {"Food": "Oats", "Serving": "1/2 cup (40 g)", "Calories": 150},
    "almond": {"Food": "Almonds", "Serving": "10 almonds (12 g)", "Calories": 70},
    "almonds": {"Food": "Almonds", "Serving": "10 almonds (12 g)", "Calories": 70},
    "peanut butter": {"Food": "Peanut Butter", "Serving": "1 tbsp (16 g)", "Calories": 94},
    "honey": {"Food": "Honey", "Serving": "1 tsp (7 g)", "Calories": 21},
    "chicken": {"Food": "Chicken Breast", "Serving": "1 piece (71 g)", "Calories": 116},
    "paneer": {"Food": "Paneer", "Serving": "1/2 cup (80 g)", "Calories": 220},
    "rice": {"Food": "Rice", "Serving": "1 cup (195 g)", "Calories": 206},
    "black rice": {"Food": "Black Rice", "Serving": "1 cup cooked (195 g)", "Calories": 205},
    "roti": {"Food": "Whole Wheat Roti", "Serving": "1 medium roti (40 g)", "Calories": 110},
    "dal": {"Food": "Cooked Lentils (Dal)", "Serving": "1/2 cup (100 g)", "Calories": 115},
    "potato": {"Food": "Boiled Potato", "Serving": "1 medium potato (150 g)", "Calories": 130},
    "onion": {"Food": "Onion", "Serving": "1 medium onion (110 g)", "Calories": 44},
    "tomato": {"Food": "Tomato", "Serving": "1 medium tomato (123 g)", "Calories": 22},
    "spinach": {"Food": "Spinach", "Serving": "1 cup cooked (180 g)", "Calories": 41},
    "broccoli": {"Food": "Broccoli", "Serving": "1 cup chopped (91 g)", "Calories": 31},
}

VALID_RECIPE_MEAL_TYPES = {"breakfast", "lunch", "dinner", "snack"}
VALID_RECIPE_GOALS = {"lose", "maintain", "gain"}
RECIPE_SAMPLE_INGREDIENTS = "rice, roti, dal, eggs, paneer, curd, oats, or banana"
RECIPE_ALIASES = {
    "brocoli": "broccoli",
    "brown rice": "rice",
    "chapati": "roti",
    "dahi": "curd",
    "lentil": "dal",
    "lentils": "dal",
    "oat": "oats",
    "peanuts": "peanut butter",
    "yougurt": "yogurt",
}

PLAN_MEAL_OPTIONS = {
    "lose": {
        "Breakfast": ["oats", "yogurt", "egg", "curd"],
        "Lunch": ["dal", "roti", "chicken", "broccoli", "curd"],
        "Dinner": ["chicken", "spinach", "dal", "curd"],
        "Snack": ["apple", "yogurt", "almonds"],
    },
    "maintain": {
        "Breakfast": ["oats", "milk", "banana", "egg"],
        "Lunch": ["rice", "dal", "roti", "curd", "broccoli"],
        "Dinner": ["roti", "chicken", "spinach", "curd"],
        "Snack": ["banana", "milk", "almonds"],
    },
    "gain": {
        "Breakfast": ["oats", "milk", "peanut butter", "banana", "egg"],
        "Lunch": ["rice", "paneer", "dal", "curd", "potato"],
        "Dinner": ["rice", "chicken", "paneer", "curd"],
        "Snack": ["milk", "peanut butter", "banana", "almonds"],
    },
}

PLAN_GOAL_TIPS = {
    "lose": "ML calorie-deficit optimizer: prioritizes high-satiety protein and fiber within a controlled daily target.",
    "maintain": "ML balanced optimizer: aligns carbs, protein, and micronutrients close to your maintenance intake.",
    "gain": "ML surplus optimizer: selects calorie-dense staples and multi-portion pairings to hit a steady surplus.",
}


def load_food_records():
    records = []
    if not os.path.exists(CSV_PATH):
        return records

    with open(CSV_PATH, mode="r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for raw_row in reader:
            cleaned = {
                str(k).strip(): (str(v).strip() if v is not None else "")
                for k, v in raw_row.items()
                if k
            }
            food_name = cleaned.get("Food", "").strip()
            if not food_name:
                continue
            cal_raw = re.sub(
                r"cal", "", cleaned.get("Calories", "0"), flags=re.IGNORECASE
            ).strip()
            try:
                calories = int(float(cal_raw))
            except ValueError:
                calories = 0
            serving = cleaned.get("Serving", "1 serving").strip() or "1 serving"
            records.append(
                {
                    "Food": food_name,
                    "food_key": food_name.lower(),
                    "Serving": serving,
                    "Calories": max(calories, 0),
                }
            )
    return records


FOOD_RECORDS = load_food_records()
FOOD_KEYS = [row["food_key"] for row in FOOD_RECORDS]


def get_db_connection():
    parent_dir = os.path.dirname(DB_PATH)
    if parent_dir and not os.path.exists(parent_dir):
        os.makedirs(parent_dir, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db_connection()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS food_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            food TEXT NOT NULL,
            calories INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            created_at TEXT
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL,
            created_at TEXT
        )
        """
    )
    columns = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(food_log)").fetchall()
    }
    if "user_id" not in columns:
        conn.execute("ALTER TABLE food_log ADD COLUMN user_id INTEGER")
    if "created_at" not in columns:
        conn.execute("ALTER TABLE food_log ADD COLUMN created_at TEXT")
    user_cols = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(users)").fetchall()
    }
    if "created_at" not in user_cols:
        conn.execute("ALTER TABLE users ADD COLUMN created_at TEXT")
    conn.execute(
        "UPDATE food_log SET created_at = CURRENT_TIMESTAMP WHERE created_at IS NULL"
    )
    conn.commit()
    conn.close()


def is_valid_email(email):
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email))


def normalize_meal_timestamp(raw_date):
    now = datetime.now()
    if not raw_date:
        return now.strftime("%Y-%m-%d %H:%M:%S")
    text = str(raw_date).strip()
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", text):
        return None
    try:
        parsed = datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        return None
    combined = parsed.replace(
        hour=now.hour, minute=now.minute, second=now.second
    )
    return combined.strftime("%Y-%m-%d %H:%M:%S")


def get_lockout_remaining(email):
    entry = FAILED_LOGIN_TRACKER.get(email)
    if not entry:
        return 0
    locked_until = entry.get("locked_until", 0)
    now = time.time()
    if locked_until > now:
        return int(math.ceil(locked_until - now))
    if locked_until and locked_until <= now:
        FAILED_LOGIN_TRACKER.pop(email, None)
    return 0


def record_failed_login(email):
    now = time.time()
    entry = FAILED_LOGIN_TRACKER.get(email, {"count": 0, "locked_until": 0})
    entry["count"] = int(entry.get("count", 0)) + 1
    if entry["count"] >= MAX_FAILED_ATTEMPTS:
        entry["locked_until"] = now + LOCKOUT_SECONDS
        entry["count"] = 0
    FAILED_LOGIN_TRACKER[email] = entry


def clear_failed_login(email):
    FAILED_LOGIN_TRACKER.pop(email, None)


def build_analytics(user_id):
    conn = get_db_connection()
    now = datetime.now()
    today_str = now.strftime("%Y-%m-%d")
    yesterday_str = (now - timedelta(days=1)).strftime("%Y-%m-%d")
    week_start_str = (now - timedelta(days=6)).strftime("%Y-%m-%d")

    daily_rows = conn.execute(
        """
        SELECT substr(created_at, 1, 10) AS log_date, SUM(calories) AS total
        FROM food_log
        WHERE user_id = ?
        GROUP BY substr(created_at, 1, 10)
        ORDER BY log_date DESC
        LIMIT 7
        """,
        (user_id,),
    ).fetchall()

    today_row = conn.execute(
        """
        SELECT COALESCE(SUM(calories), 0) AS total
        FROM food_log
        WHERE user_id = ? AND substr(created_at, 1, 10) = ?
        """,
        (user_id, today_str),
    ).fetchone()

    yesterday_row = conn.execute(
        """
        SELECT COALESCE(SUM(calories), 0) AS total
        FROM food_log
        WHERE user_id = ? AND substr(created_at, 1, 10) = ?
        """,
        (user_id, yesterday_str),
    ).fetchone()

    week_row = conn.execute(
        """
        SELECT COALESCE(SUM(calories), 0) AS total
        FROM food_log
        WHERE user_id = ? AND substr(created_at, 1, 10) >= ?
        """,
        (user_id, week_start_str),
    ).fetchone()

    summary = conn.execute(
        """
        SELECT
            COUNT(*) AS total_entries,
            COALESCE(SUM(calories), 0) AS total_calories,
            COALESCE(AVG(calories), 0) AS avg_calories
        FROM food_log
        WHERE user_id = ?
        """,
        (user_id,),
    ).fetchone()
    conn.close()

    daily_data = [
        {"date": row["log_date"], "total": int(row["total"] or 0)}
        for row in reversed(daily_rows)
    ]
    today_calories = int(today_row["total"] or 0)
    yesterday_calories = int(yesterday_row["total"] or 0)
    last_7_days_calories = int(week_row["total"] or 0)

    return {
        "daily_data": daily_data,
        "summary": {
            "total_entries": int(summary["total_entries"] or 0),
            "total_calories": int(summary["total_calories"] or 0),
            "today_calories": today_calories,
            "yesterday_calories": yesterday_calories,
            "last_7_days_calories": last_7_days_calories,
            "avg_calories": int(round(summary["avg_calories"] or 0)),
            "active_days": len(daily_data),
            "best_day": max((item["total"] for item in daily_data), default=0),
        },
    }


def calculate_daily_calories(age, gender, weight, height, activity, goal):
    if gender == "male":
        bmr = 10 * weight + 6.25 * height - 5 * age + 5
    else:
        bmr = 10 * weight + 6.25 * height - 5 * age - 161

    activity_factors = {
        "sedentary": 1.2,
        "light": 1.375,
        "moderate": 1.55,
        "active": 1.725,
    }
    total_calories = bmr * activity_factors.get(activity, 1.2)

    goal_adjustments = {
        "lose": -400,
        "maintain": 0,
        "gain": 300,
    }
    total_calories += goal_adjustments.get(goal, 0)

    return max(int(round(total_calories)), 1200)


def lookup_food_item(term):
    cleaned = term.strip().lower()
    if not cleaned:
        return None

    if cleaned in RECIPE_ALIASES:
        cleaned = RECIPE_ALIASES[cleaned]

    if cleaned in COMMON_INGREDIENTS:
        item = COMMON_INGREDIENTS[cleaned]
        return {
            "food": item["Food"],
            "serving": item["Serving"],
            "calories": int(item["Calories"]),
        }

    for row in FOOD_RECORDS:
        if row["food_key"] == cleaned:
            return {
                "food": row["Food"],
                "serving": row["Serving"],
                "calories": int(row["Calories"]),
            }

    pattern = re.compile(rf"\b{re.escape(cleaned)}\b", re.IGNORECASE)
    word_matches = [row for row in FOOD_RECORDS if pattern.search(row["food_key"])]
    if word_matches:
        best = min(word_matches, key=lambda r: r["Calories"])
        return {
            "food": best["Food"],
            "serving": best["Serving"],
            "calories": int(best["Calories"]),
        }

    close = get_close_matches(cleaned, FOOD_KEYS, n=1, cutoff=0.84)
    if close:
        for row in FOOD_RECORDS:
            if row["food_key"] == close[0]:
                return {
                    "food": row["Food"],
                    "serving": row["Serving"],
                    "calories": int(row["Calories"]),
                }

    return None


def ml_optimize_meal_portions(base_items, meal_target, goal):
    if not base_items:
        return [], 0

    candidates = base_items[:4]
    portion_choices = [range(1, 4) for _ in candidates]

    best_portions = [1] * len(candidates)
    best_score = float("inf")

    def backtrack(idx, current_portions):
        nonlocal best_portions, best_score
        if idx == len(candidates):
            total_cal = sum(
                candidates[i]["calories"] * current_portions[i]
                for i in range(len(candidates))
            )
            rel_error = abs(total_cal - meal_target) / max(meal_target, 1)
            bound_penalty = 0.0
            if total_cal < meal_target * 0.8:
                bound_penalty = 0.15 * (
                    (meal_target * 0.8 - total_cal) / max(meal_target, 1)
                )
            elif total_cal > meal_target * 1.18:
                bound_penalty = 0.2 * (
                    (total_cal - meal_target * 1.18) / max(meal_target, 1)
                )

            extra_portions_penalty = 0.02 * sum(max(0, p - 1) for p in current_portions)
            if goal == "gain":
                extra_portions_penalty *= 0.5

            score = (rel_error ** 2) + bound_penalty + extra_portions_penalty
            if score < best_score:
                best_score = score
                best_portions = list(current_portions)
            return

        for p in portion_choices[idx]:
            current_portions.append(p)
            backtrack(idx + 1, current_portions)
            current_portions.pop()

    backtrack(0, [])

    optimized_items = []
    for item, portions in zip(candidates, best_portions):
        optimized_items.append(
            {
                "food": item["food"],
                "serving": item["serving"],
                "calories": item["calories"],
                "portions": portions,
                "total_calories": item["calories"] * portions,
            }
        )

    meal_total = sum(x["total_calories"] for x in optimized_items)
    match_pct = max(
        0,
        min(
            100,
            int(
                round(
                    (
                        1
                        - min(
                            1.0,
                            abs(meal_total - meal_target) / max(meal_target, 1),
                        )
                    )
                    * 100
                )
            ),
        ),
    )
    return optimized_items, match_pct


def build_meal_plan(target_calories, goal):
    meal_distribution = {
        "lose": [
            ("Breakfast", 0.28),
            ("Lunch", 0.36),
            ("Dinner", 0.28),
            ("Snack", 0.08),
        ],
        "maintain": [
            ("Breakfast", 0.25),
            ("Lunch", 0.35),
            ("Dinner", 0.30),
            ("Snack", 0.10),
        ],
        "gain": [
            ("Breakfast", 0.27),
            ("Lunch", 0.34),
            ("Dinner", 0.29),
            ("Snack", 0.10),
        ],
    }.get(
        goal,
        [
            ("Breakfast", 0.25),
            ("Lunch", 0.35),
            ("Dinner", 0.30),
            ("Snack", 0.10),
        ],
    )

    suggestions = []
    overall_matches = []

    for meal_name, ratio in meal_distribution:
        meal_target = int(round(target_calories * ratio))
        raw_foods = [
            lookup_food_item(term)
            for term in PLAN_MEAL_OPTIONS.get(goal, PLAN_MEAL_OPTIONS["maintain"])[
                meal_name
            ]
        ]
        valid_foods = [f for f in raw_foods if f]
        items, match_pct = ml_optimize_meal_portions(valid_foods, meal_target, goal)
        overall_matches.append(match_pct)
        meal_total = sum(item["total_calories"] for item in items)

        suggestions.append(
            {
                "meal": meal_name,
                "target": meal_target,
                "food": ", ".join(item["food"] for item in items),
                "serving": " + ".join(
                    f"{item['portions']} x {item['serving']}"
                    if item["portions"] > 1
                    else item["serving"]
                    for item in items
                ),
                "calories": meal_total,
                "match_score": match_pct,
                "items": items,
                "gap": meal_total - meal_target,
                "tip": PLAN_GOAL_TIPS.get(goal, PLAN_GOAL_TIPS["maintain"]),
            }
        )

    avg_match = (
        int(round(sum(overall_matches) / len(overall_matches)))
        if overall_matches
        else 90
    )
    return suggestions, avg_match


def parse_ingredient_terms(raw_text):
    cleaned = re.sub(r"[^a-zA-Z0-9,\s+/&-]", " ", raw_text.lower()).replace(
        "&", " and "
    )
    parts = re.split(r"\s*(?:,|\+|/|\band\b|\bwith\b)\s*", cleaned)
    terms = []
    for part in parts:
        token = re.sub(
            r"\b(fresh|raw|cooked|boiled|grilled|roasted|fried|chopped|sliced|home|homemade)\b",
            " ",
            part,
        )
        token = re.sub(r"\s+", " ", token).strip()
        if token:
            terms.append(token)
    return terms


def _extract_json_block(text):
    if not text:
        return None
    cleaned = text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned, re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            return json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError:
            return None
    return None


def call_cloudflare_recipe_ai(ingredients_text, meal_type, goal, matched_foods):
    if not CLOUDFLARE_ACCOUNT_ID or not CLOUDFLARE_API_TOKEN:
        return None

    endpoint = (
        f"https://api.cloudflare.com/client/v4/accounts/{CLOUDFLARE_ACCOUNT_ID}"
        f"/ai/run/{CLOUDFLARE_MODEL}"
    )

    known_summary = ", ".join(
        f"{item['food']} ({item['serving']}, ~{item['calories']} cal)"
        for item in matched_foods
    )

    system_prompt = (
        "You are a practical home-cooking nutrition assistant. "
        "Create a simple, realistic recipe using everyday household ingredients commonly kept at home "
        "(such as roti/atta, rice, dal/lentils, eggs, paneer, curd/yogurt, onion, tomato, potato, basic spices, oil). "
        "Respond ONLY with valid JSON in this exact format: "
        '{"name": "Recipe Title", "prep_time": "15 min", "tip": "Short goal tip", '
        '"ingredients": [{"name": "Ingredient", "amount": "1 cup", "calories": 120}], '
        '"steps": ["Step 1", "Step 2", "Step 3"]}'
    )

    user_prompt = (
        f"Available ingredients: {ingredients_text}\n"
        f"Meal type: {meal_type}\n"
        f"Fitness goal: {goal}\n"
        f"Dataset calorie reference: {known_summary or 'Estimate normal home portion calories.'}"
    )

    payload = json.dumps(
        {
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "max_tokens": 500,
            "temperature": 0.5,
        }
    ).encode("utf-8")

    req = url_request.Request(
        endpoint,
        data=payload,
        headers={
            "Authorization": f"Bearer {CLOUDFLARE_API_TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "MealMetric/1.0",
        },
        method="POST",
    )

    try:
        with url_request.urlopen(req, timeout=15) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except (
        url_error.URLError,
        url_error.HTTPError,
        TimeoutError,
        json.JSONDecodeError,
        OSError,
    ):
        return None

    if not isinstance(body, dict) or not body.get("success"):
        return None

    result = body.get("result") or {}
    raw_text = ""
    if isinstance(result, dict):
        if isinstance(result.get("response"), str):
            raw_text = result["response"]
        elif isinstance(result.get("choices"), list) and result["choices"]:
            msg = result["choices"][0].get("message") or {}
            raw_text = msg.get("content") or ""

    parsed = _extract_json_block(raw_text)
    if not isinstance(parsed, dict):
        return None

    raw_ingredients = parsed.get("ingredients")
    raw_steps = parsed.get("steps")
    if (
        not isinstance(raw_ingredients, list)
        or not raw_ingredients
        or not isinstance(raw_steps, list)
        or not raw_steps
    ):
        return None

    formatted_ingredients = []
    total_cal = 0
    for ing in raw_ingredients[:8]:
        if not isinstance(ing, dict):
            continue
        ing_name = str(ing.get("name") or ing.get("food") or "").strip()
        if not ing_name:
            continue
        serving_str = str(
            ing.get("amount") or ing.get("serving") or "1 home portion"
        ).strip()
        try:
            cal_val = max(0, int(float(ing.get("calories", 0))))
        except (TypeError, ValueError):
            cal_val = 0

        if cal_val == 0:
            csv_match = lookup_food_item(ing_name)
            if csv_match:
                cal_val = csv_match["calories"]
                if not serving_str or serving_str == "1 home portion":
                    serving_str = csv_match["serving"]

        total_cal += cal_val
        formatted_ingredients.append(
            {
                "food": ing_name.title(),
                "serving": serving_str,
                "calories": cal_val,
                "category": "home staple",
            }
        )

    formatted_steps = [
        str(step).strip() for step in raw_steps if str(step).strip()
    ][:6]
    if not formatted_ingredients or not formatted_steps:
        return None

    recipe_name = str(
        parsed.get("name") or f"Home {meal_type.title()} Recipe"
    ).strip()
    prep_time = str(parsed.get("prep_time") or "15-20 min").strip()
    tip = str(
        parsed.get("tip")
        or "Use everyday kitchen staples and keep oil measured to match your goal."
    ).strip()

    return {
        "name": recipe_name,
        "meal_type": meal_type.title(),
        "goal": goal.title(),
        "source": "Cloudflare Workers AI",
        "tip": tip,
        "prep_time": prep_time,
        "summary": f"Generated with Cloudflare Workers AI for {meal_type} ({goal} goal).",
        "estimated_calories": total_cal,
        "ingredients": formatted_ingredients,
        "steps": formatted_steps,
    }


def build_fallback_home_recipe(main_ingredient, meal_type, goal):
    terms = parse_ingredient_terms(main_ingredient)
    if not terms:
        return None

    matched = []
    seen = set()
    for term in terms:
        found = lookup_food_item(term)
        if found and found["food"].lower() not in seen:
            seen.add(found["food"].lower())
            matched.append(
                {
                    "food": found["food"],
                    "serving": found["serving"],
                    "calories": found["calories"],
                    "category": "home staple",
                }
            )
        else:
            matched.append(
                {
                    "food": term.title(),
                    "serving": "1 home portion",
                    "calories": 80,
                    "category": "home staple",
                }
            )

    goal_tips = {
        "lose": "Keep cooking oil minimal (1 tsp) and pair with veggies or curd for fullness.",
        "maintain": "Keep balanced home portions with protein, grains, and light seasoning.",
        "gain": "Add a side of roti/rice, curd, or nuts/milk to boost healthy calories.",
    }
    meal_labels = {
        "breakfast": "Morning Bowl",
        "lunch": "Home Thali / Lunch",
        "dinner": "Light Dinner",
        "snack": "Quick Kitchen Snack",
    }
    prep_times = {
        "breakfast": "10 min",
        "lunch": "20 min",
        "dinner": "20 min",
        "snack": "8 min",
    }

    primary_names = ", ".join(item["food"] for item in matched[:2])
    total_calories = sum(item["calories"] for item in matched)

    steps = [
        f"Prep your home ingredients ({', '.join(item['food'].lower() for item in matched)}) and keep basic spices ready.",
        f"Cook or assemble {primary_names.lower()} on medium heat with minimal oil, salt, and everyday kitchen spices.",
        f"Serve warm as a {meal_type} portion tailored to your {goal} goal.",
    ]

    return {
        "name": f"{primary_names} {meal_labels.get(meal_type, 'Home Recipe')}",
        "meal_type": meal_type.title(),
        "goal": goal.title(),
        "source": "Home Kitchen Guide",
        "tip": goal_tips.get(goal, goal_tips["maintain"]),
        "prep_time": prep_times.get(meal_type, "15 min"),
        "summary": "Add CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN to enable live Cloudflare Workers AI recipes.",
        "estimated_calories": total_calories,
        "ingredients": matched,
        "steps": steps,
    }


def generate_recipe(main_ingredient, meal_type, goal):
    terms = parse_ingredient_terms(main_ingredient)
    if not terms:
        return None

    matched_foods = []
    for term in terms:
        found = lookup_food_item(term)
        if found:
            matched_foods.append(found)

    ai_recipe = call_cloudflare_recipe_ai(
        main_ingredient, meal_type, goal, matched_foods
    )
    if ai_recipe:
        return ai_recipe

    return build_fallback_home_recipe(main_ingredient, meal_type, goal)


def calculate_bmi(weight, height_cm):
    height_m = height_cm / 100
    bmi = weight / (height_m * height_m)

    if bmi < 18.5:
        category = "Underweight"
        advice = "Increase calorie intake with balanced meals rich in protein and healthy fats."
    elif bmi < 25:
        category = "Normal"
        advice = "Maintain your current lifestyle with regular exercise and a balanced diet."
    elif bmi < 30:
        category = "Overweight"
        advice = "Focus on portion control, regular activity, and nutrient-dense foods."
    else:
        category = "Obese"
        advice = "Work on gradual weight reduction through a structured diet and exercise plan."

    return {
        "bmi": round(bmi, 1),
        "category": category,
        "advice": advice,
    }


def get_current_user():
    user_id = flask.session.get("user_id")
    if not user_id:
        return None

    conn = get_db_connection()
    user = conn.execute(
        "SELECT id, name, email FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    conn.close()
    if not user:
        flask.session.clear()
        return None
    return {
        "id": int(user["id"]),
        "name": str(user["name"]),
        "email": str(user["email"]),
    }


def require_login():
    user = get_current_user()
    if not user:
        return None, (flask.jsonify({"error": "Please login first."}), 401)
    return user, None


init_db()


@app.route("/api/health")
def api_health():
    return flask.jsonify({"status": "ok", "service": "MealMetric API"})


@app.route("/api/session")
def api_session():
    user = get_current_user()
    if not user:
        return flask.jsonify({"authenticated": False, "user": None})
    return flask.jsonify({"authenticated": True, "user": user})


@app.route("/api/dashboard")
def api_dashboard():
    user, auth_error = require_login()
    if auth_error:
        return auth_error
    assert user is not None

    user_id = user["id"]
    date_range = str(flask.request.args.get("range") or "all").strip().lower()
    now = datetime.now()
    today_str = now.strftime("%Y-%m-%d")
    yesterday_str = (now - timedelta(days=1)).strftime("%Y-%m-%d")
    week_start_str = (now - timedelta(days=6)).strftime("%Y-%m-%d")

    conn = get_db_connection()
    all_rows = conn.execute(
        "SELECT id, food, calories, created_at FROM food_log WHERE user_id = ? ORDER BY created_at DESC, id DESC",
        (user_id,),
    ).fetchall()
    conn.close()

    all_logs = [
        {
            "id": r["id"],
            "food": r["food"],
            "calories": int(r["calories"] or 0),
            "created_at": r["created_at"],
            "day": str(r["created_at"] or "")[:10],
        }
        for r in all_rows
    ]

    if date_range == "today":
        filtered_logs = [item for item in all_logs if item["day"] == today_str]
    elif date_range == "yesterday":
        filtered_logs = [item for item in all_logs if item["day"] == yesterday_str]
    elif date_range == "week":
        filtered_logs = [
            item for item in all_logs if item["day"] and item["day"] >= week_start_str
        ]
    else:
        date_range = "all"
        filtered_logs = all_logs

    total_all = sum(item["calories"] for item in all_logs)
    range_calories = sum(item["calories"] for item in filtered_logs)
    food_names = sorted({row["Food"] for row in FOOD_RECORDS if row["Food"]})
    analytics = build_analytics(user_id)

    return flask.jsonify(
        {
            "user": user,
            "range": date_range,
            "logs": filtered_logs,
            "range_calories": range_calories,
            "total_calories": total_all,
            "food_names": food_names,
            "analytics": analytics,
        }
    )


@app.route("/api/seed-history", methods=["POST"])
def api_seed_history():
    user, auth_error = require_login()
    if auth_error:
        return auth_error
    assert user is not None

    now = datetime.now()
    sample_entries = [
        ("Oats", 300, (now - timedelta(days=6)).strftime("%Y-%m-%d 08:30:00")),
        ("Whole Wheat Roti", 330, (now - timedelta(days=6)).strftime("%Y-%m-%d 13:15:00")),
        ("Banana", 105, (now - timedelta(days=4)).strftime("%Y-%m-%d 17:00:00")),
        ("Paneer", 220, (now - timedelta(days=4)).strftime("%Y-%m-%d 20:10:00")),
        ("Egg", 156, (now - timedelta(days=2)).strftime("%Y-%m-%d 09:00:00")),
        ("Rice", 412, (now - timedelta(days=2)).strftime("%Y-%m-%d 13:30:00")),
        ("Curd", 98, (now - timedelta(days=1)).strftime("%Y-%m-%d 14:00:00")),
        ("Chicken Breast", 232, (now - timedelta(days=1)).strftime("%Y-%m-%d 20:15:00")),
    ]

    conn = get_db_connection()
    for food_name, cal_val, ts in sample_entries:
        conn.execute(
            "INSERT INTO food_log (food, calories, user_id, created_at) VALUES (?, ?, ?, ?)",
            (food_name, cal_val, user["id"], ts),
        )
    conn.commit()
    conn.close()

    return flask.jsonify(
        {"message": "Added sample meal history across yesterday and last week."}
    )


@app.route("/api/foods")
def api_foods():
    food_names = sorted({row["Food"] for row in FOOD_RECORDS if row["Food"]})
    return flask.jsonify({"food_names": food_names})


@app.route("/signup", methods=["POST"])
@app.route("/api/signup", methods=["POST"])
def signup():
    payload = flask.request.get_json(silent=True) or flask.request.form
    name = str(payload.get("name") or "").strip()
    email = str(payload.get("email") or "").strip().lower()
    password = str(payload.get("password") or "")

    if not name or not email or not password:
        return flask.jsonify({"error": "All signup fields are required."}), 400

    if not is_valid_email(email):
        return flask.jsonify({"error": "Please enter a valid email address."}), 400

    if len(password) < 8:
        return (
            flask.jsonify(
                {"error": "Password must be at least 8 characters long."}
            ),
            400,
        )

    conn = get_db_connection()
    existing_user = conn.execute(
        "SELECT id FROM users WHERE email = ?",
        (email,),
    ).fetchone()

    if existing_user:
        conn.close()
        return (
            flask.jsonify({"error": "Email already exists. Please login."}),
            400,
        )

    cursor = conn.execute(
        "INSERT INTO users (name, email, password, created_at) VALUES (?, ?, ?, ?)",
        (
            name,
            email,
            generate_password_hash(password),
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        ),
    )
    conn.commit()
    user_id = cursor.lastrowid
    conn.close()

    flask.session.clear()
    flask.session["user_id"] = user_id
    return flask.jsonify(
        {
            "message": "Signup successful.",
            "user": {"id": user_id, "name": name, "email": email},
        }
    )


@app.route("/login", methods=["POST"])
@app.route("/api/login", methods=["POST"])
def login():
    payload = flask.request.get_json(silent=True) or flask.request.form
    email = str(payload.get("email") or "").strip().lower()
    password = str(payload.get("password") or "")

    if not email or not password:
        return (
            flask.jsonify({"error": "Email and password are required."}),
            400,
        )

    locked_for = get_lockout_remaining(email)
    if locked_for > 0:
        return (
            flask.jsonify(
                {
                    "error": f"Too many failed attempts. Try again in {locked_for}s."
                }
            ),
            429,
        )

    conn = get_db_connection()
    user = conn.execute(
        "SELECT * FROM users WHERE email = ?",
        (email,),
    ).fetchone()
    conn.close()

    if not user or not check_password_hash(user["password"], password):
        record_failed_login(email)
        return flask.jsonify({"error": "Invalid email or password."}), 400

    clear_failed_login(email)
    flask.session.clear()
    flask.session["user_id"] = user["id"]
    return flask.jsonify(
        {
            "message": f"Welcome back, {user['name']}.",
            "user": {
                "id": int(user["id"]),
                "name": str(user["name"]),
                "email": str(user["email"]),
            },
        }
    )


@app.route("/reset-password", methods=["POST"])
@app.route("/api/reset-password", methods=["POST"])
def reset_password():
    payload = flask.request.get_json(silent=True) or flask.request.form
    email = str(payload.get("email") or "").strip().lower()
    new_password = str(payload.get("new_password") or "")

    if not email or not new_password:
        return (
            flask.jsonify({"error": "Email and new password are required."}),
            400,
        )

    if not is_valid_email(email):
        return (
            flask.jsonify({"error": "Please enter a valid email address."}),
            400,
        )

    if len(new_password) < 8:
        return (
            flask.jsonify(
                {"error": "New password must be at least 8 characters long."}
            ),
            400,
        )

    conn = get_db_connection()
    user = conn.execute(
        "SELECT id FROM users WHERE email = ?",
        (email,),
    ).fetchone()
    if user:
        conn.execute(
            "UPDATE users SET password = ? WHERE id = ?",
            (generate_password_hash(new_password), user["id"]),
        )
        conn.commit()
    conn.close()

    clear_failed_login(email)
    return flask.jsonify(
        {
            "message": "If an account exists for that email, the password has been updated. You can now log in."
        }
    )


@app.route("/logout", methods=["POST"])
@app.route("/api/logout", methods=["POST"])
def logout():
    flask.session.clear()
    return flask.jsonify({"message": "Logged out successfully."})


@app.route("/add", methods=["POST"])
@app.route("/api/add", methods=["POST"])
def add():
    user, auth_error = require_login()
    if auth_error:
        return auth_error
    assert user is not None

    payload = flask.request.get_json(silent=True) or flask.request.form
    food = str(payload.get("food") or "").strip()
    calories_raw = str(payload.get("calories") or "0").strip()
    meal_date_raw = str(payload.get("meal_date") or "").strip()

    if not food:
        return flask.jsonify({"error": "Food name is required."}), 400

    try:
        calories = int(float(calories_raw))
    except ValueError:
        return flask.jsonify({"error": "Calories must be a number."}), 400

    if calories < 0:
        return flask.jsonify({"error": "Calories cannot be negative."}), 400

    timestamp = normalize_meal_timestamp(meal_date_raw)
    if not timestamp:
        return (
            flask.jsonify({"error": "Meal date must be in YYYY-MM-DD format."}),
            400,
        )

    conn = get_db_connection()
    cursor = conn.execute(
        "INSERT INTO food_log (food, calories, user_id, created_at) VALUES (?, ?, ?, ?)",
        (food, calories, user["id"], timestamp),
    )
    conn.commit()
    new_id = cursor.lastrowid
    conn.close()

    return flask.jsonify({"message": "Food added successfully.", "id": new_id})


@app.route("/get_calories")
@app.route("/api/get_calories")
def get_calories():
    food = str(flask.request.args.get("food_name") or "").strip().lower()
    if not food:
        return flask.jsonify({"calories": 0, "serving": ""})

    match = lookup_food_item(food)
    if not match:
        return flask.jsonify({"calories": 0, "serving": ""})

    return flask.jsonify(
        {"calories": int(match["calories"]), "serving": match["serving"]}
    )


@app.route("/delete/<int:item_id>", methods=["POST", "DELETE"])
@app.route("/api/delete/<int:item_id>", methods=["POST", "DELETE"])
def delete(item_id):
    user, auth_error = require_login()
    if auth_error:
        return auth_error
    assert user is not None

    conn = get_db_connection()
    conn.execute(
        "DELETE FROM food_log WHERE id = ? AND user_id = ?",
        (item_id, user["id"]),
    )
    conn.commit()
    conn.close()
    return flask.jsonify({"message": "Item deleted."})


@app.route("/plan", methods=["POST"])
@app.route("/api/plan", methods=["POST"])
def plan():
    user, auth_error = require_login()
    if auth_error:
        return auth_error
    assert user is not None

    data = flask.request.get_json(silent=True) or flask.request.form

    try:
        age = int(data.get("age", 0))
        weight = float(data.get("weight", 0))
        height = float(data.get("height", 0))
        gender = str(data.get("gender", "male")).strip().lower()
        activity = str(data.get("activity", "sedentary")).strip().lower()
        goal = str(data.get("goal", "maintain")).strip().lower()
    except (TypeError, ValueError):
        return flask.jsonify({"error": "Please enter valid details."}), 400

    if age <= 0 or weight <= 0 or height <= 0:
        return (
            flask.jsonify(
                {"error": "Age, weight and height must be greater than 0."}
            ),
            400,
        )

    if gender not in {"male", "female"}:
        return flask.jsonify({"error": "Please choose a valid gender."}), 400

    if activity not in {"sedentary", "light", "moderate", "active"}:
        return (
            flask.jsonify({"error": "Please choose a valid activity level."}),
            400,
        )

    if goal not in {"lose", "maintain", "gain"}:
        return flask.jsonify({"error": "Please choose a valid goal."}), 400

    target_calories = calculate_daily_calories(
        age, gender, weight, height, activity, goal
    )
    suggestions, avg_match = build_meal_plan(target_calories, goal)

    return flask.jsonify(
        {
            "target_calories": target_calories,
            "goal": goal,
            "ml_match_score": avg_match,
            "advice": PLAN_GOAL_TIPS.get(goal, PLAN_GOAL_TIPS["maintain"]),
            "meals": suggestions,
        }
    )


@app.route("/recipe", methods=["POST"])
@app.route("/api/recipe", methods=["POST"])
def recipe():
    user, auth_error = require_login()
    if auth_error:
        return auth_error
    assert user is not None

    data = flask.request.get_json(silent=True) or flask.request.form
    main_ingredient = str(data.get("ingredient") or "").strip()
    meal_type = str(data.get("meal_type") or "lunch").strip().lower()
    goal = str(data.get("goal") or "maintain").strip().lower()

    if not main_ingredient:
        return (
            flask.jsonify({"error": "Please enter home ingredients first."}),
            400,
        )

    if meal_type not in VALID_RECIPE_MEAL_TYPES:
        return flask.jsonify({"error": "Please choose a valid meal type."}), 400

    if goal not in VALID_RECIPE_GOALS:
        return flask.jsonify({"error": "Please choose a valid goal."}), 400

    recipe_data = generate_recipe(main_ingredient, meal_type, goal)
    if not recipe_data:
        return (
            flask.jsonify(
                {
                    "error": f"Could not generate recipe. Try {RECIPE_SAMPLE_INGREDIENTS}."
                }
            ),
            400,
        )

    return flask.jsonify(recipe_data)


@app.route("/bmi", methods=["POST"])
@app.route("/api/bmi", methods=["POST"])
def bmi():
    user, auth_error = require_login()
    if auth_error:
        return auth_error
    assert user is not None

    data = flask.request.get_json(silent=True) or flask.request.form

    try:
        weight = float(data.get("weight", 0))
        height = float(data.get("height", 0))
    except (TypeError, ValueError):
        return (
            flask.jsonify({"error": "Please enter valid weight and height."}),
            400,
        )

    if weight <= 0 or height <= 0:
        return (
            flask.jsonify({"error": "Weight and height must be greater than 0."}),
            400,
        )

    return flask.jsonify(calculate_bmi(weight, height))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True, use_reloader=False)
