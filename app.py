
import streamlit as st
import ollama
import os
import json
import re
import random
from io import BytesIO
from datetime import datetime, date, timedelta
from xml.sax.saxutils import escape

from Scripts.supabase_client import render_auth, get_supabase_client, current_user_id

from pypdf import PdfReader

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    PageBreak
)

st.set_page_config(
    page_title="FlashcardGeniusAI",
    page_icon="🧠",
    layout="wide"
)


# --------------------------------------------------
# APP PREFERENCES
# --------------------------------------------------

if "app_theme" not in st.session_state:
    st.session_state.app_theme = "Dark"
if "default_difficulty" not in st.session_state:
    st.session_state.default_difficulty = "Medium"
if "default_card_count" not in st.session_state:
    st.session_state.default_card_count = 5


# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------


# --------------------------------------------------
# CUSTOM CSS - DARK / LIGHT THEME
# --------------------------------------------------

if st.session_state.app_theme == "Light":
    app_bg = "#f4f6fb"
    sidebar_bg = "#e8ecf7"
    text_color = "#1e293b"
    heading_color = "#6d28d9"
    card_bg = "#ffffff"
    card_border = "#cbd5e1"
    muted_color = "#475569"
else:
    app_bg = "#0b1020"
    sidebar_bg = "#111a30"
    text_color = "#e2e8f0"
    heading_color = "#a78bfa"
    card_bg = "#18233d"
    card_border = "#394867"
    muted_color = "#a5b4fc"

st.markdown(f"""
<style>
.stApp {{
    background-color: {app_bg};
    color: {text_color};
}}

[data-testid="stSidebar"] {{
    background-color: {sidebar_bg};
}}

h1, h2, h3 {{
    color: {heading_color};
}}

p, label, [data-testid="stMarkdownContainer"] {{
    color: {text_color};
}}

.stButton > button {{
    background: linear-gradient(90deg, #7c3aed, #2563eb);
    color: white;
    border: none;
    border-radius: 10px;
    padding: 10px 20px;
    font-weight: bold;
}}

.stButton > button:hover {{
    background: linear-gradient(90deg, #6d28d9, #1d4ed8);
    color: white;
}}

.flashcard {{
    background: {card_bg};
    border: 1px solid {card_border};
    border-radius: 15px;
    padding: 25px;
    margin: 12px 0;
}}

.stat-card {{
    background: {card_bg};
    border: 1px solid {card_border};
    border-radius: 12px;
    padding: 20px;
    text-align: center;
}}

.small-text {{
    color: {muted_color};
}}
</style>
""", unsafe_allow_html=True)

# --------------------------------------------------
# AUTHENTICATION GATE
# --------------------------------------------------

render_auth()
if not st.session_state.get("authenticated", False):
    st.stop()

supabase = get_supabase_client()
USER_ID = current_user_id()


# --------------------------------------------------
# SUPABASE DATABASE ACCESS
# --------------------------------------------------

TABLE_FLASHCARDS = "fcg_flashcards"
TABLE_HISTORY = "fcg_practice_history"
TABLE_MISTAKES = "fcg_mistake_notebook"


def _rows(table, order="id", descending=True):
    query = supabase.table(table).select("*").order(order, desc=descending)
    return query.execute().data or []


def save_flashcards(cards, topic, difficulty="Medium", category="General"):
    now = datetime.now().isoformat(timespec="seconds")
    records = []
    for card in cards:
        records.append({
            "user_id": USER_ID,
            "topic": topic,
            "question": card["question"],
            "answer": card["answer"],
            "created_at": now,
            "difficulty": card.get("difficulty", difficulty),
            "is_favorite": False,
            "category": card.get("category", category),
            "next_review": date.today().isoformat(),
            "interval_days": 0,
            "repetitions": 0,
            "last_reviewed": None,
        })
    if records:
        supabase.table(TABLE_FLASHCARDS).insert(records).execute()


def get_saved_flashcards():
    records = _rows(TABLE_FLASHCARDS)
    return [{
        "id": r["id"], "topic": r.get("topic", ""),
        "question": r.get("question", ""), "answer": r.get("answer", ""),
        "created_at": r.get("created_at", ""),
        "difficulty": r.get("difficulty") or "Medium",
        "is_favorite": bool(r.get("is_favorite")),
        "category": r.get("category") or "General",
        "next_review": r.get("next_review"),
        "interval_days": r.get("interval_days") or 0,
        "repetitions": r.get("repetitions") or 0,
        "last_reviewed": r.get("last_reviewed")
    } for r in records]


def update_flashcard(card_id, topic, question, answer, difficulty, category="General"):
    supabase.table(TABLE_FLASHCARDS).update({
        "topic": topic, "question": question, "answer": answer,
        "difficulty": difficulty, "category": category
    }).eq("id", card_id).eq("user_id", USER_ID).execute()


def toggle_flashcard_favorite(card_id, is_favorite):
    supabase.table(TABLE_FLASHCARDS).update({"is_favorite": bool(is_favorite)}).eq("id", card_id).eq("user_id", USER_ID).execute()


def record_flashcard_review(card_id, was_correct):
    response = (supabase.table(TABLE_FLASHCARDS).select("interval_days,repetitions")
                .eq("id", card_id).eq("user_id", USER_ID).limit(1).execute())
    if not response.data:
        return None
    row = response.data[0]
    interval_days = int(row.get("interval_days") or 0)
    repetitions = int(row.get("repetitions") or 0)
    if was_correct:
        next_interval = 1 if repetitions == 0 else (3 if repetitions == 1 else min(max(interval_days * 2, 7), 60))
        repetitions += 1
    else:
        next_interval, repetitions = 1, 0
    today = date.today()
    due_date = today + timedelta(days=next_interval)
    supabase.table(TABLE_FLASHCARDS).update({
        "interval_days": next_interval, "repetitions": repetitions,
        "last_reviewed": today.isoformat(), "next_review": due_date.isoformat()
    }).eq("id", card_id).eq("user_id", USER_ID).execute()
    return due_date.isoformat()


def get_due_flashcards():
    today = date.today().isoformat()
    response = (supabase.table(TABLE_FLASHCARDS).select("*")
                .or_(f"next_review.is.null,next_review.lte.{today}")
                .order("next_review").execute())
    return [{
        "id": r["id"], "topic": r.get("topic", ""),
        "question": r.get("question", ""), "answer": r.get("answer", ""),
        "created_at": r.get("created_at", ""),
        "difficulty": r.get("difficulty") or "Medium",
        "is_favorite": bool(r.get("is_favorite")),
        "category": r.get("category") or "General",
        "next_review": r.get("next_review"),
        "interval_days": r.get("interval_days") or 0,
        "repetitions": r.get("repetitions") or 0,
        "last_reviewed": r.get("last_reviewed")
    } for r in (response.data or [])]


