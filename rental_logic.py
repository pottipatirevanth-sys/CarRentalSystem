"""
rental_logic.py  --  PYTHON LOGIC (BUSINESS) LAYER
--------------------------------------------------
Validates customer input, checks car availability, calculates rental cost
(NumPy), confirms reservations, updates availability and prepares the
statistics used for the charts.
"""
import re
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd

GST_RATE = 0.18
MAX_RENTAL_DAYS = 90
DATE_FORMATS = ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y")
CAR_TYPES = ["Hatchback", "Sedan", "SUV", "MPV", "Coupe", "Convertible"]
FUEL_TYPES = ["Petrol", "Diesel", "CNG", "Electric", "Hybrid"]


class RentalLogic:
    def __init__(self, data_manager):
        self.dm = data_manager
        self.refresh_status()

    # ------------------------------------------------------------- utilities
    @staticmethod
    def today():
        return date.today()

    @staticmethod
    def parse_date(text):
        text = (text or "").strip()
        for fmt in DATE_FORMATS:
            try:
                return datetime.strptime(text, fmt).date()
            except ValueError:
                continue
        raise ValueError("Use the date format YYYY-MM-DD (or DD-MM-YYYY).")

    # ------------------------------------------------------------ validation
    @staticmethod
    def validate_customer(name, phone, email, license_no):
        """Return a list of error messages (empty list = valid)."""
        errors = []
        name, phone = (name or "").strip(), (phone or "").strip()
        email, license_no = (email or "").strip(), (license_no or "").strip()
        if not re.fullmatch(r"[A-Za-z][A-Za-z .'-]{1,59}", name):
            errors.append("Name must be 2-60 characters (letters, spaces, . ' -).")
        if not re.fullmatch(r"[6-9]\d{9}", phone):
            errors.append("Phone must be a valid 10-digit mobile number.")
        if not re.fullmatch(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", email):
            errors.append("Enter a valid e-mail address.")
        if not re.fullmatch(r"[A-Za-z0-9\- ]{8,20}", license_no):
            errors.append("Driving licence number must be 8-20 letters/digits.")
        return errors

    def validate_dates(self, start_text, end_text):
        """Return (start, end, errors)."""
        errors, start, end = [], None, None
        try:
            start = self.parse_date(start_text)
        except ValueError:
            errors.append("Pickup date: use YYYY-MM-DD (or DD-MM-YYYY).")
        try:
            end = self.parse_date(end_text)
        except ValueError:
            errors.append("Return date: use YYYY-MM-DD (or DD-MM-YYYY).")
        if start and end:
            if start < self.today():
                errors.append("Pickup date cannot be in the past.")
            if end <= start:
                errors.append("Return date must be after the pickup date.")
            elif (end - start).days > MAX_RENTAL_DAYS:
                errors.append(f"Maximum rental period is {MAX_RENTAL_DAYS} days.")
        return start, end, errors

    def validate_car(self, brand, model, car_type, year, fuel, seats, price):
        """Return (errors, clean_dict)."""
        errors, clean = [], {}
        brand, model = (brand or "").strip(), (model or "").strip()
        if not brand:
            errors.append("Brand is required.")
        if not model:
            errors.append("Model is required.")
        if car_type not in CAR_TYPES:
            errors.append("Select a car type.")
        if fuel not in FUEL_TYPES:
            errors.append("Select a fuel type.")
        try:
            year = int(year)
            if not 1990 <= year <= self.today().year + 1:
                errors.append(f"Year must be between 1990 and {self.today().year + 1}.")
        except (TypeError, ValueError):
            errors.append("Year must be a number.")
        try:
            seats = int(seats)
            if not 2 <= seats <= 12:
                errors.append("Seats must be between 2 and 12.")
        except (TypeError, ValueError):
            errors.append("Seats must be a number.")
        try:
            price = float(price)
            if not 0 < price <= 100000:
                errors.append("Price per day must be between 1 and 100000.")
        except (TypeError, ValueError):
            errors.append("Price per day must be a number.")
        if not errors:
            clean = {"Brand": brand, "Model": model, "Type": car_type, "Year": year,
                     "Fuel": fuel, "Seats": seats, "PricePerDay": price}
        return errors, clean

    # ---------------------------------------------------------- availability
    def sync_availability(self):
        """Availability column = 'No' while a confirmed reservation covers today."""
        res, cars = self.dm.reservations, self.dm.cars
        today = self.today().isoformat()
        busy = set(res[(res["Status"] == "Confirmed") &
                       (res["StartDate"] <= today) &
                       (res["EndDate"] >= today)]["CarID"])
        new_values = np.where(cars["CarID"].isin(busy), "No", "Yes")
        if not (cars["Available"].to_numpy() == new_values).all():
            cars["Available"] = new_values
            self.dm.save_cars()

    def refresh_status(self):
        """Close reservations whose return date has passed, then sync availability."""
        res = self.dm.reservations
        mask = (res["Status"] == "Confirmed") & (res["EndDate"] < self.today().isoformat())
        if mask.any():
            res.loc[mask, "Status"] = "Completed"
            self.dm.save_reservations()
        self.sync_availability()

    def is_car_available(self, car_id, start, end, exclude_reservation=None):
        """True if no confirmed reservation overlaps [start, end)."""
        res = self.dm.reservations
        r = res[(res["CarID"] == car_id) & (res["Status"] == "Confirmed")]
        if exclude_reservation:
            r = r[r["ReservationID"] != exclude_reservation]
        clash = r[(r["StartDate"] < end.isoformat()) & (r["EndDate"] > start.isoformat())]
        return clash.empty

    # ----------------------------------------------------------------- search
    def search_cars(self, brand=None, car_type=None, fuel=None, min_seats=None,
                    max_price=None, start=None, end=None):
        df = self.dm.cars.copy()
        if brand:
            df = df[df["Brand"] == brand]
        if car_type:
            df = df[df["Type"] == car_type]
        if fuel:
            df = df[df["Fuel"] == fuel]
        if min_seats:
            df = df[df["Seats"] >= int(min_seats)]
        if max_price:
            df = df[df["PricePerDay"] <= float(max_price)]
        if start and end:
            res = self.dm.reservations
            busy = set(res[(res["Status"] == "Confirmed") &
                           (res["StartDate"] < end.isoformat()) &
                           (res["EndDate"] > start.isoformat())]["CarID"])
            status = np.where(df["CarID"].isin(busy), "Booked", "Available")
        else:
            status = np.where(df["Available"] == "Yes", "Available", "Rented")
        return df.assign(Status=status).reset_index(drop=True)

    def recommend(self, max_price=None, min_seats=None, car_type=None,
                  start=None, end=None, top_n=3):
        """Rank available cars: 60% value-for-budget + 40% newer model (NumPy)."""
        df = self.search_cars(car_type=car_type, min_seats=min_seats,
                              max_price=max_price, start=start, end=end)
        df = df[df["Status"] == "Available"]
        if df.empty:
            return df
        price = df["PricePerDay"].to_numpy(dtype=float)
        year = df["Year"].to_numpy(dtype=float)
        budget = float(max_price) if max_price else price.max()
        price_score = np.clip(1.0 - price / budget, 0.0, 1.0)
        span = year.max() - year.min()
        year_score = (year - year.min()) / span if span else np.ones_like(year)
        score = 0.6 * price_score + 0.4 * year_score
        df = df.assign(Score=np.round(score * 100, 1))
        return df.sort_values("Score", ascending=False).head(top_n).reset_index(drop=True)

    # ------------------------------------------------------------------ cost
    @staticmethod
    def calculate_cost(price_per_day, days):
        """Base amount, long-rental discount (5% >= 7 days, 10% >= 15 days) and 18% GST."""
        price, d = np.float64(price_per_day), np.int64(days)
        base = price * d
        rate = float(np.select([d >= 15, d >= 7], [0.10, 0.05], default=0.0))
        discount = base * rate
        taxable = base - discount
        tax = taxable * GST_RATE
        total = taxable + tax
        return {"Days": int(d), "BaseAmount": round(float(base), 2),
                "DiscountRate": rate, "Discount": round(float(discount), 2),
                "Tax": round(float(tax), 2), "TotalAmount": round(float(total), 2)}

    def preview_cost(self, car_id, start_text, end_text):
        """Return (ok, message, cost_dict) without creating a reservation."""
        car = self.dm.get_car(car_id) if car_id else None
        if not car:
            return False, "Please select a car.", None
        start, end, errors = self.validate_dates(start_text, end_text)
        if errors:
            return False, "\n".join(errors), None
        cost = self.calculate_cost(car["PricePerDay"], (end - start).days)
        return True, "", cost

    # ----------------------------------------------------------- reservation
    def _upsert_customer(self, name, phone, email, license_no):
        cust = self.dm.customers
        existing = cust[cust["Phone"] == phone]
        if not existing.empty:
            cid = existing.iloc[0]["CustomerID"]
            cust.loc[cust["CustomerID"] == cid, ["Name", "Email", "LicenseNo"]] = \
                [name, email, license_no]
        else:
            cid = self.dm.next_id(cust, "CustomerID", "CU", 4)
            self.dm.append_row("customers", {"CustomerID": cid, "Name": name, "Phone": phone,
                                             "Email": email, "LicenseNo": license_no})
        self.dm.save_customers()
        return cid

    def _add_reservation(self, cid, cname, car, start, end, cost, status, created=None):
        rid = self.dm.next_id(self.dm.reservations, "ReservationID", "R", 4)
        row = {"ReservationID": rid, "CustomerID": cid, "CustomerName": cname,
               "CarID": car["CarID"], "CarName": f"{car['Brand']} {car['Model']}",
               "StartDate": start.isoformat(), "EndDate": end.isoformat(),
               "Days": cost["Days"], "BaseAmount": cost["BaseAmount"],
               "Discount": cost["Discount"], "Tax": cost["Tax"],
               "TotalAmount": cost["TotalAmount"], "Status": status,
               "CreatedOn": (created or self.today()).isoformat()}
        self.dm.append_row("reservations", row)
        return row

    def create_reservation(self, name, phone, email, license_no, car_id,
                           start_text, end_text):
        """Full workflow of the flowchart. Returns (ok, message, reservation_dict)."""
        self.refresh_status()
        errors = self.validate_customer(name, phone, email, license_no)
        car = self.dm.get_car(car_id) if car_id else None
        if not car:
            errors.append("Please select a car.")
        start, end, date_errors = self.validate_dates(start_text, end_text)
        errors += date_errors
        if errors:
            return False, "Please correct the following:\n\n- " + "\n- ".join(errors), None

        if not self.is_car_available(car_id, start, end):
            alt = self.search_cars(car_type=car["Type"], start=start, end=end)
            alt = alt[alt["Status"] == "Available"].head(3)
            msg = (f"{car['Brand']} {car['Model']} is not available from {start} to {end}.\n"
                   "Please select another car or different dates.")
            if not alt.empty:
                names = ", ".join(f"{r.Brand} {r.Model}" for r in alt.itertuples())
                msg += f"\n\nSimilar cars free for these dates: {names}"
            return False, msg, None

        cost = self.calculate_cost(car["PricePerDay"], (end - start).days)
        cid = self._upsert_customer(name.strip(), phone.strip(), email.strip(),
                                    license_no.strip().upper())
        row = self._add_reservation(cid, name.strip(), car, start, end, cost, "Confirmed")
        self.dm.save_reservations()
        self.sync_availability()
        return True, "Reservation confirmed.", row

    def _change_status(self, reservation_id, new_status):
        res = self.dm.reservations
        mask = res["ReservationID"] == reservation_id
        if not mask.any():
            return False, "Reservation not found."
        if res.loc[mask, "Status"].iloc[0] != "Confirmed":
            return False, "Only confirmed reservations can be changed."
        res.loc[mask, "Status"] = new_status
        self.dm.save_reservations()
        self.sync_availability()
        return True, f"Reservation {reservation_id} marked as {new_status}."

    def cancel_reservation(self, reservation_id):
        return self._change_status(reservation_id, "Cancelled")

    def complete_reservation(self, reservation_id):
        return self._change_status(reservation_id, "Completed")

    # ------------------------------------------------------- car management
    def add_car(self, **fields):
        errors, clean = self.validate_car(**fields)
        if errors:
            return False, "\n".join(errors)
        clean["CarID"] = self.dm.next_id(self.dm.cars, "CarID", "C", 3)
        clean["Available"] = "Yes"
        self.dm.append_row("cars", clean)
        self.dm.save_cars()
        return True, f"Car {clean['CarID']} added."

    def update_car(self, car_id, **fields):
        errors, clean = self.validate_car(**fields)
        if errors:
            return False, "\n".join(errors)
        cars = self.dm.cars
        mask = cars["CarID"] == car_id
        if not mask.any():
            return False, "Select a car first."
        for col, val in clean.items():
            cars.loc[mask, col] = val
        self.dm.save_cars()
        return True, f"Car {car_id} updated."

    def delete_car(self, car_id):
        res = self.dm.reservations
        if not res[(res["CarID"] == car_id) & (res["Status"] == "Confirmed")].empty:
            return False, "This car has confirmed reservations and cannot be deleted."
        cars = self.dm.cars
        if not (cars["CarID"] == car_id).any():
            return False, "Select a car first."
        self.dm.cars = cars[cars["CarID"] != car_id].reset_index(drop=True)
        self.dm.save_cars()
        return True, f"Car {car_id} deleted."

    # ------------------------------------------------------------ statistics
    def statistics(self):
        cars, res = self.dm.cars, self.dm.reservations
        valid = res[res["Status"] != "Cancelled"]
        merged = valid.merge(cars[["CarID", "Brand", "Type"]], on="CarID", how="left")
        merged[["Brand", "Type"]] = merged[["Brand", "Type"]].fillna("Unknown")

        bookings_by_type = merged.groupby("Type").size().sort_values(ascending=False)
        revenue_by_brand = (merged.groupby("Brand")["TotalAmount"].sum()
                            .sort_values(ascending=False).head(8))
        monthly = merged.assign(Month=merged["StartDate"].str[:7]) \
                        .groupby("Month")["TotalAmount"].sum().sort_index()
        availability = cars["Available"].map({"Yes": "Available", "No": "Rented"}) \
                           .value_counts()
        totals = valid["TotalAmount"].to_numpy(dtype=float)
        days = valid["Days"].to_numpy(dtype=float)
        summary = {
            "total_cars": int(len(cars)),
            "available_now": int((cars["Available"] == "Yes").sum()),
            "active_bookings": int((res["Status"] == "Confirmed").sum()),
            "total_revenue": float(np.sum(totals)) if totals.size else 0.0,
            "avg_days": float(np.mean(days)) if days.size else 0.0,
        }
        return {"bookings_by_type": bookings_by_type, "revenue_by_brand": revenue_by_brand,
                "monthly_revenue": monthly, "availability": availability,
                "summary": summary}

    # ------------------------------------------------------------- demo data
    def seed_demo_data(self):
        """Create sample customers and reservations (first run only)."""
        today = self.today()
        customers = [
            ("Aarav Sharma", "9876543210", "aarav.sharma@example.com", "PB1020230012345"),
            ("Priya Verma", "9812345678", "priya.verma@example.com", "DL0120220098765"),
            ("Rohan Mehta", "9988776655", "rohan.mehta@example.com", "MH1220210054321"),
            ("Sneha Reddy", "9123456780", "sneha.reddy@example.com", "TS0920230076543"),
            ("Karan Singh", "9001234567", "karan.singh@example.com", "HR2620220011223"),
            ("Ananya Iyer", "8899001122", "ananya.iyer@example.com", "KA0320210033445"),
            ("Vikram Patel", "7766554433", "vikram.patel@example.com", "GJ0120230066778"),
            ("Meera Nair", "6655443322", "meera.nair@example.com", "KL0720220099001"),
        ]
        cust_ids = [(self._upsert_customer(n, p, e, l), n) for n, p, e, l in customers]
        # (car, customer index, start offset in days, length in days, status)
        plan = [
            ("C001", 0, -80, 3, "Completed"), ("C003", 1, -75, 5, "Completed"),
            ("C002", 2, -70, 2, "Completed"), ("C005", 3, -66, 7, "Completed"),
            ("C008", 4, -60, 4, "Completed"), ("C004", 5, -55, 10, "Completed"),
            ("C001", 6, -50, 2, "Completed"), ("C010", 7, -45, 6, "Completed"),
            ("C006", 1, -40, 3, "Completed"), ("C003", 0, -33, 8, "Completed"),
            ("C012", 2, -28, 4, "Completed"), ("C007", 4, -22, 2, "Completed"),
            ("C009", 3, -18, 5, "Completed"), ("C002", 5, -14, 3, "Completed"),
            ("C005", 6, -10, 4, "Completed"), ("C011", 7, -8, 3, "Completed"),
            ("C004", 0, -2, 5, "Confirmed"), ("C013", 1, 0, 3, "Confirmed"),
            ("C001", 2, 5, 4, "Confirmed"), ("C008", 3, 12, 7, "Confirmed"),
            ("C003", 4, 20, 3, "Confirmed"), ("C006", 5, 3, 2, "Cancelled"),
        ]
        for car_id, ci, off, length, status in plan:
            car = self.dm.get_car(car_id)
            if not car:
                continue
            start = today + timedelta(days=off)
            end = start + timedelta(days=length)
            cost = self.calculate_cost(car["PricePerDay"], length)
            cid, cname = cust_ids[ci]
            self._add_reservation(cid, cname, car, start, end, cost, status,
                                  created=start - timedelta(days=2))
        self.dm.save_reservations()
        self.sync_availability()
