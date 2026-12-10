"""
Run with:  python tests/test_logic.py
Tests the data and logic layers (no GUI needed) using a temporary data folder.
"""
import os, sys, tempfile
from datetime import timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from data_manager import DataManager
from rental_logic import RentalLogic

passed = 0
def check(label, condition):
    global passed
    assert condition, f"FAILED: {label}"
    passed += 1
    print(f"  ok  {label}")

with tempfile.TemporaryDirectory() as tmp:
    dm = DataManager(tmp)
    logic = RentalLogic(dm)
    today = logic.today()
    d = lambda n: (today + timedelta(days=n)).isoformat()
    good = ("Test User", "9876501234", "test@example.com", "PB1020230012345")

    print("Validation")
    check("valid customer passes", logic.validate_customer(*good) == [])
    check("bad phone rejected", len(logic.validate_customer("Test User", "12345", good[2], good[3])) == 1)
    check("bad email rejected", len(logic.validate_customer(good[0], good[1], "nope", good[3])) == 1)
    check("past pickup rejected", len(logic.validate_dates(d(-1), d(2))[2]) == 1)
    check("return before pickup rejected", len(logic.validate_dates(d(5), d(3))[2]) == 1)
    check("DD-MM-YYYY accepted", logic.parse_date("05-12-2026").isoformat() == "2026-12-05")
    check("garbage date rejected", len(logic.validate_dates("abc", d(3))[2]) >= 1)

    print("Cost calculation (NumPy)")
    c = logic.calculate_cost(1000, 3)
    check("3 days: no discount, 18% GST", c["BaseAmount"] == 3000 and c["Discount"] == 0 and c["TotalAmount"] == 3540)
    c = logic.calculate_cost(1000, 7)
    check("7 days: 5% discount", c["Discount"] == 350 and c["TotalAmount"] == 7847.0)
    c = logic.calculate_cost(1000, 15)
    check("15 days: 10% discount", c["Discount"] == 1500 and c["TotalAmount"] == 15930.0)

    print("Reservation workflow")
    ok, msg, row = logic.create_reservation(*good, "C001", d(1), d(4))
    check("reservation confirmed", ok and row["ReservationID"] == "R0001" and row["Days"] == 3)
    check("customer saved", len(dm.customers) == 1)
    ok, msg, _ = logic.create_reservation(*good, "C001", d(2), d(5))
    check("overlapping dates rejected", not ok and "not available" in msg)
    check("alternatives suggested", "Similar cars" in msg)
    ok, _, _ = logic.create_reservation(*good, "C001", d(4), d(6))
    check("back-to-back booking allowed", ok)
    ok, _, _ = logic.create_reservation(*good, "C002", d(1), d(3))
    check("same customer, other car OK (no duplicate customer)", ok and len(dm.customers) == 1)
    ok, msg, _ = logic.create_reservation("", "1", "x", "y", "C003", d(1), d(2))
    check("invalid input blocked", not ok and msg.count("\n- ") >= 3)

    print("Availability update")
    ok, _, row = logic.create_reservation(*good, "C005", d(0), d(2))
    check("car rented today after booking", dm.get_car("C005")["Available"] == "No")
    check("search shows Rented", logic.search_cars().set_index("CarID").loc["C005", "Status"] == "Rented")
    okc, _ = logic.cancel_reservation(row["ReservationID"])
    check("cancel frees the car", okc and dm.get_car("C005")["Available"] == "Yes")
    ok, _, row = logic.create_reservation(*good, "C006", d(0), d(2))
    logic.complete_reservation(row["ReservationID"])
    check("return frees the car", dm.get_car("C006")["Available"] == "Yes")
    check("cannot cancel twice", not logic.cancel_reservation(row["ReservationID"])[0])

    print("Search / recommend")
    check("filter by type", set(logic.search_cars(car_type="SUV")["Type"]) == {"SUV"})
    check("filter by seats+price", (logic.search_cars(min_seats=7, max_price=4000)["Seats"] >= 7).all())
    s, e = today + timedelta(days=2), today + timedelta(days=3)
    st = logic.search_cars(start=s, end=e).set_index("CarID")["Status"]
    check("date-aware status", st["C001"] == "Booked" and st["C003"] == "Available")
    rec = logic.recommend(max_price=3000, min_seats=5)
    check("recommend returns <=3 ranked cars", 0 < len(rec) <= 3 and rec["Score"].is_monotonic_decreasing)

    print("Car management")
    ok, _ = logic.add_car(brand="BMW", model="3 Series", car_type="Sedan", year=2024, fuel="Petrol", seats=5, price=7000)
    check("add car -> C021", ok and dm.get_car("C021") is not None)
    ok, _ = logic.add_car(brand="", model="x", car_type="Sedan", year="abc", fuel="Petrol", seats=5, price=-5)
    check("invalid car rejected", not ok)
    ok, _ = logic.update_car("C021", brand="BMW", model="5 Series", car_type="Sedan", year=2024, fuel="Diesel", seats=5, price=8000)
    check("update car", ok and dm.get_car("C021")["Model"] == "5 Series")
    check("cannot delete car with bookings", not logic.delete_car("C001")[0])
    check("delete unused car", logic.delete_car("C021")[0] and dm.get_car("C021") is None)

    print("Persistence")
    dm2 = DataManager(tmp)
    check("data reloads from CSV", len(dm2.reservations) == len(dm.reservations) and len(dm2.cars) == 20)

with tempfile.TemporaryDirectory() as tmp:
    print("Demo data + statistics")
    dm = DataManager(tmp); logic = RentalLogic(dm)
    check("first run detected", dm.first_run)
    logic.seed_demo_data()
    check("22 demo reservations", len(dm.reservations) == 22)
    check("no overlapping confirmed bookings", all(
        logic.is_car_available(r.CarID, logic.parse_date(r.StartDate), logic.parse_date(r.EndDate), r.ReservationID)
        for r in dm.reservations[dm.reservations.Status == "Confirmed"].itertuples()))
    st = logic.statistics()
    check("stats summary", st["summary"]["total_cars"] == 20 and st["summary"]["total_revenue"] > 0)
    check("rented cars today = 2", st["summary"]["available_now"] == 18)
    import matplotlib; matplotlib.use("Agg")
    from matplotlib.figure import Figure
    import charts
    fig = Figure(figsize=(10, 5.5), dpi=100, layout="constrained")
    charts.draw_dashboard(fig, st)
    fig.savefig(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tests", "dashboard_preview.png"))
    check("charts render", True)
    empty = DataManager(tempfile.mkdtemp()); el = RentalLogic(empty)
    fig2 = Figure(figsize=(10, 5.5), layout="constrained"); charts.draw_dashboard(fig2, el.statistics())
    check("charts render with no reservations", True)

print(f"\nAll {passed} checks passed.")