def calculate_learning_streak(history):
    active_days = set()
    for row in history:
        try:
            value = row[4]
            active_days.add(datetime.fromisoformat(str(value).replace("Z", "+00:00")).date())
        except (TypeError, ValueError):
            continue
    if not active_days:
        return 0
    current = date.today() if date.today() in active_days else date.today() - timedelta(days=1)
    streak = 0
    while current in active_days:
        streak += 1
        current -= timedelta(days=1)
    return streak


def delete_flashcard(card_id):
    supabase.table(TABLE_FLASHCARDS).delete().eq("id", card_id).eq("user_id", USER_ID).execute()


def save_practice_history(topic, total, correct):
    accuracy = (correct / total) * 100 if total else 0
    supabase.table(TABLE_HISTORY).insert({
        "user_id": USER_ID, "topic": topic, "total_questions": total,
        "correct_answers": correct, "accuracy": accuracy,
        "completed_at": datetime.now().isoformat(timespec="seconds")
    }).execute()


def save_mistake(topic, question, correct_answer, user_answer, source):
    supabase.table(TABLE_MISTAKES).insert({
        "user_id": USER_ID, "topic": topic or "General", "question": question,
        "correct_answer": correct_answer, "user_answer": user_answer,
        "source": source, "created_at": datetime.now().isoformat(timespec="seconds"),
        "mastered": False
    }).execute()


def get_mistakes(include_mastered=True):
    query = supabase.table(TABLE_MISTAKES).select("*").order("id", desc=True)
    if not include_mastered:
        query = query.eq("mastered", False)
    rows = query.execute().data or []
    return [(r.get("id"), r.get("topic"), r.get("question"), r.get("correct_answer"),
             r.get("user_answer"), r.get("source"), r.get("created_at"), int(bool(r.get("mastered")))) for r in rows]


def update_mistake_status(mistake_id, mastered):
    supabase.table(TABLE_MISTAKES).update({"mastered": bool(mastered)}).eq("id", mistake_id).eq("user_id", USER_ID).execute()


def delete_mistake(mistake_id):
    supabase.table(TABLE_MISTAKES).delete().eq("id", mistake_id).eq("user_id", USER_ID).execute()


def get_practice_history():
    rows = _rows(TABLE_HISTORY)
    return [(r.get("topic"), r.get("total_questions"), r.get("correct_answers"),
             r.get("accuracy"), r.get("completed_at")) for r in rows]


# --------------------------------------------------
# SESSION STATE
# --------------------------------------------------

defaults = {
    "cards": [],
    "topic": "",
    "practice_index": 0,
    "score": 0,
    "answered": {},
    "practice_finished": False,
    "practice_saved": False,
    "answer_revealed": False,
    "practice_started": False,
    "practice_started_at": None,
    "practice_time_limit": 0,
    "practice_timed_out": False,
    "mcq_questions": [],
    "mcq_index": 0,
    "mcq_score": 0,
    "mcq_submitted": False,
    "mcq_finished": False,
    "mcq_saved": False,
    "mcq_selected_answer": None,
    "mcq_topic": "Multiple Choice Quiz",
    "flashcard_explanations": {}
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


# --------------------------------------------------
# OLLAMA FLASHCARD GENERATION
# --------------------------------------------------

def generate_flashcards(text, topic, number_of_cards, difficulty):

    prompt = f"""
You are an educational flashcard generator.

Create exactly {number_of_cards} useful flashcards based on the
following study material.

Topic: {topic}
Difficulty level: {difficulty}

Adjust the question complexity and answer depth to this level:
- Easy: basic definitions and simple recall.
- Medium: understanding and application.
- Hard: deeper reasoning, comparisons, and challenging concepts.

Study material:
{text}

Return ONLY valid JSON in this exact format:

{{
    "flashcards": [
        {{
            "question": "Question here",
            "answer": "Answer here"
        }}
    ]
}}

Rules:
- Generate exactly {number_of_cards} flashcards.
- Questions should be clear and educational.
- Answers should be short but informative.
- Do not repeat questions.
- Do not include markdown.
- Do not include text outside the JSON.
"""

    response = ollama.generate(
        model="qwen2.5:3b",
        prompt=prompt,
        options={
            "temperature": 0.3,
            "num_predict": 1200,
            "repeat_penalty": 1.2,
            "top_p": 0.8
        }
    )

    result = response["response"].strip()

    # Remove markdown code fences if the model adds them.
    result = re.sub(r"^```(?:json)?\s*", "", result)
    result = re.sub(r"\s*```$", "", result)

    # Extract the JSON object.
    start = result.find("{")
    end = result.rfind("}")

    if start == -1 or end == -1:
        raise ValueError("The AI did not return valid JSON.")

    data = json.loads(result[start:end + 1])

    cards = data.get("flashcards", [])

    if not isinstance(cards, list) or not cards:
        raise ValueError("No flashcards were generated.")

    cleaned_cards = []

    for card in cards:
        question = str(card.get("question", "")).strip()
        answer = str(card.get("answer", "")).strip()

        if question and answer:
            cleaned_cards.append({
                "question": question,
                "answer": answer,
                "difficulty": difficulty
            })

    if not cleaned_cards:
        raise ValueError("The generated flashcards were empty.")

    return cleaned_cards


def explain_flashcard(question, answer, topic="General"):
    """Generate a beginner-friendly explanation for one flashcard."""
    prompt = f"""You are a patient tutor. Explain this flashcard in simple, clear language.

Topic: {topic}
Question: {question}
Correct answer: {answer}

Write a concise explanation with these parts:
1. Meaning: explain the answer in easy words.
2. Example: give one short, relevant example.
3. Remember: give one useful takeaway.

Keep the explanation focused on the supplied answer. Do not change its meaning."""
    response = ollama.generate(
        model="qwen2.5:3b",
        prompt=prompt,
        options={"temperature": 0.4, "num_predict": 350, "repeat_penalty": 1.15}
    )
    explanation = str(response.get("response", "")).strip()
    if not explanation:
        raise ValueError("The AI returned an empty explanation.")
    return explanation


# --------------------------------------------------
# PDF TEXT EXTRACTION
# --------------------------------------------------

def extract_pdf_text(uploaded_file):

    reader = PdfReader(uploaded_file)

    pages_text = []

    for page in reader.pages:
        page_text = page.extract_text()

        if page_text:
            pages_text.append(page_text)

    return "\n".join(pages_text)


# --------------------------------------------------
# PDF GENERATION
# --------------------------------------------------

def create_flashcards_pdf(cards, topic):

    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=40,
        leftMargin=40,
        topMargin=40,
        bottomMargin=40
    )

    styles = getSampleStyleSheet()

    question_style = ParagraphStyle(
        "QuestionStyle",
        parent=styles["Heading3"],
        fontSize=12,
        leading=17,
        spaceAfter=8
    )

    answer_style = ParagraphStyle(
        "AnswerStyle",
        parent=styles["BodyText"],
        fontSize=10,
        leading=15
    )

    content = []

    safe_topic = escape(str(topic))

    content.append(
        Paragraph(
            f"Flashcards: {safe_topic}",
            styles["Title"]
        )
    )

    content.append(Spacer(1, 20))

    content.append(
        Paragraph(
            f"Total Flashcards: {len(cards)}",
            styles["Normal"]
        )
    )

    content.append(Spacer(1, 20))

    for index, card in enumerate(cards, start=1):

        question = escape(str(card.get("question", "")))
        answer = escape(str(card.get("answer", "")))

        content.append(
            Paragraph(
                f"Card {index}: {question}",
                question_style
            )
        )

        content.append(
            Paragraph(
                f"<b>Answer:</b> {answer}",
                answer_style
            )
        )

        if card.get("difficulty"):
            content.append(Paragraph(
                f"<b>Difficulty:</b> {escape(str(card.get('difficulty')))}",
                answer_style
            ))

        content.append(Spacer(1, 22))

    document.build(content)

    buffer.seek(0)

    return buffer


