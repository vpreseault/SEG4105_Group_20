"""RIARS core logic: database, stock movements, restocking, reports, backup."""  # Module docstring: what this file contains

import csv  # Standard library module used to write CSV export files
import os  # Used to check that files exist before restoring a backup
import shutil  # Used to copy database files for backup and restore
import sqlite3  # Built-in local database engine (no server, works offline)
from datetime import datetime  # Used to timestamp every stock transaction

MOVEMENT_TYPES = ("delivery", "usage", "waste", "adjustment")  # The four allowed kinds of stock movement
REQUIRED_TABLES = {"suppliers", "ingredients", "transactions"}  # Tables a valid backup must contain

SCHEMA = """
CREATE TABLE IF NOT EXISTS suppliers (                -- One row per supplier
    id INTEGER PRIMARY KEY AUTOINCREMENT,             -- Unique supplier number
    name TEXT NOT NULL UNIQUE,                        -- Supplier name, must not repeat
    phone TEXT,                                       -- Optional phone number
    email TEXT                                        -- Optional email address
);
CREATE TABLE IF NOT EXISTS ingredients (              -- One row per ingredient
    id INTEGER PRIMARY KEY AUTOINCREMENT,             -- Unique ingredient number
    name TEXT NOT NULL UNIQUE,                        -- Ingredient name, must not repeat
    unit TEXT NOT NULL,                               -- Single base unit (kg, L, each...)
    quantity REAL NOT NULL DEFAULT 0 CHECK (quantity >= 0),          -- Current stock, never negative
    reorder_threshold REAL NOT NULL CHECK (reorder_threshold >= 0),  -- Flag when stock is at or below this
    target_quantity REAL NOT NULL CHECK (target_quantity >= 0),      -- Level to restock up to
    supplier_id INTEGER REFERENCES suppliers(id),     -- Preferred supplier (optional)
    archived INTEGER NOT NULL DEFAULT 0               -- 1 = hidden but history kept
);
CREATE TABLE IF NOT EXISTS transactions (             -- One row per stock movement
    id INTEGER PRIMARY KEY AUTOINCREMENT,             -- Unique transaction number
    ingredient_id INTEGER NOT NULL REFERENCES ingredients(id),  -- Which ingredient moved
    type TEXT NOT NULL CHECK (type IN ('delivery','usage','waste','adjustment')),  -- Kind of movement
    change REAL NOT NULL,                             -- Signed change in quantity
    balance_after REAL NOT NULL,                      -- Stock level right after this movement
    operator TEXT NOT NULL,                           -- Who recorded it (operator attribution)
    note TEXT,                                        -- Optional comment
    created_at TEXT NOT NULL                          -- ISO date-time of the movement
);
CREATE INDEX IF NOT EXISTS idx_tx_date ON transactions(created_at);  -- Speeds up date-range reports
CREATE INDEX IF NOT EXISTS idx_ing_name ON ingredients(name);        -- Speeds up ingredient searches
"""  # End of the SQL schema text


class InventoryError(Exception):  # Custom error type so the GUI can show friendly messages
    """Raised when an inventory operation is invalid."""  # Docstring for the error class


