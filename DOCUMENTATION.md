# FixMate — Technical Documentation

**Project:** FixMate — Home Services Management System (Web Lab) with an
AI troubleshooting subsystem, "Jev" (AI Lab).
**Stack:** Python 3 / Flask / SQLite backend · plain HTML + CSS + vanilla
JavaScript frontend · System One decision-model API for the AI component.
**Author:** M. Altaaf (Fa24-BSCS-443) · Lahore Garrison University.

This document describes the complete system: architecture, every module,
the database schema, the full API reference, the AI inference pipeline,
the security model, configuration, deployment, and known limitations.

> New team members: read §1–§3 for the big picture, then §7 for the AI
> component — that is the part the viva will focus on.

---

## 1. System overview

FixMate is a home-services platform: customers browse services with
prices, create an account, book a technician for a date, manage their
bookings, and — when something at home is broken — consult **Jev**, a
troubleshooting assistant that narrows a free-text complaint down to one
of 66 predefined problems and presents structured remediation data.

The subsystems are strictly separated:

```
┌────────────────────────────────────────────────────────────┐
│ Browser (frontend/*.html + style.css, vanilla JS)          │
│  fetch() → JSON over HTTP, session cookie for identity     │
└───────────────┬────────────────────────────────────────────┘
                │
┌───────────────▼────────────────────────────────────────────┐
│ Flask application (app.py)                                 │
│  - serves static pages                                     │
│  - REST API: services, auth, bookings, escalations, Jev    │
│  - SQLite persistence (fixmate.db)                         │
└───────────────┬───────────────────────────┬────────────────┘
                │                           │
┌───────────────▼───────────────┐ ┌─────────▼─────────────────┐
│ AI subsystem (jev.py)         │ │ Knowledge base            │
│  - System One decision calls  │ │ (ai_rules_newer.py)       │
│  - confidence thresholding    │ │  66 scenarios             │
│  - deterministic emergency    │ │  22 AC · 22 electrical    │
│    gate                       │ │  22 plumbing              │
│  - response composition from  │ │  facts, urgency, emergency│
│    structured retrieval       │ │  flags, retrieval keywords│
└───────────────┬───────────────┘ └───────────────────────────┘
                │ HTTPS
┌───────────────▼────────────────────────────────────────────┐
│ System One API — model jev-1.14 (decision model)           │
│  input:  { model, state, questions }                       │
│  output: { answers: { … choice, confidence, probabilities } }│
└────────────────────────────────────────────────────────────┘
```

**Core design principle:** the model *judges*, Python *decides*.
The language-generation burden is zero — the model never produces prose,
repair steps, or safety instructions. It only assigns structured labels
(category, scenario ID) to the conversation state, and every user-visible
sentence is composed in Python from database/knowledge-base content.

---

## 2. Technology choices and why

| Layer | Choice | Rationale |
|-------|--------|-----------|
| Backend | Flask (single `app.py`) | Minimal surface; every route is explicit and readable — the course requires "no magic" |
| Database | SQLite, one file | Zero-configuration persistence; adequate for the project's scale |
| Frontend | HTML/CSS/vanilla JS | Course mandates Lab-01–07 vocabulary: no frameworks, no build step |
| HTTP client (server side) | `urllib` (standard library) | No additional dependencies; the provider supports plain HTTPS POST |
| AI | System One **decision model** (`jev-1.14`) | Deterministic, explainable classification with probabilities — the successor to a rule-based expert system rather than a text generator |
| Secrets | Environment variables + gitignored `jev.env` | Key never enters Git or the browser |

---

## 3. Frontend

Six static pages in `frontend/`, one shared `style.css`.
Design language: cream/charcoal/mustard theme (fonts: Caveat + Nunito).

| Page | File | Role |
|------|------|------|
| Home | `index.html` | Service cards with prices, search filter (`?q=`), mini AI form that deep-links into the chat (`ai.html?text=` / `?category=`) |
| Login | `login.html` | Registration + login (HTML5 validation: `required`, `minlength`, phone `pattern`; Lab-05 fieldset/legend structure) |
| Book | `book.html` | Date picker; identity comes from the session, never re-typed |
| My Bookings | `bookings.html` | Two tables: the user's bookings (with cancel) and the user's escalation cases; summary line counts both |
| AI Troubleshooter | `ai.html` | The Jev chat: message area, bubbles, typing indicator, input row (Escalate · input · Send · New), inline escalation form |
| Account | `account.html` | Current session identity, logout |

JavaScript patterns used (all beginner-readable):

