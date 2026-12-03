# FlashcardGeniusAI

An AI-powered study companion built with Streamlit, Python, Ollama (Qwen2.5:3b), and Supabase PostgreSQL. Students can create flashcards from topics or PDFs, practice, take quizzes, review mistakes, schedule spaced repetition, view learning analytics, and import/export their study material.

## 1. Problem statement

Students often study from long notes and PDFs but lack a simple way to convert material into revision questions and track what they have learned. FlashcardGeniusAI reduces manual preparation by generating flashcards with a local language model and provides practice and progress-tracking tools.

## 2. Objectives

- Generate useful flashcards from a topic or uploaded PDF.
- Explain flashcard answers using an AI model.
- Support practice mode and multiple-choice quizzes.
- Save, edit, favorite, filter, and delete flashcards.
- Record incorrect answers in a mistake notebook.
- Schedule revisions with spaced repetition.
- Track practice history, accuracy, and learning streaks.
- Store each student's data in an online PostgreSQL database with authenticated access.

## 3. Features

- Supabase email/password registration, login, and logout.
- User-specific cloud storage protected by PostgreSQL Row Level Security.
- AI flashcard generation and AI explanations.
- PDF text extraction and PDF flashcard export.
- Practice mode and multiple-choice quiz.
- Mistake notebook with mastered/unmastered status.
- Saved flashcard search/filter, editing, favorites, and deletion.
- Spaced repetition and due-card review.
- Learning analytics and practice history.
- JSON/CSV import and export.
- Dark/light theme and configurable generation defaults.

## 4. Technology stack

| Layer | Technology |
|---|---|
| User interface | Streamlit |
| Application/backend logic | Python |
| Authentication | Supabase Auth |
| Online database | Supabase PostgreSQL |
| Authorization | PostgreSQL Row Level Security (RLS) |
| Database/API client | Supabase Python SDK (`supabase-py`) |
| AI model | Qwen2.5:3b through Ollama (local inference) |
| PDF input | pypdf |
| PDF output | ReportLab |
| Analytics/data handling | pandas |

## 5. Architecture

See [`docs/architecture.md`](docs/architecture.md) for the architecture diagram and request flow. Database and SDK integration are documented in [`docs/api_documentation.md`](docs/api_documentation.md).

## 6. Database schema

Run [`supabase_schema.sql`](supabase_schema.sql) in Supabase Dashboard → SQL Editor → New query. It creates:

- `fcg_flashcards`: generated/saved cards, favorites, difficulty, category, and spaced-repetition fields.
- `fcg_practice_history`: quiz/practice totals, correct answers, accuracy, and completion time.
- `fcg_mistake_notebook`: wrong answers, source, creation time, and mastered status.

Each table contains `user_id` referencing `auth.users(id)`. RLS policies require `auth.uid() = user_id`, so users can access only their own records.

## 7. Folder structure

```text
FlashcardGeniusAI/
├── .streamlit/
│   └── config.toml
├── Scripts/
│   ├── __init__.py
│   ├── supabase_client.py
│   └── migrate_sqlite_to_supabase.py
├── docs/
│   ├── architecture.md
│   ├── api_documentation.md
│   └── test_plan.md
├── .env.example
├── .gitignore
├── app.py
├── requirements.txt
├── supabase_schema.sql
└── README.md
```

A local `flashcards.db` is not included in this package. If you already have one, keep it as a backup and use the optional migration script after creating the Supabase tables.

## 8. Setup on Windows

### Prerequisites

- Python 3.10 or newer.
- A Supabase project.
- Ollama installed and running locally.
- The Qwen2.5:3b model downloaded.

### Step A — Create and activate a virtual environment

You can run `setup_windows.ps1` in PowerShell to create the virtual environment, install packages, and create `.env` from the template. Or follow the manual steps below.

Open PowerShell in the project folder:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, use the VS Code terminal with the selected project interpreter, or run:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Step B — Install packages

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### Step C — Configure Supabase credentials

1. Copy `.env.example` and name the copy `.env` in the project root.
2. In Supabase Dashboard → Project Settings → API, copy the Project URL and publishable key.
3. Fill in `.env`:

```env
<<<<<<< HEAD
SUPABASE_URL=https://YOUR_PROJECT_REF.supabase.co
SUPABASE_PUBLISHABLE_KEY=YOUR_PUBLISHABLE_KEY
=======
SUPABASE_URL=
SUPABASE_PUBLISHABLE_KEY=
>>>>>>> a072aee278187823815e9504a125db0c8a08f8b4
```

