import os
import re
import tempfile

os.environ["DATA_DIR"] = tempfile.mkdtemp()
os.environ["SECRET_KEY"] = "test-key-" + "x" * 32

from fastapi.testclient import TestClient  # noqa: E402

from app import ad, main  # noqa: E402

PDF = b"%PDF-1.4 test"
PPTX = b"PK\x03\x04 rest"
USERS = {
    "anna": {"user": "anna", "name": "Anna", "admin": False},
    "bernd": {"user": "bernd", "name": "Bernd", "admin": False},
    "chef": {"user": "chef", "name": "Chef", "admin": True},
}


def login(name, monkeypatch):
    monkeypatch.setattr(ad, "authenticate", lambda u, p: USERS.get(u) if p == "pw" else None)
    monkeypatch.setattr(main, "convert", lambda pid, ver: None)
    c = TestClient(main.app)
    r = c.post("/login", data={"csrf": csrf(c, "/login"), "username": name, "password": "pw"},
               follow_redirects=False)
    assert r.status_code == 303, r.text
    return c


def csrf(client, url="/admin"):
    return re.search(r'name="csrf" value="([^"]+)"', client.get(url).text)[1]


def upload(client, name="x.pdf", data=PDF):
    r = client.post("/admin/upload", data={"csrf": csrf(client)}, files={"file": (name, data)},
                    follow_redirects=False)
    return r


def ids_of(user):
    return [r["id"] for r in main.db("SELECT id FROM presentations WHERE owner=?", user)]