- `fetch()` + `.then()` promise chains — **no async/await**, deliberately:
  `Promise.all` already covers the only concurrent-load case (bookings +
  escalations on one page), and `.then()` chains keep the code within the
  taught vocabulary;
- DOM rendering via `document.createElement` and `innerHTML` templates;
  **all user-authored strings are HTML-escaped** before insertion
  (`esc()` helper in `bookings.html`) to prevent stored XSS through
  complaint/description text;
- long text is truncated client-side (`shortText()`) for table display;
- the browser hides UI for logged-out users, but this is **cosmetic
  only** — the server enforces authentication independently (§8).

CSS constraint: external stylesheet, class/id selectors, pseudo-classes,
one `@import` font, box-model reset, inline-block cards, float-based
columns, sticky header — no Flexbox, Grid, CSS variables or media
queries, per the lab manual (the single exception is the chat input row,
which uses one small grid; flag this in the viva as a documented,
consciously accepted deviation).

---

## 4. Backend structure (`app.py`)

Single-module Flask application, ordered as:

1. **Configuration** — paths, `app.secret_key` (generated `secrets.token_hex(32)` literal; see §10 for the production improvement path).
2. **Database layer** — `get_db()` (`sqlite3.connect(..., timeout=10)` to avoid `database is locked` under concurrency), `setup_database()` with idempotent DDL and a check-then-alter migration pattern (`PRAGMA table_info` → `ALTER TABLE ... ADD COLUMN`).
3. **Auth API** — register / login / logout / me.
4. **Services & bookings API** — list, create (login-required), list own, cancel own.
5. **Escalations API** — list own (§6).
6. **Jev API** — message / history / reset / escalate (§6, §7).
7. **Static page serving** — the six HTML pages plus `style.css` and images.

Database bootstrap is automatic: on first run the tables are created and
the three services are seeded (Electrician 1500 · Plumber 1200 ·
AC Repair 3000 PKR).

Error convention: every error response is `{"error": "<message>"}` with
an appropriate status (400 validation, 401 auth, 403 ownership, 503
downstream AI unavailability).

---

## 5. Database schema (`fixmate.db`)

| Table | Columns | Notes |
|-------|---------|-------|
| `users` | `id` PK · `name` · `phone` UNIQUE NOT NULL · `password_hash` | hash via `werkzeug.security` (scrypt) |
| `services` | `id` PK · `name` · `price` | seeded once (row-count check) |
| `bookings` | `id` PK · `customer_name` · `phone` · `service_id` FK · `date` · `status` (`Pending`/`Cancelled`) · `user_id` | `user_id` added by migration; ownership-scoping column |
| `messages` | `id` PK · `user_id` FK · `role` (`user`/`assistant`) · `content` · `created_at` DEFAULT `datetime('now')` | Jev conversation store — one ongoing conversation per user (§7.6) |
| `escalations` | `id` PK · `user_id` FK · `complaint` NOT NULL · `category` · `description` NOT NULL · `notes` · `transcript` · `status` DEFAULT `'Open'` · `created_at` | `transcript` added by migration; `answers`/`candidates` are legacy questionnaire columns, unused by the current flow |

**Why a table and not the Flask session for the conversation:** the
default session is *signed but not encrypted* — anyone holding the
cookie can decode it — and cookies are size-limited (~4 KB). Storing
conversation in the session would leak chat content to the client and
break on long chats. The `messages` table keeps chat server-side,
per-user, and durable across reloads and re-logins.

---

## 6. REST API reference

Authentication model: Flask session cookie (server-side check on every
protected route; the frontend redirect is convenience only).

| Method | Route | Auth | Request body | Response |
|--------|-------|------|--------------|----------|
| GET | `/api/services` | — | — | `[{id, name, price}]` |
| GET | `/api/services/<id>` | — | — | single service |
| POST | `/api/register` | — | `{name, phone, password}` | `201 {id, name, phone}` · 400 validation · 409 duplicate phone |
| POST | `/api/login` | — | `{phone, password}` | `200 {id, name, phone}` · 401 generic *"Wrong phone number or password."* (no user enumeration) |
| POST | `/api/logout` | ✓ | — | clears session |
| GET | `/api/me` | ✓ | — | `{user}` or `{user: null}` |
| POST | `/api/bookings` | ✓ | `{date, service_id}` | `201 {id, status: Pending}` |
| GET | `/api/bookings` | ✓ | — | own bookings joined with service names |
| POST | `/api/bookings/<id>/cancel` | ✓ | — | `200 {id, status: Cancelled}` · 403 if not owner |
| GET | `/api/escalations` | ✓ | — | own cases, newest first: `[{id, complaint, description, notes, category, status, created_at}]` |
| POST | `/api/jev/message` | ✓ | `{message}` | `{reply, is_emergency, scenario?, scenario_id?}` · 503 when the model API is unavailable |
| GET | `/api/jev/history` | ✓ | — | own messages ascending `[{role, content, created_at}]` |
| POST | `/api/jev/reset` | ✓ | — | deletes own messages; starts a new conversation |
| POST | `/api/jev/escalate` | ✓ | `{description, notes, scenario_id?}` | `201 {id, status, message}` · 400 if description < 5 chars |

