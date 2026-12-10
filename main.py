"""
Car Rental and Reservation System  --  entry point
Run with:   python main.py
"""
import sys

from data_manager import DataManager
from rental_logic import RentalLogic


def main():
    try:
        from gui import CarRentalApp
    except ImportError as exc:
        sys.exit(f"Could not start the GUI: {exc}\n"
                 "Install the requirements with:  pip install -r requirements.txt\n"
                 "On Linux also install Tkinter:  sudo apt install python3-tk")
    data = DataManager()
    logic = RentalLogic(data)
    if data.first_run:              # first launch: add sample customers/reservations
        logic.seed_demo_data()
    CarRentalApp(logic).mainloop()


if __name__ == "__main__":
    main()