def test_check_upload():
    assert main.check_upload("a.pptx", PPTX) == "pptx"
    assert main.check_upload("A.PDF", PDF) == "pdf"
    assert main.check_upload("a.ppt", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1") is None      # legacy .ppt is blocked
    assert main.check_upload("a.pptx", PDF) is None      # extension matches, content does not
    assert main.check_upload("a.exe", PPTX) is None      # content matches, extension does not
    assert main.check_upload("pptx", PPTX) is None       # no extension
    assert main.check_upload(None, PPTX) is None


def test_new_id():
    ids = {main.new_id() for _ in range(1000)}
    assert len(ids) == 1000
    assert all(len(i) == 16 and i.replace("-", "").replace("_", "").isalnum() for i in ids)


def test_ad_normalize_and_empty_password():
    assert ad.normalize(" EXAMPLE\\MMuster ") == "mmuster"
    assert ad.normalize("mmuster@example.com") == "mmuster"
    assert ad.authenticate("mmuster", "") is None      # never send an empty password to AD
    assert ad.authenticate("", "x") is None


def test_admin_requires_login():
    c = TestClient(main.app)
    for method, url in [("get", "/admin"), ("post", "/admin/upload"),
                        ("post", "/admin/x/replace"), ("post", "/admin/x/delete")]:
        r = getattr(c, method)(url, follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == "/login", url


def test_login_wrong_password(monkeypatch):
    monkeypatch.setattr(ad, "authenticate", lambda u, p: None)
    c = TestClient(main.app)
    r = c.post("/login", data={"csrf": csrf(c, "/login"), "username": "anna", "password": "x"})
    assert r.status_code == 401
    assert c.get("/admin", follow_redirects=False).status_code == 303


def test_csrf_required(monkeypatch):
    c = login("anna", monkeypatch)
    r = c.post("/admin/upload", data={"csrf": "wrong"}, files={"file": ("x.pdf", PDF)})
    assert r.status_code == 403
    c2 = TestClient(main.app)
    assert c2.post("/login", data={"username": "anna", "password": "pw"}).status_code == 403


def test_upload_rejects_fake(monkeypatch):
    c = login("anna", monkeypatch)
    assert upload(c, "x.pptx", b"not a zip").status_code == 400
    assert upload(c, "x.sh", PPTX).status_code == 400


def test_upload_filename_never_in_path(monkeypatch):
    c = login("anna", monkeypatch)
    before = set(ids_of("anna"))
    assert upload(c, "../../evil.pdf").status_code == 303
    (pid,) = set(ids_of("anna")) - before
    assert (main.DATA / "p" / pid / "v1" / "orig.pdf").read_bytes() == PDF
    assert main.get(pid)["title"] == "evil"


def test_ownership(monkeypatch):
    anna = login("anna", monkeypatch)
    upload(anna, "annas.pdf")
    pid = ids_of("anna")[0]
    main.db("UPDATE presentations SET status='ready' WHERE id=?", pid)

    bernd = login("bernd", monkeypatch)
    assert "annas" not in bernd.get("/admin").text                     # sees only their own
    t = csrf(bernd)
    assert bernd.post(f"/admin/{pid}/delete", data={"csrf": t}).status_code == 404
    r = bernd.post(f"/admin/{pid}/replace", data={"csrf": t}, files={"file": ("b.pdf", PDF)})
    assert r.status_code == 404
    assert main.get(pid)

    chef = login("chef", monkeypatch)
    assert "annas" in chef.get("/admin").text                          # admin sees all
    assert chef.post(f"/admin/{pid}/delete", data={"csrf": csrf(chef)}, follow_redirects=False).status_code == 303
    assert not main.db("SELECT 1 FROM presentations WHERE id=?", pid)
    assert not (main.DATA / "p" / pid).exists()


def test_replace_keeps_id_and_old_version(monkeypatch):
    c = login("anna", monkeypatch)
    upload(c, "alt.pdf")
    pid = main.db("SELECT id FROM presentations WHERE title='alt'")[0]["id"]
    main.db("UPDATE presentations SET status='ready', version=1, slides=1 WHERE id=?", pid)
    r = c.post(f"/admin/{pid}/replace", data={"csrf": csrf(c)}, files={"file": ("neu.pdf", PDF)},
               follow_redirects=False)
    assert r.status_code == 303
    p = main.get(pid)
    assert (p["title"], p["version"], p["status"]) == ("neu", 1, "pending")   # v1 stays live
    assert (main.DATA / "p" / pid / "v2" / "orig.pdf").exists()


def test_viewer_and_slides():
    c = TestClient(main.app)
    assert c.get("/v/unknown").status_code == 404
    pid = main.new_id()
    main.db("INSERT INTO presentations (id, title, status, version, slides, created) "
            "VALUES (?, 't', 'ready', 1, 2, 'x')", pid)
    d = main.DATA / "p" / pid / "v1"
    d.mkdir(parents=True)
    (d / "1.webp").write_bytes(b"img")
    r = c.get(f"/v/{pid}")
    assert r.status_code == 200 and "set-cookie" not in r.headers      # viewer without login/cookie
    assert c.get(f"/v/{pid}/slide/1.webp").content == b"img"
    assert c.get(f"/v/{pid}/slide/3.webp").status_code == 404
    assert c.get(f"/v/{pid}/slide/0.webp").status_code == 404


def test_security_headers(monkeypatch):
    monkeypatch.setattr(main, "BOOKSTACK_ORIGINS", ["https://wiki.example"])
    c = TestClient(main.app)
    pid = main.new_id()
    main.db("INSERT INTO presentations (id, title, status, created) VALUES (?, 't', 'pending', 'x')", pid)

    v = c.get(f"/v/{pid}").headers
    assert "frame-ancestors https://wiki.example;" in v["content-security-policy"]
    assert "x-frame-options" not in v                       # would block embedding in BookStack
    assert v["cache-control"] == "no-cache"

    for url in ["/login", "/health"]:
        h = c.get(url).headers
        assert "frame-ancestors 'none'" in h["content-security-policy"]
        assert h["x-frame-options"] == "DENY"
        assert h["x-content-type-options"] == "nosniff"
    assert c.get("/login").headers["cache-control"] == "no-store"

    monkeypatch.setattr(main, "BOOKSTACK_ORIGINS", [])     # nothing configured -> nobody may embed
    assert "frame-ancestors 'none'" in c.get(f"/v/{pid}").headers["content-security-policy"]


def test_short_or_placeholder_secret_key_is_rejected():
    import subprocess
    import sys
    for key in ("change-me", "short"):
        r = subprocess.run([sys.executable, "-c", "import app.main"], capture_output=True, text=True,
                           env={**os.environ, "SECRET_KEY": key})
        assert r.returncode != 0 and "SECRET_KEY" in r.stderr


def test_local_password_hash():
    from app import localauth
    stored = localauth.hash_password("correct horse battery")
    assert stored.startswith("scrypt$") and "correct" not in stored
    assert localauth.verify_password("correct horse battery", stored)
    assert not localauth.verify_password("wrong", stored)
    assert stored != localauth.hash_password("correct horse battery")   # random salt
    assert not localauth.verify_password("x", "garbage")


def test_local_users():
    from app import localauth
    localauth.add_user("Lena", "long-enough-pw", name="Lena L.")
    localauth.add_user("root1", "long-enough-pw", admin=True)
    assert localauth.authenticate(" LENA ", "long-enough-pw") == {"user": "lena", "name": "Lena L.", "admin": False}
    assert localauth.authenticate("root1", "long-enough-pw")["admin"] is True
    assert localauth.authenticate("lena", "wrong-password") is None
    assert localauth.authenticate("nobody", "long-enough-pw") is None
    assert localauth.authenticate("lena", "") is None
    for bad_name, bad_pw in [("lena", "long-enough-pw"), ("../x", "long-enough-pw"), ("", "long-enough-pw"),
                             ("ok-name", "short")]:
        try:
            localauth.add_user(bad_name, bad_pw)
        except ValueError:
            continue
        raise AssertionError((bad_name, bad_pw))
    localauth.set_password("lena", "another-long-pw")
    assert localauth.authenticate("lena", "long-enough-pw") is None
    assert localauth.authenticate("lena", "another-long-pw")
    localauth.delete_user("lena")
    assert localauth.authenticate("lena", "another-long-pw") is None
    assert [u["username"] for u in localauth.list_users()] == ["root1"]


def test_login_with_local_mode(monkeypatch):
    from app import localauth
    monkeypatch.setattr(main, "AUTH_MODE", "local")
    monkeypatch.setattr(ad, "authenticate", lambda u, p: (_ for _ in ()).throw(AssertionError("AD must not be used")))
    localauth.add_user("mike", "long-enough-pw")
    c = TestClient(main.app)
    assert "Windows" not in c.get("/login").text
    r = c.post("/login", data={"csrf": csrf(c, "/login"), "username": "mike", "password": "nope-nope-nope"})
    assert r.status_code == 401
    r = c.post("/login", data={"csrf": csrf(c, "/login"), "username": "mike", "password": "long-enough-pw"},
               follow_redirects=False)
    assert r.status_code == 303 and c.get("/admin").status_code == 200


def test_users_cli(monkeypatch, capsys):
    import io
    from app import localauth, users
    monkeypatch.setattr("sys.stdin", io.StringIO("cli-password-123\n"))
    assert users.main(["add", "cliuser", "--admin", "--password-stdin"]) == 0
    assert localauth.authenticate("cliuser", "cli-password-123")["admin"] is True
    assert users.main(["list"]) == 0 and "cliuser" in capsys.readouterr().out
    monkeypatch.setattr("sys.stdin", io.StringIO("cli-password-123\n"))
    assert users.main(["add", "cliuser", "--password-stdin"]) == 1       # duplicate
    assert users.main(["delete", "cliuser"]) == 0 and users.main(["delete", "cliuser"]) == 1


def test_invalid_auth_config_is_rejected():
    import subprocess
    import sys
    for env, text in [({"AUTH_MODE": "bogus"}, "AUTH_MODE"),
                      ({"AUTH_MODE": "ldaps", "LDAP_SERVERS": "ldap://dc.example.com"}, "ldaps://")]:
        r = subprocess.run([sys.executable, "-c", "import app.main"], capture_output=True, text=True,
                           env={**os.environ, **env})
        assert r.returncode != 0 and text in r.stderr
    ok = subprocess.run([sys.executable, "-c", "import app.main"], capture_output=True, text=True,
                        env={**os.environ, "AUTH_MODE": "ldap", "LDAP_SERVERS": "ldap://dc.example.com"})
    assert ok.returncode == 0, ok.stderr
