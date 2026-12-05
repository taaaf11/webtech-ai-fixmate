# FixMate

Home services booking + AI troubleshooting assistant.

## Run it

```fish
cd /opt/data/altaaf-user-mounts/hermes-projects/fixmate
source .venv/bin/activate.fish
python app.py
```

Open http://127.0.0.1:5000 in the browser.

First time on a new machine:

```fish
python3 -m venv .venv
./.venv/bin/pip install Flask
```

## Pages

| Page | File | What it does |
|------|------|--------------|
| Home | `frontend/index.html` | Hero, service cards with prices, AI panel, rates table, why-choose |
| Login | `frontend/login.html` | Log in with phone + password, or create an account |
| Book | `frontend/book.html` | Pick a date and book (name/phone come from the account) |
| My Bookings | `frontend/bookings.html` | Your own bookings, cancel one |
| AI Troubleshooter | `frontend/ai.html` | Chat with **Jev**: describe the problem, get possible causes |
| Account | `frontend/account.html` | Shows the logged-in user, log out |

## Login system

- `users` table: name, phone (the username), `password_hash`.
- Passwords are **never stored as text** — `werkzeug.security` hashes them
  (`generate_password_hash` on register, `check_password_hash` on login).
- Logging in stores the user's id in the Flask **session cookie**, signed
  with `app.secret_key`, so it cannot be forged from the browser.
- Every booking is saved with a `user_id`. `GET /api/bookings` returns only
  the logged-in user's rows, and cancelling only works on your own rows —
  so nobody can read or touch someone else's bookings any more.

## How the frontend talks to the backend

- Plain HTML + CSS + a little vanilla JavaScript. No frameworks, no build step.
- `frontend/style.css` uses only techniques from **Lab 01–Lab 07**: external
  stylesheet, class/id selectors, `:hover`/`:focus`/`:nth-child`, `@import`
  Google Font, the Lab-07 box-model reset (`* { margin:0; padding:0;
  box-sizing:border-box; }`), inline-block cards, floats for two-column
  sections, a sticky header, absolute badges, radius/shadows/transitions.
  No Flexbox, Grid or media queries — the manual says those come in Lab 08+.
- Pages pass context to each other through the URL (taught in Lab 02):
  `index.html?q=` for the search filter, `ai.html?text=` / `ai.html?category=`
  from the home AI panel. Who is logged in travels in the session cookie,
  not in the URL.
- The booking form uses HTML5 validation attributes from Lab 05
  (`required`, `minlength`, `pattern` for the phone number) inside a
  `fieldset`/`legend`.
- The small JavaScript in each page only does what the project needs:
  `fetch()` calls to the JSON API below (booking + AI flow) and building
  the table rows. HTML/CSS could not do that part alone.

## Backend

- `app.py` — Flask server. Serves the HTML files and the JSON API.
- `ai_rules.py` — the AI knowledge base (questions + rules). Pure data.
- `fixmate.db` — the SQLite database. Created automatically on first run.

### API

| Method | URL | Purpose |
|--------|-----|---------|
| GET | `/api/services` | list services |
| GET | `/api/services/<id>` | one service |
| POST | `/api/register` | create an account (needs login-ready session) |
| POST | `/api/login` | log in with phone + password |
| POST | `/api/logout` | log out |
| GET | `/api/me` | who is logged in (or `user: null`) |
| POST | `/api/bookings` | create a booking (must be logged in) |
| GET | `/api/bookings` | your own bookings (must be logged in) |
| GET | `/api/escalations` | your own escalation cases, shown under My Bookings |
| POST | `/api/bookings/<id>/cancel` | cancel one of your bookings |
| POST | `/api/jev/message` | send one chat message to Jev (must be logged in) |
| GET | `/api/jev/history` | your own conversation history |
| POST | `/api/jev/reset` | clear your conversation and start fresh |
| POST | `/api/jev/escalate` | save your chat + description as a technician case |

## How Jev (the AI) works

Jev is a **conversational troubleshooting assistant**: you describe the problem
in your own words (English or Roman Urdu), it asks short follow-up questions
one at a time, and when it is reasonably sure it names a **possible** cause —
never a confirmed fault.

The clever part is how the work is divided (`jev.py`):

1. **Jev (jev-1.14) is a decision model** — it never writes sentences. Each
   turn the whole conversation goes to it as `state`, with two typed
   multiple-choice questions: *which area of the home* (AC / electrics /
   plumbing) and *which specific problem* (the matching 22 scenarios).
   It answers with the best option, a probability for every option, and a
   confidence value.
2. **Python is the boss**:
   - only an option that is a real catalogue ID, with confidence above a
     fixed threshold, counts as a match;
   - the cause / what-to-do / professional-help / urgency info is taken
     **from the catalogue itself**, the model never writes repair advice;
   - when Jev is unsure, Python asks the user one short follow-up question
     (or offers the two leading guesses A/B) — one question at a time;
   - a deterministic **emergency gate** (`fresh_emergency()`) runs before
     Jev: gas smell, sparks, shocks, water near electrics etc. get fixed
     safety instructions, and it understands negation ("I do not smell gas");
   - after several turns without a confident match, Python gives the
     catalogue's generic fallback advice and points to Escalate.
3. **Safety first**: the emergency gate cannot be overridden by the model.
4. **Privacy**: the whole conversation is stored in the `messages` table
   with your `user_id` — only you can read it (not in the session cookie,
   which is small and only signed, not encrypted).
5. **Escalation**: the "Escalate Issue" button is always next to the input.
   It saves your complaint, the chat transcript and your extra description
   in the `escalations` table as a case for a technician.
6. **If the API is down**: Jev shows "temporarily unavailable", the
   conversation stays intact and you can retry — there is deliberately no
   old Yes/No questionnaire fallback.

`ai_rules.py` (the old questionnaire) is kept only as a rollback option;
the live flow uses `ai_rules_newer.py`.

### Jev configuration

The model call needs three environment variables (never hard-coded, never
sent to the browser, not in Git):

- `JEV_API_KEY` — the provider key
- `JEV_BASE_URL` — the chat endpoint
- `JEV_MODEL` — the model name, e.g. `jev-1.14`

In Fish: `set -x JEV_API_KEY your-key` before starting the app.

New to the project? Start with **DOCUMENTATION.md** — the full guide in
simple words (what FixMate does, how to run it, how Jev works, database,
API, safety, known limits, demo script). **TOUR.md** walks through the
code technology by technology — where HTML, CSS, JavaScript, SQLite and
Flask are each used, and what exactly they do there.

## Notes

- Booking and "my bookings" now require being logged in (the phone-number
  lookup was removed: anyone could read another person's bookings).
- If you get `attempt to write a readonly database`, delete `fixmate.db` and start the app again.
- Turn `debug=True` off in `app.py` before the final demo.

## Deploying on Vercel (demo only)

- Vercel runs `app.py` as a **serverless function** with a read-only project
  folder, so the app keeps its SQLite file in `/tmp` there instead
  (handled in `app.py` — locally the database stays next to the code).
- Set the environment variable `SECRET_KEY` in the Vercel project settings
  (a long random string). Without it, every instance invents its own key
  and logins stop working between requests.
- Jev needs its three environment variables there too: `JEV_API_KEY`,
  `JEV_BASE_URL`, `JEV_MODEL`. Without the key, the chat politely says
  Jev is temporarily unavailable.
- Be honest in the report: the Vercel database is temporary — bookings can
  disappear when a fresh instance starts. For real use, host on Render or
  PythonAnywhere, or use a hosted database.
