# CampusLoop – University Lost & Found Platform

**Find it. Claim it. Return it.**

CampusLoop is a web application where students and faculty can report lost and found belongings on a university campus, search existing reports, submit ownership claims and follow each item until it is returned. Administrators review claims and manage the return of items.

It was built as an independent academic project to practise full-stack web development: a REST API, a relational database and a responsive interface written without front-end frameworks.

> **Status:** academic project that runs locally. It has not been deployed, and it has not been reviewed or adopted by any university.

## Problem statement

Universities often rely on WhatsApp groups, social media posts, announcements and physical noticeboards to share news of lost belongings. Reports are scattered, hard to search, quickly buried and give no reliable way to confirm that the person asking for an item is its owner.

## Proposed solution

CampusLoop keeps all reports in one searchable place. Anyone can report an item, found items can be claimed with a written explanation, and an administrator decides which claim is genuine and records when the item is handed back.

## Objectives

- Design a small relational database with two linked tables.
- Build a REST API with validation, status codes and error handling.
- Build a responsive interface using only HTML, CSS and vanilla JavaScript.
- Implement a real workflow: report, search, claim, approve or reject, return.
- Document the project clearly so that it can be run, tested and extended by others.

## Main features

- **Dashboard:** total reports, unresolved lost items, available found items, returned items, pending claims and the latest reports. All figures are calculated from the database.
- **Report an item:** separate lost and found forms with category, campus location and date.
- **Explore items:** search by name, description or location, filter by category, type and status, newest first.
- **Claims:** submit an ownership claim for an open found item. A second pending claim from the same email for the same item is rejected.
- **Track my claims:** claimants can look up the status of their claims by email.
- **Administration:** review claims, approve or reject them, and mark approved items as returned.
- **Automatic rules:** approving a claim sets the item to *Claimed* and rejects the other pending claims for that item. Only an item with an approved claim can be marked *Returned*.
- **Demonstration roles:** Student, Faculty and Administrator, chosen with a selector in the header.

## Technology stack

| Layer | Technology |
|-------|-----------|
| Frontend | HTML5, CSS3, vanilla JavaScript |
| Backend | Python, FastAPI, Uvicorn |
| Validation | Pydantic |
| Templating | Jinja2 (serves the single page) |
| Database | SQLite through Python's `sqlite3` module |

## Project structure

```
CampusLoop/
├── app/
│   ├── __init__.py
│   ├── main.py          # FastAPI app, routes and role checks
│   ├── database.py      # connections, table creation, demo data
│   └── schemas.py       # Pydantic request models and constants
├── templates/
│   └── index.html       # the single page (sidebar, header, dialog)
├── static/
│   ├── style.css
│   └── script.js        # views, API calls, claim dialog
├── data/                # campusloop.db is created here on first run
├── screenshots/         # images used in this README
├── docs/
│   ├── TESTING.md
│   ├── SCREENSHOTS.md
│   └── GITHUB_UPLOAD.md
├── tests/
│   └── test_workflow.py # automated API workflow tests
├── requirements.txt
├── requirements-dev.txt
├── .gitignore
└── README.md
```

## Database schema

SQLite with foreign keys enabled. The database file is created automatically in `data/` the first time the server starts, together with a small set of fictional demonstration records.

**items**

| Column | Type | Notes |
|--------|------|-------|
| id | INTEGER | primary key |
| title | TEXT | item name |
| description | TEXT | |
| category | TEXT | Electronics, Books and Notes, Documents, Accessories, Clothing, Other |
| location | TEXT | campus location |
| report_type | TEXT | `Lost` or `Found` |
| report_date | TEXT | date lost or found (YYYY-MM-DD) |
| contact_name | TEXT | reporter name |
| contact_email | TEXT | reporter university email |
| reported_by | TEXT | `Student` or `Faculty` |
| status | TEXT | `Open`, `Claimed` or `Returned` |
| created_at | TEXT | when the report was created |

**claims**