# --------------------------------------------------
# FLASHCARD IMPORT / EXPORT
# --------------------------------------------------

def export_flashcards_json(cards):
    """Return flashcards as a portable JSON backup."""
    export_fields = [
        "topic", "question", "answer", "created_at", "difficulty",
        "is_favorite", "category", "next_review", "interval_days",
        "repetitions", "last_reviewed"
    ]
    portable_cards = [
        {field: card.get(field) for field in export_fields}
        for card in cards
    ]
    return json.dumps(portable_cards, ensure_ascii=False, indent=2).encode("utf-8")


def export_flashcards_csv(cards):
    """Return flashcards as CSV bytes."""
    import pandas as pd

    columns = [
        "topic", "question", "answer", "created_at", "difficulty",
        "is_favorite", "category", "next_review", "interval_days",
        "repetitions", "last_reviewed"
    ]
    df = pd.DataFrame([{key: card.get(key) for key in columns} for card in cards], columns=columns)
    return df.to_csv(index=False).encode("utf-8-sig")


def import_flashcards(records):
    imported = 0
    skipped = 0
    for record in records:
        if not isinstance(record, dict):
            skipped += 1
            continue
        topic = str(record.get("topic", "")).strip()
        question = str(record.get("question", "")).strip()
        answer = str(record.get("answer", "")).strip()
        if not topic or not question or not answer:
            skipped += 1
            continue
        difficulty = str(record.get("difficulty") or "Medium").strip()
        if difficulty not in ["Easy", "Medium", "Hard"]:
            difficulty = "Medium"
        category = str(record.get("category") or "General").strip() or "General"
        try:
            is_favorite = record.get("is_favorite") in [1, True, "1", "true", "True"]
            interval_days = max(0, int(record.get("interval_days") or 0))
            repetitions = max(0, int(record.get("repetitions") or 0))
        except (TypeError, ValueError):
            is_favorite, interval_days, repetitions = False, 0, 0
        payload = {
            "user_id": USER_ID, "topic": topic, "question": question, "answer": answer,
            "created_at": str(record.get("created_at") or datetime.now().isoformat(timespec="seconds")),
            "difficulty": difficulty, "is_favorite": is_favorite, "category": category,
            "next_review": str(record.get("next_review") or date.today().isoformat()),
            "interval_days": interval_days, "repetitions": repetitions,
            "last_reviewed": record.get("last_reviewed")
        }
        try:
            supabase.table(TABLE_FLASHCARDS).insert(payload).execute()
            imported += 1
        except Exception:
            skipped += 1
    return imported, skipped


# --------------------------------------------------
# SIDEBAR NAVIGATION
# --------------------------------------------------

st.sidebar.title("🧠 FlashcardGeniusAI")

st.sidebar.markdown("---")

page = st.sidebar.radio(
    "Navigation",
    [
        "Dashboard",
        "Generate Flashcards",
        "Practice",
        "Multiple Choice Quiz",
        "Mistake Notebook",
        "Saved Flashcards",
        "Import / Export",
        "Spaced Repetition",
        "Learning Analytics",
        "Practice History",
        "Settings"
    ]
)

st.sidebar.markdown("---")

st.sidebar.caption(f"Theme: {st.session_state.app_theme}")
if st.sidebar.button("🌗 Switch Theme", use_container_width=True):
    st.session_state.app_theme = "Light" if st.session_state.app_theme == "Dark" else "Dark"
    st.rerun()

st.sidebar.caption(f"Signed in: {st.session_state.get('auth_email', 'Student')}")
if st.sidebar.button("Log out", use_container_width=True):
    from Scripts.supabase_client import logout
    logout()
    st.rerun()
st.sidebar.caption("AI: Ollama · qwen2.5:3b | Database: Supabase")


# --------------------------------------------------
# DASHBOARD
# --------------------------------------------------

