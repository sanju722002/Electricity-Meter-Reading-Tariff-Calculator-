"""
Electricity Meter Reading & Slab-wise Tariff Calculator
-------------------------------------------------------
Python mini project: Tkinter (GUI) + SQLite (database).

Features
  * Create  : save a new bill (and the consumer, if new)
  * Read    : show all bills in a ttk.Treeview, search by consumer number
  * Update  : edit the selected bill
  * Delete  : delete the selected bill (with confirmation)
  * Extra   : mark a bill as Paid
  * Slab-wise tariff for Domestic / Commercial / Industrial connections
  * Input validation (regex, non-empty, numeric checks) with messagebox alerts
  * Parameterized SQL (?) everywhere to prevent SQL injection

NOTE: The tariff rates below are ASSUMED rates for this project.
"""

import os
import re
import sqlite3
import tkinter as tk
from datetime import datetime, timedelta
from tkinter import ttk, messagebox

# The database file is created next to this .py file
DB_NAME = os.path.join(os.path.dirname(os.path.abspath(__file__)), "billing.db")

# ---------------------------------------------------------------------------
# TARIFF TABLE (assumed rates)
# Each slab is (units_in_this_slab, rate_per_unit). None = "all remaining units".
# fixed_per_kw = fixed charge per kW of sanctioned load.
# ---------------------------------------------------------------------------
TARIFF = {
    "Domestic": {
        "slabs": [(100, 3.0), (100, 5.0), (None, 7.0)],     # 0-100, 101-200, 201+
        "fixed_per_kw": 10.0,
    },
    "Commercial": {
        "slabs": [(100, 6.0), (200, 8.0), (None, 10.0)],    # 0-100, 101-300, 301+
        "fixed_per_kw": 25.0,
    },
    "Industrial": {
        "slabs": [(200, 7.0), (300, 9.0), (None, 11.0)],    # 0-200, 201-500, 501+
        "fixed_per_kw": 50.0,
    },
}


