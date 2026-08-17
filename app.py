import os
import sqlite3
from pathlib import Path
import uuid
from functools import wraps

from flask import Flask, render_template, request, jsonify, session
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv

try:
    from groq import Groq
except ImportError:
    Groq = None


# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

app = Flask(__name__)

app.config["SECRET_KEY"] = os.getenv(
    "SECRET_KEY",
    "swasthya-development-secret"
)

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"


# ============================================================
# DATABASE STORAGE
# ============================================================

if os.getenv("VERCEL"):
    DB_PATH = Path("/tmp/healthsphere.db")
else:
    DB_PATH = BASE_DIR / "healthsphere.db"


# ============================================================
# IMAGE STORAGE
# ============================================================

if os.getenv("VERCEL"):
    # Vercel allows temporary writes under /tmp
    UPLOAD_FOLDER = Path("/tmp/swasthya_uploads")
else:
    # Local development
    UPLOAD_FOLDER = BASE_DIR / "static" / "uploads"


UPLOAD_FOLDER.mkdir(
    parents=True,
    exist_ok=True
)

ALLOWED_IMAGE_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".webp"
}


# ============================================================
# GROQ CONFIGURATION
# ============================================================

GROQ_API_KEY = os.getenv(
    "GROQ_API_KEY",
    ""
).strip()

GROQ_MODEL = os.getenv(
    "GROQ_MODEL",
    "openai/gpt-oss-20b"
).strip()

print("========================================")
print("GROQ CONFIGURATION")
print("API KEY LOADED:", bool(GROQ_API_KEY))
print("API KEY LENGTH:", len(GROQ_API_KEY))
print("MODEL:", GROQ_MODEL)
print("========================================")


# ============================================================
# DATABASE
# ============================================================

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():

    with get_db() as conn:

        conn.executescript("""
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT DEFAULT 'patient',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS profiles(
            user_id INTEGER PRIMARY KEY,
            age INTEGER DEFAULT 20,
            gender TEXT DEFAULT 'Prefer not to say',
            birthday TEXT DEFAULT '',
            height REAL DEFAULT 165,
            weight REAL DEFAULT 60,
            goal TEXT DEFAULT 'Maintain weight',
            activity TEXT DEFAULT 'Moderately active',
            water_goal INTEGER DEFAULT 2500,
            profile_picture TEXT DEFAULT '',
            FOREIGN KEY(user_id)
                REFERENCES users(id)
                ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS progress(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            calories INTEGER DEFAULT 0,
            protein REAL DEFAULT 0,
            water INTEGER DEFAULT 0,
            steps INTEGER DEFAULT 0,
            weight REAL DEFAULT 60,
            log_date TEXT DEFAULT CURRENT_DATE,
            FOREIGN KEY(user_id)
                REFERENCES users(id)
                ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS women_health(
            user_id INTEGER PRIMARY KEY,
            cycle_length INTEGER DEFAULT 28,
            last_period TEXT DEFAULT '',
            symptoms TEXT DEFAULT '',
            notes TEXT DEFAULT '',
            FOREIGN KEY(user_id)
                REFERENCES users(id)
                ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS family_members(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            relation TEXT NOT NULL,
            age INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id)
                REFERENCES users(id)
                ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS medicines(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            family_member_id INTEGER NOT NULL,
            medicine_name TEXT NOT NULL,
            dosage TEXT DEFAULT '',
            medicine_time TEXT DEFAULT '',
            instructions TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id)
                REFERENCES users(id)
                ON DELETE CASCADE,
            FOREIGN KEY(family_member_id)
                REFERENCES family_members(id)
                ON DELETE CASCADE
        );
        """)

        # ------------------------------------------------------
        # Upgrade older profiles table
        # ------------------------------------------------------

        profile_columns = {
            row[1]
            for row in conn.execute(
                "PRAGMA table_info(profiles)"
            ).fetchall()
        }

        if "birthday" not in profile_columns:
            conn.execute(
                "ALTER TABLE profiles "
                "ADD COLUMN birthday TEXT DEFAULT ''"
            )

        if "profile_picture" not in profile_columns:
            conn.execute(
                "ALTER TABLE profiles "
                "ADD COLUMN profile_picture TEXT DEFAULT ''"
            )

        # ------------------------------------------------------
        # Upgrade older medicines table
        # ------------------------------------------------------

        medicine_columns = {
            row[1]
            for row in conn.execute(
                "PRAGMA table_info(medicines)"
            ).fetchall()
        }

        if "instructions" not in medicine_columns:
            conn.execute(
                "ALTER TABLE medicines "
                "ADD COLUMN instructions TEXT DEFAULT ''"
            )


