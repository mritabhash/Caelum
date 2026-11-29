"""Operational commands.

    python -m caelum_api.manage migrate
    python -m caelum_api.manage create-admin <email> <password>
    python -m caelum_api.manage purge
"""
from __future__ import annotations

import sys

from .config import settings
from .db import Database, new_id, now_iso
from .routes_account import purge_expired
from .security import hash_password


def main(argv: list[str]) -> int:
    d = Database(settings.database_path)
    applied = d.migrate(settings.migrations_dir)
    cmd = argv[0] if argv else "migrate"
    if cmd == "migrate":
        print("applied:", applied or "none (up to date)")
    elif cmd == "create-admin" and len(argv) == 3:
        email, pw = argv[1].lower(), argv[2]
        if len(pw) < 12:
            print("password must be at least 12 characters")
            return 1
        row = d.one("SELECT id FROM users WHERE email = ?", (email,))
        if row:
            d.execute("UPDATE users SET role = 'admin', password_hash = ? WHERE id = ?", (hash_password(pw), row["id"]))
        else:
            d.insert("users", {"id": new_id(), "email": email, "password_hash": hash_password(pw), "display_name": "Admin",
                               "role": "admin", "is_guest": 0, "created_at": now_iso()})
        d.insert("audit_log", {"id": new_id(), "action": "admin.created_via_cli", "target": email, "created_at": now_iso()})
        print("admin ready:", email)
    elif cmd == "purge":
        print("removed rows:", purge_expired(d))
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
