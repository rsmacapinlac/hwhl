#!/usr/bin/env python3
"""Set the Hermes web app (Conduit) login password for a family assistant.

Prompts for the password without echoing it, then stores only a scrypt hash in
the assistant's Git-ignored secrets file, in the exact format Hermes' bundled
basic-auth provider verifies (plugins/dashboard_auth/basic: scrypt$n$r$p$salt$dk).
A random session-signing secret is created once and kept on later runs, so
changing the password doesn't sign out other sessions' signing key.

The role (roles/hermes-family) copies both values into the assistant's
~/.hermes/.env when the assistant has a `webapp` entry in the inventory.

Usage: bin/hermes-family-webapp-password.py <assistant-name>     e.g. ritchie
"""

import base64
import getpass
import hashlib
import os
import secrets
import sys
from pathlib import Path

# Must match Hermes' plugins/dashboard_auth/basic parameters
N, R, P, DKLEN, SALT_BYTES = 2**14, 8, 1, 32, 16

HASH_KEY = "HERMES_DASHBOARD_BASIC_AUTH_PASSWORD_HASH"
SECRET_KEY = "HERMES_DASHBOARD_BASIC_AUTH_SECRET"


def scrypt_hash(password: str) -> str:
    salt = secrets.token_bytes(SALT_BYTES)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=N, r=R, p=P, dklen=DKLEN, maxmem=0)
    return f"scrypt${N}${R}${P}${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"


def main() -> int:
    if len(sys.argv) != 2 or not sys.argv[1].isidentifier():
        print(__doc__.strip().splitlines()[-1], file=sys.stderr)
        return 2
    name = sys.argv[1]
    repo = Path(__file__).resolve().parent.parent
    path = repo / "homelab_config/ansible/files/config/hermes-family" / f"{name}.env"
    if not path.exists():
        print(f"No secrets file for '{name}': {path}", file=sys.stderr)
        return 1

    password = getpass.getpass(f"Conduit / web app password for {name}'s assistant: ")
    if len(password) < 12:
        print("Use at least 12 characters.", file=sys.stderr)
        return 1
    if getpass.getpass("Again: ") != password:
        print("Passwords don't match; nothing changed.", file=sys.stderr)
        return 1

    lines = path.read_text().splitlines()
    existing = {l.split("=", 1)[0]: l.split("=", 1)[1] for l in lines if "=" in l}
    secret = existing.get(SECRET_KEY) or base64.b64encode(secrets.token_bytes(32)).decode()
    kept = [l for l in lines if not l.startswith((HASH_KEY + "=", SECRET_KEY + "="))]
    kept += [f"{HASH_KEY}={scrypt_hash(password)}", f"{SECRET_KEY}={secret}"]

    old_umask = os.umask(0o077)
    try:
        path.write_text("\n".join(kept) + "\n")
    finally:
        os.umask(old_umask)
    os.chmod(path, 0o600)
    print(f"Stored a password hash for {name}'s assistant (the password itself is not saved).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