if page == "Dashboard":

    st.title("🧠 FlashcardGeniusAI")

    st.subheader("Your AI-powered learning companion")

    st.write(
        "Generate flashcards from study topics or PDF documents, "
        "practice your knowledge, and track your learning progress."
    )

    saved_cards = get_saved_flashcards()
    history = get_practice_history()

    total_cards = len(saved_cards)
    total_sessions = len(history)

    col1, col2, col3 = st.columns(3)

    with col1:
        st.markdown(
            f"""
            <div class="stat-card">
                <h2>{total_cards}</h2>
                <p>📚 Saved Flashcards</p>
            </div>
            """,
            unsafe_allow_html=True
        )

    with col2:
        st.markdown(
            f"""
            <div class="stat-card">
                <h2>{total_sessions}</h2>
                <p>🎯 Practice Sessions</p>
            </div>
            """,
            unsafe_allow_html=True
        )

    with col3:
        accuracy = (
            sum(row[3] for row in history) / len(history)
            if history else 0
        )

        st.markdown(
            f"""
            <div class="stat-card">
                <h2>{accuracy:.1f}%</h2>
                <p>📊 Average Accuracy</p>
            </div>
            """,
            unsafe_allow_html=True
        )

    streak = calculate_learning_streak(history)
    streak_col1, streak_col2, streak_col3 = st.columns(3)
    with streak_col2:
        st.markdown(
            f"""<div class=\"stat-card\"><h2>🔥 {streak}</h2><p>Day Learning Streak</p></div>""",
            unsafe_allow_html=True
        )

    st.markdown("---")

    st.subheader("🚀 Getting Started")

    st.write("✨ 1. Open Generate Flashcards to create flashcards.")
    st.write("📄 2. Enter a topic or upload a PDF.")
    st.write("💾 3. Save your flashcards.")
    st.write("🎯 4. Open Practice to test your knowledge.")
    st.write("📈 5. Track your progress using Learning Analytics.")


    # --------------------------------------------------
    # RECENT ACTIVITY
    # --------------------------------------------------

    st.markdown("---")
    st.subheader("🕘 Recent Activity")

    activity_col1, activity_col2 = st.columns(2)

    with activity_col1:
        st.markdown("### 📚 Recently Saved Flashcards")

        if saved_cards:
            for card in saved_cards[:5]:
                with st.container():
                    st.markdown(f"**{card['topic']}**")
                    st.write(card["question"])
                    if card.get("created_at"):
                        st.caption(f"Saved: {card['created_at']}")
                    st.markdown("---")
        else:
            st.info("No saved flashcards yet. Generate and save some flashcards to see them here.")

    with activity_col2:
        st.markdown("### 🎯 Recent Practice Sessions")

        if history:
            for session_number, row in enumerate(history[:5], start=1):
                session_topic, total, correct, session_accuracy, completed_at = row

                st.markdown(f"**{session_topic}**")
                st.write(
                    f"✅ {correct}/{total} correct  ·  "
                    f"📊 {session_accuracy:.1f}% accuracy"
                )
                st.caption(f"Completed: {completed_at}")
                st.markdown("---")
        else:
            st.info("No practice sessions yet. Complete a practice session to see your activity here.")


# --------------------------------------------------
# GENERATE FLASHCARDS
# --------------------------------------------------

elif page == "Generate Flashcards":

    st.title("✨ Generate Flashcards")

    generation_type = st.radio(
        "Choose input type",
        ["Enter a Topic", "Upload a PDF"],
        horizontal=True
    )

    topic = ""
    source_text = ""

    if generation_type == "Enter a Topic":

        topic = st.text_input(
            "Enter your study topic",
            placeholder="Example: Python Functions"
        )

        source_text = topic

    else:

        uploaded_file = st.file_uploader(
            "Upload your study PDF",
            type=["pdf"]
        )

        if uploaded_file:

            try:
                with st.spinner("Reading your PDF..."):
                    pdf_text = extract_pdf_text(uploaded_file)

                if not pdf_text.strip():
                    st.warning(
                        "No readable text found in this PDF. "
                        "It may contain scanned pages."
                    )
                else:
                    st.success("PDF uploaded and text extracted successfully!")

                    topic = st.text_input(
                        "Enter a topic name for these flashcards",
                        value=uploaded_file.name.replace(".pdf", "")
                    )

                    # Limit input size to reduce model repetition/errors.
                    source_text = pdf_text[:6000]

                    st.caption(
                        f"Extracted {len(pdf_text)} characters. "
                        "A maximum of 6000 characters will be sent to the AI."
                    )

            except Exception as error:
                st.error(f"PDF reading error: {error}")

    difficulty = st.selectbox(
        "🎚️ Choose flashcard difficulty",
        ["Easy", "Medium", "Hard"],
        index=["Easy", "Medium", "Hard"].index(st.session_state.default_difficulty),
        help="Easy focuses on recall, Medium on understanding, and Hard on deeper reasoning."
    )

    category = st.selectbox(
        "🏷️ Choose flashcard category",
        ["General", "Programming", "Science", "Mathematics", "History", "Languages", "Technology", "Other"]
    )

    number_of_cards = st.slider(
        "Number of flashcards",
        min_value=3,
        max_value=15,
        value=int(st.session_state.default_card_count)
    )

    if st.button("🚀 Generate Flashcards", use_container_width=True):

        if not topic.strip():
            st.warning("Please enter a topic name.")

        elif not source_text.strip():
            st.warning("Please provide a topic or readable PDF.")

        else:

            try:

                with st.spinner("AI is generating your flashcards..."):

                    generated_cards = generate_flashcards(
                        source_text[:6000],
                        topic,
                        number_of_cards,
                        difficulty
                    )

                st.session_state.cards = generated_cards
                st.session_state.topic = topic
                st.session_state.difficulty = difficulty

                st.session_state.practice_index = 0
                st.session_state.score = 0
                st.session_state.answered = {}
                st.session_state.practice_finished = False
                st.session_state.practice_saved = False
                st.session_state.answer_revealed = False
                st.session_state.practice_started = False

                st.success(
                    f"Successfully generated {len(generated_cards)} flashcards!"
                )

            except Exception as error:
                st.error(f"Generation failed: {error}")

                st.info(
                    "Check that Ollama is running and that "
                    "qwen2.5:3b is installed."
                )

    # DISPLAY GENERATED FLASHCARDS

    if st.session_state.cards:

        st.markdown("---")

        st.subheader(
            f"Generated Flashcards: {st.session_state.topic}"
        )

        for index, card in enumerate(
            st.session_state.cards,
            start=1
        ):

            with st.expander(f"Flashcard {index}"):

                st.markdown("**Question:**")
                st.write(card["question"])

                st.markdown("**Answer:**")
                st.write(card["answer"])
                st.caption(f"🎚️ Difficulty: {card.get('difficulty', difficulty)}  ·  🏷️ Category: {category}")
                explanation_key = f"generated_{index - 1}"
                if st.button("💡 Explain with AI", key=f"explain_generated_{index - 1}"):
                    try:
                        with st.spinner("AI tutor is preparing an explanation..."):
                            st.session_state.flashcard_explanations[explanation_key] = explain_flashcard(
                                card["question"], card["answer"], st.session_state.topic
                            )
                    except Exception as error:
                        st.error(f"Could not generate an explanation: {error}")
                if explanation_key in st.session_state.flashcard_explanations:
                    st.markdown("**🧠 AI Explanation**")
                    st.info(st.session_state.flashcard_explanations[explanation_key])

        col1, col2 = st.columns(2)

        with col1:

            if st.button("💾 Save All Flashcards"):

                save_flashcards(
                    st.session_state.cards,
                    st.session_state.topic,
                    st.session_state.get("difficulty", "Medium"),
                    category
                )

                st.success("Flashcards saved successfully!")

        with col2:

            pdf_file = create_flashcards_pdf(
                st.session_state.cards,
                st.session_state.topic
            )

            st.download_button(
                label="📄 Download Flashcards as PDF",
                data=pdf_file,
                file_name="Flashcards.pdf",
                mime="application/pdf",
                use_container_width=True
            )


