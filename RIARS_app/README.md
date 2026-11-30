# RIARS: Restaurant Inventory and Restocking System

Desktop prototype for SEG4105 Group 20. It runs offline on one computer and stores its data in a local SQLite file (`riars.db`).

## Files

| File | What it is |
|---|---|
| `app.py` | The desktop window (Tkinter). Start the app with this file. |
| `inventory_core.py` | Database and business rules: stock movements, low stock, CSV export, reports, backup and restore. |
| `test_inventory.py` | Automated tests (pytest) for the acceptance criteria. |
| `pert_sim.py` | PERT and Monte Carlo schedule simulation used in the design document. |

## Setup (one time)

1. Install Python 3.10 or newer from python.org. On Windows, tick **Add Python to PATH** during install. Tkinter and SQLite come with it.
2. Open a terminal in this folder.
3. Only needed for the tests and the simulation: `pip install pytest numpy`

## Run the app

```
python app.py
```

(On macOS or Linux you may need `python3 app.py`.) The first run creates `riars.db` in this folder.

## Using the app

1. **Suppliers tab:** add your suppliers (name, phone, email).
2. **Inventory tab:** add each ingredient with its base unit (kg, L, each), reorder threshold, target quantity and preferred supplier. Click a row to edit its settings or archive it. Type in Search to filter. The Status column shows LOW when stock is at or below the threshold.
3. **Record movement tab:** pick an ingredient, a type, the quantity and your name, then click Record.
   - delivery adds stock
   - usage and waste remove stock (you can't remove more than is in stock)
   - adjustment sets stock to the amount you physically counted
4. **Restock list tab:** shows every low ingredient and how much to order to reach its target. Click Export CSV to save it.
5. **Reports tab:** enter a date range (YYYY-MM-DD) and click Run report to see totals by ingredient and movement type.
6. **Backup tab:** Create backup saves a copy of the database (put it on a USB drive). Restore replaces the current data with a backup; the current data is saved first as `riars.db.before_restore`.

## Run the tests

```
pytest
```

All 8 tests should pass.

## Run the schedule simulation

```
python pert_sim.py
```

## Start over

Close the app and delete `riars.db`. A new empty database is created on the next start.
