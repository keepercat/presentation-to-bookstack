# Deployment: from the local test to live operation

Placeholders in this guide – replace them with your real values:

| Placeholder | Meaning |
|---|---|
| `<folien-domain>` | domain of pptx-to-bookstack, e.g. `folien.example.com` |
| `<bookstack-domain>` | domain of the BookStack instance |
| `<repo-url>` | clone URL of this repository |
| `<npm-host-ip>` | IP of the Nginx Proxy Manager |

> Real domains, passwords and keys belong **only** in the `.env` on the server – never in the repository.

---

## Part A – Test locally (development machine)

> The dev compose file uses the test AD (`AUTH_MODE=ldap`). To try local users (`AUTH_MODE=local`) instead, leave it out and run `./install.sh`.

### A1. `.env`
```bash
cp .env.example .env
python3 -c "import secrets; print('SECRET_KEY=' + secrets.token_urlsafe(32))"   # put the value into .env
```
Nothing else is needed locally: `PUBLIC_BASE_URL`, `BOOKSTACK_ORIGINS` and all `LDAP_*` values
are overridden by `docker-compose.dev.yml` (local addresses + test AD). `.env` is excluded from the repository via `.gitignore`.

### A2. Start (with the dev compose file)
```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build
docker compose ps        # app must show "healthy"
```

| Service | Address |
|---|---|
| Admin (upload, list, iframe code) | http://localhost:6090/admin |
| Viewer | http://localhost:6090/v/`<ID>` |
| Login (test AD) | `anna` / `bernd` (editors), `chef` (admin), `fremd` (no group) – password `Test-Pass-123` |
| Embed test page (simulates BookStack) | http://localhost:8080/embed-test.html?id=`<ID>` |

### A3. Check
- [ ] `curl http://localhost:6090/health` → `{"status":"ok"}`
- [ ] Tests are green:
  `docker run --rm -v "$PWD":/srv -w /srv python:3.12-slim sh -c "pip install -q -r requirements.txt pytest && python -m pytest -q"`
- [ ] Upload a real PPTX under `/admin`, the status changes to "ready"; the ID appears in the list
- [ ] The viewer works in `embed-test.html?id=<ID>`: swiping, arrow keys, click, fullscreen
- [ ] `/admin` without login → redirect to `/login`
- [ ] `anna` only sees their own presentations, `chef` sees all, `fremd` cannot log in
- [ ] Embedding works only from the allowed page: `http://localhost:8080/embed-test.html?id=<ID>` shows the viewer,
      `http://127.0.0.1:8080/embed-test.html?id=<ID>` (different origin) shows an empty/blocked iframe

### A4. Stop and hand over
```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml down   # the volume is kept
```
For a release, tag the commit so you can roll back to it later:
```bash
git tag v1.0.0 && git push origin v1.0.0
```

---

## Part B – Go live (production server)

