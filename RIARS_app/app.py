"""RIARS desktop interface built with Tkinter (included with Python)."""  # Module docstring: the GUI layer

import tkinter as tk  # Base Tkinter toolkit for windows and widgets
from datetime import date  # Used for default report dates and backup file names
from tkinter import filedialog, messagebox, ttk  # File pickers, pop-up messages, themed widgets

from inventory_core import MOVEMENT_TYPES, Inventory, InventoryError  # Our business logic

DB_FILE = "riars.db"  # Local database file, created next to the app


class RiarsApp(tk.Tk):  # Main window class, inherits from the Tkinter root window
    """Main application window with one tab per feature."""  # Class docstring

    def __init__(self, inventory):  # Constructor receives the Inventory object
        super().__init__()  # Initialise the Tkinter window
        self.inv = inventory  # Keep a reference to the business logic
        self.title("RIARS - Restaurant Inventory and Restocking System")  # Window title
        self.geometry("980x620")  # Starting window size
        tabs = ttk.Notebook(self)  # Tab container
        tabs.pack(fill="both", expand=True)  # Let it fill the window
        self.ing_ids = {}  # Maps ingredient display names to database ids
        self.sup_ids = {"(none)": None}  # Maps supplier names to ids; "(none)" means no supplier
        self._build_inventory_tab(tabs)  # Tab 1: ingredients
        self._build_movement_tab(tabs)  # Tab 2: deliveries, usage, waste, counts
        self._build_restock_tab(tabs)  # Tab 3: low stock and CSV export
        self._build_report_tab(tabs)  # Tab 4: movement reports
        self._build_supplier_tab(tabs)  # Tab 5: suppliers
        self._build_backup_tab(tabs)  # Tab 6: backup and restore
        self.refresh_all()  # Load data into every tab

    # ----- Helpers -----  # Section: small reusable pieces

    @staticmethod  # Does not need the instance
    def _table(parent, columns):  # Creates a scrollable table
        frame = ttk.Frame(parent)  # Holder for table and scrollbar
        tree = ttk.Treeview(frame, columns=columns, show="headings", height=15)  # The table widget
        for col in columns:  # Set up each column
            tree.heading(col, text=col)  # Column title
            tree.column(col, width=110, anchor="w")  # Column width and alignment
        bar = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)  # Vertical scrollbar
        tree.configure(yscrollcommand=bar.set)  # Link table and scrollbar
        tree.pack(side="left", fill="both", expand=True)  # Place the table
        bar.pack(side="right", fill="y")  # Place the scrollbar
        return frame, tree  # Return both so the caller can place and fill them

    @staticmethod  # Does not need the instance
    def _fill(tree, rows):  # Replaces all rows of a table
        tree.delete(*tree.get_children())  # Remove old rows
        for row in rows:  # Add each new row
            tree.insert("", "end", values=row)  # Append at the end

    @staticmethod  # Does not need the instance
    def _field(parent, label, row, widget=None):  # Adds a labelled input on a grid row
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=4, pady=3)  # The label
        widget = widget or ttk.Entry(parent, width=28)  # Default to a text box
        widget.grid(row=row, column=1, sticky="w", padx=4, pady=3)  # Place the input
        return widget  # Return it so the caller can read it

    def _run(self, action, success=None):  # Runs an action and shows errors nicely
        try:  # Catch validation errors
            result = action()  # Do the work
        except InventoryError as exc:  # A known, user-fixable problem
            messagebox.showerror("Error", str(exc))  # Show the message
            return None  # Signal failure
        if success:  # Optional confirmation text
            messagebox.showinfo("Done", success if isinstance(success, str) else success(result))  # Show it
        self.refresh_all()  # Update every tab with fresh data
        return result  # Return the action's result

    # ----- Tab 1: Inventory -----  # Section: ingredient list and form

    def _build_inventory_tab(self, tabs):  # Builds the ingredients tab
        tab = ttk.Frame(tabs, padding=8)  # Tab page
        tabs.add(tab, text="Inventory")  # Add it to the notebook
        top = ttk.Frame(tab)  # Search bar row
        top.pack(fill="x")  # Stretch across
        ttk.Label(top, text="Search:").pack(side="left")  # Search label
        self.search_var = tk.StringVar()  # Holds the search text
        self.search_var.trace_add("write", lambda *_: self.refresh_inventory())  # Re-search on every keystroke
        ttk.Entry(top, textvariable=self.search_var, width=30).pack(side="left", padx=4)  # Search box
        cols = ("ID", "Name", "Unit", "Quantity", "Threshold", "Target", "Supplier", "Status")  # Column names
        frame, self.inv_tree = self._table(tab, cols)  # Create the table
        frame.pack(fill="both", expand=True, pady=6)  # Place it
        form = ttk.LabelFrame(tab, text="Add ingredient / edit selected", padding=6)  # Form box
        form.pack(fill="x")  # Stretch across
        self.f_name = self._field(form, "Name", 0)  # Name input
        self.f_unit = self._field(form, "Base unit (kg, L, each)", 1)  # Unit input
        self.f_thr = self._field(form, "Reorder threshold", 2)  # Threshold input
        self.f_tgt = self._field(form, "Target quantity", 3)  # Target input
        self.f_sup = self._field(form, "Preferred supplier", 4, ttk.Combobox(form, state="readonly", width=26))  # Supplier list
        btns = ttk.Frame(form)  # Button row
        btns.grid(row=0, column=2, rowspan=5, padx=12)  # Place to the right of the form
        ttk.Button(btns, text="Add", command=self.add_ingredient).pack(fill="x", pady=2)  # Add button
        ttk.Button(btns, text="Save settings", command=self.update_ingredient).pack(fill="x", pady=2)  # Update button
        ttk.Button(btns, text="Archive", command=self.archive_ingredient).pack(fill="x", pady=2)  # Archive button
        self.inv_tree.bind("<<TreeviewSelect>>", self.load_selected)  # Fill form when a row is clicked

    def _selected_id(self):  # Returns the id of the selected ingredient
        sel = self.inv_tree.selection()  # Currently selected rows
        if not sel:  # Nothing selected
            messagebox.showwarning("Select", "Select an ingredient first.")  # Ask the user to pick one
            return None  # Signal nothing selected
        return int(self.inv_tree.item(sel[0], "values")[0])  # First column holds the id

    def load_selected(self, _event=None):  # Copies the selected row into the form
        sel = self.inv_tree.selection()  # Selected rows
        if not sel:  # Nothing selected
            return  # Nothing to do
        v = self.inv_tree.item(sel[0], "values")  # Values of the selected row
        for entry, value in ((self.f_name, v[1]), (self.f_unit, v[2]), (self.f_thr, v[4]), (self.f_tgt, v[5])):  # Pairs to copy
            entry.delete(0, "end")  # Clear the box
            entry.insert(0, value)  # Put the value in
        self.f_sup.set(v[6] or "(none)")  # Select the supplier

    def add_ingredient(self):  # Handler for the Add button
        self._run(lambda: self.inv.add_ingredient(  # Call the core with form values
            self.f_name.get(), self.f_unit.get(), self.f_thr.get(), self.f_tgt.get(),  # Text inputs
            self.sup_ids.get(self.f_sup.get())), "Ingredient added.")  # Supplier id and success message

    def update_ingredient(self):  # Handler for Save settings
        ing_id = self._selected_id()  # Which ingredient
        if ing_id is not None:  # Only if one is selected
            self._run(lambda: self.inv.update_ingredient(  # Call the core
                ing_id, self.f_thr.get(), self.f_tgt.get(), self.sup_ids.get(self.f_sup.get())),  # New values
                "Settings saved.")  # Success message

    def archive_ingredient(self):  # Handler for Archive
        ing_id = self._selected_id()  # Which ingredient
        if ing_id is not None and messagebox.askyesno("Archive", "Archive this ingredient? History is kept."):  # Confirm first
            self._run(lambda: self.inv.archive_ingredient(ing_id), "Ingredient archived.")  # Archive it

    def refresh_inventory(self):  # Reloads the ingredient table
        rows = []  # Rows to display
        for r in self.inv.search_ingredients(self.search_var.get()):  # Each matching ingredient
            status = "LOW" if r["quantity"] <= r["reorder_threshold"] else "OK"  # Low-stock indicator
            rows.append((r["id"], r["name"], r["unit"], f"{r['quantity']:g}", f"{r['reorder_threshold']:g}",  # First values
                         f"{r['target_quantity']:g}", r["supplier"] or "", status))  # Remaining values
        self._fill(self.inv_tree, rows)  # Show them

    # ----- Tab 2: Record movement -----  # Section: stock transaction form

    def _build_movement_tab(self, tabs):  # Builds the movement tab
        tab = ttk.Frame(tabs, padding=8)  # Tab page
        tabs.add(tab, text="Record movement")  # Add to notebook
        form = ttk.LabelFrame(tab, text="New stock movement", padding=6)  # Form box
        form.pack(fill="x")  # Stretch across
        self.m_ing = self._field(form, "Ingredient", 0, ttk.Combobox(form, state="readonly", width=26))  # Ingredient picker
        self.m_type = self._field(form, "Type", 1, ttk.Combobox(form, values=MOVEMENT_TYPES, state="readonly", width=26))  # Type picker
        self.m_type.set("delivery")  # Default type
        self.m_qty = self._field(form, "Quantity (for adjustment: counted amount)", 2)  # Quantity input
        self.m_op = self._field(form, "Operator name", 3)  # Who is recording
        self.m_note = self._field(form, "Note (optional)", 4)  # Optional note
        ttk.Button(form, text="Record", command=self.record_movement).grid(row=5, column=1, sticky="w", pady=6)  # Submit button
        cols = ("ID", "Date", "Ingredient", "Type", "Change", "Balance", "Operator", "Note")  # History columns
        frame, self.hist_tree = self._table(tab, cols)  # History table
        frame.pack(fill="both", expand=True, pady=6)  # Place it

    def record_movement(self):  # Handler for Record
        ing_id = self.ing_ids.get(self.m_ing.get())  # Look up the chosen ingredient's id
        if ing_id is None:  # Nothing chosen
            messagebox.showwarning("Select", "Choose an ingredient.")  # Ask for one
            return  # Stop here
        result = self._run(lambda: self.inv.record_movement(  # Call the core
            ing_id, self.m_type.get(), self.m_qty.get(), self.m_op.get(), self.m_note.get()),  # Form values
            lambda bal: f"Saved. New balance: {bal:g}")  # Show the new balance
        if result is not None:  # Success
            self.m_qty.delete(0, "end")  # Clear quantity for the next entry
            self.m_note.delete(0, "end")  # Clear the note

    def refresh_history(self):  # Reloads the history table
        self._fill(self.hist_tree, [(r["id"], r["created_at"], r["name"], r["type"], f"{r['change']:+g}",  # First values
                                     f"{r['balance_after']:g}", r["operator"], r["note"] or "")  # Remaining values
                                    for r in self.inv.history()])  # One row per transaction

    # ----- Tab 3: Restock -----  # Section: low stock list

    def _build_restock_tab(self, tabs):  # Builds the restock tab
        tab = ttk.Frame(tabs, padding=8)  # Tab page
        tabs.add(tab, text="Restock list")  # Add to notebook
        ttk.Button(tab, text="Export CSV...", command=self.export_csv).pack(anchor="w")  # Export button
        cols = ("Ingredient", "Unit", "In stock", "Threshold", "Target", "Suggested order", "Supplier")  # Columns
        frame, self.restock_tree = self._table(tab, cols)  # Table
        frame.pack(fill="both", expand=True, pady=6)  # Place it

    def refresh_restock(self):  # Reloads the restock table
        self._fill(self.restock_tree, [(r["name"], r["unit"], f"{r['quantity']:g}", f"{r['reorder_threshold']:g}",  # First values
                                        f"{r['target_quantity']:g}", f"{max(r['suggested'], 0):g}", r["supplier"] or "")  # Rest
                                       for r in self.inv.low_stock()])  # One row per low item

    def export_csv(self):  # Handler for Export CSV
        path = filedialog.asksaveasfilename(defaultextension=".csv", initialfile=f"restock_{date.today()}.csv")  # Ask where
        if path:  # User did not cancel
            self._run(lambda: self.inv.export_restock_csv(path), lambda n: f"Exported {n} items.")  # Write the file

    # ----- Tab 4: Reports -----  # Section: movement summary by date

    def _build_report_tab(self, tabs):  # Builds the reports tab
        tab = ttk.Frame(tabs, padding=8)  # Tab page
        tabs.add(tab, text="Reports")  # Add to notebook
        bar = ttk.Frame(tab)  # Date input row
        bar.pack(fill="x")  # Stretch across
        ttk.Label(bar, text="From (YYYY-MM-DD)").pack(side="left")  # Start label
        self.r_start = ttk.Entry(bar, width=12)  # Start date box
        self.r_start.insert(0, date.today().replace(day=1).isoformat())  # Default: first of month
        self.r_start.pack(side="left", padx=4)  # Place it
        ttk.Label(bar, text="To").pack(side="left")  # End label
        self.r_end = ttk.Entry(bar, width=12)  # End date box
        self.r_end.insert(0, date.today().isoformat())  # Default: today
        self.r_end.pack(side="left", padx=4)  # Place it
        ttk.Button(bar, text="Run report", command=self.refresh_report).pack(side="left", padx=6)  # Run button
        frame, self.rep_tree = self._table(tab, ("Ingredient", "Unit", "Type", "Total quantity", "Count"))  # Results table
        frame.pack(fill="both", expand=True, pady=6)  # Place it

    def refresh_report(self):  # Runs the movement summary
        rows = self.inv.movement_summary(self.r_start.get(), self.r_end.get())  # Query by date range
        self._fill(self.rep_tree, [(r["name"], r["unit"], r["type"], f"{r['total']:g}", r["n"]) for r in rows])  # Show

    # ----- Tab 5: Suppliers -----  # Section: supplier records

    def _build_supplier_tab(self, tabs):  # Builds the suppliers tab
        tab = ttk.Frame(tabs, padding=8)  # Tab page
        tabs.add(tab, text="Suppliers")  # Add to notebook
        form = ttk.LabelFrame(tab, text="Add supplier", padding=6)  # Form box
        form.pack(fill="x")  # Stretch across
        self.s_name = self._field(form, "Name", 0)  # Name input
        self.s_phone = self._field(form, "Phone", 1)  # Phone input
        self.s_email = self._field(form, "Email", 2)  # Email input
        ttk.Button(form, text="Add supplier", command=self.add_supplier).grid(row=3, column=1, sticky="w", pady=6)  # Submit
        frame, self.sup_tree = self._table(tab, ("ID", "Name", "Phone", "Email"))  # Supplier table
        frame.pack(fill="both", expand=True, pady=6)  # Place it

    def add_supplier(self):  # Handler for Add supplier
        self._run(lambda: self.inv.add_supplier(self.s_name.get(), self.s_phone.get(), self.s_email.get()),  # Call core
                  "Supplier added.")  # Success message

    def refresh_suppliers(self):  # Reloads suppliers everywhere they appear
        sups = self.inv.list_suppliers()  # All suppliers
        self._fill(self.sup_tree, [(s["id"], s["name"], s["phone"], s["email"]) for s in sups])  # Supplier table
        self.sup_ids = {"(none)": None, **{s["name"]: s["id"] for s in sups}}  # Rebuild name-to-id map
        self.f_sup["values"] = list(self.sup_ids)  # Update the ingredient form's supplier list

    # ----- Tab 6: Backup -----  # Section: backup and restore

    def _build_backup_tab(self, tabs):  # Builds the backup tab
        tab = ttk.Frame(tabs, padding=16)  # Tab page
        tabs.add(tab, text="Backup")  # Add to notebook
        ttk.Label(tab, text="Save backups to an external USB drive regularly.").pack(anchor="w")  # Advice text
        ttk.Button(tab, text="Create backup...", command=self.do_backup).pack(anchor="w", pady=6)  # Backup button
        ttk.Button(tab, text="Restore from backup...", command=self.do_restore).pack(anchor="w")  # Restore button

    def do_backup(self):  # Handler for Create backup
        path = filedialog.asksaveasfilename(defaultextension=".db", initialfile=f"riars_backup_{date.today()}.db")  # Ask where
        if path:  # User did not cancel
            self._run(lambda: self.inv.backup(path), lambda p: f"Backup saved to {p}")  # Make the backup

    def do_restore(self):  # Handler for Restore
        path = filedialog.askopenfilename(filetypes=[("Database", "*.db")])  # Pick the backup file
        if path and messagebox.askyesno("Restore", "Replace current data with this backup?"):  # Confirm first
            self._run(lambda: self.inv.restore(path), lambda s: f"Restored. Previous data saved as {s}")  # Restore

    # ----- Refresh -----  # Section: keep every tab in sync

    def refresh_all(self):  # Reloads every tab
        self.refresh_suppliers()  # Suppliers first (other tabs use their names)
        self.refresh_inventory()  # Ingredient table
        active = self.inv.search_ingredients()  # Non-archived ingredients
        self.ing_ids = {f"{r['name']} ({r['unit']})": r["id"] for r in active}  # Display name to id map
        self.m_ing["values"] = list(self.ing_ids)  # Update the movement ingredient picker
        self.refresh_history()  # Transaction history
        self.refresh_restock()  # Low-stock list
        self.refresh_report()  # Report table


if __name__ == "__main__":  # Only runs when the file is started directly
    app = RiarsApp(Inventory(DB_FILE))  # Create the window with the local database
    app.mainloop()  # Start the event loop (keeps the window open)
