# The FixMate Tour — where every technology lives

We all know the short version: *HTML is the structure, CSS is the
styling, JavaScript is the behaviour, SQLite is the memory.* This
document is the long, friendly version — it walks through the project
technology by technology and shows **exactly where each one is used and
what it is doing there**, in plain language.

Think of FixMate as a small house:

- **HTML** is the walls and rooms — where things *are*.
- **CSS** is the paint and furniture — how things *look*.
- **JavaScript** is the electricity — what happens when you *touch* something.
- **SQLite** is the cupboard with notebooks — what the house *remembers*.
- **Flask (Python)** is the butler — carries messages between the guests
  (the browser) and the cupboard (the database).

One page to keep in mind:

| Technology | Its one job | Where it lives |
|------------|-------------|----------------|
| HTML | structure of every page | `frontend/*.html` |
| CSS | looks of every page | `frontend/style.css` (one file for all six pages) |
| JavaScript | reacting to clicks/typing, calling the server, drawing updates | a `<script>` block at the bottom of each page |
| SQLite | storing users, services, bookings, chats, cases | `fixmate.db`, used only through `app.py` |
| Flask/Python | routes, rules, safety, talking to the AI | `app.py` + `jev.py` |

---

## 1. HTML — the walls and rooms

Every page follows the same gentle skeleton:

```
<head>   →  character set, phone-width hint, Google Fonts, style.css
<header> →  navbar: logo, search box, five links (current one marked active)
<section>→  the page's main content
<footer> →  brand line + a small honest note
```

HTML's specific jobs in FixMate:

1. **Forms** — the login page has two forms (register, log in), each
   wrapped in a `fieldset` with a `legend`, every field paired with a
   `label`. The booking form uses `required` and a phone `pattern`, so
   the browser itself blocks empty or silly input before anything is
   sent.
2. **Tables** — My Bookings shows two tables (bookings, escalation
   cases); the home page shows a rates table. Each has a `thead` for the
   headings and a `tbody` with an `id` — JavaScript fills that body with
   rows later.
3. **Anchors for JavaScript** — every element the script needs to touch
   has an `id` (for example `chat-input`, `send-button`, `booking-body`,
   `escalation-body`, `list-message`). JavaScript finds things by these
   names; HTML provides the name tags.
4. **Little data pockets** — the home service cards carry
   `data-service="electrician"` etc., so JavaScript can match a card to
   the right price it receives from the server.
5. **Deep links** — the home AI panel is a plain form that opens
   `ai.html?text=your+problem`, and the quick links carry
   `?category=ac`. HTML passes the message along in the URL; no magic.

Where each page's unique structure sits:

- **index.html** — hero (two columns), three service cards, rates table,
  small AI panel, "why choose us" band.
- **login.html** — register form + login form side by side.
- **book.html** — one fieldset: shows the chosen service's name and
  price, one date input, one submit.
- **bookings.html** — summary message, bookings card, escalation card.
- **ai.html** — chat panel, input row (Escalate · input · Send · New),
  error line, hidden escalation form.
- **account.html** — a "logged in" box and a "logged out" box; the
  script shows the right one.

Notice what HTML **never** does here: it does not decide colors, it
does not fetch data, it does not remember you. It only holds the rooms
open and waits.

---

## 2. CSS — the paint and furniture

One file, `frontend/style.css`, dresses all six pages. It is written in
the course's own vocabulary — classes, ids, `:hover`, `:focus`,
`:nth-child`, floats, a sticky header — with **no CSS variables, no
Flexbox, no media queries** (the one small exception: the chat input
row uses a single grid; it is written down as an accepted exception in
the documentation).

The palette is plain and warm, written as literal colors:
cream background `#F7F1E6`, lighter card cream `#FFFDF7`, charcoal text
`#26221C`, mustard accent `#F0A830`.

The stylesheet is organised with comment headings, in this order:

| Section (comment in the file) | What it dresses | Used by |
|-------------------------------|-----------------|---------|
| headings | `.page-title`, `.section-title`, the Caveat handwriting accents | all pages |
| navbar | `.navbar` sticky top bar, `.nav-link` pills, `.search-input` | all pages |
| buttons | `.button`, `.button-dark`, `.button-small`, hover lift | everywhere |
| hero | two float columns (`.hero-left`, `.hero-right`), badge, illustration box | home |
| service cards | `.service-card` inline-block cards, price, hover lift | home |
| AI panel | `.ai-panel`, quick links, scribble divider | home |
| why choose | `.why-item`, call-to-action band | home |
| data tables | `.data-card`, `.data-table`, even-row shading, `.status-chip` | home rates + bookings |
| forms | `.form-card`, `.field`, `.label`, `.input` | login, book, escalation form |
| messages | `.message`, `.message-ok`, `.message-error` | every feedback line |
| AI question/result | `.question-card`, `.result-label`, `.urgency-chip` | chat facts card |
| footer | `.footer`, brand + note | all pages |
| Jev chat | `.chat-panel`, `.chat-messages` (scrollable), `.bubble-user` (dark, floats right), `.bubble-jev` (cream, floats left), `.bubble-scenario` (dark facts card), `.bubble-emergency` (red, full width), `.chat-typing`, `.chat-input-row`, `.chat-input` | ai.html only |

