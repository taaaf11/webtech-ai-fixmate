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
| AI Troubleshooter | `frontend/ai.html` | Writes a complaint, asks questions, gives a diagnosis |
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
| POST | `/api/bookings/<id>/cancel` | cancel one of your bookings |
| GET | `/api/ai/categories` | the 3 problem categories |
| POST | `/api/ai/start` | complaint text → category + questions |
| GET | `/api/ai/questions/<category>` | questions of a category |
| POST | `/api/ai/diagnose` | answers → problem + solution |

## How the AI works

It is a **rule-based expert system** (no machine learning, no model, no API).

1. The user writes a complaint: "My AC is not cooling".
2. `detect_category()` looks for keywords and finds `ac`.
3. The app sends that category's questions as data (`QUESTIONS`).
4. The user answers Yes/No.
5. The inference engine in `api_ai_diagnose()` checks every rule in `RULES`:
   a rule fires only if **all** of its conditions are answered "yes".
6. If several rules fire, the most specific one (most conditions) wins.
7. If no rule fires, the generic `FALLBACK` advice is returned.

To add a rule, add one dictionary to `RULES` in `ai_rules.py` — no code change needed.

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
- Be honest in the report: the Vercel database is temporary — bookings can
  disappear when a fresh instance starts. For real use, host on Render or
  PythonAnywhere, or use a hosted database.