# --------------------------------------------------
# PRACTICE MODE
# --------------------------------------------------

elif page == "Practice":

    st.title("📝 Practice Mode")

    cards = st.session_state.cards

    if not cards:

        st.warning(
            "No generated flashcards available. "
            "Generate flashcards first."
        )

        if st.button("Go to Generate Flashcards"):
            st.session_state.cards = []
            st.rerun()

    else:

        total = len(cards)

        if not st.session_state.practice_started:

            st.info(
                f"Ready to practice {total} flashcards "
                f"on {st.session_state.topic}."
            )

            time_limit_choice = st.selectbox(
                "⏱️ Practice time limit",
                ["No time limit", "5 minutes", "10 minutes", "15 minutes", "20 minutes"],
                key="practice_time_choice"
            )

            if st.button("Start Practice"):

                st.session_state.practice_index = 0
                st.session_state.score = 0
                st.session_state.answered = {}
                st.session_state.practice_finished = False
                st.session_state.practice_saved = False
                st.session_state.answer_revealed = False
                st.session_state.practice_started = True
                limits = {"No time limit": 0, "5 minutes": 300, "10 minutes": 600, "15 minutes": 900, "20 minutes": 1200}
                st.session_state.practice_time_limit = limits[time_limit_choice]
                st.session_state.practice_started_at = datetime.now().timestamp()
                st.session_state.practice_timed_out = False

                st.rerun()

        elif st.session_state.practice_started and st.session_state.practice_time_limit:
            elapsed = datetime.now().timestamp() - (st.session_state.practice_started_at or datetime.now().timestamp())
            remaining = max(0, int(st.session_state.practice_time_limit - elapsed))
            timer_col1, timer_col2 = st.columns([3, 1])
            timer_col1.progress(min(1.0, elapsed / st.session_state.practice_time_limit))
            timer_col2.metric("⏱️ Time left", f"{remaining // 60:02d}:{remaining % 60:02d}")
            if remaining <= 0:
                st.session_state.practice_finished = True
                st.session_state.practice_timed_out = True
                st.rerun()
            st.caption("The countdown refreshes when the app reruns (for example, after revealing or answering a card).")

        if st.session_state.practice_started and st.session_state.practice_finished:

            st.success("⏰ Time is up!" if st.session_state.practice_timed_out else "🎉 Practice Completed!")

            correct = st.session_state.score
            accuracy = (correct / total) * 100 if total else 0

            col1, col2, col3 = st.columns(3)

            col1.metric("Total Questions", total)
            col2.metric("Correct Answers", correct)
            col3.metric("Accuracy", f"{accuracy:.1f}%")

            if not st.session_state.practice_saved:

                save_practice_history(
                    st.session_state.topic,
                    total,
                    correct
                )

                st.session_state.practice_saved = True

            st.info("Your practice result has been saved in Practice History.")

            if st.button("Practice Again"):

                st.session_state.practice_index = 0
                st.session_state.score = 0
                st.session_state.answered = {}
                st.session_state.practice_finished = False
                st.session_state.practice_saved = False
                st.session_state.answer_revealed = False
                st.session_state.practice_started = True
                st.session_state.practice_started_at = datetime.now().timestamp()
                st.session_state.practice_timed_out = False

                st.rerun()

        else:

            index = st.session_state.practice_index
            card = cards[index]

            st.progress((index + 1) / total)

            st.caption(f"Question {index + 1} of {total}")

            st.markdown(
                f"""
                <div class="flashcard">
                    <h3>Question {index + 1}</h3>
                    <h2>{escape(str(card["question"]))}</h2>
                </div>
                """,
                unsafe_allow_html=True
            )

            if st.button("👁️ Reveal Answer"):

                st.session_state.answer_revealed = True
                st.rerun()

            if st.session_state.answer_revealed:

                st.markdown("### Answer")

                st.info(card["answer"])

                if index not in st.session_state.answered:

                    col1, col2 = st.columns(2)

                    with col1:

                        if st.button("✅ Correct", use_container_width=True):

                            st.session_state.answered[index] = True
                            st.session_state.score += 1
                            st.session_state.answer_revealed = False

                            if index == total - 1:
                                st.session_state.practice_finished = True
                            else:
                                st.session_state.practice_index += 1

                            st.rerun()

                    with col2:

                        if st.button("❌ Incorrect", use_container_width=True):

                            save_mistake(
                                st.session_state.topic,
                                card["question"],
                                card["answer"],
                                "Marked incorrect in Practice Mode",
                                "Practice Mode"
                            )
                            st.session_state.answered[index] = False
                            st.session_state.answer_revealed = False

                            if index == total - 1:
                                st.session_state.practice_finished = True
                            else:
                                st.session_state.practice_index += 1

                            st.rerun()


# --------------------------------------------------
# MULTIPLE CHOICE QUIZ
# --------------------------------------------------

