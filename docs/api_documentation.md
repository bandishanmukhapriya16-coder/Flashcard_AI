# API and Database Integration

The application uses the official Supabase Python SDK (`supabase-py`) rather than maintaining a separate custom HTTP API server.

## Authentication

- Supabase Auth sign-up: `client.auth.sign_up({"email": email, "password": password})`
- Supabase Auth sign-in: `client.auth.sign_in_with_password({"email": email, "password": password})`
- Supabase Auth sign-out: `client.auth.sign_out()`

## Database resources

All resources are under the Supabase project's PostgREST API (`/rest/v1/`) and are accessed through the authenticated SDK client.

| Resource | Operations used | Purpose |
|---|---|---|
| `fcg_flashcards` | SELECT, INSERT, UPDATE, DELETE | Flashcards, favorites, editing, scheduling, deletion |
| `fcg_practice_history` | SELECT, INSERT | Practice results and analytics |
| `fcg_mistake_notebook` | SELECT, INSERT, UPDATE, DELETE | Incorrect answers and mastery status |

## Security

Every table has Row Level Security enabled. Policies apply only to the `authenticated` role and enforce `auth.uid() = user_id` for both row visibility and writes. The app uses a publishable key plus the signed-in user's access token. A service-role key must never be placed in the client application or `.env` used by this project.

## AI integration

- Model: `qwen2.5:3b`
- Runtime: Ollama local model server
- Usage: generate flashcards from text/PDF-extracted text and produce answer explanations.
- The model runs locally; this project does not claim to use a hosted AI API.
