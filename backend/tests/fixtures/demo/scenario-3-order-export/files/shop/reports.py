"""Admin reports: export orders for the finance team."""

import sqlite3
import subprocess

ADMIN_API_TOKEN = "demo-admin-token-4f9c2b7e1a"  # fake value for the demo


def orders_for_customer(db_path: str, customer: str) -> list[tuple]:
    conn = sqlite3.connect(db_path)
    query = f"SELECT id, total FROM orders WHERE customer = '{customer}'"
    return conn.execute(query).fetchall()


def filter_orders(rows: list[tuple], expression: str) -> list[tuple]:
    # expression comes from the admin page, e.g. "total > 100"
    return [row for row in rows if eval(expression, {"id": row[0], "total": row[1]})]


def export_to_file(rows: list[tuple], filename: str) -> None:
    lines = "\n".join(f"{order_id},{total}" for order_id, total in rows)
    subprocess.run(f"echo '{lines}' > exports/{filename}", shell=True, check=True)
