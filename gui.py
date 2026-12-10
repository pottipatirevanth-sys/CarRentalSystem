"""
gui.py  --  TKINTER GUI LAYER
-----------------------------
Car forms, reservation controls and availability tables. Every button simply
calls the Python logic layer (rental_logic.py) and displays the result.
"""
import functools
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import timedelta

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

import charts
from rental_logic import CAR_TYPES, FUEL_TYPES, GST_RATE

PRIMARY, PRIMARY_DARK = "#F37021", "#D85F14"
BG, TEXT = "#F6F7F9", "#2B2B2B"
GREEN, RED, GREY = "#1B7F3B", "#C0392B", "#6B7280"
FONT = ("Segoe UI", 10)
FONT_BOLD = ("Segoe UI", 10, "bold")


def money(value):
    return f"₹{float(value):,.2f}"


def guarded(method):
    """Show a friendly message instead of crashing if something goes wrong."""
    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        try:
            return method(self, *args, **kwargs)
        except PermissionError:
            messagebox.showerror(
                "File in use",
                "The data could not be saved. Close any program (e.g. Excel) "
                "that has the CSV files open and try again.")
        except Exception as exc:                      # pragma: no cover
            messagebox.showerror("Unexpected error", f"{type(exc).__name__}: {exc}")
    return wrapper


