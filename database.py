"""SQLite storage and validation for the shop."""
import re
import sqlite3
from pathlib import Path

FIELDS = {
    "customers": ("first_name", "last_name", "address", "email", "phone"),
    "products": ("name", "description", "price", "stock"),
}
LIMIT = 1_000_000


def money(cents):
    euros = cents // 100
    remaining_cents = cents % 100
    return f"{euros},{remaining_cents:02d} €"


def number(value, label, minimum=0):
    text = str(value).strip()
    if not re.fullmatch(r"[0-9]{1,7}", text) or not minimum <= int(text) <= LIMIT:
        raise ValueError(f"{label} muss eine ganze Zahl zwischen {minimum} und {LIMIT} sein.")
    return int(text)


def price_cents(value):
    text = value.strip().replace(",", ".")
    if not re.fullmatch(r"[0-9]{1,7}(?:\.[0-9]{1,2})?", text):
        raise ValueError("Preis bitte in Euro eingeben, zum Beispiel 49,95.")
    euros, _, fraction = text.partition(".")
    return int(euros) * 100 + int(fraction.ljust(2, "0"))


class Database:
    def __init__(self, path):
        self.connection = sqlite3.connect(path, timeout=0.2)
        self.connection.execute("PRAGMA foreign_keys = ON")
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            if not self.connection.execute("SELECT 1 FROM sqlite_master WHERE name='customers'").fetchone():
                script = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
                for statement in script.split(";"):
                    if statement.strip():
                        self.connection.execute(statement)

    def rows(self, table, search=""):
        if table == "orders":
            query = """SELECT o.id, o.created, c.first_name || ' ' || c.last_name,
                       SUM(i.quantity * i.price) FROM orders o
                       JOIN customers c ON o.customer_id=c.id
                       JOIN items i ON i.order_id=o.id
                       WHERE instr(CAST(o.id AS TEXT), ?) OR instr(o.created, ?)
                       OR instr(lower(c.first_name || ' ' || c.last_name), lower(?))
                       GROUP BY o.id ORDER BY o.id DESC"""
            return self.connection.execute(query, (search,) * 3).fetchall()
        columns = ("id",) + FIELDS[table]
        conditions = " OR ".join(f"instr(lower({field}), lower(?))" for field in columns)
        return self.connection.execute(
            f"SELECT * FROM {table} WHERE {conditions} ORDER BY id", (search,) * len(columns)
        ).fetchall()

    def save_record(self, table, record_id, values):
        columns = FIELDS[table]
        values = [value.strip() for value in values]
        if table == "customers":
            if not all(values[:2]):
                raise ValueError("Bitte Vorname und Nachname eingeben.")
            if values[3] and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", values[3]):
                raise ValueError("Bitte die E-Mail-Adresse prüfen.")
        else:
            if not values[0]:
                raise ValueError("Bitte eine Artikelbezeichnung eingeben.")
            values[2] = price_cents(values[2])
            values[3] = number(values[3], "Der Lagerbestand")
        with self.connection:
            if record_id is None:
                marks = ", ".join("?" for _ in columns)
                self.connection.execute(f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({marks})", values)
            else:
                changes = ", ".join(f"{field}=?" for field in columns)
                self.connection.execute(f"UPDATE {table} SET {changes} WHERE id=?", [*values, record_id])

    def order_details(self, order_id):
        customer = self.connection.execute("SELECT customer_id FROM orders WHERE id=?", (order_id,)).fetchone()
        if not customer:
            raise ValueError("Diese Bestellung ist nicht mehr vorhanden.")
        lines = self.connection.execute("SELECT product_id, quantity, price FROM items WHERE order_id=?", (order_id,))
        return customer[0], {product: (quantity, price) for product, quantity, price in lines}

    def restore_stock(self, order_id):
        _, old_lines = self.order_details(order_id)
        for product, (quantity, _) in old_lines.items():
            self.connection.execute("UPDATE products SET stock=stock+? WHERE id=?", (quantity, product))
        self.connection.execute("DELETE FROM items WHERE order_id=?", (order_id,))
        return old_lines

    def save_order(self, order_id, customer_id, quantities):
        if not quantities:
            raise ValueError("Bitte mindestens einen Artikel hinzufügen.")
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            old_lines = {}
            if order_id is None:
                order_id = self.connection.execute("INSERT INTO orders(customer_id) VALUES (?)", (customer_id,)).lastrowid
            else:
                old_lines = self.restore_stock(order_id)
                self.connection.execute("UPDATE orders SET customer_id=? WHERE id=?", (customer_id, order_id))
            for product, value in quantities.items():
                quantity = number(value, "Die Menge", 1)
                row = self.connection.execute("SELECT name, price, stock FROM products WHERE id=?", (product,)).fetchone()
                if not row:
                    raise ValueError("Der gewählte Artikel ist nicht mehr vorhanden.")
                name, price, stock = row
                if quantity > stock:
                    raise ValueError(f"Für {name} sind nur {stock} Stück verfügbar.")
                if product in old_lines:
                    price = old_lines[product][1]
                self.connection.execute("UPDATE products SET stock=stock-? WHERE id=?", (quantity, product))
                self.connection.execute("INSERT INTO items VALUES (?, ?, ?, ?)", (order_id, product, quantity, price))
        return order_id

    def delete(self, table, record_id):
        if table not in (*FIELDS, "orders"):
            raise ValueError("Unbekannte Tabelle.")
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            if table == "orders":
                self.restore_stock(record_id)
            self.connection.execute(f"DELETE FROM {table} WHERE id=?", (record_id,))
