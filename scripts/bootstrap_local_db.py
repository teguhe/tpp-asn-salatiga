"""Bootstrap role & database PostgreSQL lokal (idempotent).

Dipakai oleh `scripts/local-postgres.ps1`. Binari embedded PostgreSQL
tidak menyertakan `psql`/`createdb`, sehingga pembuatan role/database
dilakukan lewat driver murni Python (`pg8000`).

Contoh:
    python scripts/bootstrap_local_db.py \
        --superpassword postgres_dev_password \
        --dbname tpp_asn_salatiga --dbuser tpp_app --dbpassword tpp_dev_password
"""

from __future__ import annotations

import argparse
import sys

try:
    import pg8000.native
except ImportError:  # pragma: no cover - jalur bantuan manual
    print(
        "pg8000 belum terpasang. Jalankan: pip install pg8000",
        file=sys.stderr,
    )
    raise SystemExit(2)


def quote_ident(value: str) -> str:
    """Kutip identifier PostgreSQL."""
    return '"' + value.replace('"', '""') + '"'


def quote_literal(value: str) -> str:
    """Kutip literal string PostgreSQL."""
    return "'" + value.replace("'", "''") + "'"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Bootstrap role & database lokal.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5432)
    parser.add_argument("--superuser", default="postgres")
    parser.add_argument("--superpassword", default="postgres_dev_password")
    parser.add_argument("--dbname", default="tpp_asn_salatiga")
    parser.add_argument("--dbuser", default="tpp_app")
    parser.add_argument("--dbpassword", default="tpp_dev_password")

    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    connection = pg8000.native.Connection(
        user=args.superuser,
        password=args.superpassword,
        host=args.host,
        port=args.port,
        database="postgres",
        timeout=10,
    )

    try:
        role_exists = connection.run(
            "SELECT 1 FROM pg_roles WHERE rolname = :name",
            name=args.dbuser,
        )

        if not role_exists:
            connection.run(
                f"CREATE ROLE {quote_ident(args.dbuser)} "
                f"LOGIN PASSWORD {quote_literal(args.dbpassword)}",
            )
            print(f"role {args.dbuser}: dibuat")
        else:
            print(f"role {args.dbuser}: sudah ada")

        database_exists = connection.run(
            "SELECT 1 FROM pg_database WHERE datname = :name",
            name=args.dbname,
        )

        if not database_exists:
            connection.run(
                f"CREATE DATABASE {quote_ident(args.dbname)} "
                f"OWNER {quote_ident(args.dbuser)}",
            )
            print(f"database {args.dbname}: dibuat")
        else:
            print(f"database {args.dbname}: sudah ada")
    finally:
        connection.close()

    print(
        "siap: postgresql+asyncpg://"
        f"{args.dbuser}:***@{args.host}:{args.port}/{args.dbname}",
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