init_db()


# ============================================================
# AUTHENTICATION
# ============================================================

def login_required(fn):

    @wraps(fn)
    def wrapper(*args, **kwargs):

        if "user_id" not in session:
            return jsonify(
                ok=False,
                message="Please sign in first."
            ), 401

        return fn(*args, **kwargs)

    return wrapper


def current_user():

    uid = session.get("user_id")

    if not uid:
        return None

    with get_db() as conn:

        row = conn.execute(
            """
            SELECT
                id,
                name,
                email,
                role
            FROM users
            WHERE id=?
            """,
            (uid,)
        ).fetchone()

    return dict(row) if row else None


# ============================================================
# PROFILE HELPERS
# ============================================================

def get_profile(uid):

    with get_db() as conn:

        row = conn.execute(
            """
            SELECT *
            FROM profiles
            WHERE user_id=?
            """,
            (uid,)
        ).fetchone()

    return dict(row) if row else {}


def profile_prompt(profile):

    return f"""
Age: {profile.get('age', 'not provided')}
Gender: {profile.get('gender', 'not provided')}
Birthday: {profile.get('birthday', 'not provided')}
Height: {profile.get('height', 'not provided')} cm
Weight: {profile.get('weight', 'not provided')} kg
Goal: {profile.get('goal', 'not provided')}
Activity level: {profile.get('activity', 'not provided')}
Water goal: {profile.get('water_goal', 'not provided')} ml/day
"""


# ============================================================
# CALCULATIONS
# ============================================================

def targets(profile):

    weight = max(
        float(profile.get("weight", 60) or 60),
        1
    )

    height = max(
        float(profile.get("height", 165) or 165),
        1
    )

    age = max(
        int(profile.get("age", 20) or 20),
        1
    )

    activity = profile.get(
        "activity",
        "Moderately active"
    )

    goal = profile.get(
        "goal",
        "Maintain weight"
    )

    bmr = (
        10 * weight
        + 6.25 * height
        - 5 * age
        + 5
    )

    factors = {
        "Sedentary": 1.2,
        "Lightly active": 1.375,
        "Moderately active": 1.55,
        "Very active": 1.725
    }

    calories = bmr * factors.get(
        activity,
        1.55
    )

    if goal == "Lose weight":
        calories -= 300

    elif goal == "Gain weight":
        calories += 300

    protein = weight * (
        1.5 if goal == "Gain weight"
        else 1.2
    )

    bmi = weight / (
        (height / 100) ** 2
    )

    return {
        "calories": max(
            1200,
            round(calories)
        ),
        "protein": round(protein),
        "bmi": round(bmi, 1)
    }


# ============================================================
# GROQ AI
# ============================================================

# ============================================================
# GROQ AI
# ============================================================

# ============================================================
# GROQ AI
# ============================================================

def ai_text(prompt):

    if not GROQ_API_KEY:
        print("GROQ ERROR: API KEY NOT LOADED")
        return None

    if Groq is None:
        print("GROQ ERROR: groq package is not installed")
        return None

    try:

        client = Groq(
            api_key=GROQ_API_KEY
        )

        # ----------------------------------------------------
        # FIRST REQUEST
        # ----------------------------------------------------

        print("Calling Groq...")
        print("Model:", GROQ_MODEL)

        response = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are Swasthya+ AI, a practical wellness "
                        "assistant. Give a direct final answer only. "
                        "Do not diagnose diseases. "
                        "Do not prescribe medicines."
                    )
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.7,
            max_completion_tokens=1200,
            include_reasoning=False
        )

        message = response.choices[0].message
        text = message.content

        if text and text.strip():
            print("Groq response received successfully.")
            return text.strip()

        print("GROQ WARNING: Empty first response. Retrying...")

        # ----------------------------------------------------
        # SECOND REQUEST
        # ----------------------------------------------------

        retry_prompt = (
            prompt
            + "\n\nIMPORTANT: Return the final answer directly. "
              "Do not return an empty response."
        )

        retry_response = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are Swasthya+ AI. "
                        "Return only the useful final answer. "
                        "Be practical and concise."
                    )
                },
                {
                    "role": "user",
                    "content": retry_prompt
                }
            ],
            temperature=0.4,
            max_completion_tokens=1200,
            include_reasoning=False
        )

        retry_message = retry_response.choices[0].message
        retry_text = retry_message.content

        if retry_text and retry_text.strip():
            print("Groq retry response received successfully.")
            return retry_text.strip()

        print("GROQ ERROR: Empty response after retry.")
        print("GROQ DEBUG MESSAGE:", retry_message)

        return None

    except Exception as exc:

        print("=" * 70)
        print("GROQ API ERROR")
        print("Error type:", type(exc).__name__)
        print("Error message:", str(exc))
        print("=" * 70)

        return None
