import logging
import os
import secrets
import shutil
import sqlite3
import subprocess
from datetime import datetime
from pathlib import Path

import httpx
from fastapi import BackgroundTasks, Depends, FastAPI, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from PIL import Image
from starlette.middleware.sessions import SessionMiddleware

from app import ad, localauth

DATA = Path(os.environ.get("DATA_DIR", "/data"))
PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "").rstrip("/")
GOTENBERG_URL = os.environ.get("GOTENBERG_URL", "http://gotenberg:3000")
MAX_UPLOAD_BYTES = int(os.environ.get("MAX_UPLOAD_MB", "200")) * 1024 * 1024
SLIDE_WIDTH = int(os.environ.get("SLIDE_WIDTH", "1920"))
SECRET_KEY = os.environ["SECRET_KEY"]
# the placeholder from .env.example or a short key would make session cookies forgeable
if len(SECRET_KEY) < 32 or SECRET_KEY == "change-me":
    raise RuntimeError("SECRET_KEY too short (at least 32 characters), "
                       'generate one with: python3 -c "import secrets; print(secrets.token_urlsafe(32))"')
# local = users in the database (python -m app.users), ldaps/ldap = Windows AD
AUTH_MODE = os.environ.get("AUTH_MODE", "ldaps").strip().lower()
if AUTH_MODE not in ("local", "ldap", "ldaps"):
    raise RuntimeError("AUTH_MODE must be one of: local, ldaps, ldap")
if AUTH_MODE == "ldaps" and any(not s.lower().startswith("ldaps://") for s in ad.LDAP_SERVERS):
    raise RuntimeError("AUTH_MODE=ldaps requires ldaps:// URLs in LDAP_SERVERS (use AUTH_MODE=ldap for plain LDAP)")
# only these sites may embed the viewer (no trailing "/", otherwise the origin does not match)
BOOKSTACK_ORIGINS = [o.rstrip("/") for o in os.environ.get("BOOKSTACK_ORIGINS", "").split()]

# extension -> expected magic bytes (pptx/ppsx/odp are ZIP); legacy .ppt (OLE2) is deliberately not allowed
ALLOWED = {
    "pptx": b"PK\x03\x04",
    "ppsx": b"PK\x03\x04",
    "odp": b"PK\x03\x04",
    "pdf": b"%PDF-",
}

log = logging.getLogger("folien")
HERE = Path(__file__).parent
templates = Jinja2Templates(HERE / "templates")

app = FastAPI(title="pptx-to-bookstack", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY, session_cookie="folien_session",
                   max_age=8 * 3600, same_site="lax", https_only=PUBLIC_BASE_URL.startswith("https"))


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    path = request.url.path
    h = resp.headers
    if path.startswith("/v/"):
        # viewer: only BookStack may embed it; deliberately NO X-Frame-Options (it has no allow list)
        ancestors = " ".join(BOOKSTACK_ORIGINS) or "'none'"
    else:
        ancestors = "'none'"
        h["X-Frame-Options"] = "DENY"
    if path.startswith(("/admin", "/login", "/logout")):
        h["Cache-Control"] = "no-store"
    h["Content-Security-Policy"] = (f"default-src 'self'; frame-ancestors {ancestors}; "
                                    "base-uri 'none'; form-action 'self'; object-src 'none'")
    h["X-Content-Type-Options"] = "nosniff"
    h["Referrer-Policy"] = "same-origin"
    return resp


def db(sql, *args):
    with sqlite3.connect(DATA / "app.db") as con:
        con.row_factory = sqlite3.Row
        return con.execute(sql, args).fetchall()


def init_db():
    DATA.mkdir(parents=True, exist_ok=True)
    # version = currently displayed version (0 = none yet); status = state of the last conversion
    db("""CREATE TABLE IF NOT EXISTS presentations (
        id TEXT PRIMARY KEY, title TEXT NOT NULL, status TEXT NOT NULL,
        version INTEGER NOT NULL DEFAULT 0, slides INTEGER NOT NULL DEFAULT 0,
        error TEXT, created TEXT NOT NULL)""")
    # owner = sAMAccountName of the creator (lower case)
    if "owner" not in [c["name"] for c in db("PRAGMA table_info(presentations)")]:
        db("ALTER TABLE presentations ADD COLUMN owner TEXT")
    # conversions interrupted by a restart never resume
    db("UPDATE presentations SET status='error', error='Aborted (restart)' "
       "WHERE status IN ('pending','converting')")


