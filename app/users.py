"""Manage local users (AUTH_MODE=local). Run inside the app container:

    docker compose exec app python -m app.users add alice --admin
    docker compose exec app python -m app.users list
    docker compose exec app python -m app.users passwd alice
    docker compose exec app python -m app.users delete alice

The password is asked for interactively; --password-stdin reads it from stdin (for scripts).
"""
import argparse
import getpass
import sys

from app import localauth


def read_password(args):
    if args.password_stdin:
        return sys.stdin.readline().rstrip("\r\n")
    first = getpass.getpass("Password: ")
    if first != getpass.getpass("Repeat password: "):
        raise ValueError("Passwords do not match.")
    return first


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m app.users", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    add = sub.add_parser("add", help="create a user")
    add.add_argument("username")
    add.add_argument("--name", help="display name (default: username)")
    add.add_argument("--admin", action="store_true", help="may see and manage all presentations")
    passwd = sub.add_parser("passwd", help="set a new password")
    passwd.add_argument("username")
    delete = sub.add_parser("delete", help="delete a user (their presentations are kept)")
    delete.add_argument("username")
    sub.add_parser("list", help="list users")
    for p in (add, passwd):
        p.add_argument("--password-stdin", action="store_true", help="read the password from stdin")
    args = parser.parse_args(argv)
    try:
        if args.cmd == "add":
            localauth.add_user(args.username, read_password(args), args.name, args.admin)
            print(f"User '{localauth.normalize(args.username)}' created" + (" (admin)." if args.admin else "."))
        elif args.cmd == "passwd":
            localauth.set_password(args.username, read_password(args))
            print("Password changed.")
        elif args.cmd == "delete":
            localauth.delete_user(args.username)
            print("User deleted.")
        else:
            for u in localauth.list_users():
                print(f"{u['username']:<24} {'admin' if u['admin'] else 'editor':<7} {u['name']}")
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