A few touches worth naming in the viva:

- the navbar is **sticky** — it stays with you while you scroll;
- cards **lift slightly on hover** (a soft shadow + tiny move) — the
  page feels alive without any JavaScript;
- table rows are shaded on **every second row** (`:nth-child(even)`)
  so long lists stay readable;
- inputs show a **mustard outline on focus** — the user always knows
  where they are typing;
- chat bubbles use **floats** (the same technique as the hero columns):
  your words float right in charcoal, Jev's float left in cream, and an
  emergency message breaks the pattern with a red border so it cannot
  be mistaken for normal talk.

So the sentence "CSS is used for styling" becomes concrete: in FixMate,
CSS is the entire visual identity — layout (floats, inline-block,
sticky), components (cards, chips, tables, buttons), feedback colors
(green ok, red error), and the whole chat experience.

---

## 3. JavaScript — the electricity

HTML cannot ask the server for anything, and a form submit used to mean
a full page reload. JavaScript is present in exactly that gap: it
**listens**, **asks** (with `fetch()`), and **updates** the page gently
without reloading.

Every script uses the same three polite moves:

1. `document.getElementById(...)` — find the element by its name tag;
2. `addEventListener(...)` — "when this is clicked/typed/submitted, do this";
3. `fetch(...).then(...)` — quietly ask the server, and when the answer
   arrives, update the page.

We deliberately do **not** use `async/await` — `.then()` says the same
thing in the vocabulary the course taught, and the one place where two
requests run together (My Bookings) is handled by `Promise.all`.

Page by page, here is every script's actual job:

- **index.html** — asks `/api/services` and writes the real prices into
  the cards and the rates table (so prices live in one place, the
  database). Then it makes the search box *live*: as you type, it hides
  service cards that don't match. It also remembers `?q=` from the URL,
  so a search can be shared as a link.
- **login.html** — two submit handlers: one posts to `/api/register`,
  one to `/api/login`. On success the server sends back a session
  cookie and the script walks you to My Bookings. On failure it shows
  the server's message in red.
- **book.html** — first quietly asks `/api/me`. Not logged in? It walks
  you to the login page. Logged in? It fills your name and phone from
  your account (you never retype them), fetches the chosen service's
  name and price, and on submit sends `{date, service_id}` to
  `/api/bookings`.
- **bookings.html** — the busiest reader. It fetches `/api/bookings`
  and `/api/escalations` **together**, builds both tables row by row,
  counts everything into one friendly summary line, and handles the
  Cancel button (`POST /api/bookings/<id>/cancel`, then refreshes).
  Before showing user-typed text (a complaint, a description) it runs
  it through a small `esc()` helper that makes the text harmless — a
  typed `<script>` is displayed as text, never run.
- **ai.html** — the chat. On open: check `/api/me` (walk to login if
  needed), then fetch `/api/jev/history` and rebuild the conversation
  as bubbles. On send: show your bubble, show "Jev is thinking…",
  `POST /api/jev/message`, then draw the reply — a normal bubble, a red
  emergency bubble, or a dark facts card when Jev identified a possible
  problem. If the server says 503, it shows a soft red line
  ("temporarily unavailable") and keeps the chat — you just press Send
  again. The Escalate button opens a small form under the chat; the New
  button clears everything and starts fresh; `?text=` or `?category=`
  from the home page pre-fills the input.
- **account.html** — shows who is logged in (or the locked box), and
  the logout button calls `/api/logout` and walks you home.

And what JavaScript **never** does: it holds no passwords, makes no
rules, remembers no prices. If JavaScript were deleted, the walls,
paint and cupboard would survive — you just couldn't talk to the
butler without leaving the room.

---

## 4. SQLite — the cupboard with notebooks

All remembering happens in **one file**: `fixmate.db`, next to the
code. Only the Python butler touches it — the browser never does.

### The five notebooks (tables)