def require_ai():

    if not GROQ_API_KEY:
        return jsonify(
            ok=False,
            message="Groq API key is not configured."
        ), 500

    if Groq is None:
        return jsonify(
            ok=False,
            message="Groq package is not installed. Run: pip install groq"
        ), 500

    return None


# ============================================================
# HOME
# ============================================================

@app.get("/")
def home():
    return render_template("index.html")


# ============================================================
# REGISTER
# ============================================================

@app.post("/api/register")
def register():

    data = request.get_json(silent=True) or {}

    name = str(
        data.get("name", "")
    ).strip()

    email = str(
        data.get("email", "")
    ).strip().lower()

    password = str(
        data.get("password", "")
    )

    if not name or not email or not password:
        return jsonify(
            ok=False,
            message="Name, email and password are required."
        ), 400

    if len(password) < 6:
        return jsonify(
            ok=False,
            message="Password must contain at least 6 characters."
        ), 400

    try:

        with get_db() as conn:

            cursor = conn.execute(
                """
                INSERT INTO users
                (name, email, password)
                VALUES (?, ?, ?)
                """,
                (
                    name,
                    email,
                    generate_password_hash(password)
                )
            )

            uid = cursor.lastrowid

            conn.execute(
                """
                INSERT INTO profiles(user_id)
                VALUES(?)
                """,
                (uid,)
            )

            conn.execute(
                """
                INSERT INTO women_health(user_id)
                VALUES(?)
                """,
                (uid,)
            )

    except sqlite3.IntegrityError:

        return jsonify(
            ok=False,
            message="This email is already registered."
        ), 409

    session.clear()
    session["user_id"] = uid

    return jsonify(
        ok=True,
        message="Account created successfully!",
        user={
            "name": name,
            "email": email,
            "role": "patient"
        }
    )


# ============================================================
# LOGIN
# ============================================================

@app.post("/api/login")
def login():

    data = request.get_json(silent=True) or {}

    email = str(
        data.get("email", "")
    ).strip().lower()

    password = str(
        data.get("password", "")
    )

    with get_db() as conn:

        user = conn.execute(
            """
            SELECT *
            FROM users
            WHERE email=?
            """,
            (email,)
        ).fetchone()

    if not user or not check_password_hash(
        user["password"],
        password
    ):

        return jsonify(
            ok=False,
            message="Invalid email or password."
        ), 401

    session.clear()
    session["user_id"] = user["id"]

    return jsonify(
        ok=True,
        message="Login successful.",
        user={
            "name": user["name"],
            "email": user["email"],
            "role": user["role"]
        }
    )


# ============================================================
# LOGOUT
# ============================================================

@app.post("/api/logout")
def logout():

    session.clear()

    return jsonify(
        ok=True,
        message="Logged out successfully."
    )


# ============================================================
# ME
# ============================================================

@app.get("/api/me")
def me():

    user = current_user()

    if user:
        return jsonify(
            ok=True,
            user=user
        )

    return jsonify(
        ok=False,
        message="Not signed in."
    ), 401


# ============================================================
# DASHBOARD
# ============================================================

@app.get("/api/dashboard")
@login_required
def dashboard():

    uid = session["user_id"]

    profile = get_profile(uid)

    calculated_targets = targets(profile)

    with get_db() as conn:

        latest = conn.execute(
            """
            SELECT *
            FROM progress
            WHERE user_id=?
            ORDER BY id DESC
            LIMIT 1
            """,
            (uid,)
        ).fetchone()

        history = conn.execute(
            """
            SELECT
                log_date,
                calories,
                protein,
                water,
                steps,
                weight
            FROM progress
            WHERE user_id=?
            ORDER BY id DESC
            LIMIT 14
            """,
            (uid,)
        ).fetchall()

    if latest:

        latest = dict(latest)

    else:

        latest = {
            "calories": 0,
            "protein": 0,
            "water": 0,
            "steps": 0,
            "weight": profile.get("weight", 60)
        }

    return jsonify(
        ok=True,
        user=current_user(),
        profile=profile,
        targets=calculated_targets,
        latest=latest,
        history=[
            dict(item)
            for item in history
        ]
    )


