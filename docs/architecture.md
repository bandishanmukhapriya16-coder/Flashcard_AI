# System Architecture

```text
Student (Browser)
      |
      v
Streamlit UI (app.py)
      |------------------------------|
      |                              |
      v                              v
Supabase Auth                    Ollama local API
(email/password, JWT)            qwen2.5:3b
      |                              |
      v                              v
Supabase Python SDK              AI-generated flashcards
      |
      v
Supabase PostgreSQL
  - fcg_flashcards
  - fcg_practice_history
  - fcg_mistake_notebook
      |
      v
Row Level Security: auth.uid() = user_id
```

## Request flow
1. The student creates an account or signs in using Supabase Auth.
2. The app retains the access/refresh tokens in that Streamlit browser session.
3. The Supabase Python client sends authenticated table requests.
4. PostgreSQL Row Level Security restricts every record to its owner.
5. Flashcard generation and explanations call the local Ollama service using `qwen2.5:3b`.
6. Generated flashcards and learning records are stored in Supabase, not SQLite.

## Technology responsibilities
- Frontend and application routing: Streamlit.
- Server-side application logic: Python functions in `app.py` and `Scripts/`.
- Authentication and authorization: Supabase Auth + PostgreSQL RLS.
- Online database: Supabase PostgreSQL.
- AI inference: Ollama running locally with Qwen2.5:3b.
- PDF input: pypdf.
- PDF export: ReportLab.
- Analytics and CSV handling: pandas.