elif page == "Multiple Choice Quiz":

    st.title("🧩 Multiple Choice Quiz")
    st.write("Test your knowledge with four answer choices for each flashcard question.")

    quiz_source = st.radio(
        "Choose flashcard source",
        ["Current generated flashcards", "All saved flashcards"],
        horizontal=True,
        key="mcq_source"
    )

    if quiz_source == "Current generated flashcards":
        source_cards = st.session_state.cards
        source_topic = st.session_state.topic or "Generated Flashcards Quiz"
    else:
        source_cards = get_saved_flashcards()
        source_topic = "Saved Flashcards Quiz"

    if st.button("🔄 Create New Quiz", use_container_width=True):
        # Remove duplicate question/answer pairs and collect distinct answers.
        unique_cards = []
        seen_pairs = set()
        for item in source_cards:
            question = str(item.get("question", "")).strip()
            answer = str(item.get("answer", "")).strip()
            pair = (question, answer)
            if question and answer and pair not in seen_pairs:
                unique_cards.append({"question": question, "answer": answer})
                seen_pairs.add(pair)

        answer_pool = list(dict.fromkeys(card["answer"] for card in unique_cards))

        if len(answer_pool) < 4:
            st.session_state.mcq_questions = []
            st.warning(
                "You need at least 4 flashcards with different answers to create "
                "four-option questions. Generate or save more flashcards first."
            )
        else:
            quiz_items = []
            for item in unique_cards:
                correct_answer = item["answer"]
                distractors = [answer for answer in answer_pool if answer != correct_answer]
                options = random.sample(distractors, 3) + [correct_answer]
                random.shuffle(options)
                quiz_items.append({
                    "question": item["question"],
                    "answer": correct_answer,
                    "options": options
                })

            random.shuffle(quiz_items)
            st.session_state.mcq_questions = quiz_items
            st.session_state.mcq_index = 0
            st.session_state.mcq_score = 0
            st.session_state.mcq_submitted = False
            st.session_state.mcq_finished = False
            st.session_state.mcq_saved = False
            st.session_state.mcq_selected_answer = None
            st.session_state.mcq_topic = source_topic
            st.rerun()

    questions = st.session_state.mcq_questions

    if questions:
        total_mcq = len(questions)

        if st.session_state.mcq_finished:
            st.success("🎉 Quiz completed!")
            final_accuracy = (st.session_state.mcq_score / total_mcq) * 100 if total_mcq else 0
            result_col1, result_col2, result_col3 = st.columns(3)
            result_col1.metric("Total Questions", total_mcq)
            result_col2.metric("Correct Answers", st.session_state.mcq_score)
            result_col3.metric("Accuracy", f"{final_accuracy:.1f}%")

            if not st.session_state.mcq_saved:
                save_practice_history(
                    st.session_state.mcq_topic,
                    total_mcq,
                    st.session_state.mcq_score
                )
                st.session_state.mcq_saved = True
                st.info("Your quiz result has been saved in Practice History.")

            if st.button("🔁 Try Another Quiz", use_container_width=True):
                st.session_state.mcq_questions = []
                st.session_state.mcq_index = 0
                st.session_state.mcq_score = 0
                st.session_state.mcq_submitted = False
                st.session_state.mcq_finished = False
                st.session_state.mcq_saved = False
                st.session_state.mcq_selected_answer = None
                st.rerun()

        else:
            current_index = st.session_state.mcq_index
            current_question = questions[current_index]
            st.progress((current_index + 1) / total_mcq)
            st.caption(f"Question {current_index + 1} of {total_mcq}")
            st.markdown(
                f"""
                <div class="flashcard">
                    <h3>Choose the correct answer</h3>
                    <h2>{escape(current_question['question'])}</h2>
                </div>
                """,
                unsafe_allow_html=True
            )

            if not st.session_state.mcq_submitted:
                selected_option = st.radio(
                    "Your answer",
                    current_question["options"],
                    key=f"mcq_option_{current_index}"
                )

                if st.button("Submit Answer", use_container_width=True):
                    st.session_state.mcq_selected_answer = selected_option
                    st.session_state.mcq_submitted = True
                    if selected_option == current_question["answer"]:
                        st.session_state.mcq_score += 1
                    else:
                        save_mistake(
                            st.session_state.mcq_topic,
                            current_question["question"],
                            current_question["answer"],
                            selected_option,
                            "Multiple Choice Quiz"
                        )
                    st.rerun()
            else:
                if st.session_state.mcq_selected_answer == current_question["answer"]:
                    st.success("✅ Correct answer!")
                else:
                    st.error("❌ Not quite. Review the correct answer below.")
                st.info(f"Correct answer: {current_question['answer']}")

                button_label = "Finish Quiz" if current_index == total_mcq - 1 else "Next Question"
                if st.button(button_label, use_container_width=True):
                    if current_index == total_mcq - 1:
                        st.session_state.mcq_finished = True
                    else:
                        st.session_state.mcq_index += 1
                    st.session_state.mcq_submitted = False
                    st.session_state.mcq_selected_answer = None
                    st.rerun()


# --------------------------------------------------
# MISTAKE NOTEBOOK PAGE
# --------------------------------------------------

elif page == "Mistake Notebook":

    st.title("📕 Mistake Notebook")
    st.write("Review questions you answered incorrectly and track the topics you have mastered.")

    mistakes = get_mistakes(include_mastered=True)
    active_mistakes = [item for item in mistakes if item[7] == 0]
    mastered_mistakes = [item for item in mistakes if item[7] == 1]

    metric_cols = st.columns(3)
    metric_cols[0].metric("Total Mistakes", len(mistakes))
    metric_cols[1].metric("To Review", len(active_mistakes))
    metric_cols[2].metric("Mastered", len(mastered_mistakes))

    view_choice = st.radio(
        "Show", ["Needs Review", "Mastered", "All"], horizontal=True, key="mistake_view"
    )
    if view_choice == "Needs Review":
        visible_mistakes = active_mistakes
    elif view_choice == "Mastered":
        visible_mistakes = mastered_mistakes
    else:
        visible_mistakes = mistakes

    if not visible_mistakes:
        st.success("Nothing to show here yet. Incorrect answers from Practice Mode and Multiple Choice Quiz will appear here.")
    else:
        for mistake in visible_mistakes:
            mistake_id, topic, question, correct_answer, user_answer, source, created_at, mastered = mistake
            with st.expander(f"{'✅' if mastered else '📌'} {topic} — {question}"):
                st.markdown("**Correct answer**")
                st.success(correct_answer)
                st.markdown("**Your answer**")
                st.error(user_answer)
                st.caption(f"Source: {source} · Recorded: {created_at}")
                action_col1, action_col2 = st.columns(2)
                with action_col1:
                    status_label = "↩️ Move to Review" if mastered else "✅ Mark as Mastered"
                    if st.button(status_label, key=f"mistake_status_{mistake_id}", use_container_width=True):
                        update_mistake_status(mistake_id, not bool(mastered))
                        st.rerun()
                with action_col2:
                    if st.button("🗑️ Delete", key=f"mistake_delete_{mistake_id}", use_container_width=True):
                        delete_mistake(mistake_id)
                        st.rerun()

    st.markdown("---")
    st.caption("Tip: Revisit the questions marked for review, then mark them as mastered when you feel confident.")


