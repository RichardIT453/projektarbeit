import sqlite3
import tempfile
import unittest
from pathlib import Path

from database import Database


class ShopTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "shop.sqlite3"
        self.db = Database(self.path)
        self.addCleanup(self.db.connection.close)

    def test_records_and_persistence(self):
        for table, fields, changed in [
            ("customers", ["Eva", "Rad", "", "", ""], "Anna"),
            ("products", ["Helm", "", "12,34", "5"], "Tourenhelm"),
        ]:
            self.db.save_record(table, None, fields)
            key = self.db.rows(table, fields[0])[0][0]
            fields[0] = changed
            self.db.save_record(table, key, fields)
            other = Database(self.path)
            try:
                self.assertEqual(other.rows(table, changed)[0][0], key)
            finally:
                other.connection.close()
            self.db.delete(table, key)
            self.assertFalse(self.db.rows(table, changed))

    def test_order_lifecycle(self):
        key = self.db.save_order(None, 2, {2: 3, 3: 1})
        self.assertEqual(self.db.rows("orders", "Winter")[0][3], 8375)
        self.db.save_record("products", 2, ["Korb", "", "50", "9"])
        self.db.save_order(key, 1, {2: 2})
        self.assertEqual(self.db.rows("orders", "Sommer")[0][3], 4990)
        self.assertEqual(self.db.rows("products")[2][-1], 18)
        self.db.delete("orders", key)
        self.assertEqual(self.db.rows("products")[1][-1], 12)
        self.assertEqual(len(self.db.rows("orders")), 1)

    def test_rollback_and_references(self):
        before = self.db.rows("products")
        details = self.db.order_details(1)
        with self.assertRaises(ValueError):
            self.db.save_order(1, 2, {2: 1, 3: 500})
        self.assertEqual(self.db.rows("products"), before)
        self.assertEqual(self.db.order_details(1), details)
        for table, key in [("customers", 1), ("products", 2)]:
            with self.assertRaises(sqlite3.IntegrityError):
                self.db.delete(table, key)

    def test_invalid_input(self):
        for lines in [{}, {1: 0}, {1: -1}, {1: "2.5"}]:
            with self.assertRaises(ValueError):
                self.db.save_order(None, 1, lines)
        with self.assertRaises(ValueError):
            self.db.save_record("products", None, ["Rad", "", "2,555", "0"])
        self.assertEqual(len(self.db.rows("orders")), 1)
