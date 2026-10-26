# Security notes

## Reporting a vulnerability

Please **do not open a public issue**. Use GitHub's **Security → "Report a vulnerability"** (private security advisory).
Briefly describe what is affected and how to reproduce it.

The project is maintained on a best-effort basis; a response time cannot be guaranteed.

## Known limitations

- Slide links (`/v/<id>`) can be opened by readers **without a login**; the ID is a random token (96 bit), but not access control.
  Do not upload confidential presentations.
- Complete download protection is not possible in a browser (images can still be saved, e.g. with a screenshot).
- The login has no limit of its own for failed attempts; locking out after failed attempts is up to the AD policy,
  rate limiting belongs in the reverse proxy.
- Local users (`AUTH_MODE=local`): passwords are stored as scrypt hashes in the SQLite database in the `/data` volume; protect and back up that volume.
  `AUTH_MODE=ldap` sends passwords unencrypted – use it only in isolated test networks.
- The session is a signed cookie (valid for 8 h); "Log out" only deletes it in the browser.
- Uploaded files are processed by LibreOffice (Gotenberg) and Poppler. Only allow trusted editors
  (`LDAP_GROUP_EDITORS`) and keep the containers up to date.
- The app port (`6090`) must only be reachable from the reverse proxy (`--forwarded-allow-ips "*"` trusts the proxy headers).
