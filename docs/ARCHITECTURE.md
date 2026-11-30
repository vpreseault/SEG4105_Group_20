# System Architecture
## 1. Architectural Style
- Pattern: Two-layer desktop application (Tkinter UI over a core logic module backed by SQLite)
- Rationale: A small offline app for one computer; keeping the UI separate from the business rules lets the core be tested with pytest without opening a window.
## 2. Component Interaction Diagram (Mermaid)
```mermaid
flowchart LR
User[User] --> UI[app.py - Tkinter GUI]
UI --> Core[inventory_core.py - Inventory class]
Core --> DB[(riars.db - SQLite)]
Core --> Files[CSV exports / backup files]
```
## 3. Data Flow & Execution Lifecycle
1. Ingestion: The user fills in a form on one of the GUI tabs and clicks a button.
2. Processing: The GUI calls a method on `Inventory`, which validates the values and applies the business rules (e.g. no negative stock). Invalid input raises `InventoryError`, which the GUI shows as a message.
3. Persistence & Response: Changes are written to `riars.db` in a transaction, and the GUI refreshes its tables from the database.
## 4. Architecture Decision Records (ADRs)
- ADR-01 (Local SQLite storage): The restaurant needs the app to work offline on one computer, so data is kept in a single SQLite file instead of a database server. Trade-off: no multi-user access, but setup is trivial and backup is a file copy.
