# Test Plan

| ID | Test | Expected result |
|---|---|---|
| T01 | Create account with valid email/password | Supabase Auth creates the account or requests email confirmation |
| T02 | Sign in with valid credentials | User reaches the dashboard |
| T03 | Sign in with invalid credentials | Error is shown; protected app pages remain unavailable |
| T04 | Generate cards from a topic | Qwen2.5:3b returns flashcards when Ollama is running |
| T05 | Generate cards from a text PDF | PDF text is extracted and sent to the model |
| T06 | Save generated cards | Rows appear in `fcg_flashcards` for the signed-in user |
| T07 | Edit/favorite/delete a card | The corresponding Supabase row is updated/deleted |
| T08 | Complete practice/MCQ | A row is added to `fcg_practice_history` |
| T09 | Record a wrong answer | A row is added to `fcg_mistake_notebook` |
| T10 | Mark a mistake mastered | `mastered` is updated for that user's row |
| T11 | Use spaced repetition | Review date and interval are updated |
| T12 | Sign out | Authenticated pages are no longer accessible |
| T13 | RLS isolation | A second account cannot read or modify the first account's rows |
| T14 | Export PDF/JSON/CSV | Downloaded file contains the selected flashcards |
| T15 | Import JSON/CSV | Valid records are inserted under the signed-in account |

Run the RLS isolation test with two separate test accounts before submission. Do not use another student's private data.