# ============================================================
# PROFILE GET
# ============================================================

@app.get("/api/profile")
@login_required
def profile():

    return jsonify(
        ok=True,
        user=current_user(),
        profile=get_profile(
            session["user_id"]
        )
    )


# ============================================================
# PROFILE UPDATE
# ============================================================

@app.post("/api/profile")
@login_required
def update_profile():

    data = request.get_json(silent=True) or {}

    try:

        age = int(
            data.get("age", 20)
        )

        height = float(
            data.get("height", 165)
        )

        weight = float(
            data.get("weight", 60)
        )

        water_goal = int(
            data.get("water_goal", 2500)
        )

    except (TypeError, ValueError):

        return jsonify(
            ok=False,
            message="Please enter valid numeric values."
        ), 400

    gender = str(
        data.get(
            "gender",
            "Prefer not to say"
        )
    ).strip()

    birthday = str(
        data.get(
            "birthday",
            ""
        )
    ).strip()

    goal = str(
        data.get(
            "goal",
            "Maintain weight"
        )
    ).strip()

    activity = str(
        data.get(
            "activity",
            "Moderately active"
        )
    ).strip()

    name = str(
        data.get(
            "name",
            ""
        )
    ).strip()

    # Update user's name
    if name:

        with get_db() as conn:

            conn.execute(
                """
                UPDATE users
                SET name=?
                WHERE id=?
                """,
                (
                    name,
                    session["user_id"]
                )
            )

    # Update profile
    with get_db() as conn:

        conn.execute(
            """
            UPDATE profiles
            SET
                age=?,
                gender=?,
                birthday=?,
                height=?,
                weight=?,
                goal=?,
                activity=?,
                water_goal=?
            WHERE user_id=?
            """,
            (
                age,
                gender,
                birthday,
                height,
                weight,
                goal,
                activity,
                water_goal,
                session["user_id"]
            )
        )

    return jsonify(
        ok=True,
        message="Profile updated successfully.",
        user=current_user(),
        profile=get_profile(
            session["user_id"]
        )
    )


# ============================================================
# PROFILE PICTURE
# ============================================================

@app.post("/api/profile/picture")
@login_required
def upload_profile_picture():

    if "profile_picture" not in request.files:

        return jsonify(
            ok=False,
            message="No image was selected."
        ), 400

    file = request.files["profile_picture"]

    if not file.filename:

        return jsonify(
            ok=False,
            message="Please select an image."
        ), 400

    extension = Path(
        file.filename
    ).suffix.lower()

    if extension not in ALLOWED_IMAGE_EXTENSIONS:

        return jsonify(
            ok=False,
            message="Please upload PNG, JPG, JPEG or WEBP."
        ), 400

    filename = (
        f"user_{session['user_id']}_"
        f"{uuid.uuid4().hex}"
        f"{extension}"
    )

    filepath = UPLOAD_FOLDER / filename

    try:

        file.save(filepath)

    except OSError as exc:

        print("PROFILE IMAGE ERROR:", exc)

        return jsonify(
            ok=False,
            message="Profile picture could not be saved."
        ), 500

    image_url = (
        f"/static/uploads/{filename}"
    )

    with get_db() as conn:

        old = conn.execute(
            """
            SELECT profile_picture
            FROM profiles
            WHERE user_id=?
            """,
            (session["user_id"],)
        ).fetchone()

        old_picture = (
            old["profile_picture"]
            if old else ""
        )

        conn.execute(
            """
            UPDATE profiles
            SET profile_picture=?
            WHERE user_id=?
            """,
            (
                image_url,
                session["user_id"]
            )
        )

    # Delete previous uploaded picture
    # For local development this removes old files.
    # On Vercel /tmp is temporary.
    if old_picture and old_picture.startswith(
        "/static/uploads/"
    ):

        if os.getenv("VERCEL"):

            old_path = (
                UPLOAD_FOLDER /
                Path(old_picture).name
            )

        else:

            old_path = (
                BASE_DIR /
                old_picture.lstrip("/")
            )

        try:

            if old_path.exists():
                old_path.unlink()

        except OSError:
            pass

    return jsonify(
        ok=True,
        message="Profile picture updated.",
        profile_picture=image_url
    )


