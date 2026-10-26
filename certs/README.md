Put the certificates of your internal **root CA and sub CA** here (optional, only needed if your domain controllers use an
internal CA for LDAPS) – just copy the files in, e.g. `root-ca.crt` and `sub-ca.crt`. Allowed are `.crt`, `.cer` and `.pem`,
exported either as Base64 or binary (DER). The files are not checked into the repository (see `.gitignore`).
The app reads all files in this folder on startup and uses them to trust the LDAPS certificate of the domain controllers.

After adding or replacing files: `docker compose restart app`
