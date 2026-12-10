"""CampusLoop - University Lost & Found Platform (FastAPI backend).

Role handling is a demonstration feature only. The browser sends the selected
role in an "X-Role" header (student, faculty or admin) and the API checks it.
This is NOT real authentication: anyone can send any header value.
"""

import sqlite3
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.database import BASE_DIR, get_connection, init_db
from app.schemas import (
    CATEGORIES,
    CLAIM_STATUSES,
    ITEM_STATUSES,
    LOCATIONS,
    REPORT_TYPES,
    ClaimCreate,
    ItemCreate,
)

ROLES = ("student", "faculty", "admin")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()  # create tables and demo data on startup
    yield


app = FastAPI(
    title="CampusLoop API",
    description=(
        "Lost & Found platform for a university campus. "
        "Role selection is demonstration-only: set the X-Role header to "
        "student, faculty or admin."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


# ----------------------------------------------------------------------
# Role helpers (demonstration only)
# ----------------------------------------------------------------------
def get_role(x_role: str = Header(default="student")) -> str:
    role = x_role.strip().lower()
    if role not in ROLES:
        raise HTTPException(status_code=400, detail="X-Role must be student, faculty or admin.")
    return role


def require_roles(*allowed):
    """Return a dependency that only lets the listed roles through."""

    def checker(role: str = Depends(get_role)) -> str:
        if role not in allowed:
            raise HTTPException(
                status_code=403,
                detail="The " + role + " role is not allowed to do this.",
            )
        return role

    return checker


require_member = require_roles("student", "faculty")
require_admin = require_roles("admin")


# ----------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------
ITEM_SELECT = """
    SELECT items.*,
           (SELECT COUNT(*) FROM claims
             WHERE claims.item_id = items.id AND claims.status = 'Pending') AS pending_claims
    FROM items
"""


def item_to_dict(row, role):
    """Convert a database row to a dict. Contact emails of found items stay private."""
    data = dict(row)
    if data["report_type"] == "Found" and role != "admin":
        data["contact_email"] = None
    return data


def get_item_or_404(conn, item_id):
    row = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Item not found.")
    return row


def get_claim_or_404(conn, claim_id):
    row = conn.execute("SELECT * FROM claims WHERE id = ?", (claim_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Claim not found.")
    return row


def escape_like(text):
    """Escape the LIKE wildcards so a search for '50%' is treated literally."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


# ----------------------------------------------------------------------
# Page
# ----------------------------------------------------------------------
@app.get("/", include_in_schema=False)
def home(request: Request):
    return templates.TemplateResponse(request, "index.html")


# ----------------------------------------------------------------------
# Reference data and dashboard
# ----------------------------------------------------------------------
@app.get("/api/meta", tags=["Reference"])
def get_meta():
    """Categories, locations and statuses used by the forms and filters."""
    return {
        "categories": CATEGORIES,
        "locations": LOCATIONS,
        "report_types": REPORT_TYPES,
        "item_statuses": ITEM_STATUSES,
        "claim_statuses": CLAIM_STATUSES,
    }


@app.get("/api/stats", tags=["Dashboard"])
def get_stats(role: str = Depends(get_role)):
    """Dashboard numbers, calculated from the database on every request."""
    with get_connection() as conn:
        def count(sql):
            return conn.execute(sql).fetchone()[0]

        stats = {
            "total_items": count("SELECT COUNT(*) FROM items"),
            "unresolved_lost": count(
                "SELECT COUNT(*) FROM items WHERE report_type = 'Lost' AND status = 'Open'"),
            "available_found": count(
                "SELECT COUNT(*) FROM items WHERE report_type = 'Found' AND status = 'Open'"),
            "awaiting_return": count("SELECT COUNT(*) FROM items WHERE status = 'Claimed'"),
            "returned": count("SELECT COUNT(*) FROM items WHERE status = 'Returned'"),
            "pending_claims": count("SELECT COUNT(*) FROM claims WHERE status = 'Pending'"),
        }
        recent = conn.execute(
            ITEM_SELECT + " ORDER BY items.created_at DESC, items.id DESC LIMIT 6"
        ).fetchall()
    stats["recent_items"] = [item_to_dict(row, role) for row in recent]
    return stats


# ----------------------------------------------------------------------
# Items
# ----------------------------------------------------------------------
@app.get("/api/items", tags=["Items"])
def list_items(
    search: Optional[str] = Query(None, description="Matches title, description or location"),
    category: Optional[str] = None,
    report_type: Optional[str] = Query(None, description="Lost or Found"),
    status: Optional[str] = Query(None, description="Open, Claimed or Returned"),
    role: str = Depends(get_role),
):
    """List items, newest first, with optional search and filters."""
    sql = ITEM_SELECT
    conditions = []
    params = []

    if search and search.strip():
        pattern = "%" + escape_like(search.strip()) + "%"
        conditions.append(
            "(items.title LIKE ? ESCAPE '\\' OR items.description LIKE ? ESCAPE '\\' "
            "OR items.location LIKE ? ESCAPE '\\')"
        )
        params.extend([pattern, pattern, pattern])
    if category:
        conditions.append("items.category = ?")
        params.append(category)
    if report_type:
        conditions.append("items.report_type = ?")
        params.append(report_type)
    if status:
        conditions.append("items.status = ?")
        params.append(status)

    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY items.created_at DESC, items.id DESC"

    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [item_to_dict(row, role) for row in rows]


@app.get("/api/items/{item_id}", tags=["Items"])
def get_item(item_id: int, role: str = Depends(get_role)):
    with get_connection() as conn:
        row = conn.execute(ITEM_SELECT + " WHERE items.id = ?", (item_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Item not found.")
    return item_to_dict(row, role)


@app.post("/api/items", status_code=201, tags=["Items"])
def create_item(item: ItemCreate, role: str = Depends(require_member)):
    """Report a lost or found item (students and faculty)."""
    with get_connection() as conn:
        cursor = conn.execute(
            """INSERT INTO items (title, description, category, location, report_type,
                                  report_date, contact_name, contact_email, reported_by)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                item.title, item.description, item.category, item.location,
                item.report_type, item.report_date.isoformat(), item.contact_name,
                item.contact_email, role.capitalize(),
            ),
        )
        new_id = cursor.lastrowid
        row = conn.execute(ITEM_SELECT + " WHERE items.id = ?", (new_id,)).fetchone()
    return item_to_dict(row, role)


# ----------------------------------------------------------------------
# Claims
# ----------------------------------------------------------------------
@app.post("/api/items/{item_id}/claims", status_code=201, tags=["Claims"])
def create_claim(item_id: int, claim: ClaimCreate, role: str = Depends(require_member)):
    """Submit an ownership claim for an open found item."""
    with get_connection() as conn:
        item = get_item_or_404(conn, item_id)
        if item["report_type"] != "Found":
            raise HTTPException(status_code=400, detail="Ownership claims can only be made for found items.")
        if item["status"] != "Open":
            raise HTTPException(status_code=409, detail="This item is no longer open for claims.")

        duplicate = conn.execute(
            """SELECT 1 FROM claims
               WHERE item_id = ? AND lower(claimant_email) = lower(?) AND status = 'Pending'""",
            (item_id, claim.claimant_email),
        ).fetchone()
        if duplicate:
            raise HTTPException(
                status_code=409,
                detail="You already have a pending claim for this item.",
            )

        try:
            cursor = conn.execute(
                """INSERT INTO claims (item_id, claimant_name, claimant_email,
                                       explanation, identifying_details)
                   VALUES (?, ?, ?, ?, ?)""",
                (item_id, claim.claimant_name, claim.claimant_email,
                 claim.explanation, claim.identifying_details),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail="You already have a pending claim for this item.")
        new_id = cursor.lastrowid
        row = conn.execute("SELECT * FROM claims WHERE id = ?", (new_id,)).fetchone()
    return dict(row)


@app.get("/api/claims", tags=["Claims"])
def track_claims(
    email: str = Query(..., min_length=5, description="Email used when the claim was submitted"),
    role: str = Depends(get_role),
):
    """Let a claimant see the status of the claims they submitted."""
    with get_connection() as conn:
        rows = conn.execute(
            """SELECT claims.id, claims.item_id, claims.status, claims.created_at,
                      claims.explanation, items.title AS item_title,
                      items.location AS item_location, items.status AS item_status
               FROM claims JOIN items ON items.id = claims.item_id
               WHERE lower(claims.claimant_email) = lower(?)
               ORDER BY claims.created_at DESC, claims.id DESC""",
            (email.strip(),),
        ).fetchall()
    return [dict(row) for row in rows]


@app.get("/api/admin/claims", tags=["Administration"])
def admin_list_claims(
    status: Optional[str] = Query(None, description="Pending, Approved or Rejected"),
    role: str = Depends(require_admin),
):
    """All claims with details of the claimed item (administrators only)."""
    sql = """SELECT claims.*, items.title AS item_title, items.location AS item_location,
                    items.category AS item_category, items.status AS item_status,
                    items.contact_name AS finder_name, items.contact_email AS finder_email
             FROM claims JOIN items ON items.id = claims.item_id"""
    params = []
    if status:
        sql += " WHERE claims.status = ?"
        params.append(status)
    # Pending claims first, then newest first
    sql += """ ORDER BY CASE claims.status WHEN 'Pending' THEN 0 ELSE 1 END,
                        claims.created_at DESC, claims.id DESC"""
    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [dict(row) for row in rows]


@app.post("/api/admin/claims/{claim_id}/approve", tags=["Administration"])
def approve_claim(claim_id: int, role: str = Depends(require_admin)):
    """Approve a claim, mark the item Claimed and reject the other pending claims."""
    with get_connection() as conn:
        claim = get_claim_or_404(conn, claim_id)
        if claim["status"] != "Pending":
            raise HTTPException(status_code=409, detail="Only pending claims can be approved.")
        item = get_item_or_404(conn, claim["item_id"])
        if item["status"] != "Open":
            raise HTTPException(status_code=409, detail="This item has already been claimed.")

        conn.execute("UPDATE claims SET status = 'Approved' WHERE id = ?", (claim_id,))
        conn.execute("UPDATE items SET status = 'Claimed' WHERE id = ?", (item["id"],))
        rejected = conn.execute(
            "UPDATE claims SET status = 'Rejected' WHERE item_id = ? AND id != ? AND status = 'Pending'",
            (item["id"], claim_id),
        ).rowcount
    return {
        "message": "Claim approved. The item is now marked as Claimed.",
        "claim_id": claim_id,
        "other_claims_rejected": rejected,
    }


@app.post("/api/admin/claims/{claim_id}/reject", tags=["Administration"])
def reject_claim(claim_id: int, role: str = Depends(require_admin)):
    with get_connection() as conn:
        claim = get_claim_or_404(conn, claim_id)
        if claim["status"] != "Pending":
            raise HTTPException(status_code=409, detail="Only pending claims can be rejected.")
        conn.execute("UPDATE claims SET status = 'Rejected' WHERE id = ?", (claim_id,))
    return {"message": "Claim rejected.", "claim_id": claim_id}


@app.post("/api/admin/items/{item_id}/return", tags=["Administration"])
def mark_returned(item_id: int, role: str = Depends(require_admin)):
    """Mark a claimed item as returned. Requires an approved claim."""
    with get_connection() as conn:
        item = get_item_or_404(conn, item_id)
        approved = conn.execute(
            "SELECT 1 FROM claims WHERE item_id = ? AND status = 'Approved'", (item_id,)
        ).fetchone()
        if item["status"] != "Claimed" or approved is None:
            raise HTTPException(
                status_code=409,
                detail="Only an item with an approved claim can be marked as returned.",
            )
        conn.execute("UPDATE items SET status = 'Returned' WHERE id = ?", (item_id,))
    return {"message": "Item marked as returned.", "item_id": item_id}