**Scenario-ID handling:** `scenario_id` returned by `/api/jev/message` is
the server-validated catalogue ID (never model-invented, never shown to
users as text). On escalation the backend **re-validates** it against
`SCENARIOS_BY_ID` before storing the category — a client-supplied ID is
treated only as a hint, never as trusted input.

---

## 7. AI subsystem (Jev) — detailed

### 7.1 Knowledge base (`ai_rules_newer.py`)

66 scenarios — 22 AC/cooling, 22 electrical, 22 plumbing. Each record:

| Field | Meaning |
|-------|---------|
| `id` | stable ID, e.g. `ac_013` (internal only — never shown to users) |
| `category`, `category_label` | grouping key and human label |
| `problem` | short problem name |
| `example_complaint`, `example_complaint_en` | original + English-translated exemplar |
| `key_symptoms` | discriminating symptoms |
| `likely_cause` | probable cause |
| `what_to_do` | user-safe remediation steps |
| `professional_help` | whether a technician is required |
| `urgency` | `low` / `medium` / `high` / `emergency` |
| `is_emergency`, `retrieval_keywords` | safety flag; keyword-retrieval terms |
| `requires_expert_verification` | confidence caveat flag |

Also in the file: `SCENARIOS_BY_ID` (validated lookup), `CATEGORIES`
(keys `ac`, `electrician`, `plumber`), `FALLBACK` (per-category generic
advice), `SAFETY_MESSAGES` (fixed emergency texts), `detect_emergency()`
and `normalize_text()`, plus `QUESTIONS`/`RULES` from the previous
questionnaire generation (unused by the live flow; `ai_rules.py` — the
fully old KB — is preserved untouched purely as a rollback option).

### 7.2 The model: System One decision inference

`jev-1.14` is a **decision model**, not a generative LLM. It performs
probabilistic classification over a supplied state:

```
POST {JEV_BASE_URL}
Authorization: Bearer JEV_API_KEY
{
  "model":     "jev-1.14",
  "state":     "<plain-text conversation transcript>",
  "questions": {
    "<qid>": { "type": "choice", "instructions": "...",
               "criteria": { "<option>": "<description>", ... } }
  }
}
→ { "model": "jev-1.14",
    "answers": { "<qid>": { "type": "choice", "choice": "<option>",
                             "confidence": 0.92,
                             "probabilities": { ... } } } }
```

Key characteristics: no text generation; typed question primitives
(`choice`, `noul`); per-option probability distribution plus a
self-rated confidence; negligible per-call latency and cost. HTTP
errors (including 403 from user-agent filtering — fixed by sending a
normal `User-Agent`) are converted into one internal exception,
`JevUnavailable`.

### 7.3 Per-turn inference pipeline

Every `POST /api/jev/message` executes, in order:

```
1. input validation & length cap (2000 chars)
2. persist user turn (messages table)          ← durability before inference
3. EMERGENCY GATE (§7.5) — deterministic, may short-circuit
4. state encoding: last ≤20 turns →
     "Customer: …" / "Jev asked or said: …" lines
5. STAGE 1 — category inference (3-way choice)
     confidence < 0.60 → reply template: ask the area
6. STAGE 2 — scenario identification (22-way choice,
     criteria = "problem (top-2 symptoms)" per scenario)
     confidence ≥ 0.65 → IDENTIFIED
     else            → present top-2 candidates as A/B choice
7. probe cap: after 4 non-identifying assistant turns →
     KB FALLBACK advice + escalate hint
8. response composition (Python templates) +
     structured retrieval of scenario facts from the KB
9. persist assistant turn; return JSON
```

The two confidence thresholds (0.60 category, 0.65 scenario) and the
probe cap (4) are module constants in `jev.py` — chosen to be
**explainable**: these are the exact numbers to quote when asked how a
diagnosis is accepted.

### 7.4 Hallucination mitigation

Three independent mechanisms ensure the model cannot fabricate content:

1. **Option-space constraint** — the model may only select among option
   labels that Python derived from real catalogue IDs; a `choice`
   outside `SCENARIOS_BY_ID` is discarded (set to `null`).