| Column | Type | Notes |
|--------|------|-------|
| id | INTEGER | primary key |
| item_id | INTEGER | foreign key to `items.id` |
| claimant_name | TEXT | |
| claimant_email | TEXT | |
| explanation | TEXT | why the claimant owns the item |
| identifying_details | TEXT | marks, contents, colour and so on |
| status | TEXT | `Pending`, `Approved` or `Rejected` |
| created_at | TEXT | |

A unique partial index on `(item_id, lower(claimant_email))` where `status = 'Pending'` prevents duplicate pending claims at database level.

## API endpoints

Interactive documentation: <http://127.0.0.1:8000/docs>

Every request can carry an `X-Role` header with the value `student` (default), `faculty` or `admin`. In Swagger, fill in the `x-role` field of each endpoint.

| Method | Endpoint | Role | Description |
|--------|----------|------|-------------|
| GET | `/api/meta` | any | Categories, locations and statuses |
| GET | `/api/stats` | any | Dashboard statistics and recent items |
| GET | `/api/items` | any | List items. Query: `search`, `category`, `report_type`, `status` |
| GET | `/api/items/{id}` | any | One item |
| POST | `/api/items` | student, faculty | Create a lost or found report (201) |
| POST | `/api/items/{id}/claims` | student, faculty | Submit a claim for an open found item (201) |
| GET | `/api/claims?email=` | any | Claim statuses for one email address |
| GET | `/api/admin/claims` | admin | All claims. Optional `status` filter |
| POST | `/api/admin/claims/{id}/approve` | admin | Approve a claim |
| POST | `/api/admin/claims/{id}/reject` | admin | Reject a claim |
| POST | `/api/admin/items/{id}/return` | admin | Mark a claimed item as returned |

Status codes used: `200`, `201`, `400` (invalid role or rule), `403` (role not allowed), `404` (not found), `409` (conflict, such as a duplicate claim), `422` (validation error).

The contact email of a *found* item is only returned to administrators.

## Installation

Requires **Python 3.9 or newer** (developed and tested with Python 3.12).

```bash
# 1. Open a terminal in the CampusLoop folder
cd CampusLoop

# 2. Create and activate a virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
source venv/bin/activate       # macOS / Linux

# 3. Install the dependencies
pip install -r requirements.txt
```

## Running the application

```bash
uvicorn app.main:app --reload
```

Then open:

- Application: <http://127.0.0.1:8000>
- API documentation: <http://127.0.0.1:8000/docs>

Stop the server with `Ctrl + C`. To reset the data to the demonstration records, stop the server and delete `data/campusloop.db`.

## Demonstration workflow

1. Open the dashboard as **Student** and look at the statistics.
2. Go to **Explore items**, search for "calculator" and filter by category.
3. Report a lost item, then report a found item.
4. Click **Claim this item** on a found item and submit a claim.
5. Switch the selector to **Administrator** and open **Review claims**.
6. Approve one claim and reject another.
7. Click **Mark item as returned** on an approved claim.
8. Return to the dashboard and check that the numbers changed.

A full checklist is in [`docs/TESTING.md`](docs/TESTING.md). Automated tests:

```bash
pip install -r requirements-dev.txt
python -m pytest -v
```

## Screenshots

| Dashboard | Explore items |
|-----------|---------------|
| ![Dashboard](screenshots/dashboard.png) | ![Explore items](screenshots/explore.png) |

| Claim dialog | Review claims |
|--------------|---------------|
| ![Claim dialog](screenshots/claim-dialog.png) | ![Review claims](screenshots/admin-claims.png) |

## Limitations

- **No authentication.** The role selector is for demonstration only. The role is sent in an `X-Role` header that any client can change, so the API checks are not real security.
- Claim tracking uses the email address as typed, without verifying that the person owns it.
- No image uploads, notifications or email sending.
- SQLite and a single server process are suitable for a demonstration, not for many simultaneous users.
- Administrators decide claims manually. There is no audit log.

## Future improvements

- Real registration and login with hashed passwords and university email verification.
- Photo upload for reports.
- Email notifications when a claim is approved or rejected.
- An audit log of administrator decisions.
- Pagination for long item lists.
- Deployment with a production database.

## Sample data

All names and email addresses in the demonstration records are fictional and use the reserved `.example` domain.
