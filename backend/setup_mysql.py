"""One-time setup of the MySQL database on this computer.

Creates the database online_store and a user that can reach only that database,
then saves the connection in .env. The administrator password is not saved.
"""
import argparse
import getpass
import secrets

import pymysql

from . import database

NAME, USER = "online_store", "store_app"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=3306)
    parser.add_argument("--admin", default="root")
    args = parser.parse_args()

    print("This is the password you chose when installing MySQL. Nothing appears as you type.")
    password = getpass.getpass(f"MySQL password for {args.admin}: ")
    try:
        admin = pymysql.connect(host=args.host, port=args.port, user=args.admin, password=password)
    except pymysql.MySQLError as error:
        raise SystemExit(f"Could not connect to MySQL: {error.args[-1]}")

    app_password = secrets.token_urlsafe(24)
    with admin, admin.cursor() as sql:
        sql.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = %s", (NAME,))
        unknown = {row[0] for row in sql.fetchall()} - set(database.metadata.tables)
        if unknown:
            raise SystemExit(f"A database called {NAME} already holds other tables. Nothing was changed.")
        sql.execute(f"CREATE DATABASE IF NOT EXISTS {NAME} CHARACTER SET utf8mb4")
        for host in ("localhost", "127.0.0.1"):
            sql.execute(f"CREATE USER IF NOT EXISTS '{USER}'@'{host}'")
            sql.execute(f"ALTER USER '{USER}'@'{host}' IDENTIFIED BY %s", (app_password,))
            sql.execute(f"GRANT ALL PRIVILEGES ON {NAME}.* TO '{USER}'@'{host}'")

    url = f"mysql://{USER}:{app_password}@{args.host}:{args.port}/{NAME}"
    env = database.ROOT / ".env"
    old = env.read_text(encoding="utf-8").splitlines() if env.exists() else []
    lines = [line for line in old if not line.startswith("DATABASE_URL=")] + [f"DATABASE_URL={url}"]
    env.write_text("\n".join(lines) + "\n", encoding="utf-8")

    database.start(url)
    print(f"Done. The store now uses the MySQL database {NAME}. Restart the store to see it.")


if __name__ == "__main__":
    main()