class Inventory:  # Main class that wraps every database operation
    """All RIARS operations on one local SQLite database file."""  # Class docstring

    def __init__(self, db_path):  # Constructor receives the path of the database file
        self.db_path = db_path  # Remember the path for backup and restore
        self.conn = self._connect(db_path)  # Open the connection to the database

    @staticmethod  # This helper does not need the instance
    def _connect(path):  # Opens a connection and prepares it
        conn = sqlite3.connect(path)  # Create or open the database file
        conn.row_factory = sqlite3.Row  # Let rows be read by column name
        conn.execute("PRAGMA foreign_keys = ON")  # Enforce links between tables
        conn.executescript(SCHEMA)  # Create tables and indexes if they are missing
        return conn  # Hand the ready connection back

    def close(self):  # Closes the database connection
        self.conn.close()  # Release the database file

    # ----- Suppliers -----  # Section: supplier records

    def add_supplier(self, name, phone="", email=""):  # Adds a new supplier
        name = (name or "").strip()  # Remove surrounding spaces from the name
        if not name:  # A supplier must have a name
            raise InventoryError("Supplier name is required.")  # Stop with a clear message
        try:  # Catch duplicate names
            with self.conn:  # Run inside a transaction (commit or roll back)
                cur = self.conn.execute(  # Insert the supplier row
                    "INSERT INTO suppliers (name, phone, email) VALUES (?, ?, ?)",  # Parameterized SQL (prevents injection)
                    (name, phone.strip(), email.strip()),  # Values for the placeholders
                )  # End of execute call
        except sqlite3.IntegrityError as exc:  # Raised when the name already exists
            raise InventoryError(f"Supplier '{name}' already exists.") from exc  # Friendly message
        return cur.lastrowid  # Return the new supplier's id

    def list_suppliers(self):  # Returns all suppliers
        return self.conn.execute("SELECT * FROM suppliers ORDER BY name").fetchall()  # Sorted by name

    # ----- Ingredients -----  # Section: ingredient records

    @staticmethod  # Validation helper, no instance needed
    def _number(value, label):  # Converts input to a non-negative number
        try:  # Text from the form may not be a number
            number = float(value)  # Convert to a decimal number
        except (TypeError, ValueError) as exc:  # Conversion failed
            raise InventoryError(f"{label} must be a number.") from exc  # Explain which field is wrong
        if number < 0:  # Negative values make no sense here
            raise InventoryError(f"{label} cannot be negative.")  # Reject it
        return number  # Return the clean number

    def add_ingredient(self, name, unit, threshold, target, supplier_id=None):  # Creates an ingredient
        name, unit = (name or "").strip(), (unit or "").strip()  # Clean the text inputs
        if not name or not unit:  # Both are mandatory
            raise InventoryError("Ingredient name and unit are required.")  # Explain the problem
        threshold = self._number(threshold, "Reorder threshold")  # Validate the threshold
        target = self._number(target, "Target quantity")  # Validate the target
        if target < threshold:  # Target below threshold would never clear the alert
            raise InventoryError("Target quantity must be at least the reorder threshold.")  # Reject it
        try:  # Catch duplicate names
            with self.conn:  # Atomic insert
                cur = self.conn.execute(  # Insert the new ingredient
                    "INSERT INTO ingredients (name, unit, reorder_threshold, target_quantity, supplier_id)"  # Columns to fill
                    " VALUES (?, ?, ?, ?, ?)",  # Placeholders for the values
                    (name, unit, threshold, target, supplier_id),  # The values themselves
                )  # End of execute call
        except sqlite3.IntegrityError as exc:  # Name already used
            raise InventoryError(f"Ingredient '{name}' already exists.") from exc  # Friendly message
        return cur.lastrowid  # Return the new ingredient's id

    def update_ingredient(self, ingredient_id, threshold, target, supplier_id=None):  # Changes restock settings
        threshold = self._number(threshold, "Reorder threshold")  # Validate the threshold
        target = self._number(target, "Target quantity")  # Validate the target
        if target < threshold:  # Same rule as when creating
            raise InventoryError("Target quantity must be at least the reorder threshold.")  # Reject it
        with self.conn:  # Atomic update
            self.conn.execute(  # Save the new settings
                "UPDATE ingredients SET reorder_threshold=?, target_quantity=?, supplier_id=? WHERE id=?",  # SQL update
                (threshold, target, supplier_id, ingredient_id),  # New values and which row
            )  # End of execute call

    def archive_ingredient(self, ingredient_id):  # Hides an ingredient without deleting history
        with self.conn:  # Atomic update
            self.conn.execute("UPDATE ingredients SET archived=1 WHERE id=?", (ingredient_id,))  # Mark as archived

    def get_ingredient(self, ingredient_id):  # Fetches one ingredient
        row = self.conn.execute("SELECT * FROM ingredients WHERE id=?", (ingredient_id,)).fetchone()  # Look it up
        if row is None:  # No such ingredient
            raise InventoryError("Ingredient not found.")  # Report it
        return row  # Return the row

    def search_ingredients(self, text="", include_archived=False):  # Finds ingredients by name
        sql = (  # Build the query
            "SELECT i.*, s.name AS supplier FROM ingredients i"  # Ingredient columns plus supplier name
            " LEFT JOIN suppliers s ON s.id = i.supplier_id"  # Join keeps ingredients with no supplier
            " WHERE i.name LIKE ?"  # Partial-name match
        )  # End of base query
        if not include_archived:  # Normally hide archived items
            sql += " AND i.archived = 0"  # Add the filter
        sql += " ORDER BY i.name"  # Alphabetical order
        return self.conn.execute(sql, (f"%{text.strip()}%",)).fetchall()  # Run with wildcard search text

    # ----- Stock movements -----  # Section: deliveries, usage, waste, counts

    def record_movement(self, ingredient_id, kind, amount, operator, note=""):  # Records one stock movement
        if kind not in MOVEMENT_TYPES:  # Only the four known types are allowed
            raise InventoryError(f"Unknown movement type '{kind}'.")  # Reject anything else
        operator = (operator or "").strip()  # Clean the operator name
        if not operator:  # Every movement must be attributed
            raise InventoryError("Operator name is required.")  # Explain the problem
        amount = self._number(amount, "Quantity")  # Validate the amount
        ing = self.get_ingredient(ingredient_id)  # Load the ingredient (also checks it exists)
        if ing["archived"]:  # Archived items cannot move
            raise InventoryError("Cannot record movements for an archived ingredient.")  # Reject it
        current = ing["quantity"]  # Stock before this movement
        if kind == "delivery":  # Delivery adds stock
            if amount == 0:  # A zero delivery is meaningless
                raise InventoryError("Delivery quantity must be greater than zero.")  # Reject it
            change = amount  # Positive change
        elif kind in ("usage", "waste"):  # Usage and waste remove stock
            if amount == 0:  # Zero removal is meaningless
                raise InventoryError("Quantity must be greater than zero.")  # Reject it
            if amount > current:  # Cannot remove more than we have
                raise InventoryError(f"Only {current:g} {ing['unit']} in stock.")  # Tell the user how much is left
            change = -amount  # Negative change
        else:  # Adjustment = physical count; amount is the counted quantity
            change = amount - current  # Difference between count and system value
        new_balance = round(current + change, 6)  # New stock level, rounded to avoid float noise
        with self.conn:  # One transaction: both writes succeed or neither does
            self.conn.execute(  # Save the movement record
                "INSERT INTO transactions (ingredient_id, type, change, balance_after, operator, note, created_at)"  # Columns
                " VALUES (?, ?, ?, ?, ?, ?, ?)",  # Placeholders
                (ingredient_id, kind, change, new_balance, operator, note.strip(),  # Values (part 1)
                 datetime.now().isoformat(timespec="seconds")),  # Current date-time (part 2)
            )  # End of insert
            self.conn.execute("UPDATE ingredients SET quantity=? WHERE id=?", (new_balance, ingredient_id))  # Update balance
        return new_balance  # Return the new stock level

    # ----- Restocking -----  # Section: low stock and purchase suggestions

    def low_stock(self):  # Lists ingredients at or below their threshold
        return self.conn.execute(  # Run the query
            "SELECT i.*, s.name AS supplier, (i.target_quantity - i.quantity) AS suggested"  # Columns plus suggested amount
            " FROM ingredients i LEFT JOIN suppliers s ON s.id = i.supplier_id"  # Include supplier name
            " WHERE i.archived = 0 AND i.quantity <= i.reorder_threshold"  # The low-stock rule
            " ORDER BY s.name, i.name"  # Group by supplier for easy ordering
        ).fetchall()  # Return all matching rows

    def export_restock_csv(self, path):  # Writes the restocking list to a CSV file
        rows = self.low_stock()  # Same data the screen shows, so values match
        with open(path, "w", newline="", encoding="utf-8") as f:  # Open the file for writing
            writer = csv.writer(f)  # CSV writer object
            writer.writerow(["Ingredient", "Unit", "In stock", "Threshold", "Target", "Suggested order", "Supplier"])  # Header
            for r in rows:  # One line per low-stock ingredient
                writer.writerow([r["name"], r["unit"], r["quantity"], r["reorder_threshold"],  # Ingredient values
                                 r["target_quantity"], max(r["suggested"], 0), r["supplier"] or ""])  # Order amount and supplier
        return len(rows)  # Tell the caller how many lines were written

    # ----- Reports -----  # Section: stock movement reports

    def movement_summary(self, start, end):  # Totals per ingredient and type between two dates
        return self.conn.execute(  # Run the query
            "SELECT i.name, i.unit, t.type, SUM(ABS(t.change)) AS total, COUNT(*) AS n"  # Totals and counts
            " FROM transactions t JOIN ingredients i ON i.id = t.ingredient_id"  # Link movements to ingredients
            " WHERE date(t.created_at) BETWEEN date(?) AND date(?)"  # Inclusive date range
            " GROUP BY i.name, t.type ORDER BY i.name, t.type",  # One line per ingredient and type
            (start, end),  # The date range values
        ).fetchall()  # Return all rows

    def history(self, ingredient_id=None, limit=200):  # Recent transactions, optionally for one ingredient
        sql = ("SELECT t.*, i.name FROM transactions t JOIN ingredients i ON i.id = t.ingredient_id")  # Base query
        params = []  # Query parameters
        if ingredient_id is not None:  # Filter by ingredient if asked
            sql += " WHERE t.ingredient_id = ?"  # Add the filter
            params.append(ingredient_id)  # And its value
        sql += " ORDER BY t.id DESC LIMIT ?"  # Newest first, limited
        params.append(limit)  # The limit value
        return self.conn.execute(sql, params).fetchall()  # Run and return

    # ----- Backup and restore -----  # Section: protecting the data

    def backup(self, dest_path):  # Copies the live database to a backup file
        target = sqlite3.connect(dest_path)  # Open (or create) the backup file
        try:  # Make sure the file is closed even on error
            self.conn.backup(target)  # SQLite's safe online backup
        finally:  # Always runs
            target.close()  # Close the backup file
        return dest_path  # Return where it was saved

    @staticmethod  # Does not need the instance
    def validate_backup(path):  # Checks that a file is a usable RIARS backup
        if not os.path.isfile(path):  # The file must exist
            raise InventoryError("Backup file not found.")  # Report it
        try:  # Opening a non-database file raises an error
            conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)  # Open read-only so nothing changes
            ok = conn.execute("PRAGMA integrity_check").fetchone()[0]  # SQLite's built-in corruption check
            tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}  # Table names
            conn.close()  # Close the check connection
        except sqlite3.DatabaseError as exc:  # Not a database or unreadable
            raise InventoryError("File is not a valid database.") from exc  # Report it
        if ok != "ok":  # Integrity check failed
            raise InventoryError("Backup file is corrupted.")  # Report it
        if not REQUIRED_TABLES <= tables:  # Missing RIARS tables
            raise InventoryError("File is not a RIARS backup.")  # Report it

    def restore(self, backup_path):  # Replaces the live database with a backup
        self.validate_backup(backup_path)  # Refuse to restore a bad file
        safety = self.db_path + ".before_restore"  # Name for a safety copy of current data
        self.backup(safety)  # Save current data first, in case the restore was a mistake
        self.conn.close()  # Close the live database before replacing it
        shutil.copyfile(backup_path, self.db_path)  # Copy the backup over the live file
        self.conn = self._connect(self.db_path)  # Reopen the restored database
        return safety  # Tell the caller where the safety copy is