# ===========================================================================
# DATABASE
# ===========================================================================
def get_conn():
    """Open a database connection with foreign key checking turned on."""
    conn = sqlite3.connect(DB_NAME)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_tables():
    """Create the two tables (only if they do not already exist)."""
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS consumers (
            consumer_id     INTEGER PRIMARY KEY AUTOINCREMENT,
            consumer_no     TEXT UNIQUE NOT NULL,
            name            TEXT NOT NULL,
            address         TEXT,
            connection_type TEXT NOT NULL,
            sanctioned_load REAL NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS meter_readings (
            reading_id     INTEGER PRIMARY KEY AUTOINCREMENT,
            consumer_id    INTEGER NOT NULL,
            reading_month  TEXT NOT NULL,
            prev_reading   REAL NOT NULL,
            curr_reading   REAL NOT NULL,
            units_consumed REAL NOT NULL,
            bill_amount    REAL NOT NULL,
            due_date       TEXT,
            status         TEXT NOT NULL DEFAULT 'Unpaid',
            FOREIGN KEY (consumer_id) REFERENCES consumers(consumer_id)
        )
    """)

    conn.commit()
    conn.close()


# ===========================================================================
# TARIFF LOGIC
# ===========================================================================
def calculate_bill(units, connection_type, load):
    """
    Slab-wise bill calculation.
    Each slab is charged only for the units that fall inside that slab.
    Returns (energy_charge, fixed_charge, total).

    Example (Domestic, 250 units): 100*3 + 100*5 + 50*7 = 1150
    """
    remaining = units
    energy = 0.0

    for slab_units, rate in TARIFF[connection_type]["slabs"]:
        if remaining <= 0:
            break
        if slab_units is None:              # last slab: takes everything left
            used = remaining
        else:
            used = min(remaining, slab_units)
        energy += used * rate
        remaining -= used

    fixed = load * TARIFF[connection_type]["fixed_per_kw"]
    return round(energy, 2), round(fixed, 2), round(energy + fixed, 2)


# ===========================================================================
# HELPER FUNCTIONS
# ===========================================================================
def fmt(value):
    """Show 120.0 as 120, but keep 120.5 as 120.5."""
    if value is None:
        return ""
    return int(value) if float(value).is_integer() else value


def set_entry(entry, value):
    """Replace the text inside an Entry widget."""
    entry.delete(0, tk.END)
    entry.insert(0, str(value))


def get_form_data():
    """
    Read and VALIDATE every input field.
    Returns a dictionary of clean values, or None if something is wrong
    (a messagebox is shown in that case).
    """
    consumer_no = ent_consumer_no.get().strip()
    name = ent_name.get().strip()
    address = ent_address.get().strip()
    conn_type = cmb_type.get().strip()
    load_text = ent_load.get().strip()
    month = ent_month.get().strip()
    prev_text = ent_prev.get().strip()
    curr_text = ent_curr.get().strip()

    # 1. Non-empty checks (address is optional)
    if not all([consumer_no, name, conn_type, load_text, month, prev_text, curr_text]):
        messagebox.showerror("Validation Error",
                             "Please fill all fields (Address is optional).")
        return None

    # 2. Regex checks
    if not re.fullmatch(r"[0-9]{6,10}", consumer_no):
        messagebox.showerror("Validation Error",
                             "Consumer No must be 6 to 10 digits (numbers only).")
        return None
    if not re.fullmatch(r"[A-Za-z][A-Za-z .'-]{1,49}", name):
        messagebox.showerror("Validation Error",
                             "Name must contain only letters and spaces (2-50 characters).")
        return None

    # 3. Connection type must be one of the allowed values
    if conn_type not in TARIFF:
        messagebox.showerror("Validation Error", "Please select a valid Connection Type.")
        return None

    # 4. Numeric checks
    try:
        load = float(load_text)
        prev = float(prev_text)
        curr = float(curr_text)
    except ValueError:
        messagebox.showerror("Validation Error",
                             "Sanctioned Load and meter readings must be numbers.")
        return None

    if load <= 0:
        messagebox.showerror("Validation Error", "Sanctioned Load must be greater than 0.")
        return None
    if prev < 0 or curr < 0:
        messagebox.showerror("Validation Error", "Readings cannot be negative.")
        return None

    # 5. Logical check
    if curr < prev:
        messagebox.showerror("Validation Error",
                             "Current Reading cannot be less than Previous Reading.")
        return None

    return {
        "consumer_no": consumer_no, "name": name, "address": address,
        "conn_type": conn_type, "load": load, "month": month,
        "prev": prev, "curr": curr,
    }


def get_selected_reading_id():
    """Return the reading_id of the selected Treeview row (or None)."""
    selection = tree.selection()
    if not selection:
        messagebox.showwarning("No Selection", "Please select a bill from the table first.")
        return None
    return int(selection[0])      # we used reading_id as the row id


# ===========================================================================
# CRUD FUNCTIONS
# ===========================================================================
def load_bills(consumer_no_filter=""):
    """READ: fill the Treeview with bills (optionally filtered by consumer no)."""
    tree.delete(*tree.get_children())

    sql = """
        SELECT r.reading_id, c.consumer_no, c.name, c.connection_type,
               r.reading_month, r.prev_reading, r.curr_reading,
               r.units_consumed, r.bill_amount, r.due_date, r.status
        FROM meter_readings r
        JOIN consumers c ON r.consumer_id = c.consumer_id
    """
    params = ()
    if consumer_no_filter:
        sql += " WHERE c.consumer_no LIKE ?"
        params = ("%" + consumer_no_filter + "%",)
    sql += " ORDER BY r.reading_id DESC"

    conn = get_conn()
    try:
        rows = conn.execute(sql, params).fetchall()
    finally:
        conn.close()

    for row in rows:
        (rid, cno, name, ctype, month, prev, curr, units, amount, due, status) = row
        # Row colour: green for Paid, orange for Unpaid (see tag_configure in GUI)
        row_tag = "paid" if status == "Paid" else "unpaid"
        tree.insert("", tk.END, iid=str(rid), tags=(row_tag,), values=(
            rid, cno, name, ctype, month, fmt(prev), fmt(curr),
            fmt(units), f"{amount:.2f}", due, status))


def calculate_only():
    """Show units and bill on screen without saving anything."""
    data = get_form_data()
    if not data:
        return
    units = data["curr"] - data["prev"]
    energy, fixed, total = calculate_bill(units, data["conn_type"], data["load"])
    lbl_result.config(
        text=(f"Units: {fmt(units)}   |   Energy charge: Rs {energy:.2f}   |   "
              f"Fixed charge: Rs {fixed:.2f}   |   TOTAL BILL: Rs {total:.2f}"))


def save_bill():
    """CREATE: save a new bill (creates the consumer first if new)."""
    data = get_form_data()
    if not data:
        return

    units = data["curr"] - data["prev"]
    _, _, total = calculate_bill(units, data["conn_type"], data["load"])
    due_date = (datetime.now() + timedelta(days=15)).strftime("%Y-%m-%d")

    conn = get_conn()
    try:
        cur = conn.cursor()

        # Does this consumer already exist?
        cur.execute("SELECT consumer_id FROM consumers WHERE consumer_no = ?",
                    (data["consumer_no"],))
        row = cur.fetchone()

        if row:
            consumer_id = row[0]
            # One bill per consumer per month
            cur.execute("SELECT 1 FROM meter_readings "
                        "WHERE consumer_id = ? AND reading_month = ?",
                        (consumer_id, data["month"]))
            if cur.fetchone():
                messagebox.showwarning("Duplicate",
                                       "A bill for this consumer and month already exists.")
                return
            cur.execute("UPDATE consumers SET name = ?, address = ?, "
                        "connection_type = ?, sanctioned_load = ? WHERE consumer_id = ?",
                        (data["name"], data["address"], data["conn_type"],
                         data["load"], consumer_id))
        else:
            cur.execute("INSERT INTO consumers "
                        "(consumer_no, name, address, connection_type, sanctioned_load) "
                        "VALUES (?, ?, ?, ?, ?)",
                        (data["consumer_no"], data["name"], data["address"],
                         data["conn_type"], data["load"]))
            consumer_id = cur.lastrowid

        cur.execute("INSERT INTO meter_readings "
                    "(consumer_id, reading_month, prev_reading, curr_reading, "
                    " units_consumed, bill_amount, due_date, status) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, 'Unpaid')",
                    (consumer_id, data["month"], data["prev"], data["curr"],
                     units, total, due_date))
        conn.commit()
    except sqlite3.Error as err:
        conn.rollback()
        messagebox.showerror("Database Error", str(err))
        return
    finally:
        conn.close()

    messagebox.showinfo("Success",
                        f"Bill saved successfully.\nUnits: {fmt(units)}\n"
                        f"Bill Amount: Rs {total:.2f}\nDue Date: {due_date}")
    clear_form()


def update_bill():
    """UPDATE: change the selected bill (readings, month, consumer details)."""
    reading_id = get_selected_reading_id()
    if reading_id is None:
        return
    data = get_form_data()
    if not data:
        return

    units = data["curr"] - data["prev"]
    _, _, total = calculate_bill(units, data["conn_type"], data["load"])

    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute("SELECT r.consumer_id, c.consumer_no FROM meter_readings r "
                    "JOIN consumers c ON r.consumer_id = c.consumer_id "
                    "WHERE r.reading_id = ?", (reading_id,))
        row = cur.fetchone()
        if not row:
            messagebox.showerror("Error", "Selected bill no longer exists.")
            return
        consumer_id, old_consumer_no = row

        if old_consumer_no != data["consumer_no"]:
            messagebox.showerror("Not Allowed",
                                 "Consumer No cannot be changed for an existing bill.")
            return

        # Month must stay unique for this consumer
        cur.execute("SELECT 1 FROM meter_readings WHERE consumer_id = ? "
                    "AND reading_month = ? AND reading_id <> ?",
                    (consumer_id, data["month"], reading_id))
        if cur.fetchone():
            messagebox.showwarning("Duplicate",
                                   "Another bill for this consumer and month already exists.")
            return

        cur.execute("UPDATE consumers SET name = ?, address = ?, "
                    "connection_type = ?, sanctioned_load = ? WHERE consumer_id = ?",
                    (data["name"], data["address"], data["conn_type"],
                     data["load"], consumer_id))
        cur.execute("UPDATE meter_readings SET reading_month = ?, prev_reading = ?, "
                    "curr_reading = ?, units_consumed = ?, bill_amount = ? "
                    "WHERE reading_id = ?",
                    (data["month"], data["prev"], data["curr"], units, total, reading_id))
        conn.commit()
    except sqlite3.Error as err:
        conn.rollback()
        messagebox.showerror("Database Error", str(err))
        return
    finally:
        conn.close()

    messagebox.showinfo("Success", f"Bill updated successfully.\nNew Bill Amount: Rs {total:.2f}")
    clear_form()


def delete_bill():
    """DELETE: remove the selected bill after confirmation."""
    reading_id = get_selected_reading_id()
    if reading_id is None:
        return
    if not messagebox.askyesno("Confirm Delete",
                               "Are you sure you want to delete the selected bill?"):
        return

    conn = get_conn()
    try:
        conn.execute("DELETE FROM meter_readings WHERE reading_id = ?", (reading_id,))
        conn.commit()
    except sqlite3.Error as err:
        conn.rollback()
        messagebox.showerror("Database Error", str(err))
        return
    finally:
        conn.close()

    messagebox.showinfo("Deleted", "Bill deleted successfully.")
    clear_form()


def mark_paid():
    """UPDATE: set the status of the selected bill to Paid."""
    reading_id = get_selected_reading_id()
    if reading_id is None:
        return

    conn = get_conn()
    try:
        status = conn.execute("SELECT status FROM meter_readings WHERE reading_id = ?",
                              (reading_id,)).fetchone()
        if status and status[0] == "Paid":
            messagebox.showinfo("Info", "This bill is already marked as Paid.")
            return
        conn.execute("UPDATE meter_readings SET status = 'Paid' WHERE reading_id = ?",
                     (reading_id,))
        conn.commit()
    except sqlite3.Error as err:
        conn.rollback()
        messagebox.showerror("Database Error", str(err))
        return
    finally:
        conn.close()

    messagebox.showinfo("Success", "Bill marked as Paid.")
    clear_form()


def search_bills():
    """READ: filter the table by consumer number (blank = show all)."""
    text = ent_consumer_no.get().strip()
    if text and not text.isdigit():
        messagebox.showerror("Validation Error", "Search using digits of the Consumer No only.")
        return
    load_bills(text)
    if text and not tree.get_children():
        messagebox.showinfo("Not Found", "No bills found for this Consumer No.")


def on_row_select(event=None):
    """When a table row is clicked, copy its data into the form."""
    selection = tree.selection()
    if not selection:
        return
    reading_id = int(selection[0])

    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT c.consumer_no, c.name, c.address, c.connection_type, "
            "       c.sanctioned_load, r.reading_month, r.prev_reading, r.curr_reading "
            "FROM meter_readings r JOIN consumers c ON r.consumer_id = c.consumer_id "
            "WHERE r.reading_id = ?", (reading_id,)).fetchone()
    finally:
        conn.close()
    if not row:
        return

    set_entry(ent_consumer_no, row[0])
    set_entry(ent_name, row[1])
    set_entry(ent_address, row[2] or "")
    cmb_type.set(row[3])
    set_entry(ent_load, fmt(row[4]))
    set_entry(ent_month, row[5])
    set_entry(ent_prev, fmt(row[6]))
    set_entry(ent_curr, fmt(row[7]))


def clear_form():
    """Empty every input, reset the result text and reload the full table."""
    for entry in (ent_consumer_no, ent_name, ent_address, ent_load, ent_prev, ent_curr):
        entry.delete(0, tk.END)
    cmb_type.set("")
    set_entry(ent_month, datetime.now().strftime("%B %Y"))
    lbl_result.config(text="Bill details will appear here after you click 'Calculate Bill'.")
    tree.selection_remove(tree.selection())
    load_bills()


# ===========================================================================
# GUI  (Electric Blue + Amber theme)
# ===========================================================================

# ---- Colour palette ----
NAVY = "#0B2545"        # header, labels
BLUE = "#13599E"        # main buttons, selection
BG = "#EEF4FB"          # window background
CARD = "#FFFFFF"        # form cards
AMBER = "#F5A623"       # accent
GREEN = "#2E9E5B"       # Save
ORANGE = "#E67E22"      # Update
RED = "#D64545"         # Delete
TEAL = "#1A9E9E"        # Mark as Paid
GREY = "#6C7A89"        # Clear
FONT = "Segoe UI"


def lighten(color, amount=30):
    """Return a slightly lighter version of a #RRGGBB colour (for hover)."""
    r = min(255, int(color[1:3], 16) + amount)
    g = min(255, int(color[3:5], 16) + amount)
    b = min(255, int(color[5:7], 16) + amount)
    return f"#{r:02x}{g:02x}{b:02x}"


def make_button(parent, text, command, color):
    """Flat coloured button that gets lighter when the mouse is over it."""
    btn = tk.Button(parent, text=text, command=command, bg=color, fg="white",
                    activebackground=lighten(color), activeforeground="white",
                    font=(FONT, 10, "bold"), relief="flat", bd=0,
                    padx=10, pady=8, width=15, cursor="hand2")
    btn.bind("<Enter>", lambda e: btn.config(bg=lighten(color)))
    btn.bind("<Leave>", lambda e: btn.config(bg=color))
    return btn


def make_label(parent, text):
    return tk.Label(parent, text=text, font=(FONT, 10, "bold"), fg=NAVY, bg=CARD)


def make_entry(parent, width):
    return tk.Entry(parent, width=width, font=(FONT, 10), relief="flat",
                    bg="#F7FAFD", insertbackground=NAVY, highlightthickness=1,
                    highlightbackground="#B8C7DB", highlightcolor=BLUE)


def make_card(parent, title):
    return tk.LabelFrame(parent, text=title, font=(FONT, 10, "bold"),
                         fg=BLUE, bg=CARD, padx=12, pady=10)


if __name__ == "__main__":
    create_tables()

    root = tk.Tk()
    root.title("Electricity Meter Reading & Slab-wise Tariff Calculator")
    root.geometry("1200x760")
    root.configure(bg=BG)

    # ---- Header ----
    header = tk.Frame(root, bg=NAVY)
    header.pack(fill="x")
    tk.Label(header, text="Electricity Meter Reading & Slab-wise Tariff Calculator",
             font=(FONT, 18, "bold"), fg="white", bg=NAVY, pady=8).pack()
    tk.Label(header, text="⚡  Public Utilities  |  Consumer Billing System",
             font=(FONT, 10), fg=AMBER, bg=NAVY, pady=0).pack(pady=(0, 8))
    tk.Frame(root, bg=AMBER, height=4).pack(fill="x")      # amber strip

    # ---- Consumer details card ----
    frm_consumer = make_card(root, "Consumer Details")
    frm_consumer.pack(fill="x", padx=14, pady=(12, 4))

    make_label(frm_consumer, "Consumer No:").grid(row=0, column=0, sticky="w", padx=6, pady=6)
    ent_consumer_no = make_entry(frm_consumer, 22)
    ent_consumer_no.grid(row=0, column=1, padx=6, pady=6, ipady=3)

    make_label(frm_consumer, "Name:").grid(row=0, column=2, sticky="w", padx=6, pady=6)
    ent_name = make_entry(frm_consumer, 28)
    ent_name.grid(row=0, column=3, padx=6, pady=6, ipady=3)

    make_label(frm_consumer, "Address:").grid(row=0, column=4, sticky="w", padx=6, pady=6)
    ent_address = make_entry(frm_consumer, 35)
    ent_address.grid(row=0, column=5, padx=6, pady=6, ipady=3)

    make_label(frm_consumer, "Connection Type:").grid(row=1, column=0, sticky="w", padx=6, pady=6)
    cmb_type = ttk.Combobox(frm_consumer, values=list(TARIFF.keys()),
                            state="readonly", width=20, font=(FONT, 10))
    cmb_type.grid(row=1, column=1, padx=6, pady=6)

    make_label(frm_consumer, "Sanctioned Load (kW):").grid(row=1, column=2, sticky="w", padx=6, pady=6)
    ent_load = make_entry(frm_consumer, 28)
    ent_load.grid(row=1, column=3, padx=6, pady=6, ipady=3)

    # ---- Meter reading card ----
    frm_reading = make_card(root, "Meter Reading")
    frm_reading.pack(fill="x", padx=14, pady=4)

    make_label(frm_reading, "Reading Month:").grid(row=0, column=0, sticky="w", padx=6, pady=6)
    ent_month = make_entry(frm_reading, 22)
    ent_month.grid(row=0, column=1, padx=6, pady=6, ipady=3)

    make_label(frm_reading, "Previous Reading:").grid(row=0, column=2, sticky="w", padx=6, pady=6)
    ent_prev = make_entry(frm_reading, 20)
    ent_prev.grid(row=0, column=3, padx=6, pady=6, ipady=3)

    make_label(frm_reading, "Current Reading:").grid(row=0, column=4, sticky="w", padx=6, pady=6)
    ent_curr = make_entry(frm_reading, 20)
    ent_curr.grid(row=0, column=5, padx=6, pady=6, ipady=3)

    # ---- Buttons (colour matches the action) ----
    frm_buttons = tk.Frame(root, bg=BG)
    frm_buttons.pack(fill="x", padx=14, pady=8)

    buttons = [
        ("Calculate Bill", calculate_only, BLUE),
        ("Save Bill", save_bill, GREEN),
        ("Update Selected", update_bill, ORANGE),
        ("Delete Selected", delete_bill, RED),
        ("Mark as Paid", mark_paid, TEAL),
        ("Search", search_bills, BLUE),
        ("Clear / Show All", clear_form, GREY),
    ]
    for text, command, color in buttons:
        make_button(frm_buttons, text, command, color).pack(side="left", padx=5)

    # ---- Result box ----
    result_box = tk.Frame(root, bg="#FFF4DB", highlightbackground=AMBER,
                          highlightthickness=2)
    result_box.pack(fill="x", padx=14, pady=(2, 8))
    lbl_result = tk.Label(result_box, text="", font=(FONT, 12, "bold"),
                          fg=NAVY, bg="#FFF4DB", anchor="w", padx=12, pady=8)
    lbl_result.pack(fill="x")

    # ---- Bills register (Treeview) ----
    frm_table = make_card(root, "Bills Register")
    frm_table.pack(fill="both", expand=True, padx=14, pady=(0, 12))

    style = ttk.Style()
    style.theme_use("clam")
    style.configure("Treeview", font=(FONT, 10), rowheight=30, background="white",
                    fieldbackground="white", foreground="#1B2A41", borderwidth=0)
    style.configure("Treeview.Heading", font=(FONT, 10, "bold"), background=NAVY,
                    foreground="white", relief="flat", padding=6)
    style.map("Treeview.Heading", background=[("active", BLUE)])
    style.map("Treeview", background=[("selected", BLUE)],
              foreground=[("selected", "white")])

    # Combobox colours (otherwise the read-only box shows a dark blue fill)
    style.map("TCombobox",
              fieldbackground=[("readonly", "#F7FAFD")],
              background=[("readonly", "#DCE6F2")],
              foreground=[("readonly", NAVY)],
              selectbackground=[("readonly", "#F7FAFD")],
              selectforeground=[("readonly", NAVY)])

    columns = ("ID", "Consumer No", "Name", "Type", "Month", "Prev", "Curr",
               "Units", "Bill (Rs)", "Due Date", "Status")
    tree = ttk.Treeview(frm_table, columns=columns, show="headings", height=10)
    widths = (45, 100, 140, 90, 110, 70, 70, 70, 90, 95, 70)
    for col, width in zip(columns, widths):
        tree.heading(col, text=col)
        tree.column(col, width=width, anchor="center")

    # Row colours: Paid = light green, Unpaid = light orange
    tree.tag_configure("paid", background="#DFF5E8", foreground="#1B6B3A")
    tree.tag_configure("unpaid", background="#FFF0DC", foreground="#9A5B00")

    scroll = ttk.Scrollbar(frm_table, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=scroll.set)
    tree.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")

    tree.bind("<<TreeviewSelect>>", on_row_select)

    clear_form()          # sets default month, result text, and loads the table
    root.mainloop()