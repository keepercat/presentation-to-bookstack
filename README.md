# pptx-to-bookstack

Editors upload PowerPoint files, the app converts them into individual images and provides an
`<iframe>` code for BookStack. Readers see the presentation there (swipe, arrow keys, fullscreen) –
they never get to see the PDF or PPTX.

```
Nginx Proxy Manager (HTTPS) ──► app :6090 (FastAPI) ──► gotenberg (PPTX → PDF)
                                  │  └─ pdftoppm (PDF → WebP per slide)
                                  └─ volume /data (SQLite, originals, slide images)
```

## Usage

| Who | Where | What |
|---|---|---|
| Editor | `https://<folien-domain>/admin` | Log in (Windows account or local user, see below), drop in a PPTX, "Copy iframe code", paste into BookStack (*Insert media → Embed* or source code `</>`) |
| Editor | same | **Replace**: new file, same link – BookStack does not need to be changed. **Delete**: own presentations only |
| Admin (AD group) | same | sees and manages all presentations |
| Reader | BookStack page | viewer in the iframe, no login required |

End-user instructions: [USER_GUIDE.md](USER_GUIDE.md).

## Supported file formats

Not only PPTX: the app accepts four formats, each up to `MAX_UPLOAD_MB` (default 200 MB).

| Format | Extension | Notes |
|---|---|---|
| PowerPoint presentation | `.pptx` | converted via Gotenberg (LibreOffice) |
| PowerPoint slide show | `.ppsx` | converted via Gotenberg (LibreOffice) |
| OpenDocument presentation | `.odp` | converted via Gotenberg (LibreOffice) |
| PDF | `.pdf` | used directly, no conversion step; good fallback for rare fonts |

- **Not supported:** the legacy PowerPoint format `.ppt` (save it as `.pptx` first), and any other file type (Word, Excel, images, …).
- Both the extension **and** the first bytes of the file are checked, so a renamed file (e.g. an `.exe` called `.pptx`) is rejected.
- Animations, transitions, videos and audio are not preserved; every slide becomes an image of its final state.
- To allow further formats, extend `ALLOWED` in `app/main.py` (extension → expected magic bytes).

## Quick start

```bash
git clone https://github.com/keepercat/presentation-to-bookstack.git
cd presentation-to-bookstack
./install.sh
```

`install.sh` asks for the login mode, writes `.env` (with a generated `SECRET_KEY`), builds and starts the containers and,
for local users, creates the first admin. The app then listens on port `6090`; put a reverse proxy with HTTPS in front of it.

## Login modes

Exactly one mode per installation, set with `AUTH_MODE` in `.env`:

| `AUTH_MODE` | Who can log in | Notes |
|---|---|---|
| `local` | users stored in the app's database | no directory needed; passwords are stored as scrypt hashes (min. 10 characters) |
| `ldaps` | Windows Active Directory over LDAPS | encrypted; put an internal CA into `certs/` if the domain controllers use one |
| `ldap` | Windows Active Directory over plain LDAP | **unencrypted** – only for isolated test networks |

Manage local users (any time, no restart needed):
```bash
docker compose exec app python -m app.users add alice          # asks for the password
docker compose exec app python -m app.users add bob --admin    # admins see and manage all presentations
docker compose exec app python -m app.users list
docker compose exec app python -m app.users passwd alice
docker compose exec app python -m app.users delete alice       # their presentations are kept
```

## Operation

Everything else is described in **[deployment.md](deployment.md)**:

- **Test locally** (part A): `docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build` –
  including a test AD and an embed test page
- **Go live** (part B): fill in `.env`, `docker compose up -d --build`, Nginx Proxy Manager, `ALLOWED_IFRAME_SOURCES` in BookStack
- **Update, backup, restore, rollback** (part C) – backup = volume `/data` + `.env`

## Layout

| Path | Content |
|---|---|
| `app/main.py` | routes, upload validation, conversion, security headers |
| `app/ad.py` | login against Windows AD (LDAPS/LDAP, service account, failover) |
| `app/localauth.py`, `app/users.py` | local users (scrypt hashes in SQLite) and the `python -m app.users` tool |
| `install.sh` | interactive setup: login mode, `.env`, start, first admin |
| `app/templates/`, `app/static/` | admin page, login, viewer (vanilla JS, no external sources) |
| `gotenberg/` | Gotenberg image with free substitute fonts and Microsoft Core Fonts (downloaded at build time) |
| `fonts/` | optional: your own, licensed fonts (not in the repo) |
| `certs/` | optional: root/sub CA of an internal CA for LDAPS (not in the repo) |
| `dev/` | local only: embed test page, test AD (Samba) |
| `tests/` | pytest |

## Requirements

- Docker with the Compose plugin
- For `AUTH_MODE=ldaps`/`ldap`: Windows Active Directory (LDAPS port 636), a service account with read permissions and, optionally, two groups (editors, admins). Not needed for `AUTH_MODE=local`
- A reverse proxy with HTTPS (e.g. Nginx Proxy Manager) and a BookStack instance where `ALLOWED_IFRAME_SOURCES` can be extended
- When the Gotenberg image is built, the Microsoft Core Fonts are downloaded via `ttf-mscorefonts-installer`.
  **By building it you accept the Microsoft EULA for these fonts yourself.** If you do not want that, remove `ttf-mscorefonts-installer`
  and the matching `debconf` line in `gotenberg/Dockerfile`; the free substitute fonts (Carlito, Caladea, Liberation) remain.
- Your own licensed fonts (e.g. Calibri) and the CA certificates only live locally in `fonts/` and `certs/` and are not checked in.
- Do not publish the built Gotenberg image to a registry: the Microsoft font EULA restricts redistribution.

## Security notes

- Slide links can be opened by readers **without a login** (the link is a random, unguessable token, but not access control).
  **Do not upload confidential presentations.**
- Never check in `.env` (it holds the bind password and `SECRET_KEY`); `SECRET_KEY` must be at least 32 characters long.
- Only expose port `6090` to the reverse proxy. More notes and known limitations: [SECURITY.md](SECURITY.md).

## Status

Not affiliated with BookStack or Microsoft.

Best-effort project: there is no guarantee of support, updates or answers to issues.

## License

[MIT-0](LICENSE): do what you want with the code, no attribution required. The components used keep their own licenses: [THIRD_PARTY.md](THIRD_PARTY.md). Gotenberg (MIT) runs as a separate container,
Poppler/`pdftoppm` (GPL) as a separate process; neither is linked into the code.
