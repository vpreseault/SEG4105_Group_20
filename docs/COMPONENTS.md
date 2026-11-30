# Software Components
## 1. Component Inventory
| Component / Module | Directory / File Path | Primary Responsibility | Key Dependencies |
| :--- | :--- | :--- | :--- |
| Presentation / UI | RIARS_app/app.py | Tabs for inventory, movements, restock list, reports, suppliers and backup | Tkinter |
| Core Logic & Data Access | RIARS_app/inventory_core.py | Business rules, stock movements, low stock, CSV export, backup/restore, SQL queries | sqlite3, csv, shutil |
| Storage | riars.db (created at first run) | Stores suppliers, ingredients and stock transactions | SQLite |
| Tests | RIARS_app/test_inventory.py | Automated checks for the acceptance criteria | pytest |
| Schedule simulation | RIARS_app/pert_sim.py | PERT / Monte Carlo estimate of the project schedule | NumPy |
## 2. External Interfaces & APIs
- Input Interfaces: GUI forms and buttons; backup files selected for restore.
- Output Interfaces: GUI tables and messages, restock list CSV, backup files, writes to `riars.db`.