Do not put a service-role/secret key in this application. Never commit `.env` to GitHub.

### Step D — Create database tables and security policies

1. Open Supabase Dashboard → SQL Editor.
2. Open `supabase_schema.sql` from this project.
3. Copy all SQL into a new query and click Run.
4. Confirm the three `fcg_` tables appear in Table Editor.

### Step E — Configure Ollama

In a separate PowerShell window:

```powershell
ollama pull qwen2.5:3b
ollama serve
```

If Ollama is already running as a background service, the `ollama serve` command may report that the port is already in use; in that case, leave the existing Ollama service running. Verify the model is installed:

```powershell
ollama list
```

### Step F — Run the application

From the project root, with the virtual environment activated, run:

```powershell
streamlit run app.py
```

Alternatively, double-click `RUN_APP.bat` after setup.

Create an account or sign in from the app's authentication screen.

## 9. Existing SQLite data migration (optional)

If your earlier version has a `flashcards.db` file, copy it into the project root (beside `app.py`) and keep an untouched backup. After running the Supabase SQL and configuring `.env`, run:

```powershell
python Scripts/migrate_sqlite_to_supabase.py
```

Enter the Supabase account credentials when prompted. Review the record counts and type `IMPORT` to confirm. The script imports the local flashcards, practice history, and mistake notebook into the signed-in account. It does not delete or modify the local SQLite database. Run it only once for a given local database to avoid duplicate imports.

## 10. AI integration details

- Model: `qwen2.5:3b`.
- Model version/runtime: Ollama model tag `qwen2.5:3b`; Ollama must be installed locally and serving requests.
- Input: typed study topic/content or extracted PDF text.
- Output: structured flashcard question/answer JSON; the application validates and displays the result.
- Explanation workflow: the question, answer, and topic are sent to the same local model for a student-friendly explanation.
- This is local AI inference, not a hosted OpenAI API integration.

## 11. Testing and validation

Use [`docs/test_plan.md`](docs/test_plan.md) to test authentication, CRUD, quiz/practice history, mistake tracking, spaced repetition, import/export, and RLS isolation. Verify that a second test account cannot access the first account's data.

## 12. Screenshots and deployment

Follow [`docs/SCREENSHOTS_README.md`](docs/SCREENSHOTS_README.md) and add genuine screenshots from your running application to a `screenshots/` folder before submission. Suggested screenshots:

<<<<<<< HEAD
1. Login/registration screen.
2. Dashboard after signing in.
3. Flashcards generated from a topic or PDF.
4. Saved flashcards page.
5. Multiple-choice quiz result.
6. Mistake notebook and spaced-repetition page.
7. Learning analytics and practice history.
8. Supabase Table Editor showing the three `fcg_` tables (hide personal emails/IDs).
=======
## 📸 Application Screenshots

### 1. Login and Registration
![Login](./screenshots/01-login.png)

### 2. Dashboard
![Dashboard](./screenshots/02-dashboard.png)

### 3. Flashcard Generation
![Flashcard Generation](./screenshots/03-generate.png)

### 4. Saved Flashcards and CRUD Controls
![Saved Flashcards](./screenshots/04-saved-cards.png)

### 5. Quiz Results
![Quiz Results](./screenshots/05-quiz.png)

### 6. Mistake Notebook
![Mistake Notebook](./screenshots/06-mistakes.png)

### 7. Learning Analytics and History
![Analytics](./screenshots/07-analytics.png)

### 8. Supabase Tables
![Supabase Tables](./screenshots/08-supabase-tables.png)
>>>>>>> a072aee278187823815e9504a125db0c8a08f8b4

The app requires a reachable Ollama service for AI generation. For deployment, use a host where the Ollama model can run or configure a secured reachable model service; a typical serverless Streamlit host cannot automatically access Ollama running on your personal computer. Configure secrets through the hosting provider's secret manager, not a committed `.env` file.

## 13. Future enhancements

- Hosted model endpoint option for cloud deployments.
- Teacher/admin roles and class-level study analytics.
- More model choices and multilingual flashcards.
- Scheduled reminders for due flashcards.
- Automated tests and CI deployment pipeline.

## 14. References

- Streamlit: https://docs.streamlit.io/
- Supabase Python: https://supabase.com/docs/reference/python/introduction
- Supabase Auth: https://supabase.com/docs/guides/auth
- Supabase Row Level Security: https://supabase.com/docs/guides/database/postgres/row-level-security
- Ollama: https://ollama.com/
- pypdf: https://pypdf.readthedocs.io/
- ReportLab: https://docs.reportlab.com/