init_db()


def new_id():
    return secrets.token_urlsafe(12)


def check_upload(filename, head):
    """Returns the extension if extension AND magic bytes match, otherwise None."""
    ext = Path(filename or "").suffix.lower().lstrip(".")
    magic = ALLOWED.get(ext)
    return ext if magic and head.startswith(magic) else None


def authenticate(username, password):
    if AUTH_MODE == "local":
        return localauth.authenticate(username, password)
    return ad.authenticate(username, password)


def get(pid):
    rows = db("SELECT * FROM presentations WHERE id=?", pid)
    if not rows:
        raise HTTPException(404)
    return rows[0]


def convert(pid, ver):
    d = DATA / "p" / pid / f"v{ver}"
    db("UPDATE presentations SET status='converting' WHERE id=?", pid)
    try:
        src = next(d.glob("orig.*"))
        pdf = src if src.suffix == ".pdf" else d / "tmp.pdf"
        if pdf != src:
            with src.open("rb") as f:
                r = httpx.post(f"{GOTENBERG_URL}/forms/libreoffice/convert",
                               files={"files": (src.name, f)}, timeout=600)
            r.raise_for_status()
            pdf.write_bytes(r.content)
        subprocess.run(["pdftoppm", "-png", "-scale-to-x", str(SLIDE_WIDTH), "-scale-to-y", "-1",
                        str(pdf), str(d / "s")], check=True, capture_output=True, timeout=600)
        if pdf != src:
            pdf.unlink()
        # pdftoppm names the files s-1.png or s-01.png, depending on the page count
        pngs = sorted(d.glob("s-*.png"), key=lambda p: int(p.stem.split("-")[1]))
        if not pngs:
            raise RuntimeError("No slides found")
        for i, png in enumerate(pngs, 1):
            Image.open(png).save(d / f"{i}.webp", quality=85)
            png.unlink()
        db("UPDATE presentations SET status='ready', version=?, slides=?, error=NULL WHERE id=?",
           ver, len(pngs), pid)
        for old in d.parent.glob("v*"):
            if old != d:
                shutil.rmtree(old)
    except Exception as e:
        log.exception("Conversion %s v%s failed", pid, ver)
        db("UPDATE presentations SET status='error', error=? WHERE id=?", str(e)[:500], pid)
        shutil.rmtree(d, ignore_errors=True)


def iframe_code(pid):
    return (f'<iframe src="{PUBLIC_BASE_URL}/v/{pid}" width="100%" height="560" '
            f'style="border:0;aspect-ratio:16/9;height:auto" allowfullscreen loading="lazy"></iframe>')


class LoginRequired(Exception):
    pass


@app.exception_handler(LoginRequired)
def to_login(request, exc):
    return RedirectResponse("/login", status_code=303)


def csrf_token(request):
    return request.session.setdefault("csrf", secrets.token_urlsafe(24))


def check_csrf(request: Request, csrf: str = Form("")):
    expected = request.session.get("csrf")
    if not expected or not secrets.compare_digest(csrf, expected):
        raise HTTPException(403, "Invalid form – reload the page and try again.")


def current_user(request: Request):
    user = request.session.get("user")
    if not user:
        raise LoginRequired
    return user


def owned(pid, user):
    """The presentation if the user may manage it, otherwise 404 (does not reveal that it exists)."""
    p = get(pid)
    if not user["admin"] and p["owner"] != user["user"]:
        raise HTTPException(404)
    return p


def render(request, name, ctx=None, status_code=200):
    ctx = {"csrf": csrf_token(request), "user": request.session.get("user"), "auth_mode": AUTH_MODE, **(ctx or {})}
    return templates.TemplateResponse(request, name, ctx, status_code=status_code)


def render_admin(request, user, error=None, status_code=200):
    if user["admin"]:
        items = db("SELECT * FROM presentations ORDER BY created DESC")
    else:
        items = db("SELECT * FROM presentations WHERE owner=? ORDER BY created DESC", user["user"])
    busy = any(p["status"] in ("pending", "converting") for p in items)
    return render(request, "admin.html", {
        "items": items, "busy": busy, "error": error, "iframe_code": iframe_code,
        "accept": ",".join("." + e for e in ALLOWED), "max_mb": MAX_UPLOAD_BYTES // 1024 // 1024,
    }, status_code)