# ============================================================
# PROGRESS
# ============================================================

@app.post("/api/progress")
@login_required
def save_progress():

    data = request.get_json(silent=True) or {}

    uid = session["user_id"]

    profile = get_profile(uid)

    try:

        values = (
            uid,
            int(
                data.get(
                    "calories",
                    0
                )
            ),
            float(
                data.get(
                    "protein",
                    0
                )
            ),
            int(
                data.get(
                    "water",
                    0
                )
            ),
            int(
                data.get(
                    "steps",
                    0
                )
            ),
            float(
                data.get(
                    "weight",
                    profile.get("weight", 60)
                )
            )
        )

    except (TypeError, ValueError):

        return jsonify(
            ok=False,
            message="Enter valid progress values."
        ), 400

    with get_db() as conn:

        conn.execute(
            """
            INSERT INTO progress
            (
                user_id,
                calories,
                protein,
                water,
                steps,
                weight
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            values
        )

    return jsonify(
        ok=True,
        message="Today's progress saved."
    )


# ============================================================
# FEATURE 1
# PERSONALIZED NUTRITION AI
# ============================================================

@app.post("/api/nutrition")
@login_required
def nutrition():

    data = request.get_json(silent=True) or {}

    uid = session["user_id"]

    # Saved profile
    saved_profile = get_profile(uid)

    # Merge saved profile with page values
    merged = {
        **saved_profile,
        **{
            key: value
            for key, value in data.items()
            if value not in (None, "")
        }
    }

    # Numeric validation
    try:

        merged["age"] = int(
            merged.get(
                "age",
                20
            )
        )

        merged["weight"] = float(
            merged.get(
                "weight",
                60
            )
        )

        merged["height"] = float(
            merged.get(
                "height",
                165
            )
        )

    except (TypeError, ValueError):

        return jsonify(
            ok=False,
            message="Please enter valid age, height and weight."
        ), 400

    merged["gender"] = merged.get(
        "gender",
        "Prefer not to say"
    )

    merged["goal"] = merged.get(
        "goal",
        "Maintain weight"
    )

    merged["activity"] = merged.get(
        "activity",
        "Moderately active"
    )

    # Calculate personalized targets
    calculated = targets(merged)

    prompt = f"""
You are Swasthya+ AI, a personalized nutrition and wellness assistant.

USER PROFILE:
Age: {merged["age"]}
Gender: {merged["gender"]}
Height: {merged["height"]} cm
Weight: {merged["weight"]} kg
Goal: {merged["goal"]}
Activity level: {merged["activity"]}

CALCULATED TARGETS:
Calories: approximately {calculated["calories"]} kcal/day
Protein: approximately {calculated["protein"]} g/day
BMI: {calculated["bmi"]}

Create a genuinely personalized Indian-friendly daily nutrition plan.

The response MUST be different when the user's age, gender,
weight, height, goal or activity level changes.

Include:

1. Personalized calorie target
2. Personalized protein target
3. Breakfast
4. Morning snack
5. Lunch
6. Evening snack
7. Dinner
8. Hydration recommendation
9. Five practical personalized nutrition tips

Consider the user's goal and activity level when selecting foods.

Use common affordable Indian foods such as:
rice, roti, dal, vegetables, curd, paneer, eggs, fruits,
millets, oats, sprouts, nuts and legumes where appropriate.

Do not diagnose diseases.
Do not prescribe medicines.
Do not recommend extreme dieting.
Do not claim that this is medical treatment.

Clearly state that calorie and protein targets are estimates.

Keep the response practical and easy to follow.
"""

    answer = ai_text(prompt)

    if not answer:

        return jsonify(
            ok=False,
            message=(
                "Swasthya AI is temporarily unavailable. "
                "Please try again."
            )
        ), 502

    return jsonify(
        ok=True,
        analysis={
            "calories": calculated["calories"],
            "protein": calculated["protein"],
            "bmi": calculated["bmi"],
            "plan": answer
        },
        source="groq"
    )


# ============================================================
# FEATURE 2
# AI HEALTH ASSISTANT
# ============================================================

@app.post("/api/ai")
@login_required
def ai_health():

    ai_error = require_ai()

    if ai_error:
        return ai_error

    data = request.get_json(silent=True) or {}

    question = str(
        data.get(
            "question",
            ""
        )
    ).strip()

    if not question:

        return jsonify(
            ok=False,
            message="Please enter a question or symptom."
        ), 400

    profile = get_profile(
        session["user_id"]
    )

    prompt = f"""
You are Swasthya+ AI Health Assistant.

USER PROFILE:
{profile_prompt(profile)}

USER'S CURRENT QUESTION:
{question}

Answer THIS specific question.
Do not give a generic wellness paragraph.

Give:

1. What the symptom/question could generally relate to
2. Safe general steps appropriate to the situation
3. What the user should monitor
4. When professional medical care is appropriate
5. Emergency warning signs if relevant

Use the user's profile only when relevant.

Do not diagnose.
Do not prescribe medicines.
Do not tell the user to start, stop or change prescribed medicine.

If the question is about lifestyle, sleep, hydration, stress,
fitness or nutrition, give practical personalized guidance.
"""

    answer = ai_text(prompt)

    if not answer:

        return jsonify(
            ok=False,
            message=(
                "Swasthya AI could not answer this question. "
                "Please try again."
            )
        ), 502

    return jsonify(
        ok=True,
        source="groq",
        response=answer,
        answer=answer
    )


# ============================================================
# FEATURE 3
# AI ANALYTICS INSIGHT
# ============================================================

@app.post("/api/analytics-ai")
@login_required
def analytics_ai():

    ai_error = require_ai()

    if ai_error:
        return ai_error

    uid = session["user_id"]

    profile = get_profile(uid)

    calculated = targets(profile)

    with get_db() as conn:

        rows = conn.execute(
            """
            SELECT
                calories,
                protein,
                water,
                steps,
                weight,
                log_date
            FROM progress
            WHERE user_id=?
            ORDER BY id DESC
            LIMIT 14
            """,
            (uid,)
        ).fetchall()

    history = [
        dict(row)
        for row in rows
    ]

    prompt = f"""
You are Swasthya+ Smart Analytics AI.

USER PROFILE:
{profile_prompt(profile)}

TARGETS:
Calories: {calculated["calories"]}
Protein: {calculated["protein"]}
BMI: {calculated["bmi"]}

RECENT PROGRESS:
{history}

Analyze the user's actual progress data.

Do NOT return generic advice.

Give:

1. Progress summary
2. Positive trends
3. Areas needing attention
4. Nutrition observation
5. Hydration observation
6. Activity/steps observation
7. Weight trend observation
8. Three personalized next steps

If there is insufficient history, explicitly say so.

Do not diagnose medical conditions.
"""

    answer = ai_text(prompt)

    if not answer:

        return jsonify(
            ok=False,
            message="Analytics AI could not generate an insight."
        ), 502

    return jsonify(
        ok=True,
        source="groq",
        insight=answer
    )


# ============================================================
# FEATURE 4
# WOMEN'S WELLNESS
# ============================================================

@app.post("/api/women")
@login_required
def save_women():

    data = request.get_json(silent=True) or {}

    try:

        cycle_length = int(
            data.get(
                "cycle_length",
                28
            )
        )

    except (TypeError, ValueError):

        return jsonify(
            ok=False,
            message="Cycle length must be a number."
        ), 400

    with get_db() as conn:

        conn.execute(
            """
            UPDATE women_health
            SET
                cycle_length=?,
                last_period=?,
                symptoms=?,
                notes=?
            WHERE user_id=?
            """,
            (
                cycle_length,
                str(
                    data.get(
                        "last_period",
                        ""
                    )
                ),
                str(
                    data.get(
                        "symptoms",
                        ""
                    )
                ),
                str(
                    data.get(
                        "notes",
                        ""
                    )
                ),
                session["user_id"]
            )
        )

    return jsonify(
        ok=True,
        message="Women's health details saved."
    )


@app.get("/api/women")
@login_required
def get_women():

    with get_db() as conn:

        row = conn.execute(
            """
            SELECT *
            FROM women_health
            WHERE user_id=?
            """,
            (session["user_id"],)
        ).fetchone()

    return jsonify(
        ok=True,
        data=dict(row) if row else {}
    )


@app.post("/api/women-ai")
@login_required
def women_ai():

    ai_error = require_ai()

    if ai_error:
        return ai_error

    data = request.get_json(silent=True) or {}

    profile = get_profile(
        session["user_id"]
    )

    cycle_length = data.get(
        "cycle_length",
        28
    )

    last_period = data.get(
        "last_period",
        "Not provided"
    )

    symptoms = data.get(
        "symptoms",
        "None reported"
    )

    notes = data.get(
        "notes",
        "None"
    )

    prompt = f"""
You are Swasthya+ Women's Wellness AI.

USER PROFILE:
{profile_prompt(profile)}

WOMEN'S WELLNESS DATA:

Cycle length:
{cycle_length} days

Last period:
{last_period}

Current symptoms:
{symptoms}

Additional notes:
{notes}

IMPORTANT:
Generate a NEW response based specifically on these values.

Do not use a fixed response.

Discuss only educational wellness topics such as:
- cycle tracking
- hydration
- nutrition
- sleep
- gentle movement
- self-care
- symptom tracking
- when to seek professional care

If symptoms are concerning, recommend professional medical evaluation.

Do not diagnose.
Do not assume pregnancy.
Do not prescribe medicine.
"""

    answer = ai_text(prompt)

    if not answer:

        return jsonify(
            ok=False,
            message="Women's Wellness AI could not generate a response."
        ), 502

    return jsonify(
        ok=True,
        source="groq",
        recommendations=answer
    )


# ============================================================
# FEATURE 5
# FAMILY
# ============================================================

@app.get("/api/family")
@login_required
def family():

    with get_db() as conn:

        rows = conn.execute(
            """
            SELECT *
            FROM family_members
            WHERE user_id=?
            ORDER BY id DESC
            """,
            (session["user_id"],)
        ).fetchall()

    return jsonify(
        ok=True,
        members=[
            dict(row)
            for row in rows
        ]
    )


@app.post("/api/family")
@login_required
def add_family():

    data = request.get_json(silent=True) or {}

    name = str(
        data.get(
            "name",
            ""
        )
    ).strip()

    relation = str(
        data.get(
            "relation",
            ""
        )
    ).strip()

    age = data.get("age")

    if not name or not relation:

        return jsonify(
            ok=False,
            message="Name and relation are required."
        ), 400

    with get_db() as conn:

        cursor = conn.execute(
            """
            INSERT INTO family_members
            (
                user_id,
                name,
                relation,
                age
            )
            VALUES(?,?,?,?)
            """,
            (
                session["user_id"],
                name,
                relation,
                int(age) if age else None
            )
        )

        member_id = cursor.lastrowid

    return jsonify(
        ok=True,
        message="Family member added.",
        member={
            "id": member_id,
            "name": name,
            "relation": relation,
            "age": age
        }
    )


# ============================================================
# MEDICINES
# ============================================================

@app.get("/api/medicines")
@login_required
def medicines():

    with get_db() as conn:

        rows = conn.execute(
            """
            SELECT
                m.id,
                m.family_member_id,
                m.medicine_name,
                m.dosage,
                m.medicine_time,
                m.instructions,
                f.name AS member_name
            FROM medicines m
            JOIN family_members f
                ON f.id = m.family_member_id
            WHERE m.user_id=?
            ORDER BY m.medicine_time
            """,
            (session["user_id"],)
        ).fetchall()

    return jsonify(
        ok=True,
        medicines=[
            dict(row)
            for row in rows
        ]
    )


@app.post("/api/medicines")
@login_required
def add_medicine():

    data = request.get_json(silent=True) or {}

    member_id = data.get(
        "member_id"
    )

    medicine_name = str(
        data.get(
            "medicine_name",
            ""
        )
    ).strip()

    if not member_id or not medicine_name:

        return jsonify(
            ok=False,
            message=(
                "Family member and medicine name "
                "are required."
            )
        ), 400

    with get_db() as conn:

        member = conn.execute(
            """
            SELECT id
            FROM family_members
            WHERE id=? AND user_id=?
            """,
            (
                member_id,
                session["user_id"]
            )
        ).fetchone()

        if not member:

            return jsonify(
                ok=False,
                message="Invalid family member."
            ), 400

        conn.execute(
            """
            INSERT INTO medicines
            (
                user_id,
                family_member_id,
                medicine_name,
                dosage,
                medicine_time,
                instructions
            )
            VALUES(?,?,?,?,?,?)
            """,
            (
                session["user_id"],
                member_id,
                medicine_name,
                str(
                    data.get(
                        "dosage",
                        ""
                    )
                ),
                str(
                    data.get(
                        "medicine_time",
                        ""
                    )
                ),
                str(
                    data.get(
                        "instructions",
                        ""
                    )
                )
            )
        )

    return jsonify(
        ok=True,
        message="Medicine reminder added."
    )


# ============================================================
# MEDICINE AI
# ============================================================

@app.post("/api/medicine-ai")
@login_required
def medicine_ai():

    ai_error = require_ai()

    if ai_error:
        return ai_error

    data = request.get_json(silent=True) or {}

    question = str(
        data.get(
            "question",
            ""
        )
    ).strip()

    if not question:

        question = (
            "How can I organize medicine reminders "
            "for family members?"
        )

    with get_db() as conn:

        medicines_data = conn.execute(
            """
            SELECT
                m.medicine_name,
                m.dosage,
                m.medicine_time,
                m.instructions,
                f.name,
                f.relation
            FROM medicines m
            JOIN family_members f
                ON f.id = m.family_member_id
            WHERE m.user_id=?
            """,
            (session["user_id"],)
        ).fetchall()

    prompt = f"""
You are Swasthya+ Medicine Organization AI.

USER REQUEST:
{question}

CURRENT FAMILY MEDICINE INFORMATION:
{[dict(row) for row in medicines_data]}

Help organize reminders and adherence.

You may suggest:
- alarm organization
- calendar reminders
- keeping medicines labeled
- tracking whether a dose was taken
- keeping medicines in original labeled containers
- questions to ask a pharmacist or doctor

Do NOT:
- choose medicine doses
- change doses
- prescribe medicines
- tell someone to start or stop prescribed medication
"""

    answer = ai_text(prompt)

    if not answer:

        return jsonify(
            ok=False,
            message="Medicine AI could not generate a response."
        ), 502

    return jsonify(
        ok=True,
        source="groq",
        response=answer
    )


# ============================================================
# FEATURE 6
# EXERCISE AI
# ============================================================

@app.post("/api/exercises-ai")
@login_required
def exercises_ai():

    ai_error = require_ai()

    if ai_error:
        return ai_error

    data = request.get_json(silent=True) or {}

    goal = str(
        data.get(
            "goal",
            "general wellness"
        )
    )

    profile = get_profile(
        session["user_id"]
    )

    prompt = f"""
You are Swasthya+ Gentle Exercise AI.

USER PROFILE:
{profile_prompt(profile)}

USER'S GOAL:
{goal}

Create a personalized beginner-friendly routine.

Include:

1. Warm-up
2. 4-6 simple exercises
3. Time/repetitions
4. Breathing guidance
5. Cooldown
6. Safety notes

Make the routine suitable for the user's profile and goal.

Do not claim exercise treats or cures disease.

Tell the user to stop if they experience unusual pain,
dizziness, chest discomfort or significant breathing difficulty.
"""

    answer = ai_text(prompt)

    if not answer:

        return jsonify(
            ok=False,
            message="Exercise AI could not generate a routine."
        ), 502

    return jsonify(
        ok=True,
        source="groq",
        recommendations=answer
    )


# ============================================================
# ERROR HANDLERS
# ============================================================

@app.errorhandler(404)
def not_found(error):

    if request.path.startswith("/api/"):

        return jsonify(
            ok=False,
            message="API endpoint not found."
        ), 404

    return "Page not found", 404


@app.errorhandler(500)
def server_error(error):

    print("SERVER ERROR:", error)

    if request.path.startswith("/api/"):

        return jsonify(
            ok=False,
            message="Internal server error."
        ), 500

    return "Internal server error", 500


# ============================================================
# RUN
# ============================================================

if __name__ == "__main__":

    print("=" * 60)
    print("SWASTHYA+ SERVER")
    print("=" * 60)
    print(
        "Groq installed:",
        Groq is not None
    )
    print(
        "Groq API key loaded:",
        bool(GROQ_API_KEY)
    )
    print(
        "Groq model:",
        GROQ_MODEL
    )
    print(
        "URL: http://127.0.0.1:5000"
    )
    print("=" * 60)

    app.run(
        debug=True,
        host="127.0.0.1",
        port=5000
    )