class CarRentalApp(tk.Tk):
    def __init__(self, logic):
        super().__init__()
        self.logic = logic
        self.title("Car Rental and Reservation System")
        self.geometry("1200x760")
        self.minsize(1050, 680)
        self.configure(bg=BG)
        self._setup_style()
        self._build_header()

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=12, pady=(8, 12))
        self.tab_cars = ttk.Frame(self.notebook, padding=12)
        self.tab_reserve = ttk.Frame(self.notebook, padding=12)
        self.tab_history = ttk.Frame(self.notebook, padding=12)
        self.tab_manage = ttk.Frame(self.notebook, padding=12)
        self.tab_stats = ttk.Frame(self.notebook, padding=12)
        self.notebook.add(self.tab_cars, text="  Available Cars  ")
        self.notebook.add(self.tab_reserve, text="  New Reservation  ")
        self.notebook.add(self.tab_history, text="  Reservations  ")
        self.notebook.add(self.tab_manage, text="  Manage Cars  ")
        self.notebook.add(self.tab_stats, text="  Statistics  ")

        self._build_cars_tab()
        self._build_reserve_tab()
        self._build_history_tab()
        self._build_manage_tab()
        self._build_stats_tab()
        self.notebook.bind("<<NotebookTabChanged>>", lambda e: self.refresh_stats())
        self.refresh_all()

    # ============================================================== styling
    def _setup_style(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", font=FONT, background=BG, foreground=TEXT)
        s.configure("TFrame", background=BG)
        s.configure("TLabel", background=BG, foreground=TEXT)
        s.configure("TLabelframe", background=BG)
        s.configure("TLabelframe.Label", background=BG, foreground=PRIMARY_DARK, font=FONT_BOLD)
        s.configure("TNotebook", background=BG)
        s.configure("TNotebook.Tab", padding=(14, 8), font=FONT_BOLD)
        s.map("TNotebook.Tab", background=[("selected", "white")],
              foreground=[("selected", PRIMARY_DARK)])
        s.configure("Treeview", rowheight=26, font=FONT, background="white",
                    fieldbackground="white")
        s.configure("Treeview.Heading", font=FONT_BOLD, background="#E9ECEF",
                    foreground=TEXT, relief="flat")
        s.map("Treeview", background=[("selected", "#FDE3D3")],
              foreground=[("selected", TEXT)])
        s.configure("Accent.TButton", background=PRIMARY, foreground="white",
                    font=FONT_BOLD, padding=(14, 7), borderwidth=0)
        s.map("Accent.TButton", background=[("active", PRIMARY_DARK), ("disabled", "#cccccc")])
        s.configure("TButton", padding=(12, 6))
        s.configure("Card.TLabel", background="white", font=("Segoe UI", 18, "bold"),
                    foreground=PRIMARY_DARK)
        s.configure("CardCaption.TLabel", background="white", foreground=GREY)
        s.configure("Total.TLabel", font=("Segoe UI", 13, "bold"), foreground=PRIMARY_DARK)

    def _build_header(self):
        bar = tk.Frame(self, bg=PRIMARY)
        bar.pack(fill="x")
        tk.Label(bar, text="Car Rental and Reservation System", bg=PRIMARY, fg="white",
                 font=("Segoe UI", 18, "bold")).pack(side="left", padx=16, pady=10)
        tk.Label(bar, text=self.logic.today().strftime("%A, %d %B %Y"), bg=PRIMARY, fg="white",
                 font=("Segoe UI", 10)).pack(side="right", padx=16)

    # ============================================================== helpers
    @staticmethod
    def _make_table(parent, columns, widths, height=12):
        """Create a Treeview with scrollbars. columns = list of heading names."""
        frame = ttk.Frame(parent)
        tree = ttk.Treeview(frame, columns=columns, show="headings", height=height,
                            selectmode="browse")
        for col, width in zip(columns, widths):
            tree.heading(col, text=col)
            tree.column(col, width=width, anchor="center", stretch=True)
        vsb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=vsb.set)
        tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        return frame, tree

    @staticmethod
    def _selected(tree, index=0):
        sel = tree.selection()
        if not sel:
            return None
        return str(tree.item(sel[0])["values"][index])

    @staticmethod
    def _fill(tree, rows, tags=None):
        tree.delete(*tree.get_children())
        for i, row in enumerate(rows):
            tree.insert("", "end", values=row, tags=(tags[i],) if tags else ())

    @staticmethod
    def _field(parent, label, widget, row, col):
        ttk.Label(parent, text=label).grid(row=row, column=col * 2, sticky="w",
                                           padx=(0, 6), pady=4)
        widget.grid(row=row, column=col * 2 + 1, sticky="ew", padx=(0, 16), pady=4)

    @staticmethod
    def _car_label(car):
        return f"{car['CarID']} | {car['Brand']} {car['Model']} | ₹{car['PricePerDay']:,.0f}/day"

    # ============================================================ TAB 1: CARS
    def _build_cars_tab(self):
        f = self.tab_cars
        self.f_brand, self.f_type, self.f_fuel = (tk.StringVar(value="All") for _ in range(3))
        self.f_seats = tk.StringVar(value="Any")
        self.f_price, self.f_start, self.f_end = tk.StringVar(), tk.StringVar(), tk.StringVar()

        box = ttk.LabelFrame(f, text="Search & Filter", padding=10)
        box.pack(fill="x")
        self.cb_brand = ttk.Combobox(box, textvariable=self.f_brand, state="readonly", width=16)
        self.cb_type = ttk.Combobox(box, textvariable=self.f_type, state="readonly", width=14)
        self.cb_fuel = ttk.Combobox(box, textvariable=self.f_fuel, state="readonly", width=14)
        cb_seats = ttk.Combobox(box, textvariable=self.f_seats, state="readonly", width=8,
                                values=["Any", "4", "5", "7"])
        self._field(box, "Brand", self.cb_brand, 0, 0)
        self._field(box, "Type", self.cb_type, 0, 1)
        self._field(box, "Fuel", self.cb_fuel, 0, 2)
        self._field(box, "Min seats", cb_seats, 0, 3)
        self._field(box, "Max ₹/day", ttk.Entry(box, textvariable=self.f_price, width=10), 1, 0)
        self._field(box, "Pickup (YYYY-MM-DD)", ttk.Entry(box, textvariable=self.f_start, width=14), 1, 1)
        self._field(box, "Return (YYYY-MM-DD)", ttk.Entry(box, textvariable=self.f_end, width=14), 1, 2)
        btns = ttk.Frame(box)
        btns.grid(row=1, column=6, columnspan=2, sticky="e")
        ttk.Button(btns, text="Search", style="Accent.TButton",
                   command=self.search_cars).pack(side="left", padx=3)
        ttk.Button(btns, text="Reset", command=self.reset_filters).pack(side="left", padx=3)
        ttk.Button(btns, text="Suggest Best Cars", command=self.suggest_cars).pack(side="left", padx=3)

        cols = ["Car ID", "Brand", "Model", "Type", "Year", "Fuel", "Seats", "Price / Day", "Status"]
        frame, self.car_tree = self._make_table(f, cols, [70, 130, 130, 100, 60, 90, 60, 110, 90])
        frame.pack(fill="both", expand=True, pady=10)
        self.car_tree.tag_configure("avail", foreground=GREEN)
        self.car_tree.tag_configure("unavail", foreground=RED)

        bottom = ttk.Frame(f)
        bottom.pack(fill="x")
        self.car_info = tk.StringVar()
        ttk.Label(bottom, textvariable=self.car_info, foreground=GREY).pack(side="left")
        ttk.Button(bottom, text="Reserve Selected Car  →", style="Accent.TButton",
                   command=self.reserve_selected).pack(side="right")

    def _read_filters(self, show_errors=True):
        """Return dict of search arguments or None when the input is invalid."""
        max_price = None
        if self.f_price.get().strip():
            try:
                max_price = float(self.f_price.get())
                if max_price <= 0:
                    raise ValueError
            except ValueError:
                if show_errors:
                    messagebox.showwarning("Invalid price", "Max price must be a positive number.")
                return None
        start = end = None
        if self.f_start.get().strip() or self.f_end.get().strip():
            start, end, errors = self.logic.validate_dates(self.f_start.get(), self.f_end.get())
            if errors:
                if show_errors:
                    messagebox.showwarning("Invalid dates", "\n".join(errors))
                return None
        pick = lambda v, none: None if v == none else v
        seats = pick(self.f_seats.get(), "Any")
        return dict(brand=pick(self.f_brand.get(), "All"), car_type=pick(self.f_type.get(), "All"),
                    fuel=pick(self.f_fuel.get(), "All"),
                    min_seats=int(seats) if seats else None,
                    max_price=max_price, start=start, end=end)

    @guarded
    def search_cars(self, show_errors=True):
        args = self._read_filters(show_errors)
        if args is None:
            args = {}
        df = self.logic.search_cars(**args)
        rows, tags = [], []
        for r in df.itertuples():
            rows.append((r.CarID, r.Brand, r.Model, r.Type, r.Year, r.Fuel, r.Seats,
                         f"₹{r.PricePerDay:,.0f}", r.Status))
            tags.append("avail" if r.Status == "Available" else "unavail")
        self._fill(self.car_tree, rows, tags)
        free = int((df["Status"] == "Available").sum()) if len(df) else 0
        extra = ""
        if args.get("start"):
            extra = f"  for {args['start']} → {args['end']}"
        self.car_info.set(f"{len(df)} car(s) found, {free} available{extra}")

    def reset_filters(self):
        for var, default in ((self.f_brand, "All"), (self.f_type, "All"), (self.f_fuel, "All"),
                             (self.f_seats, "Any"), (self.f_price, ""), (self.f_start, ""),
                             (self.f_end, "")):
            var.set(default)
        self.search_cars()

    @guarded
    def suggest_cars(self):
        args = self._read_filters()
        if args is None:
            return
        top = self.logic.recommend(max_price=args["max_price"], min_seats=args["min_seats"],
                                   car_type=args["car_type"], start=args["start"], end=args["end"])
        if top.empty:
            messagebox.showinfo("Suggestions", "No available car matches your requirements.")
            return
        lines = [f"{i}. {r.Brand} {r.Model} ({r.Type}, {r.Fuel}, {r.Year}) - "
                 f"₹{r.PricePerDay:,.0f}/day   [match score {r.Score}]"
                 for i, r in enumerate(top.itertuples(), 1)]
        messagebox.showinfo("Suggested cars",
                            "Best matches (value for budget + newer models):\n\n" + "\n".join(lines))

    def reserve_selected(self):
        car_id = self._selected(self.car_tree)
        if not car_id:
            messagebox.showinfo("Select a car", "Please select a car from the table first.")
            return
        self._select_car_in_reserve(car_id)
        if self.f_start.get().strip() and self.f_end.get().strip():
            self.r_start.set(self.f_start.get().strip())
            self.r_end.set(self.f_end.get().strip())
        self.notebook.select(self.tab_reserve)

    # ====================================================== TAB 2: RESERVATION
    def _build_reserve_tab(self):
        f = self.tab_reserve
        self.r_name, self.r_phone, self.r_email, self.r_license = (tk.StringVar() for _ in range(4))
        self.r_car = tk.StringVar()
        today = self.logic.today()
        self.r_start = tk.StringVar(value=(today + timedelta(days=1)).isoformat())
        self.r_end = tk.StringVar(value=(today + timedelta(days=4)).isoformat())

        top = ttk.Frame(f)
        top.pack(fill="x")
        top.columnconfigure(0, weight=1, uniform="a")
        top.columnconfigure(1, weight=1, uniform="a")

        cust = ttk.LabelFrame(top, text="1. Customer Details", padding=12)
        cust.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        cust.columnconfigure(1, weight=1)
        for i, (label, var) in enumerate((("Full name", self.r_name),
                                          ("Phone (10 digits)", self.r_phone),
                                          ("E-mail", self.r_email),
                                          ("Driving licence no.", self.r_license))):
            ttk.Label(cust, text=label).grid(row=i, column=0, sticky="w", pady=6, padx=(0, 10))
            ttk.Entry(cust, textvariable=var).grid(row=i, column=1, sticky="ew", pady=6)

        rent = ttk.LabelFrame(top, text="2. Car & Rental Dates", padding=12)
        rent.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        rent.columnconfigure(1, weight=1)
        ttk.Label(rent, text="Car").grid(row=0, column=0, sticky="w", pady=6, padx=(0, 10))
        self.cb_reserve_car = ttk.Combobox(rent, textvariable=self.r_car, state="readonly")
        self.cb_reserve_car.grid(row=0, column=1, sticky="ew", pady=6)
        ttk.Label(rent, text="Pickup date").grid(row=1, column=0, sticky="w", pady=6)
        ttk.Entry(rent, textvariable=self.r_start).grid(row=1, column=1, sticky="ew", pady=6)
        ttk.Label(rent, text="Return date").grid(row=2, column=0, sticky="w", pady=6)
        ttk.Entry(rent, textvariable=self.r_end).grid(row=2, column=1, sticky="ew", pady=6)
        ttk.Label(rent, text="Format: YYYY-MM-DD (e.g. 2026-12-10)",
                  foreground=GREY).grid(row=3, column=1, sticky="w")

        cost = ttk.LabelFrame(f, text="3. Cost Summary", padding=12)
        cost.pack(fill="x", pady=12)
        self.cost_vars = {k: tk.StringVar(value="—") for k in
                          ("Days", "Base", "Discount", "GST", "Total")}
        for i, (key, label) in enumerate((("Days", "Rental days"), ("Base", "Base amount"),
                                          ("Discount", "Long-rental discount"),
                                          ("GST", f"GST ({GST_RATE:.0%})"), ("Total", "TOTAL"))):
            ttk.Label(cost, text=label, foreground=GREY).grid(row=0, column=i, padx=24, sticky="w")
            lbl = ttk.Label(cost, textvariable=self.cost_vars[key],
                            style="Total.TLabel" if key == "Total" else "TLabel",
                            font=None if key == "Total" else FONT_BOLD)
            lbl.grid(row=1, column=i, padx=24, sticky="w")
        ttk.Label(cost, text="Discount: 5% for 7+ days, 10% for 15+ days.",
                  foreground=GREY).grid(row=2, column=0, columnspan=5, sticky="w", padx=24, pady=(8, 0))

        btns = ttk.Frame(f)
        btns.pack(fill="x")
        ttk.Button(btns, text="Confirm Reservation", style="Accent.TButton",
                   command=self.confirm_reservation).pack(side="right", padx=(8, 0))
        ttk.Button(btns, text="Calculate Cost", command=self.calculate_cost).pack(side="right", padx=8)
        ttk.Button(btns, text="Clear Form", command=self.clear_reserve_form).pack(side="right", padx=8)

    def _select_car_in_reserve(self, car_id):
        for label in self.cb_reserve_car["values"]:
            if label.startswith(car_id + " |"):
                self.r_car.set(label)
                return

    def _reserve_car_id(self):
        label = self.r_car.get()
        return label.split(" | ")[0] if label else None

    @guarded
    def calculate_cost(self):
        ok, msg, cost = self.logic.preview_cost(self._reserve_car_id(), self.r_start.get(),
                                                self.r_end.get())
        if not ok:
            messagebox.showwarning("Cannot calculate", msg)
            return None
        self.cost_vars["Days"].set(str(cost["Days"]))
        self.cost_vars["Base"].set(money(cost["BaseAmount"]))
        self.cost_vars["Discount"].set(f"-{money(cost['Discount'])}")
        self.cost_vars["GST"].set(money(cost["Tax"]))
        self.cost_vars["Total"].set(money(cost["TotalAmount"]))
        return cost

    @guarded
    def confirm_reservation(self):
        ok, msg, row = self.logic.create_reservation(
            self.r_name.get(), self.r_phone.get(), self.r_email.get(), self.r_license.get(),
            self._reserve_car_id(), self.r_start.get(), self.r_end.get())
        if not ok:
            messagebox.showwarning("Reservation not confirmed", msg)
            return
        messagebox.showinfo(
            "Reservation confirmed",
            f"Reservation ID : {row['ReservationID']}\n"
            f"Customer       : {row['CustomerName']}\n"
            f"Car            : {row['CarName']}\n"
            f"Pickup         : {row['StartDate']}\n"
            f"Return         : {row['EndDate']}  ({row['Days']} days)\n"
            f"Total payable  : {money(row['TotalAmount'])}  (incl. GST)")
        self.clear_reserve_form()
        self.refresh_all()

    def clear_reserve_form(self):
        for var in (self.r_name, self.r_phone, self.r_email, self.r_license):
            var.set("")
        for var in self.cost_vars.values():
            var.set("—")

    # ===================================================== TAB 3: RESERVATIONS
    def _build_history_tab(self):
        f = self.tab_history
        self.h_status, self.h_search = tk.StringVar(value="All"), tk.StringVar()
        bar = ttk.Frame(f)
        bar.pack(fill="x", pady=(0, 8))
        ttk.Label(bar, text="Status").pack(side="left", padx=(0, 6))
        cb = ttk.Combobox(bar, textvariable=self.h_status, state="readonly", width=12,
                          values=["All", "Confirmed", "Completed", "Cancelled"])
        cb.pack(side="left", padx=(0, 16))
        cb.bind("<<ComboboxSelected>>", lambda e: self.refresh_history())
        ttk.Label(bar, text="Search (customer / car / ID)").pack(side="left", padx=(0, 6))
        entry = ttk.Entry(bar, textvariable=self.h_search, width=26)
        entry.pack(side="left")
        entry.bind("<KeyRelease>", lambda e: self.refresh_history())

        cols = ["Res. ID", "Customer", "Car", "Pickup", "Return", "Days", "Total", "Status"]
        frame, self.res_tree = self._make_table(f, cols, [80, 160, 170, 100, 100, 60, 120, 100])
        frame.pack(fill="both", expand=True)
        self.res_tree.tag_configure("Confirmed", foreground=GREEN)
        self.res_tree.tag_configure("Completed", foreground=GREY)
        self.res_tree.tag_configure("Cancelled", foreground=RED)

        bottom = ttk.Frame(f)
        bottom.pack(fill="x", pady=(10, 0))
        self.h_info = tk.StringVar()
        ttk.Label(bottom, textvariable=self.h_info, foreground=GREY).pack(side="left")
        ttk.Button(bottom, text="Export to CSV", command=self.export_reservations).pack(side="right", padx=(8, 0))
        ttk.Button(bottom, text="Cancel Reservation", command=self.cancel_selected).pack(side="right", padx=8)
        ttk.Button(bottom, text="Mark Car Returned", style="Accent.TButton",
                   command=self.complete_selected).pack(side="right", padx=8)

    def _filtered_reservations(self):
        df = self.logic.dm.reservations.copy()
        if self.h_status.get() != "All":
            df = df[df["Status"] == self.h_status.get()]
        q = self.h_search.get().strip().lower()
        if q:
            hay = (df["ReservationID"] + " " + df["CustomerName"] + " " + df["CarName"]).str.lower()
            df = df[hay.str.contains(q, regex=False)]
        return df.sort_values("StartDate", ascending=False)

    def refresh_history(self):
        df = self._filtered_reservations()
        rows = [(r.ReservationID, r.CustomerName, r.CarName, r.StartDate, r.EndDate, r.Days,
                 f"₹{r.TotalAmount:,.2f}", r.Status) for r in df.itertuples()]
        self._fill(self.res_tree, rows, [r[-1] for r in rows])
        self.h_info.set(f"{len(rows)} reservation(s)")

    @guarded
    def complete_selected(self):
        rid = self._selected(self.res_tree)
        if not rid:
            messagebox.showinfo("Select a reservation", "Please select a reservation first.")
            return
        ok, msg = self.logic.complete_reservation(rid)
        (messagebox.showinfo if ok else messagebox.showwarning)("Return car", msg)
        self.refresh_all()

    @guarded
    def cancel_selected(self):
        rid = self._selected(self.res_tree)
        if not rid:
            messagebox.showinfo("Select a reservation", "Please select a reservation first.")
            return
        if not messagebox.askyesno("Cancel reservation", f"Cancel reservation {rid}?"):
            return
        ok, msg = self.logic.cancel_reservation(rid)
        (messagebox.showinfo if ok else messagebox.showwarning)("Cancel reservation", msg)
        self.refresh_all()

    @guarded
    def export_reservations(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv", initialfile="reservations_export.csv",
                                            filetypes=[("CSV files", "*.csv")])
        if path:
            self._filtered_reservations().to_csv(path, index=False)
            messagebox.showinfo("Export", f"Saved to:\n{path}")

    # ======================================================= TAB 4: MANAGE CARS
    def _build_manage_tab(self):
        f = self.tab_manage
        self.m_brand, self.m_model, self.m_year = (tk.StringVar() for _ in range(3))
        self.m_type, self.m_fuel = tk.StringVar(), tk.StringVar()
        self.m_seats, self.m_price = tk.StringVar(), tk.StringVar()
        self.m_selected_id = None

        form = ttk.LabelFrame(f, text="Car Details", padding=10)
        form.pack(fill="x")
        self._field(form, "Brand", ttk.Entry(form, textvariable=self.m_brand, width=18), 0, 0)
        self._field(form, "Model", ttk.Entry(form, textvariable=self.m_model, width=18), 0, 1)
        self._field(form, "Type", ttk.Combobox(form, textvariable=self.m_type, values=CAR_TYPES,
                                               state="readonly", width=15), 0, 2)
        self._field(form, "Year", ttk.Entry(form, textvariable=self.m_year, width=8), 0, 3)
        self._field(form, "Fuel", ttk.Combobox(form, textvariable=self.m_fuel, values=FUEL_TYPES,
                                               state="readonly", width=15), 1, 0)
        self._field(form, "Seats", ttk.Entry(form, textvariable=self.m_seats, width=8), 1, 1)
        self._field(form, "Price / day (₹)", ttk.Entry(form, textvariable=self.m_price, width=12), 1, 2)
        btns = ttk.Frame(form)
        btns.grid(row=1, column=6, columnspan=2, sticky="e")
        ttk.Button(btns, text="Add Car", style="Accent.TButton", command=self.add_car).pack(side="left", padx=3)
        ttk.Button(btns, text="Update", command=self.update_car).pack(side="left", padx=3)
        ttk.Button(btns, text="Delete", command=self.delete_car).pack(side="left", padx=3)
        ttk.Button(btns, text="Clear", command=self.clear_car_form).pack(side="left", padx=3)

        cols = ["Car ID", "Brand", "Model", "Type", "Year", "Fuel", "Seats", "Price / Day", "Available"]
        frame, self.manage_tree = self._make_table(f, cols, [70, 130, 130, 100, 60, 90, 60, 110, 90])
        frame.pack(fill="both", expand=True, pady=10)
        self.manage_tree.bind("<<TreeviewSelect>>", self._on_manage_select)
        ttk.Label(f, text="Select a car in the table to edit or delete it.",
                  foreground=GREY).pack(anchor="w")

    def _car_form_values(self):
        return dict(brand=self.m_brand.get(), model=self.m_model.get(), car_type=self.m_type.get(),
                    year=self.m_year.get(), fuel=self.m_fuel.get(), seats=self.m_seats.get(),
                    price=self.m_price.get())

    def _on_manage_select(self, _event=None):
        car_id = self._selected(self.manage_tree)
        car = self.logic.dm.get_car(car_id) if car_id else None
        if not car:
            return
        self.m_selected_id = car_id
        self.m_brand.set(car["Brand"]); self.m_model.set(car["Model"])
        self.m_type.set(car["Type"]); self.m_year.set(str(car["Year"]))
        self.m_fuel.set(car["Fuel"]); self.m_seats.set(str(car["Seats"]))
        self.m_price.set(f"{car['PricePerDay']:.0f}")

    def clear_car_form(self):
        self.m_selected_id = None
        for var in (self.m_brand, self.m_model, self.m_type, self.m_year, self.m_fuel,
                    self.m_seats, self.m_price):
            var.set("")
        self.manage_tree.selection_remove(self.manage_tree.selection())

    @guarded
    def add_car(self):
        ok, msg = self.logic.add_car(**self._car_form_values())
        if ok:
            self.clear_car_form()
            self.refresh_all()
            messagebox.showinfo("Add car", msg)
        else:
            messagebox.showwarning("Cannot add car", msg)

    @guarded
    def update_car(self):
        if not self.m_selected_id:
            messagebox.showinfo("Update car", "Select a car in the table first.")
            return
        ok, msg = self.logic.update_car(self.m_selected_id, **self._car_form_values())
        if ok:
            self.refresh_all()
            messagebox.showinfo("Update car", msg)
        else:
            messagebox.showwarning("Cannot update car", msg)

    @guarded
    def delete_car(self):
        if not self.m_selected_id:
            messagebox.showinfo("Delete car", "Select a car in the table first.")
            return
        if not messagebox.askyesno("Delete car", f"Delete car {self.m_selected_id}?"):
            return
        ok, msg = self.logic.delete_car(self.m_selected_id)
        if ok:
            self.clear_car_form()
            self.refresh_all()
            messagebox.showinfo("Delete car", msg)
        else:
            messagebox.showwarning("Cannot delete car", msg)

    # ======================================================== TAB 5: STATISTICS
    def _build_stats_tab(self):
        f = self.tab_stats
        cards = ttk.Frame(f)
        cards.pack(fill="x", pady=(0, 8))
        self.stat_vars, self._stat_keys = {}, ("Total cars", "Available now", "Active bookings",
                                               "Total revenue", "Avg. rental days")
        for i, key in enumerate(self._stat_keys):
            cards.columnconfigure(i, weight=1, uniform="c")
            card = tk.Frame(cards, bg="white", highlightbackground="#DDE1E6", highlightthickness=1)
            card.grid(row=0, column=i, sticky="ew", padx=4)
            var = tk.StringVar(value="0")
            self.stat_vars[key] = var
            ttk.Label(card, textvariable=var, style="Card.TLabel").pack(pady=(8, 0))
            ttk.Label(card, text=key, style="CardCaption.TLabel").pack(pady=(0, 8))
        ttk.Button(f, text="Refresh Charts", command=self.refresh_stats).pack(anchor="e", pady=(0, 4))

        self.figure = Figure(figsize=(10, 5.2), dpi=100, layout="constrained")
        self.canvas = FigureCanvasTkAgg(self.figure, master=f)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)

    @guarded
    def refresh_stats(self):
        stats = self.logic.statistics()
        s = stats["summary"]
        self.stat_vars["Total cars"].set(str(s["total_cars"]))
        self.stat_vars["Available now"].set(str(s["available_now"]))
        self.stat_vars["Active bookings"].set(str(s["active_bookings"]))
        self.stat_vars["Total revenue"].set(f"₹{s['total_revenue']:,.0f}")
        self.stat_vars["Avg. rental days"].set(f"{s['avg_days']:.1f}")
        charts.draw_dashboard(self.figure, stats)
        self.canvas.draw_idle()

    # ============================================================== refresh
    @guarded
    def refresh_all(self):
        self.logic.refresh_status()
        cars = self.logic.dm.cars
        self.cb_brand["values"] = ["All"] + sorted(cars["Brand"].unique())
        self.cb_type["values"] = ["All"] + sorted(cars["Type"].unique())
        self.cb_fuel["values"] = ["All"] + sorted(cars["Fuel"].unique())
        previous = self._reserve_car_id()
        self.cb_reserve_car["values"] = [self._car_label(c) for c in cars.to_dict("records")]
        if previous:
            self._select_car_in_reserve(previous)
        self.search_cars(show_errors=False)
        self.refresh_history()
        rows = [(r.CarID, r.Brand, r.Model, r.Type, r.Year, r.Fuel, r.Seats,
                 f"₹{r.PricePerDay:,.0f}", r.Available) for r in cars.itertuples()]
        self._fill(self.manage_tree, rows)
        self.refresh_stats()