def store_upload(file, pid, ver):
    """Validates and stores the file as <pid>/v<ver>/orig.<ext>. Returns an error message or None."""
    # shortcut: the file is already completely in the temp directory here; the hard limit is set by the reverse proxy
    if file.size is not None and file.size > MAX_UPLOAD_BYTES:
        return f"File is larger than {MAX_UPLOAD_BYTES // 1024 // 1024} MB."
    ext = check_upload(file.filename, file.file.read(8))
    if not ext:
        return "Only genuine PPTX, PPSX, ODP or PDF files are allowed. Please save old .ppt files as .pptx in PowerPoint."
    file.file.seek(0)
    d = DATA / "p" / pid / f"v{ver}"
    d.mkdir(parents=True)
    with (d / f"orig.{ext}").open("wb") as out:
        shutil.copyfileobj(file.file, out, 1024 * 1024)
    return None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def root():
    return RedirectResponse("/admin")


@app.get("/login")
def login_form(request: Request):
    return render(request, "login.html")


@app.post("/login", dependencies=[Depends(check_csrf)])
def login(request: Request, username: str = Form(""), password: str = Form("")):
    user = authenticate(username, password)
    if not user:
        return render(request, "login.html", {"error": "Login failed – wrong username/password "
                                              "or no permission.", "username": username}, 401)
    request.session.clear()  # new session + new CSRF token after login
    request.session["user"] = user
    return RedirectResponse("/admin", status_code=303)


@app.post("/logout", dependencies=[Depends(check_csrf)])
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=303)


# check login first (-> redirect), then CSRF (-> 403)
ADMIN_POST = [Depends(current_user), Depends(check_csrf)]


@app.get("/admin")
def admin(request: Request, user=Depends(current_user)):
    return render_admin(request, user)


@app.post("/admin/upload", dependencies=ADMIN_POST)
def upload(request: Request, file: UploadFile, tasks: BackgroundTasks, user=Depends(current_user)):
    pid = new_id()
    if err := store_upload(file, pid, 1):
        return render_admin(request, user, err, 400)
    db("INSERT INTO presentations (id, title, status, created, owner) VALUES (?, ?, 'pending', ?, ?)",
       pid, Path(file.filename).stem[:200], datetime.now().isoformat(timespec="seconds"), user["user"])
    tasks.add_task(convert, pid, 1)
    return RedirectResponse("/admin", status_code=303)


@app.post("/admin/{pid}/replace", dependencies=ADMIN_POST)
def replace(request: Request, pid: str, file: UploadFile, tasks: BackgroundTasks,
            user=Depends(current_user)):
    p = owned(pid, user)
    if p["status"] in ("pending", "converting"):
        return render_admin(request, user, "This presentation is being converted right now – please wait a moment.", 409)
    # the old version stays live until the new one is ready (convert cleans up afterwards)
    ver = p["version"] + 1
    shutil.rmtree(DATA / "p" / pid / f"v{ver}", ignore_errors=True)
    if err := store_upload(file, pid, ver):
        return render_admin(request, user, err, 400)
    db("UPDATE presentations SET status='pending', title=?, error=NULL WHERE id=?",
       Path(file.filename).stem[:200], pid)
    tasks.add_task(convert, pid, ver)
    return RedirectResponse("/admin", status_code=303)


@app.post("/admin/{pid}/delete", dependencies=ADMIN_POST)
def delete(pid: str, user=Depends(current_user)):
    owned(pid, user)
    db("DELETE FROM presentations WHERE id=?", pid)
    shutil.rmtree(DATA / "p" / pid, ignore_errors=True)
    return RedirectResponse("/admin", status_code=303)


@app.get("/v/{pid}")
def viewer(request: Request, pid: str):
    p = get(pid)
    resp = templates.TemplateResponse(request, "viewer.html", {"p": p})
    resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.get("/v/{pid}/slide/{n}.webp")
def slide(pid: str, n: int):
    p = get(pid)
    if not 1 <= n <= p["slides"]:
        raise HTTPException(404)
    # the URL carries ?v=<version>; a new version changes the URL -> cacheable for a long time
    return FileResponse(DATA / "p" / pid / f"v{p['version']}" / f"{n}.webp", media_type="image/webp",
                        headers={"Cache-Control": "public, max-age=31536000, immutable"})