# --------------------------------------------------
# SAVED FLASHCARDS
# --------------------------------------------------
elif page == "Saved Flashcards":

    st.title("📚 Saved Flashcards")

    saved_cards = get_saved_flashcards()

    if not saved_cards:

        st.info("No saved flashcards yet.")

    else:

        topics = sorted(set(
            card["topic"] for card in saved_cards
        ))

        selected_topic = st.selectbox(
            "Filter by topic",
            ["All Topics"] + topics
        )

        categories = sorted(set(card.get("category", "General") for card in saved_cards))
        selected_category = st.selectbox("🏷️ Filter by category", ["All Categories"] + categories)

        search_text = st.text_input(
            "🔎 Search saved flashcards",
            placeholder="Search by topic, question, or answer..."
        ).strip().lower()

        favorite_filter = st.selectbox(
            "⭐ Filter flashcards",
            ["All Flashcards", "Favorites Only"]
        )

        if selected_topic == "All Topics":
            filtered_cards = saved_cards
        else:
            filtered_cards = [
                card for card in saved_cards
                if card["topic"] == selected_topic
            ]

        if selected_category != "All Categories":
            filtered_cards = [card for card in filtered_cards if card.get("category", "General") == selected_category]

        if search_text:
            filtered_cards = [
                card for card in filtered_cards
                if search_text in str(card["topic"]).lower()
                or search_text in str(card["question"]).lower()
                or search_text in str(card["answer"]).lower()
            ]

        if favorite_filter == "Favorites Only":
            filtered_cards = [card for card in filtered_cards if card["is_favorite"]]

        st.write(f"Total flashcards: {len(filtered_cards)}")

        if not filtered_cards:
            st.info("No flashcards match your search. Try another keyword.")

        for card in filtered_cards:

            with st.expander(
                f"{card['topic']} — {card['question']}"
            ):

                st.markdown("**Question:**")
                st.write(card["question"])

                st.markdown("**Answer:**")
                st.write(card["answer"])
                st.caption(f"🎚️ Difficulty: {card.get('difficulty', 'Medium')}  ·  🏷️ Category: {card.get('category', 'General')}")

                explanation_key = f"saved_{card['id']}"
                if st.button("💡 Explain with AI", key=f"explain_saved_{card['id']}"):
                    try:
                        with st.spinner("AI tutor is preparing an explanation..."):
                            st.session_state.flashcard_explanations[explanation_key] = explain_flashcard(
                                card["question"], card["answer"], card["topic"]
                            )
                    except Exception as error:
                        st.error(f"Could not generate an explanation: {error}")
                if explanation_key in st.session_state.flashcard_explanations:
                    st.markdown("**🧠 AI Explanation**")
                    st.info(st.session_state.flashcard_explanations[explanation_key])

                st.caption(f"Created: {card['created_at']}")

                favorite_label = "★ Remove from Favorites" if card["is_favorite"] else "☆ Add to Favorites"
                if st.button(favorite_label, key=f"favorite_{card['id']}"):
                    toggle_flashcard_favorite(card["id"], not card["is_favorite"])
                    st.rerun()

                with st.form(key=f"edit_form_{card['id']}"):
                    st.markdown("**✏️ Edit this flashcard**")
                    edited_topic = st.text_input(
                        "Topic",
                        value=card["topic"],
                        key=f"edit_topic_{card['id']}"
                    )
                    edited_question = st.text_area(
                        "Question",
                        value=card["question"],
                        key=f"edit_question_{card['id']}"
                    )
                    edited_answer = st.text_area(
                        "Answer",
                        value=card["answer"],
                        key=f"edit_answer_{card['id']}"
                    )
                    edited_difficulty = st.selectbox(
                        "Difficulty",
                        ["Easy", "Medium", "Hard"],
                        index=["Easy", "Medium", "Hard"].index(card.get("difficulty", "Medium")) if card.get("difficulty", "Medium") in ["Easy", "Medium", "Hard"] else 1,
                        key=f"edit_difficulty_{card['id']}"
                    )
                    category_options = ["General", "Programming", "Science", "Mathematics", "History", "Languages", "Technology", "Other"]
                    current_category = card.get("category", "General")
                    if current_category not in category_options:
                        category_options.append(current_category)
                    edited_category = st.selectbox("Category", category_options, index=category_options.index(current_category), key=f"edit_category_{card['id']}")
                    save_edit = st.form_submit_button("💾 Save Changes")

                if save_edit:
                    if not edited_topic.strip() or not edited_question.strip() or not edited_answer.strip():
                        st.warning("Topic, question, and answer cannot be empty.")
                    else:
                        update_flashcard(
                            card["id"],
                            edited_topic.strip(),
                            edited_question.strip(),
                            edited_answer.strip(),
                            edited_difficulty,
                            edited_category
                        )
                        st.success("Flashcard updated successfully!")
                        st.rerun()

                if st.button(
                    "🗑️ Delete Flashcard",
                    key=f"delete_{card['id']}"
                ):

                    delete_flashcard(card["id"])
                    st.success("Flashcard deleted.")
                    st.rerun()

        # Export currently filtered saved cards.
        pdf_cards = [
            {
                "question": card["question"],
                "answer": card["answer"],
                "difficulty": card.get("difficulty", "Medium")
            }
            for card in filtered_cards
        ]

        pdf_topic = (
            selected_topic
            if selected_topic != "All Topics"
            else "All Saved Topics"
        )

        pdf_file = create_flashcards_pdf(
            pdf_cards,
            pdf_topic
        )

        st.download_button(
            "📄 Download Saved Flashcards as PDF",
            data=pdf_file,
            file_name="Saved_Flashcards.pdf",
            mime="application/pdf"
        )


# --------------------------------------------------
# IMPORT / EXPORT FLASHCARDS
# --------------------------------------------------

elif page == "Import / Export":

    st.title("📦 Import / Export Flashcards")
    st.write("Create a backup of your flashcards or import cards from a JSON or CSV file.")

    all_cards = get_saved_flashcards()
    st.metric("Total saved flashcards", len(all_cards))

    st.subheader("📤 Export Flashcards")
    if all_cards:
        export_col1, export_col2 = st.columns(2)
        with export_col1:
            st.download_button(
                "⬇️ Download JSON Backup",
                data=export_flashcards_json(all_cards),
                file_name="flashcard_backup.json",
                mime="application/json",
                use_container_width=True
            )
        with export_col2:
            st.download_button(
                "⬇️ Download CSV File",
                data=export_flashcards_csv(all_cards),
                file_name="flashcards.csv",
                mime="text/csv",
                use_container_width=True
            )
    else:
        st.info("Save some flashcards before exporting.")

    st.markdown("---")
    st.subheader("📥 Import Flashcards")
    st.caption("Supported formats: .json and .csv. Required fields: topic, question, answer.")
    import_file = st.file_uploader(
        "Choose a flashcard backup file",
        type=["json", "csv"],
        key="flashcard_import_file"
    )

    if import_file is not None:
        if st.button("📥 Import Flashcards", use_container_width=True):
            try:
                file_bytes = import_file.getvalue()
                if import_file.name.lower().endswith(".json"):
                    imported_records = json.loads(file_bytes.decode("utf-8-sig"))
                    if isinstance(imported_records, dict):
                        imported_records = imported_records.get("flashcards", [])
                else:
                    import pandas as pd
                    imported_records = pd.read_csv(BytesIO(file_bytes)).fillna("").to_dict(orient="records")

                if not isinstance(imported_records, list):
                    raise ValueError("The file must contain a list of flashcards.")

                imported_count, skipped_count = import_flashcards(imported_records)
                if imported_count:
                    st.success(f"Successfully imported {imported_count} flashcard(s).")
                if skipped_count:
                    st.warning(f"Skipped {skipped_count} invalid record(s). Check that topic, question, and answer are present.")
                if not imported_count and not skipped_count:
                    st.info("The file did not contain any flashcards.")
                st.rerun()
            except Exception as error:
                st.error(f"Could not import this file: {error}")


