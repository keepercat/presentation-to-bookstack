# For local tests ONLY: mini Active Directory (Samba AD DC) with test users (dummy passwords).
FROM debian:trixie-slim
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends samba samba-ad-dc samba-ad-provision \
 && rm -rf /var/lib/apt/lists/* /etc/samba/smb.conf
# xattrs in a TDB instead of the file system -> runs without privileged; ldap:// without TLS for tests only
RUN samba-tool domain provision --realm=TEST.LOCAL --domain=TEST --server-role=dc --dns-backend=NONE \
      --adminpass='Admin-Pass-123' --use-rfc2307 \
      --option="posix:eadb = /var/lib/samba/private/eadb.tdb" \
 && sed -i '/^\[global\]/a \\tldap server require strong auth = no' /etc/samba/smb.conf \
 && samba-tool group add Folien-Redakteure \
 && samba-tool group add Folien-Admins \
 && samba-tool user add anna 'Test-Pass-123' --given-name=Anna --surname=Redakteurin \
 && samba-tool user add bernd 'Test-Pass-123' --given-name=Bernd --surname=Redakteur \
 && samba-tool user add chef 'Test-Pass-123' --given-name=Chef --surname=Admin \
 && samba-tool user add fremd 'Test-Pass-123' --given-name=Ohne --surname=Gruppe \
 && samba-tool user add ldap-user 'Svc-Pass-123' \
 && samba-tool group addmembers Folien-Redakteure anna,bernd \
 && samba-tool group addmembers Folien-Admins chef
CMD ["samba", "-i", "--debug-stdout"]
