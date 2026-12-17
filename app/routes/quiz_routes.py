import json

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from app.db import fetch_all, fetch_one
from app.routes.auth_routes import login_required
from app.services.quiz_service import (
    DIFFICULTY_LEVELS,
    persist_quiz_attempt,
    save_food_preference,
    save_meal_plan,
    select_quiz_questions,
)

quiz_bp = Blueprint("quiz", __name__, url_prefix="/quiz")
DRAFT_KEY = "citizen_quiz_draft"


def _draft_questions(user_id, draft_key, requested_difficulty):
    draft = session.get(draft_key)
    if not isinstance(draft, dict) or draft.get("user_id") != user_id:
        difficulty = requested_difficulty if requested_difficulty in DIFFICULTY_LEVELS else "Beginner"
        questions = select_quiz_questions(user_id, difficulty)
        if not questions:
            return [], None
        draft = {
            "user_id": user_id,
            "difficulty": difficulty,
            "question_ids": [question["question_id"] for question in questions],
            "answers": {},
        }
        session[draft_key] = draft
        return questions, draft
    questions = select_quiz_questions(
        user_id,
        draft.get("difficulty", "Beginner"),
        draft.get("question_ids"),
    )
    return questions, draft


def _answer_snapshot(questions, form):
    return {
        str(question["question_id"]): form.get(f"question_{question['question_id']}", "").strip()
        for question in questions
    }


def _analysis_for_attempt(result):
    positive_keys = {
        "breakfast_timing", "meal_regular", "fruit_daily", "vegetable_daily",
        "leafy_vegetables", "pulses", "whole_grains", "protein_source",
        "water", "home_cooking", "food_safety", "leftovers", "meal_planning",
    }
    negative_keys = {
        "breakfast_skip", "late_night", "outside_food", "packaged_snacks",
        "sugary_drinks", "fried_food", "screen_meals", "food_delivery",
    }
    strengths = []
    improvement = []
    for item in result["review"]:
        answer = item["selected"]
        if item["question_key"] in positive_keys and answer in {
            "Every day", "Most days", "Very confident", "Somewhat confident",
        }:
            strengths.append(item["question"])
        elif item["question_key"] in negative_keys and answer in {
            "Every day", "Most days", "Very confident", "Somewhat confident",
        }:
            improvement.append(item["question"])
        elif item["question_key"].startswith("awareness_") and answer == "Not sure yet":
            improvement.append(item["question"])
    percentage = result["percentage"]
    return {
        "level": (
            "Strong awareness" if percentage >= 80
            else "Developing awareness" if percentage >= 50
            else "Learning in progress"
        ) if result["total"] else "Personal habits survey",
        "percentage": percentage,
        "healthy": strengths[:5],
        "unhealthy": improvement[:5],
        "improvement": improvement[:5],
        "fruits": [],
        "vegetables": [],
    }


def _save_plan_and_preferences(user_id, result):
    preference = result["dietary_preference"]
    if preference not in ("Vegetarian", "Eggetarian", "Non-Vegetarian"):
        raise ValueError("Select a dietary preference before generating your meal plan.")
    save_food_preference(user_id, preference, result["answers"])

    planner_answers = dict(result["answers"])
    planner_answers.update({
        "vegetables": result["answers"].get("vegetable_daily", ""),
        "leafy": result["answers"].get("leafy_vegetables", ""),
        "fruits": result["answers"].get("fruit_daily", ""),
        "protein": result["answers"].get("protein_source", ""),
    })
    from app.routes.user_routes import _generate_seven_day_meal_plan

    recipes = fetch_all("SELECT * FROM recipes ORDER BY recipe_name")
    plan = _generate_seven_day_meal_plan(recipes, planner_answers, preference)
    stored_plan = []
    for day in plan:
        stored_day = {"day": day["day"]}
        for slot, recipe in day.items():
            if slot == "day":
                continue
            stored_day[slot] = {
                key: recipe.get(key)
                for key in (
                    "recipe_id", "recipe_name", "description", "image_url",
                    "ingredients", "preparation_method", "servings",
                    "preparation_time", "cooking_time", "meal_category",
                    "dietary_category", "plan_meal_category", "plan_meal_name",
                    "plan_dietary_type", "plan_food_type", "plan_servings",
                )
            }
        stored_plan.append(stored_day)
    save_meal_plan(user_id, result["attempt_id"], preference, stored_plan)