# --------------------------------------------------
# SPACED REPETITION
# --------------------------------------------------

elif page == "Spaced Repetition":

    st.title("🔁 Spaced Repetition")
    st.write("Review flashcards when they are due. Correct answers increase the review interval; incorrect answers schedule an earlier review.")
    due_cards = get_due_flashcards()
    all_cards_count = len(get_saved_flashcards())
    st.metric("Flashcards due for review", len(due_cards))

    if not all_cards_count:
        st.info("Save some flashcards first. They will appear here for scheduled review.")
    elif not due_cards:
        st.success("You're all caught up! No flashcards are due today.")
        upcoming = [c for c in get_saved_flashcards() if c.get("next_review")]
        if upcoming:
            st.subheader("Upcoming reviews")
            for card in sorted(upcoming, key=lambda x: x["next_review"])[:10]:
                st.write(f"**{card['topic']}** — {card['question']}")
                st.caption(f"Next review: {card['next_review']}")
    else:
        st.caption("Choose whether you remembered each answer. Your next review date is saved automatically.")
        for card in due_cards:
            with st.expander(f"{card['topic']} · {card['question']}"):
                st.markdown("**Answer:**")
                st.write(card["answer"])
                st.caption(f"Category: {card['category']} · Difficulty: {card['difficulty']}")
                c1, c2 = st.columns(2)
                with c1:
                    if st.button("✅ I remembered", key=f"spaced_yes_{card['id']}", use_container_width=True):
                        due = record_flashcard_review(card["id"], True)
                        st.success(f"Next review scheduled for {due}.")
                        st.rerun()
                with c2:
                    if st.button("🔄 Need more practice", key=f"spaced_no_{card['id']}", use_container_width=True):
                        due = record_flashcard_review(card["id"], False)
                        st.info(f"We'll show this card again on {due}.")
                        st.rerun()


# --------------------------------------------------
# LEARNING ANALYTICS
# --------------------------------------------------

elif page == "Learning Analytics":

    st.title("📊 Learning Analytics")

    history = get_practice_history()

    if not history:

        st.info(
            "Complete a practice session to see your learning analytics."
        )

    else:

        total_sessions = len(history)

        total_questions = sum(row[1] for row in history)
        total_correct = sum(row[2] for row in history)

        overall_accuracy = (
            total_correct / total_questions * 100
            if total_questions else 0
        )

        col1, col2, col3 = st.columns(3)

        col1.metric("Practice Sessions", total_sessions)
        col2.metric("Questions Attempted", total_questions)
        col3.metric("Overall Accuracy", f"{overall_accuracy:.1f}%")
        st.metric("🔥 Current Learning Streak", f"{calculate_learning_streak(history)} days")

        st.markdown("---")

        st.subheader("Accuracy by Practice Session")

        import pandas as pd

        df = pd.DataFrame(
            [
                {
                    "Session": f"Session {i + 1}",
                    "Accuracy": row[3]
                }
                for i, row in enumerate(reversed(history))
            ]
        )

        st.line_chart(
            df.set_index("Session")["Accuracy"]
        )

        st.subheader("Correct Answers by Session")

        correct_df = pd.DataFrame(
            [
                {
                    "Session": f"Session {i + 1}",
                    "Correct Answers": row[2]
                }
                for i, row in enumerate(reversed(history))
            ]
        )

        st.bar_chart(
            correct_df.set_index("Session")
        )


# --------------------------------------------------
# PRACTICE HISTORY
# --------------------------------------------------

elif page == "Practice History":

    st.title("📅 Practice History")

    history = get_practice_history()

    if not history:

        st.info("No completed practice sessions yet.")

    else:

        st.write(f"Total completed sessions: {len(history)}")

        for index, row in enumerate(history, start=1):

            topic = row[0]
            total = row[1]
            correct = row[2]
            accuracy = row[3]
            completed_at = row[4]

            with st.expander(
                f"Session {index} — {topic}"
            ):

                col1, col2, col3 = st.columns(3)

                col1.metric("Total Questions", total)
                col2.metric("Correct Answers", correct)
                col3.metric("Accuracy", f"{accuracy:.1f}%")

                st.caption(f"Completed at: {completed_at}")


# --------------------------------------------------
# APPLICATION SETTINGS
# --------------------------------------------------

elif page == "Settings":

    st.title("⚙️ Application Settings")
    st.write("Customize the appearance and default generation preferences of FlashcardGeniusAI.")

    st.subheader("🎨 Appearance")
    st.caption(f"Current theme: {st.session_state.app_theme}")

    with st.form("app_settings_form"):
        selected_theme = st.radio(
            "Choose theme",
            ["Dark", "Light"],
            index=0 if st.session_state.app_theme == "Dark" else 1,
            horizontal=True
        )

        st.subheader("🧠 Flashcard Generation Defaults")
        selected_difficulty = st.selectbox(
            "Default difficulty",
            ["Easy", "Medium", "Hard"],
            index=["Easy", "Medium", "Hard"].index(st.session_state.default_difficulty)
        )
        selected_count = st.slider(
            "Default number of flashcards",
            min_value=3,
            max_value=15,
            value=int(st.session_state.default_card_count)
        )

        if st.form_submit_button("💾 Save Settings", use_container_width=True):
            st.session_state.app_theme = selected_theme
            st.session_state.default_difficulty = selected_difficulty
            st.session_state.default_card_count = selected_count
            st.success("Settings saved successfully!")
            st.rerun()

    st.markdown("---")
    st.subheader("ℹ️ Application Information")
    info_col1, info_col2 = st.columns(2)
    info_col1.metric("AI Model", "qwen2.5:3b")
    info_col2.metric("Database", "Supabase PostgreSQL")
    st.caption("Your flashcards, practice history, and mistakes are stored securely in Supabase PostgreSQL under your signed-in account. Changing preferences does not delete your saved data.")


# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.sidebar.markdown("---")
st.sidebar.caption("FlashcardGeniusAI | Supabase Cloud Database | Learn Smarter 🧠")
