"""
data_manager.py  --  DATA-MANAGEMENT LAYER
------------------------------------------
Loads and saves the three CSV files used by the Car Rental and Reservation
System (cars, customers, reservations) using Pandas.
"""
import os
import pandas as pd

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")

CAR_COLUMNS = ["CarID", "Brand", "Model", "Type", "Year", "Fuel", "Seats",
               "PricePerDay", "Available"]
CUSTOMER_COLUMNS = ["CustomerID", "Name", "Phone", "Email", "LicenseNo"]
RESERVATION_COLUMNS = ["ReservationID", "CustomerID", "CustomerName", "CarID",
                       "CarName", "StartDate", "EndDate", "Days", "BaseAmount",
                       "Discount", "Tax", "TotalAmount", "Status", "CreatedOn"]

# Default fleet (prices are illustrative, in Indian Rupees per day).
DEFAULT_CARS = [
    ("C001", "Maruti Suzuki", "Swift", "Hatchback", 2024, "Petrol", 5, 1500),
    ("C002", "Hyundai", "i20", "Hatchback", 2023, "Petrol", 5, 1700),
    ("C003", "Tata", "Tiago EV", "Hatchback", 2024, "Electric", 5, 1800),
    ("C004", "Honda", "City", "Sedan", 2024, "Petrol", 5, 2500),
    ("C005", "Skoda", "Slavia", "Sedan", 2023, "Petrol", 5, 2600),
    ("C006", "Volkswagen", "Virtus", "Sedan", 2024, "Petrol", 5, 2700),
    ("C007", "Hyundai", "Creta", "SUV", 2024, "Diesel", 5, 3200),
    ("C008", "Kia", "Seltos", "SUV", 2023, "Diesel", 5, 3100),
    ("C009", "Tata", "Nexon", "SUV", 2024, "Petrol", 5, 2800),
    ("C010", "Mahindra", "XUV700", "SUV", 2024, "Diesel", 7, 4200),
    ("C011", "Mahindra", "Thar", "SUV", 2023, "Diesel", 4, 3800),
    ("C012", "Toyota", "Fortuner", "SUV", 2023, "Diesel", 7, 5800),
    ("C013", "Toyota", "Innova Crysta", "MPV", 2024, "Diesel", 7, 3900),
    ("C014", "Maruti Suzuki", "Ertiga", "MPV", 2024, "CNG", 7, 2400),
    ("C015", "Maruti Suzuki", "Brezza", "SUV", 2024, "Petrol", 5, 2300),
    ("C016", "Tata", "Punch", "SUV", 2023, "Petrol", 5, 1900),
    ("C017", "Renault", "Kwid", "Hatchback", 2022, "Petrol", 5, 1200),
    ("C018", "MG", "Hector", "SUV", 2023, "Petrol", 5, 3300),
    ("C019", "Honda", "Amaze", "Sedan", 2022, "Petrol", 5, 2000),
    ("C020", "Mahindra", "Scorpio-N", "SUV", 2024, "Diesel", 7, 4000),
]


class DataManager:
    """Reads / writes the CSV files and keeps the DataFrames in memory."""

    def __init__(self, data_dir=DATA_DIR):
        self.data_dir = data_dir
        os.makedirs(self.data_dir, exist_ok=True)
        self.cars_file = os.path.join(data_dir, "cars.csv")
        self.customers_file = os.path.join(data_dir, "customers.csv")
        self.reservations_file = os.path.join(data_dir, "reservations.csv")
        # True when the app is started for the very first time (no data yet)
        self.first_run = not os.path.exists(self.reservations_file)
        self._ensure_files()
        self.load_all()

    # ------------------------------------------------------------------ files
    def _ensure_files(self):
        if not os.path.exists(self.cars_file):
            pd.DataFrame(
                [c + ("Yes",) for c in DEFAULT_CARS], columns=CAR_COLUMNS
            ).to_csv(self.cars_file, index=False)
        if not os.path.exists(self.customers_file):
            pd.DataFrame(columns=CUSTOMER_COLUMNS).to_csv(self.customers_file, index=False)
        if not os.path.exists(self.reservations_file):
            pd.DataFrame(columns=RESERVATION_COLUMNS).to_csv(self.reservations_file, index=False)

    @staticmethod
    def _read(path, columns, int_cols=(), float_cols=()):
        df = pd.read_csv(path, dtype=str, keep_default_na=False)
        for col in columns:                      # tolerate missing columns
            if col not in df.columns:
                df[col] = ""
        df = df[columns].copy()
        for col in int_cols:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)
        for col in float_cols:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0).astype(float)
        return df

    def load_all(self):
        self.cars = self._read(self.cars_file, CAR_COLUMNS,
                               int_cols=("Year", "Seats"), float_cols=("PricePerDay",))
        self.customers = self._read(self.customers_file, CUSTOMER_COLUMNS)
        self.reservations = self._read(
            self.reservations_file, RESERVATION_COLUMNS, int_cols=("Days",),
            float_cols=("BaseAmount", "Discount", "Tax", "TotalAmount"))

    def save_cars(self):
        self.cars.to_csv(self.cars_file, index=False)

    def save_customers(self):
        self.customers.to_csv(self.customers_file, index=False)

    def save_reservations(self):
        self.reservations.to_csv(self.reservations_file, index=False)

    # --------------------------------------------------------------- helpers
    @staticmethod
    def next_id(df, column, prefix, width):
        """Return the next sequential ID, e.g. C021, R0015."""
        if df.empty:
            return f"{prefix}{1:0{width}d}"
        nums = pd.to_numeric(df[column].str.replace(prefix, "", regex=False),
                             errors="coerce").dropna()
        n = int(nums.max()) + 1 if not nums.empty else 1
        return f"{prefix}{n:0{width}d}"

    def get_car(self, car_id):
        row = self.cars[self.cars["CarID"] == car_id]
        return None if row.empty else row.iloc[0].to_dict()

    def append_row(self, attr, row_dict):
        """Append one row (dict) to the DataFrame stored in self.<attr>."""
        df = getattr(self, attr)
        new = pd.DataFrame([row_dict], columns=df.columns)
        setattr(self, attr, pd.concat([df, new], ignore_index=True) if not df.empty else new)
