# Third-party components

The viewer (`app/static/`, `app/templates/`) consists of our own HTML/CSS/vanilla JS. It loads **no** external
scripts, stylesheets, icons or fonts (only `system-ui`). The repository contains no font files.

## Python dependencies (`requirements.txt`)

Checked with `pip-licenses`; versions as in `requirements.txt`, transitive packages are not listed individually.

| Package | License | Source |
|---|---|---|
| fastapi | MIT | https://github.com/fastapi/fastapi |
| uvicorn | BSD-3-Clause | https://www.uvicorn.org/ |
| jinja2 | BSD-3-Clause | https://github.com/pallets/jinja/ |
| python-multipart | Apache-2.0 | https://github.com/Kludex/python-multipart |
| httpx | BSD-3-Clause | https://github.com/encode/httpx |
| pillow | MIT-CMU (HPND) | https://python-pillow.github.io |
| ldap3 | LGPL-3.0 | https://github.com/cannatag/ldap3 |
| itsdangerous | BSD-3-Clause | https://github.com/pallets/itsdangerous/ |

Transitive packages with a notable license: `certifi` (MPL-2.0), `typing_extensions` (PSF-2.0), `uvloop` (Apache-2.0/MIT).
`ldap3` (LGPL) and `certifi` (MPL) are installed unmodified as libraries from PyPI, not copied or modified.

## Standalone programs and images (not part of this repository)

| Component | License | Integration |
|---|---|---|
| [Gotenberg](https://github.com/gotenberg/gotenberg) | MIT | separate container, called over HTTP |
| LibreOffice (in Gotenberg) | MPL-2.0 | inside the Gotenberg container |
| [Poppler](https://poppler.freedesktop.org/) (`pdftoppm`) | GPL-2.0/3.0 | separate process in the app container (Debian package `poppler-utils`), no linking |
| Carlito, Caladea (`fonts-crosextra-*`) | SIL OFL 1.1 | Debian packages in the Gotenberg image |
| Liberation Fonts (`fonts-liberation`) | SIL OFL 1.1 | Debian package in the Gotenberg image |
| Microsoft Core Fonts (`ttf-mscorefonts-installer`) | Microsoft-EULA | downloaded at build time, not in the repo; whoever builds the image accepts the EULA |
| Samba (only `dev/`) | GPL-3.0 | test AD container, local only |