2. **Confidence thresholding** — below-threshold picks are never
   presented as conclusions; the reply is an explicit follow-up instead.
3. **Grounded response composition** — problem, cause, remediation,
   professional-help and urgency are retrieved from the KB record; the
   model contributes no prose. All reply sentences are Python templates,
   and the facts card is rendered client-side from the structured
   `scenario` payload.

### 7.5 Deterministic emergency gate

`jev.fresh_emergency(message)` runs **before** any model call and
**cannot be overridden** by the model:

- **Scope** — evaluates only the latest user message; history is never
  re-evaluated, so an old emergency report does not re-trigger.
- **Sentence segmentation** — text is split on `[.!?\n;]`.
- **Negation suppression** — a sentence containing a negation token
  (`not`, `no`, `never`, `without`, `nahi`, …) is skipped, so *"I do not
  smell gas anymore"* is treated as safe. (Known, accepted trade-off: a
  negated sentence that also contains a danger word is skipped
  entirely.)
- **Phrase matching** — the KB's `detect_emergency()` phrase list per
  non-negated sentence (gas leak, electric shock, sparks, burning
  smell, water near electrics, …).
- **Token co-occurrence fallback** — a Roman-Urdu-friendly check for
  cases the English phrase list may miss: `gas` + {`smell`, `leak`,
  `hissing`, `badboo`} in one sentence → gas emergency;
  `water`/`paani` + {`switch`, `socket`, `board`, `wire`, …} →
  water-electricity emergency.
- **Fixed output** — the reply is the KB's predefined `SAFETY_MESSAGES`
  text, rendered as a red bubble (`bubble-emergency`). No questions are
  asked, no diagnosis is produced.

### 7.6 Conversation state & persistence

- Storage: `messages` table keyed by `user_id`; one ongoing conversation
  per user; `POST /api/jev/reset` clears only that user's rows.
- Durability: the user's message is persisted **before** inference, so
  an API failure leaves the conversation intact and a retry re-runs
  inference over the same state.
- Failure UX: on `JevUnavailable` the API answers `503` with a friendly
  message; the client shows a non-fatal error line and keeps the
  transcript. **There is deliberately no questionnaire fallback** — the
  old Yes/No flow was retired by design decision.
- Logging: every 503 logs its underlying cause (config missing, HTTP
  status + response body excerpt, timeout) to `server.log`.

### 7.7 Escalation

The Escalate button is always visible in the input row (always
reachable, independent of the dialogue state — escalation is a user
right, not a Jev failure state). Submission composes a structured case:

- `user_id` (authenticated identity),
- `complaint` (first user turn of the conversation),
- `transcript` (up to 40 recent turns, JSON),
- `description` (required, ≥ 5 chars — validated server-side),
- `notes` (optional),
- `category` (from the re-validated `scenario_id` hint, else NULL),
- `status = 'Open'`, `created_at` (DB default).

Confirmation is a green bubble with the case ID; cases are listed under
My Bookings in their own table. A case cannot be withdrawn once
recorded.

### 7.8 Terminology map (for the viva)

| Common phrase | Precise term |
|---------------|--------------|
| "Jev understands the chat" | *state encoding of the dialogue history into the model input* |
| "Jev decides the area/problem" | *two-stage probabilistic classification (category inference → scenario identification)* |
| "how sure Jev is" | *model-estimated confidence with per-option probability distribution* |
| "Python checks the answer" | *post-inference validation against the knowledge base ID space* |
| "the app shows real facts" | *grounded response composition via structured retrieval from the knowledge base* |
| "the safety check" | *deterministic, pre-inference emergency gate (negation-aware pattern matching)* |
| "Jev gives up after a while" | *probe-cap fallback to KB generic guidance + human escalation path* |

---

## 8. Security model

| Concern | Mechanism |
|---------|-----------|
| Password storage | scrypt hash via `werkzeug.security` (`generate_password_hash` / `check_password_hash`) — never plaintext |
| Session integrity | Flask signed cookie with `app.secret_key`; forging requires the secret |
| User enumeration | login failure returns one generic message for wrong phone *or* wrong password |
| Authorization (IDOR) | every booking/message/escalation query filters by the session's `user_id`; cancel returns 403 for foreign rows; the old look-up-any-bookings-by-phone endpoint was removed |
| Server-side authz | 401 enforced inside each route; frontend redirects are cosmetic |
| XSS | user-authored text HTML-escaped before `innerHTML`; `textContent` for plain bubbles |
| SQL injection | parameterised queries only (`?` placeholders) throughout |
| Secret handling | `JEV_API_KEY` from environment or gitignored `jev.env`; never committed, never sent to the browser; 503 causes logged without echoing the key |

