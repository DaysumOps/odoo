#!/usr/bin/env python3
"""Start standalone Odoo with the database settings supplied by Tower."""

import argparse
import configparser
import os
from pathlib import Path
import sys
import time

import psycopg2


def wait_for_postgres(args):
    # Mirror the database options that take precedence over libpq defaults.
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    parser.add_argument("-c", "--config", default=os.environ["ODOO_RC"])
    parser.add_argument("--db_host")
    parser.add_argument("--db_port")
    parser.add_argument("-r", "--db_user")
    parser.add_argument("-w", "--db_password")
    parser.add_argument("--db_sslmode")
    options, _ = parser.parse_known_args(args)
    config = configparser.RawConfigParser()
    config.read(options.config)
    connection = {}
    for key in ("host", "port", "user", "password", "sslmode"):
        name = "db_" + key
        value = getattr(options, name) or config.get("options", name, fallback=None)
        if value and value != "False":
            connection[key] = value

    deadline = time.monotonic() + 30
    while True:
        try:
            psycopg2.connect(dbname="postgres", connect_timeout=3, **connection).close()
            return
        except psycopg2.OperationalError:
            if time.monotonic() >= deadline:
                sys.exit("PostgreSQL is unavailable. Check the database host, role and credentials.")
            time.sleep(1)


def main(args):
    if args and args[0] in ("odoo", "--"):
        args = args[1:]
    elif args and not args[0].startswith("-"):
        os.execvp(args[0], args)

    if args and args[0] in ("scaffold", "help", "--help", "-h", "--version"):
        os.execvp("odoo", ["odoo", *args])

    # Odoo and the readiness probe both use libpq. Explicit CLI and mounted
    # config values take precedence, without putting the password on argv.
    env = os.environ
    env.setdefault("PGHOST", env.get("HOST", "db"))
    env.setdefault("PGPORT", env.get("PORT", "5432"))
    env.setdefault("PGUSER", env.get("USER") or env.get("POSTGRES_USER", "odoo"))
    if env.get("PASSWORD_FILE"):
        env["PGPASSWORD"] = Path(env["PASSWORD_FILE"]).read_text().rstrip("\r\n")
    else:
        env.setdefault("PGPASSWORD", env.get("PASSWORD") or env.get("POSTGRES_PASSWORD", "odoo"))
    wait_for_postgres(args)
    os.execvp("odoo", ["odoo", *args])


if __name__ == "__main__":
    main(sys.argv[1:])
