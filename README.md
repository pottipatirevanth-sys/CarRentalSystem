# Car Rental and Reservation System
Python project (CSM216) - Pottipati Ram Revanth Reddy, Reg. No. 12523438

A desktop application built with **Python, Tkinter, Pandas, NumPy, Matplotlib and CSV storage**,
following the three-layer design from the project report.

## How to run
1. Install Python 3.9+ (Tkinter is included with the Windows/macOS installers;
   on Linux run `sudo apt install python3-tk`).
2. Install the libraries:  `pip install -r requirements.txt`
3. Start the app:  `python main.py`

On the first run the app creates sample customers and reservations so the
Statistics charts are not empty. To start fresh, delete `customers.csv` and
`reservations.csv` inside the `data/` folder (cars.csv holds the fleet).

## Project structure
| File | Layer | Role |
|---|---|---|
| `main.py` | - | Entry point |
| `gui.py` | Tkinter GUI layer | Car forms, reservation buttons, availability tables, charts tab |
| `rental_logic.py` | Python logic layer | Input validation, availability check, cost calculation (NumPy), reservation confirmation, availability update, statistics |
| `charts.py` | Visualisation | Matplotlib charts used by the Statistics tab |
| `data_manager.py` | Data-management layer | Loads/saves `cars.csv`, `customers.csv`, `reservations.csv` with Pandas |
| `data/` | Storage | CSV files |
| `tests/test_logic.py` | Testing | 39 automated checks for the logic + data layers (`python tests/test_logic.py`) |

## Features
* **Available Cars** - filter by brand, type, fuel, seats, max price; check which cars are free for given dates; "Suggest Best Cars" ranks cars with NumPy.
* **New Reservation** - customer form (validated), car and date selection, live cost summary, confirmation.
* **Reservations** - search/filter, mark car returned, cancel, export to CSV.
* **Manage Cars** - add, update, delete cars (stored in `cars.csv`).
* **Statistics** - summary cards + 4 Matplotlib charts (bookings by type, revenue by brand, monthly revenue, fleet status).

## Business rules
* Dates: `YYYY-MM-DD` (or `DD-MM-YYYY`); pickup cannot be in the past; max 90 days.
* A car is unavailable if a confirmed reservation overlaps the dates (same-day return/pickup is allowed).
* Cost = days x price/day, minus 5% (7+ days) or 10% (15+ days), plus 18% GST.
* Reservations are auto-completed after their return date; a car shows "Rented" while a confirmed reservation covers today.
* Car prices in `cars.csv` are sample values - edit them freely.