### B0. Prerequisites (once)
- [ ] Docker including the Compose plugin on the server (`docker compose version`)
- [ ] DNS: `<folien-domain>` points to the NPM host – **for all readers**, not only editors
- [ ] TLS certificate for `<folien-domain>` (Let's Encrypt if publicly resolvable, otherwise your own/internal certificate that all clients trust)
- [ ] Enough disk space for the Docker volume (originals + slide images)

### B1. Get the code onto the server
```bash
git clone <repo-url> pptx-to-bookstack
cd pptx-to-bookstack
git checkout v1.0.0        # optional: use a fixed release
```

### B2. Fill in `.env`
**Easiest:** run `./install.sh` – it asks for the login mode (`local`, `ldaps` or `ldap`), writes `.env` with a generated `SECRET_KEY`,
starts the containers and creates the first local admin. Then continue with B4. The manual way:

Create `.env` from the template; it is excluded from the repository via `.gitignore` – **enter passwords only here**:
```bash
cp .env.example .env
nano .env
chmod 600 .env
```
If new variables are added to `.env.example` in an update, copy them into your `.env` by hand.

| Variable | Value |
|---|---|
| `AUTH_MODE` | `local` (users in the app), `ldaps` (AD over LDAPS, default) or `ldap` (AD over plain LDAP, unencrypted) |
| `PUBLIC_BASE_URL` | `https://<folien-domain>` |
| `BOOKSTACK_ORIGINS` | `https://<bookstack-domain>` (append further instances separated by spaces) |
| `GOTENBERG_URL` | unchanged `http://gotenberg:3000` |
| `MAX_UPLOAD_MB` | desired limit – must match `client_max_body_size` in NPM |
| `SLIDE_WIDTH` | unchanged `1920` |
| `LDAP_SERVERS` | `ldaps://dc01.<domain> ldaps://dc02.<domain>` – first one preferred, second one on failure |
| `LDAP_BIND_USER` | service account, e.g. `ldap-user@<domain>` |
| `LDAP_BIND_PASSWORD` | password of the service account, **in single quotes** (otherwise Compose replaces `$`) |
| `LDAP_BASE_DN` | e.g. `DC=example,DC=com` |
| `LDAP_GROUP_EDITORS` | DN of the editors group – only its members may log in. **Empty** = all active domain users |
| `LDAP_GROUP_ADMINS` | full DN of the admin group – sees and manages all presentations |
| `SECRET_KEY` | random value of at least 32 characters, see below |

The `LDAP_*` variables are only used with `AUTH_MODE=ldaps` or `ldap`. With `AUTH_MODE=local` create users instead:
```bash
docker compose exec app python -m app.users add alice --admin
```

Generate `SECRET_KEY`:
```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

**Prepare Active Directory** (only for `AUTH_MODE=ldaps`/`ldap`):
- Create two groups, e.g. `pptx-editors` and `pptx-admins`, and add users (nested groups work too).
  The DN of a group is shown by `Get-ADGroup pptx-editors | Select DistinguishedName` (PowerShell).
- Service account `ldap-user`: a normal domain user is enough (any authenticated user may read),
  password does not expire, no interactive logon needed.
- dc01 and dc02 must offer LDAPS (port 636), and the Docker server must be allowed to reach both on port 636.
- If the domain controllers use a certificate from an internal CA: copy the root CA and sub CA (`.crt`, `.cer` or `.pem`, Base64 or binary) into the `certs/` folder (it is not checked in).

Check once the app is running (the password is prompted without echo):
```bash
docker compose exec app python -c "import getpass; from app import ad; print(ad.authenticate(input('User: '), getpass.getpass()))"
```
Result `{'user': ..., 'admin': ...}` = ok, `None` = wrong password, no group or DC not reachable
(details: `docker compose logs app | grep folien.ad`).

### B3. Start – **without** the dev compose file
```bash
docker compose up -d --build
docker compose ps                      # app "healthy"
curl http://localhost:6090/health      # {"status":"ok"}
```
`docker-compose.dev.yml` is **not** used on the server.

**Fonts:** The Gotenberg image contains the free substitute fonts Carlito/Caladea/Liberation (metric-compatible with Calibri,
Cambria, Arial, Times New Roman) and downloads the Microsoft Core Fonts (Arial, Verdana, Georgia, Trebuchet …) at build time via
`ttf-mscorefonts-installer`; by building it you accept the Microsoft EULA yourself. Genuine Office fonts (Calibri, Cambria, Segoe …) are licensed
and do **not** belong in the repository: put `.ttf`/`.otf` files from a licensed Office installation only on the server into the `fonts/` folder
(unpack ZIPs first, subfolders are fine), then run `docker compose restart gotenberg`. Everything works without files in `fonts/` as well. Check:
```bash
docker compose exec gotenberg fc-list : family | grep -iE 'calibri|carlito'
```

### B4. Secure the port
Only allow port `6090` for the Nginx Proxy Manager, e.g. with ufw:
```bash
ufw allow from <npm-host-ip> to any port 6090 proto tcp
```
Note: Docker port publishing partly bypasses ufw. If NPM runs on the same host, check that `6090` is really **not** reachable from another machine.

### B5. Nginx Proxy Manager – create the proxy host

**Details**
| Field | Value |
|---|---|
| Domain Names | `<folien-domain>` |
| Scheme | `http` |
| Forward Hostname / IP | IP of the Docker server |
| Forward Port | `6090` |
| Block Common Exploits | on |
| Websockets Support | off |

**SSL:** select the certificate, enable *Force SSL* and *HTTP/2*. Enable HSTS only once everything works.

**Advanced** (adjust the values to `MAX_UPLOAD_MB`):
```nginx
client_max_body_size 200m;
proxy_request_buffering off;
proxy_read_timeout 300s;
proxy_send_timeout 300s;
```

**Do not** set `X-Frame-Options` or `Content-Security-Policy` in NPM – the app sets these headers itself. An `X-Frame-Options` from NPM blocks embedding in BookStack.

### B6. Allow it in BookStack
In BookStack's `.env` or `environment:`, add the slides domain and restart BookStack:
```
ALLOWED_IFRAME_SOURCES="https://*.draw.io https://*.youtube.com https://*.youtube-nocookie.com https://*.vimeo.com https://<folien-domain>"
```

### B7. Acceptance
- [ ] `https://<folien-domain>/health` in the browser → `{"status":"ok"}`, certificate without warning
- [ ] `http://<folien-domain>` redirects to HTTPS
- [ ] Login at `https://<folien-domain>/admin` works: with `AUTH_MODE=local` using a local user (a wrong password is rejected), otherwise with a Windows account (an account without the group is rejected)
- [ ] Upload a test PPTX → status `ready`, preview correct
- [ ] Paste the iframe code into a BookStack test page → the viewer appears and works
- [ ] Check headers: `curl -sI https://<folien-domain>/login | grep -i frame` → `frame-ancestors 'none'` and `X-Frame-Options: DENY`;
      for the viewer (`curl -s -D - -o /dev/null https://<folien-domain>/v/<ID>`) there is `frame-ancestors https://<bookstack-domain>` and **no** `X-Frame-Options`
- [ ] Check the viewer on a reader's computer (without admin rights) and on a phone
- [ ] Port `6090` is **not** reachable from a foreign machine

---

## Part C – Operation

### Update to a new version
```bash
cd pptx-to-bookstack
# back up first (see below)
git pull                      # or: git fetch --tags && git checkout v1.1.0
docker compose build --pull   # rebuilds app + Gotenberg, pulling new base images
docker compose up -d
docker compose ps
```

### Backup
All data (database, originals, slide images) lives in the volume `<folder-name>_data`, so `pptx-to-bookstack_data` for the clone above (after the README quick start it is `presentation-to-bookstack_data`). Check with `docker volume ls` and adjust the name in the commands below.
```bash
docker run --rm -v pptx-to-bookstack_data:/data -v "$PWD":/backup alpine \
  tar czf /backup/folien-data-$(date +%F).tgz -C /data .
```
Also back up `.env` – without it login and sessions no longer work after a restore.

### Restore
```bash
docker compose down
docker run --rm -v pptx-to-bookstack_data:/data -v "$PWD":/backup alpine \
  sh -c 'rm -rf /data/* && tar xzf /backup/folien-data-<DATE>.tgz -C /data'
docker compose up -d
```

### Rollback
```bash
git checkout <previous-tag-or-commit>
docker compose up -d --build
```
If the update changed data: additionally restore the backup from before the update.

### Logs
```bash
docker compose logs -f app
docker compose logs -f gotenberg
```