---

## 9. Configuration & running

Environment variables (or `jev.env`, same names, gitignored;
environment wins):

| Variable | Purpose |
|----------|---------|
| `JEV_API_KEY` | provider credential |
| `JEV_BASE_URL` | System One endpoint (POST target — the base URL itself, no `/chat/completions` suffix) |
| `JEV_MODEL` | model identifier, `jev-1.14` |
| `JEV_TIMEOUT` | optional per-call timeout in seconds (default 45) |

Run (Fish):

```fish
cd /opt/data/altaaf-user-mounts/hermes-projects/fixmate
./.venv/bin/python app.py          # http://127.0.0.1:5000
```

The database and seed services are created on first start. Without a
key the app degrades gracefully: the chat returns the friendly
"temporarily unavailable" message; bookings and services work fully.

---

## 10. Deployment & limitations

- **Local** (primary): dev server on 127.0.0.1:5000. Turn `debug=True`
  off before the final recorded demo.
- **Vercel demo**: serverless function; the project folder is read-only,
  so SQLite lives in `/tmp` there and is **ephemeral** — bookings can
  vanish between cold starts (be explicit about this in the report).
  Set `SECRET_KEY` and the `JEV_*` variables in the project settings;
  consider `JEV_TIMEOUT=8` for the platform's function time limit.
- Known limitations (honest list for the viva):
  1. Jev's reply templates are English-only; input understanding works
     for English and Roman Urdu, output does not (single-language
     response composition).
  2. Jev provides *possible* causes with an explicit disclaimer — by
     design, never a confirmed diagnosis.
  3. The negation check is sentence-level; a negated sentence that also
     contains a danger word is skipped entirely (proportional
     trade-off).
  4. `messages.user_id` has no index — irrelevant at lab scale, listed
     as future work.
  5. Escalations have no admin panel; cases are inspected via SQL.
  6. The chat input row uses one CSS grid — a conscious, documented
     deviation from the Lab-01–07-only rule.
  7. `app.secret_key` is a committed literal (generated, non-guessable);
     production path: load from environment, rotate, and rewrite Git
     history if the project ever leaves the course context.
  8. The model performs two API calls per user message (stage 1 + 2);
     cost is negligible but internet access is required.

---

## 11. Verification log (what was tested)

- **Auth**: register/login/logout/me; wrong-password path; generic 401
  message; session survives restart via signed cookie.
- **Ownership**: two-account test — user B cannot list, cancel, or read
  the history of user A (401/403 semantics).
- **Jev routes unauthenticated**: message/history/reset/escalate → 401.
- **Live model flow**: clear AC complaint → identified `ac_013`
  ("Runs all day, never cools") with KB facts card; vague complaint →
  context carried; gas emergency → red safety bubble; negated emergency
  → no trigger, flow continues; escalation → `201`, persisted with
  transcript; cross-user isolation confirmed.
- **Failure handling**: missing config / network error / bad response →
  503 + friendly message; conversation intact; retry works.
- **Regression**: services, booking create/list/cancel, login redirect
  on the book page — all unaffected by the AI subsystem.
- **Knowledge base integrity**: 66 scenarios, 22/22/22 per category,
  unique IDs, 7 emergency scenario IDs present.

---

## 12. Glossary

| Term | Meaning |
|------|---------|
| **Decision model** | a model that assigns labels/probabilities to an input instead of generating text |
| **State** | the model's input text: the encoded conversation so far |
| **Choice question** | typed question with named options + descriptions; returns best option, per-option probabilities, confidence |
| **Noul** | the System One yes/no question primitive |
| **Confidence threshold** | minimum model confidence for Python to accept a classification (0.60 area, 0.65 scenario here) |
| **Inference pipeline** | the fixed per-turn sequence: persist → emergency gate → state encoding → two-stage classification → thresholding → response composition |
| **Knowledge base (KB)** | the structured catalogue of 66 troubleshooting scenarios |
| **Grounded response composition** | building user-visible text from retrieved KB fields, never from model-generated prose |
| **Hallucination mitigation** | the three mechanisms of §7.4 (option-space constraint, thresholding, grounded composition) |
| **Emergency gate** | deterministic pre-inference safety check that can override the model |
| **Escalation** | human-handoff case record: complaint + transcript + description, owned by the user |
| **IDOR** | Insecure Direct Object Reference — accessing another user's record by guessing its ID; prevented by `user_id` scoping |
| **Scrypt** | the password-hashing algorithm used by werkzeug (slow by design) |