def _render_quiz(questions, difficulty, saved_answers=None):
    return render_template(
        "citizen/quiz.html",
        questions=questions,
        difficulty=difficulty,
        difficulty_levels=DIFFICULTY_LEVELS,
        saved_answers=saved_answers or {},
    )


@quiz_bp.route("/", methods=["GET", "POST"])
@login_required
def quiz():
    user_id = session["user_id"]
    if request.method == "POST":
        if request.form.get("action") == "start_new":
            session.pop(DRAFT_KEY, None)
            return redirect(
                url_for(
                    "quiz.quiz",
                    difficulty=request.form.get("difficulty", "Beginner"),
                )
            )
        questions, draft = _draft_questions(
            user_id,
            DRAFT_KEY,
            request.form.get("difficulty", "Beginner"),
        )
        if not questions or not draft:
            flash("The nutrition question bank is unavailable. Please try again later.", "danger")
            return redirect(url_for("user.dashboard"))
        if request.form.get("action") == "save_draft":
            draft["answers"] = _answer_snapshot(questions, request.form)
            session[DRAFT_KEY] = draft
            flash("Your quiz progress has been saved. Resume it from this page.", "success")
            return redirect(url_for("quiz.quiz"))
        try:
            result = persist_quiz_attempt(
                user_id,
                session.get("role_name", "Citizen"),
                draft["difficulty"],
                questions,
                request.form,
            )
        except ValueError as error:
            flash(str(error), "danger")
            return _render_quiz(
                questions,
                draft["difficulty"],
                _answer_snapshot(questions, request.form),
            )
        try:
            _save_plan_and_preferences(user_id, result)
            result["plan_generated"] = True
        except ValueError as error:
            flash(f"Quiz saved. A meal plan could not be generated: {error}", "warning")
            result["plan_generated"] = False
        result["analysis"] = _analysis_for_attempt(result)
        session["latest_quiz"] = result
        session.pop(DRAFT_KEY, None)
        flash("Quiz submitted.", "success")
        return redirect(url_for("quiz.results"))

    difficulty = request.args.get("difficulty", "Beginner")
    questions, draft = _draft_questions(user_id, DRAFT_KEY, difficulty)
    if not questions:
        flash("The nutrition question bank is unavailable. Please try again later.", "danger")
    return _render_quiz(
        questions,
        draft["difficulty"] if draft else difficulty,
        draft.get("answers") if draft else {},
    )


@quiz_bp.route("/submit", methods=["POST"])
@login_required
def submit():
    return quiz()


@quiz_bp.route("/results")
@login_required
def results():
    latest = session.get("latest_quiz")
    previous = fetch_all(
        """
        SELECT attempt_id, score, total_questions, score_percent, attempted_at,
               role_name, difficulty
        FROM quiz_attempts
        WHERE user_id=%s
        ORDER BY attempted_at DESC, attempt_id DESC
        LIMIT 20
        """,
        (session["user_id"],),
    )
    plan = fetch_one(
        """
        SELECT plan_id, dietary_preference, plan_json, created_at
        FROM meal_plan_records
        WHERE user_id=%s
        ORDER BY created_at DESC, plan_id DESC
        LIMIT 1
        """,
        (session["user_id"],),
    )
    if plan:
        plan["days"] = json.loads(plan.pop("plan_json"))
    return render_template(
        "citizen/quiz_results.html",
        latest=latest,
        previous=previous,
        meal_plan=plan,
    )
