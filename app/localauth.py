"""Local users (AUTH_MODE=local): username + scrypt password hash in the SQLite database."""
import base64
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
from datetime import datetime
from pathlib import Path

USERNAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
MIN_PASSWORD_LENGTH = 10
# scrypt parameters (memory = 128 * N * r = 16 MiB); stored in the hash so they can be raised later
N, R, P = 2 ** 14, 8, 1


def _con():
    data = Path(os.environ.get("DATA_DIR", "/data"))
    data.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(data / "app.db")
    con.row_factory = sqlite3.Row
    con.execute("""CREATE TABLE IF NOT EXISTS users (
        username TEXT PRIMARY KEY, name TEXT NOT NULL, pw_hash TEXT NOT NULL,
        admin INTEGER NOT NULL DEFAULT 0, created TEXT NOT NULL)""")
    return con


def _b64(raw):
    return base64.b64encode(raw).decode()


def hash_password(password):
    salt = secrets.token_bytes(16)
    key = hashlib.scrypt(password.encode(), salt=salt, n=N, r=R, p=P, dklen=32)
    return f"scrypt${N}${R}${P}${_b64(salt)}${_b64(key)}"


def verify_password(password, stored):
    try:
        scheme, n, r, p, salt, key = stored.split("$")
        n, r, p, salt, key = int(n), int(r), int(p), base64.b64decode(salt), base64.b64decode(key)
        if scheme != "scrypt":
            return False
        test = hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p, dklen=len(key))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(test, key)


# unknown users still cost one scrypt run, so response time does not reveal which usernames exist
_DUMMY_HASH = hash_password(secrets.token_urlsafe(16))


def normalize(username):
    return (username or "").strip().lower()


def authenticate(username, password):
    """Returns {'user', 'name', 'admin'} or None (unknown user / wrong password)."""
    user = normalize(username)
    if not user or not password:
        return None
    with _con() as con:
        row = con.execute("SELECT * FROM users WHERE username=?", (user,)).fetchone()
    if not verify_password(password, row["pw_hash"] if row else _DUMMY_HASH) or not row:
        return None
    return {"user": row["username"], "name": row["name"], "admin": bool(row["admin"])}


def check_new_user(username, password):
    """Returns an error message or None."""
    if not USERNAME_RE.match(username):
        return "Username must be 1-64 characters: lower-case letters, digits, '.', '_' or '-'."
    if len(password) < MIN_PASSWORD_LENGTH:
        return f"Password must be at least {MIN_PASSWORD_LENGTH} characters long."
    return None


def add_user(username, password, name=None, admin=False):
    username = normalize(username)
    if err := check_new_user(username, password):
        raise ValueError(err)
    with _con() as con:
        try:
            con.execute("INSERT INTO users (username, name, pw_hash, admin, created) VALUES (?, ?, ?, ?, ?)",
                        (username, name or username, hash_password(password), int(admin),
                         datetime.now().isoformat(timespec="seconds")))
        except sqlite3.IntegrityError:
            raise ValueError(f"User '{username}' already exists.") from None


def set_password(username, password):
    username = normalize(username)
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters long.")
    with _con() as con:
        if not con.execute("UPDATE users SET pw_hash=? WHERE username=?",
                           (hash_password(password), username)).rowcount:
            raise ValueError(f"User '{username}' does not exist.")


def delete_user(username):
    with _con() as con:
        if not con.execute("DELETE FROM users WHERE username=?", (normalize(username),)).rowcount:
            raise ValueError(f"User '{username}' does not exist.")


def list_users():
    with _con() as con:
        return [dict(r) for r in con.execute("SELECT username, name, admin, created FROM users ORDER BY username")]
