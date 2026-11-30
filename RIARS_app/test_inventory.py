"""Automated acceptance tests for the RIARS core (run with: pytest)."""  # Module docstring

import csv  # Read back the exported CSV
import time  # Measure the performance objective

import pytest  # Test framework

from inventory_core import Inventory, InventoryError  # Code under test


@pytest.fixture  # Reusable setup for every test
def inv(tmp_path):  # Gives each test a fresh database in a temporary folder
    i = Inventory(str(tmp_path / "test.db"))  # New empty database
    yield i  # Hand it to the test
    i.close()  # Clean up afterwards


def _flour(inv):  # Helper: create a standard test ingredient
    sup = inv.add_supplier("Sysco")  # One supplier
    return inv.add_ingredient("Flour", "kg", 10, 50, sup)  # Threshold 10, target 50


def test_movements_update_balance(inv):  # Inventory calculations criterion
    fid = _flour(inv)  # Create flour
    assert inv.record_movement(fid, "delivery", 40, "Ana") == 40  # +40
    assert inv.record_movement(fid, "usage", 12.5, "Ana") == 27.5  # -12.5
    assert inv.record_movement(fid, "waste", 2.5, "Ana") == 25  # -2.5
    assert inv.record_movement(fid, "adjustment", 23, "Ana") == 23  # Count says 23
    assert [r["type"] for r in inv.history(fid)] == ["adjustment", "waste", "usage", "delivery"]  # All logged


def test_invalid_movement_saves_nothing(inv):  # Input validation / atomicity criterion
    fid = _flour(inv)  # Create flour
    inv.record_movement(fid, "delivery", 5, "Ana")  # Stock = 5
    for bad in [("usage", 6, "Ana"), ("delivery", -1, "Ana"), ("delivery", "abc", "Ana"),  # Invalid inputs
                ("usage", 1, ""), ("theft", 1, "Ana")]:  # More invalid inputs
        with pytest.raises(InventoryError):  # Each must be rejected
            inv.record_movement(fid, *bad)  # Try it
    assert inv.get_ingredient(fid)["quantity"] == 5  # Balance unchanged
    assert len(inv.history(fid)) == 1  # No partial transaction rows


def test_low_stock_flags_exactly(inv):  # Low-stock detection criterion
    fid = _flour(inv)  # Threshold 10
    sid = inv.add_ingredient("Salt", "kg", 2, 8)  # Threshold 2
    inv.record_movement(fid, "delivery", 10, "Ana")  # At threshold -> flagged
    inv.record_movement(sid, "delivery", 3, "Ana")  # Above threshold -> not flagged
    low = {r["name"]: r["suggested"] for r in inv.low_stock()}  # Low items and suggestions
    assert low == {"Flour": 40}  # Only flour, suggest 50 - 10


def test_csv_matches_screen(inv, tmp_path):  # Export criterion
    _flour(inv)  # Stock 0, so flagged
    path = tmp_path / "r.csv"  # Output file
    assert inv.export_restock_csv(str(path)) == 1  # One line written
    rows = list(csv.reader(open(path, encoding="utf-8")))  # Read it back
    assert rows[1][0] == "Flour" and float(rows[1][5]) == 50 and rows[1][6] == "Sysco"  # Values match


def test_archive_keeps_history(inv):  # Ingredient management criterion
    fid = _flour(inv)  # Create flour
    inv.record_movement(fid, "delivery", 5, "Ana")  # One movement
    inv.archive_ingredient(fid)  # Archive it
    assert inv.search_ingredients("Flour") == []  # Hidden from normal search
    assert len(inv.history(fid)) == 1  # History preserved
    with pytest.raises(InventoryError):  # Cannot move archived stock
        inv.record_movement(fid, "delivery", 1, "Ana")


def test_backup_restore_roundtrip(inv, tmp_path):  # Backup and restore criterion
    fid = _flour(inv)  # Create flour
    inv.record_movement(fid, "delivery", 30, "Ana")  # Stock 30
    bk = str(tmp_path / "bk.db")  # Backup path
    inv.backup(bk)  # Take backup
    inv.record_movement(fid, "usage", 20, "Ana")  # Change data after backup
    inv.restore(bk)  # Restore
    assert inv.get_ingredient(fid)["quantity"] == 30  # Balance restored
    assert len(inv.history(fid)) == 1  # History restored


def test_restore_rejects_bad_file(inv, tmp_path):  # Restore validation
    bad = tmp_path / "bad.db"  # Not a database
    bad.write_text("hello")  # Junk content
    with pytest.raises(InventoryError):  # Must be refused
        inv.restore(str(bad))


def test_performance_500_items_10000_tx(inv):  # 2-second performance objective
    ids = [inv.add_ingredient(f"Item {n}", "kg", 5, 20) for n in range(500)]  # 500 ingredients
    with inv.conn:  # Bulk-load 10 000 transactions quickly
        inv.conn.executemany(  # Insert many rows
            "INSERT INTO transactions (ingredient_id,type,change,balance_after,operator,created_at)"
            " VALUES (?,'delivery',1,1,'seed','2026-10-01T10:00:00')",
            [(ids[n % 500],) for n in range(10000)])
    start = time.perf_counter()  # Start timer
    inv.search_ingredients("Item 4")  # A search
    inv.record_movement(ids[0], "delivery", 3, "Ana")  # A stock update
    inv.low_stock()  # The restock list
    assert time.perf_counter() - start < 2  # Under two seconds