| Table | What it remembers | Who writes it | Who reads it |
|-------|-------------------|---------------|--------------|
| `users` | name, phone (unique), **hashed** password | `/api/register` | `/api/login`, `/api/me` |
| `services` | the three services and prices | seeded once, automatically | home page, book page |
| `bookings` | who booked what, when, status, `user_id` | `/api/bookings` | My Bookings, cancel |
| `messages` | every chat line with `user_id` and time | every chat turn | chat history restore |
| `escalations` | each case: complaint, transcript, description, status, time | `/api/jev/escalate` | My Bookings escalation table |

### How the cupboard is opened

Every time a route needs the database, `app.py` calls its small
`get_db()` helper, which opens `fixmate.db` and politely waits up to
10 seconds if the file is momentarily busy (that little wait fixed a
rare "database is locked" hiccup when two requests arrived together).
After writing, it calls `conn.commit()` — like closing the notebook
cover so the entry is safe — and then closes the file.

On the very first start, `setup_database()` runs: it creates any table
that does not exist yet (safe to run again and again), adds the
`user_id` and `transcript` columns to older tables if they are missing
(it checks first, then adds), and seeds the three services **only** if
the services table is empty.

### The one safety habit everywhere

Every piece of user input reaches SQL through a `?` placeholder:

```python
conn.execute("INSERT INTO bookings ... VALUES (?, ?, ?, ?)", (...))
```

The `?` hands the value to SQLite as *data*, never as *instructions* —
so even a phone number typed as `'; DROP TABLE bookings; --` is stored
as a harmless (if cheeky) phone number. There is not a single place in
the project where user text is glued into SQL by hand.

### And the remembering rule

Every notebook entry carries the owner's `user_id`, and every read
filters by it:

```python
"SELECT ... WHERE user_id = ?", (user["id"],)
```

That single habit is why one person's bookings, chats and cases are
invisible to everyone else.

---

## 5. Flask + Python — the butler

`app.py` is one readable file, top to bottom: setup, database helpers,
then the routes. A route is a named door: the browser knocks on
`/api/bookings`, Flask answers with whatever that door's function
returns — usually JSON (a neat, machine-readable list or message),
sometimes a page.

A few of the butler's specific duties:

- **sessions** — after login, Flask gives the browser a small signed
  cookie that says "this is user #18". Signed means nobody can fake it
  without the secret key. Every protected door reads it first.
- **passwords** — on register, the password is immediately turned into
  an irreversible hash (`werkzeug.security`); on login, the attempt is
  hashed the same way and compared. The real password is never stored
  anywhere.
- **the rules** — date format checks, phone checks, ownership checks,
  and the whole emergency-safety gate (in `jev.py`) are plain, readable
  Python. This is deliberate: the course wants a system where every
  rule can be pointed at in the code.
- **talking to the AI** — `jev.py` sends the conversation to the
  decision model and brings back structured answers; the full details
  live in `DOCUMENTATION.md`, §7 (that section uses the proper AI
  wording for the viva).

---

## 6. Follow one click through the house

**Booking a service:**
you fill the date (`book.html` form, HTML) → the script sends it
(JavaScript `fetch`) → the butler checks you are logged in and the
service exists (Flask) → the entry is written with your `user_id`
(SQLite `INSERT`) → the confirmation comes back → My Bookings re-reads
the notebook (`SELECT ... WHERE user_id = ?`) and the table is dressed
by the stylesheet (CSS).

**Chatting with Jev:**
you type in the input (HTML) → the script posts it (JavaScript) → the
butler saves your line and runs the safety gate (Flask + Python) → the
decision model judges the conversation (System One API) → Python
validates the answer and picks the reply (Python) → the reply line is
saved (`INSERT INTO messages`) → the bubble is drawn (JavaScript) and
dressed (CSS: dark right, cream left, red if danger).

One complaint, one booking — four technologies, each doing only its own
job, in a straight line.

---

## 7. What you will *not* find here (and why)

- **No frameworks** (React, Bootstrap, jQuery…) — the course asks for
  the taught vocabulary; every line is one we can explain.
- **No CSS variables or media queries** — same reason (one small grid
  in the chat row is documented as an accepted exception).
- **No async/await** — `.then()` says the same thing in the taught
  vocabulary; `Promise.all` covers the one concurrent case.
- **No chat inside the browser cookie** — cookies are small and only
  signed, not secret; the chat lives in the database where it belongs.
- **No ORM** — every SQL statement is written by hand and visible,
  which is exactly what the labs teach.
- **No secrets in code** — the API key sits in a gitignored
  `jev.env` (or environment variables), never in `app.py`, never in
  Git, never seen by the browser.
