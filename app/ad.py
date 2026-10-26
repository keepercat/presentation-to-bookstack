"""Login against Windows AD: a service account looks up the user, then a bind with the user's password."""
import logging
import os
import ssl
from pathlib import Path

from ldap3 import FIRST, SUBTREE, Connection, Server, ServerPool, Tls
from ldap3.core.exceptions import LDAPException
from ldap3.utils.conv import escape_filter_chars

LDAP_SERVERS = os.environ.get("LDAP_SERVERS", "").split()     # ldaps://dc01... ldaps://dc02...
LDAP_BIND_USER = os.environ.get("LDAP_BIND_USER", "")          # ldap-user@example.com
LDAP_BIND_PASSWORD = os.environ.get("LDAP_BIND_PASSWORD", "")
LDAP_BASE_DN = os.environ.get("LDAP_BASE_DN", "")              # DC=example,DC=com
LDAP_GROUP_EDITORS = os.environ.get("LDAP_GROUP_EDITORS", "")  # empty = all active domain users
LDAP_GROUP_ADMINS = os.environ.get("LDAP_GROUP_ADMINS", "")
LDAP_CA_DIR = Path(os.environ.get("LDAP_CA_DIR", "/certs"))    # root/sub CA for LDAPS; empty -> system CAs

# LDAP_MATCHING_RULE_IN_CHAIN: also takes nested groups into account
IN_CHAIN = "1.2.840.113556.1.4.1941"
DISABLED = "(!(userAccountControl:1.2.840.113556.1.4.803:=2))"

log = logging.getLogger("folien.ad")


def normalize(username):
    """'DOMAIN\\mmuster', 'mmuster@example.com', ' MMuster ' -> 'mmuster'"""
    return username.strip().split("\\")[-1].split("@")[0].lower()


def ca_data():
    """All .crt/.cer/.pem files from LDAP_CA_DIR as PEM text – whether exported as Base64 or binary (DER)."""
    pems = []
    for f in sorted(LDAP_CA_DIR.glob("*")):
        if f.suffix.lower() in (".crt", ".cer", ".pem"):
            raw = f.read_bytes()
            pems.append(raw.decode() if b"BEGIN CERTIFICATE" in raw else ssl.DER_cert_to_PEM_cert(raw))
    return "\n".join(pems) or None


_pool = None


def pool():
    # create once: the pool remembers a failed DC for 60 s and uses the next one for that time
    global _pool
    if _pool is None:
        tls = Tls(validate=ssl.CERT_REQUIRED, ca_certs_data=ca_data())
        _pool = ServerPool([Server(u, tls=tls, connect_timeout=3) for u in LDAP_SERVERS],
                           FIRST, active=1, exhaust=60)
    return _pool


def in_group(group):
    return f"(memberOf:{IN_CHAIN}:={escape_filter_chars(group)})" if group else ""


def authenticate(username, password):
    """Returns {'user', 'name', 'admin'} or None (wrong password / not in the group)."""
    user = normalize(username)
    # an empty password would be an "unauthenticated bind" in AD and would succeed
    if not user or not password:
        return None
    try:
        servers = pool()
        with Connection(servers, user=LDAP_BIND_USER, password=LDAP_BIND_PASSWORD,
                        auto_bind=True, receive_timeout=10) as svc:
            def find(group_filter):
                svc.search(LDAP_BASE_DN, f"(&(objectCategory=person)(objectClass=user)(sAMAccountName={escape_filter_chars(user)})"
                           f"{DISABLED}{group_filter})", SUBTREE, attributes=["displayName"])
                return svc.entries[0] if svc.entries else None

            # "Domain Users" is the primary group and not listed in memberOf -> empty means: no group check
            editors = f"(|{in_group(LDAP_GROUP_EDITORS)}{in_group(LDAP_GROUP_ADMINS)})" if LDAP_GROUP_EDITORS else ""
            entry = find(editors)
            if not entry:
                log.info("Login %s rejected: unknown, disabled or not in the editors/admins group", user)
                return None
            admin = bool(LDAP_GROUP_ADMINS and find(in_group(LDAP_GROUP_ADMINS)))

        con = Connection(servers, user=entry.entry_dn, password=password, receive_timeout=10)
        ok = con.bind()
        con.unbind()
        if not ok:
            log.info("Login %s rejected: wrong password", user)
            return None
        return {"user": user, "name": str(entry.displayName or user), "admin": admin}
    except LDAPException as e:
        log.warning("Login %s: AD error: %s", user, e)
        return None
