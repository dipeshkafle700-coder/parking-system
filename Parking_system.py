from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from math import ceil
from typing import Dict, Optional, List, Set, Iterable


DATETIME_FMT = "%Y-%m-%d %H:%M"



def parse_dt(prompt: str) -> datetime:
    """Parse datetime in a loop until valid input is provided."""
    while True:
        raw = input(prompt).strip()
        try:
            return datetime.strptime(raw, DATETIME_FMT)
        except ValueError:
            print(f"❌ Invalid format. Use: {DATETIME_FMT} (e.g., 2025-08-10 14:30)")


def read_nonempty(prompt: str) -> str:
    while True:
        val = input(prompt).strip()
        if val:
            return val
        print("❌ Input cannot be empty.")


def read_choice(prompt: str, choices: List[str]) -> str:
    """Read a choice (case-insensitive) from the provided list."""
    normalized = {c.lower(): c for c in choices}
    print(prompt)
    for c in choices:
        print(f"  - {c}")
    while True:
        ans = input("> ").strip().lower()
        if ans in normalized:
            return normalized[ans]
        print("❌ Invalid choice. Choose one from the list.")


class Vehicle(ABC):
    """Abstract base class for all vehicles (required by assessment)."""

    def __init__(self, plate: str):
        self._plate = plate.strip().upper()

    @property
    def plate(self) -> str:
        return self._plate

    @property
    @abstractmethod
    def vehicle_type(self) -> str:
        """Human-readable type name (e.g., Car)."""

    @property
    @abstractmethod
    def rate_key(self) -> str:
        """Rate key used by pricing strategy (e.g., 'car')."""


class Car(Vehicle):
    @property
    def vehicle_type(self) -> str:
        return "Car"

    @property
    def rate_key(self) -> str:
        return "car"


class Bike(Vehicle):
    @property
    def vehicle_type(self) -> str:
        return "Bike"

    @property
    def rate_key(self) -> str:
        return "bike"


class Truck(Vehicle):
    @property
    def vehicle_type(self) -> str:
        return "Truck"

    @property
    def rate_key(self) -> str:
        return "truck"


def create_vehicle(vehicle_type: str, plate: str) -> Vehicle:
    """Factory function for vehicle creation."""
    vt = vehicle_type.strip().lower()
    if vt == "car":
        return Car(plate)
    if vt == "bike":
        return Bike(plate)
    if vt == "truck":
        return Truck(plate)
    raise ValueError("Unknown vehicle type. Allowed: Car, Bike, Truck.")

class Pass(ABC):
    """Abstract base class for all parking passes."""

    def __init__(self, pass_id: str):
        self._pass_id = pass_id.strip().upper()

    @property
    def pass_id(self) -> str:
        return self._pass_id

    @abstractmethod
    def validate(self, now: datetime, vehicle_plate: str) -> bool:
        """True if pass can be used now for this vehicle."""

    @abstractmethod
    def apply(self, fee: float) -> float:
        """Return updated fee after pass benefit is applied."""


class MonthlyPass(Pass):
    """
    Monthly pass linked to a specific plate.
    If valid, fee becomes 0 for that parking instance.
    """

    def __init__(self, pass_id: str, plate: str, valid_until: datetime):
        super().__init__(pass_id)
        self._plate = plate.strip().upper()
        self._valid_until = valid_until

    @property
    def plate(self) -> str:
        return self._plate

    @property
    def valid_until(self) -> datetime:
        return self._valid_until

    def renew(self, new_valid_until: datetime) -> None:
        self._valid_until = new_valid_until

    def validate(self, now: datetime, vehicle_plate: str) -> bool:
        return vehicle_plate.strip().upper() == self._plate and now <= self._valid_until

    def apply(self, fee: float) -> float:
        return 0.0


class SingleEntryPass(Pass):
    """Single entry pass can be used once for any vehicle; after use it becomes invalid."""

    def __init__(self, pass_id: str):
        super().__init__(pass_id)
        self._used = False

    @property
    def used(self) -> bool:
        return self._used

    def validate(self, now: datetime, vehicle_plate: str) -> bool:
        return not self._used

    def apply(self, fee: float) -> float:
        return 0.0

    def mark_used(self) -> None:
        self._used = True


class PassManager:
    """Manages monthly + single-entry passes (encapsulation)."""

    def __init__(self):
        self._monthly_by_plate: Dict[str, MonthlyPass] = {}
        self._single_by_id: Dict[str, SingleEntryPass] = {}

    # Monthly
    def add_or_update_monthly(self, monthly_pass: MonthlyPass) -> None:
        self._monthly_by_plate[monthly_pass.plate] = monthly_pass

    def get_monthly_for_plate(self, plate: str) -> Optional[MonthlyPass]:
        return self._monthly_by_plate.get(plate.strip().upper())

    # Single entry
    def create_single_entry(self, pass_id: str) -> SingleEntryPass:
        pid = pass_id.strip().upper()
        if pid in self._single_by_id:
            raise ValueError("Single entry pass ID already exists.")
        sp = SingleEntryPass(pid)
        self._single_by_id[pid] = sp
        return sp

    def get_single(self, pass_id: str) -> Optional[SingleEntryPass]:
        return self._single_by_id.get(pass_id.strip().upper())

    def list_passes(self) -> None:
        print("\n--- Monthly Passes ---")
        if not self._monthly_by_plate:
            print("  (none)")
        else:
            for plate, mp in self._monthly_by_plate.items():
                print(f"  Plate: {plate} | PassID: {mp.pass_id} | Valid Until: {mp.valid_until.strftime(DATETIME_FMT)}")

        print("\n--- Single Entry Passes ---")
        if not self._single_by_id:
            print("  (none)")
        else:
            for pid, sp in self._single_by_id.items():
                status = "USED" if sp.used else "AVAILABLE"
                print(f"  PassID: {pid} | Status: {status}")
        print()



class PricingStrategy(ABC):
    """Strategy interface for pricing (supports 'Different pricing strategies')."""

    @abstractmethod
    def calculate_fee(self, vehicle: Vehicle, entry: datetime, exit: datetime) -> float:
        pass


class FlatHourlyPricing(PricingStrategy):
    """Simple hourly pricing: ceil(hours) * base_rate."""

    def __init__(self, base_hourly_rates: Dict[str, float], minimum_fee: float = 0.0):
        self._rates = base_hourly_rates
        self._minimum_fee = minimum_fee

    def calculate_fee(self, vehicle: Vehicle, entry: datetime, exit: datetime) -> float:
        if exit <= entry:
            raise ValueError("Exit time must be after entry time.")

        base_rate = self._rates.get(vehicle.rate_key)
        if base_rate is None:
            raise ValueError(f"No base rate for vehicle type: {vehicle.vehicle_type}")

        hours = ceil((exit - entry).total_seconds() / 3600.0)
        total = max(hours * base_rate, self._minimum_fee)
        return round(total, 2)


class PeakOffPeakWeekendPricing(PricingStrategy):
    """
    Peak/off-peak + weekend multiplier.
    Counts by hour blocks (ceil), charging each hour based on its start time.
    """

    def __init__(
        self,
        base_hourly_rates: Dict[str, float],
        peak_start: time = time(8, 0),
        peak_end: time = time(18, 0),
        peak_multiplier: float = 1.25,
        weekend_multiplier: float = 1.20,
        minimum_fee: float = 0.0,
    ):
        self._rates = base_hourly_rates
        self._peak_start = peak_start
        self._peak_end = peak_end
        self._peak_multiplier = peak_multiplier
        self._weekend_multiplier = weekend_multiplier
        self._minimum_fee = minimum_fee

    def _is_weekend(self, dt: datetime) -> bool:
        return dt.weekday() in (5, 6)  # Sat/Sun

    def _is_peak(self, dt: datetime) -> bool:
        t = dt.time()
        return self._peak_start <= t < self._peak_end

    def calculate_fee(self, vehicle: Vehicle, entry: datetime, exit: datetime) -> float:
        if exit <= entry:
            raise ValueError("Exit time must be after entry time.")

        base_rate = self._rates.get(vehicle.rate_key)
        if base_rate is None:
            raise ValueError(f"No base rate configured for vehicle type: {vehicle.vehicle_type}")

        hours = ceil((exit - entry).total_seconds() / 3600.0)

        total = 0.0
        current = entry
        for _ in range(hours):
            hour_rate = base_rate

            
            if self._is_peak(current):
                hour_rate *= self._peak_multiplier
            if self._is_weekend(current):
                hour_rate *= self._weekend_multiplier

            total += hour_rate
            current += timedelta(hours=1)

        total = max(total, self._minimum_fee)
        return round(total, 2)


@dataclass
class ParkingTicket:
    vehicle: Vehicle
    entry_time: datetime
    spot_number: int
    exit_time: Optional[datetime] = None
    pass_id_used: Optional[str] = None
    base_fee: Optional[float] = None
    final_fee: Optional[float] = None

    def duration_minutes(self) -> Optional[int]:
        if not self.exit_time:
            return None
        return int((self.exit_time - self.entry_time).total_seconds() // 60)


# -----------------------------
# Parking Lot Core
# -----------------------------
class ParkingLot:
    """
    Parking lot manages space allocation + entry/exit tracking.
    Keeps:
      - active tickets (vehicles currently parked)
      - completed tickets history (for sample outputs/reporting)
    """

    def __init__(self, capacity: int, pricing: PricingStrategy, pass_manager: PassManager):
        if capacity <= 0:
            raise ValueError("Capacity must be positive.")
        self._capacity = capacity
        self._pricing = pricing
        self._passes = pass_manager

        self._active: Dict[str, ParkingTicket] = {}  # plate -> active ticket
        self._history: List[ParkingTicket] = []      # completed tickets

        # Simple "lowest spot first" allocation
        self._available_spots: List[int] = list(range(1, capacity + 1))
        self._available_set: Set[int] = set(self._available_spots)

    @property
    def capacity(self) -> int:
        return self._capacity

    def available_count(self) -> int:
        return len(self._available_spots)

    def occupied_count(self) -> int:
        return len(self._active)

    def is_full(self) -> bool:
        return self.available_count() == 0

    def set_pricing_strategy(self, pricing: PricingStrategy) -> None:
        """Switch strategy at runtime (supports 'Different pricing strategies')."""
        self._pricing = pricing

    def check_in(self, vehicle: Vehicle, entry_time: datetime) -> ParkingTicket:
        plate = vehicle.plate
        if plate in self._active:
            raise ValueError(f"Vehicle {plate} is already inside the parking lot.")
        if self.is_full():
            raise ValueError("Parking is full. No available spaces.")

        spot = self._available_spots.pop(0)
        self._available_set.remove(spot)

        ticket = ParkingTicket(vehicle=vehicle, entry_time=entry_time, spot_number=spot)
        self._active[plate] = ticket
        return ticket

    def check_out(self, plate: str, exit_time: datetime, single_pass_id: Optional[str] = None) -> ParkingTicket:
        plate = plate.strip().upper()
        ticket = self._active.get(plate)
        if not ticket:
            raise ValueError(f"No active parking record found for plate: {plate}")

        if exit_time <= ticket.entry_time:
            raise ValueError("Exit time must be after entry time.")

        base_fee = self._pricing.calculate_fee(ticket.vehicle, ticket.entry_time, exit_time)
        final_fee = base_fee
        used_pass = None

        # Monthly pass (plate-bound)
        monthly = self._passes.get_monthly_for_plate(plate)
        if monthly and monthly.validate(exit_time, plate):
            final_fee = monthly.apply(base_fee)
            used_pass = monthly.pass_id

        # Single entry pass (optional)
        elif single_pass_id:
            single = self._passes.get_single(single_pass_id)
            if not single:
                raise ValueError("Provided single entry pass not found.")
            if not single.validate(exit_time, plate):
                raise ValueError("Provided single entry pass is not valid (already used).")
            final_fee = single.apply(base_fee)
            single.mark_used()
            used_pass = single.pass_id

        # Close ticket + free spot
        ticket.exit_time = exit_time
        ticket.pass_id_used = used_pass
        ticket.base_fee = base_fee
        ticket.final_fee = final_fee

        spot = ticket.spot_number
        if spot not in self._available_set:
            self._available_spots.append(spot)
            self._available_spots.sort()
            self._available_set.add(spot)

        # Move from active -> history
        del self._active[plate]
        self._history.append(ticket)
        return ticket

    def status(self) -> None:
        print("\n=== Parking Lot Status ===")
        print(f"Capacity: {self._capacity}")
        print(f"Available spaces: {self.available_count()}")
        print(f"Occupied spaces: {self.occupied_count()}")

        if not self._active:
            print("No vehicles currently parked.\n")
            return

        print("\nCurrently Parked Vehicles:")
        for plate, t in self._active.items():
            print(
                f"  Plate: {plate} | Type: {t.vehicle.vehicle_type} | "
                f"Spot: {t.spot_number} | Entry: {t.entry_time.strftime(DATETIME_FMT)}"
            )
        print()

    def print_recent_history(self, n: int = 5) -> None:
        """Useful for 'Sample outputs' section of your report."""
        print("\n=== Recent Completed Tickets ===")
        if not self._history:
            print("  (none)\n")
            return
        for t in self._history[-n:]:
            print(
                f"- {t.vehicle.plate} ({t.vehicle.vehicle_type}) | "
                f"{t.entry_time.strftime(DATETIME_FMT)} -> {t.exit_time.strftime(DATETIME_FMT)} | "
                f"Spot {t.spot_number} | Base ${t.base_fee:.2f} | Final ${t.final_fee:.2f} | Pass: {t.pass_id_used or 'None'}"
            )
        print()


# -----------------------------
# Console App
# -----------------------------
def print_menu() -> None:
    print(
        "\n========= Urban City Parking =========\n"
        "1) Vehicle Entry (Check-in)\n"
        "2) Vehicle Exit (Check-out)\n"
        "3) Add/Renew Monthly Pass\n"
        "4) Create Single Entry Pass\n"
        "5) Show Parking Status\n"
        "6) List Passes\n"
        "7) Switch Pricing Strategy\n"
        "8) Show Recent Completed Tickets (Sample Output)\n"
        "0) Exit\n"
    )


def main() -> None:
    # Two strategies available (shows 'Different pricing strategies')
    base_rates = {"car": 5.00, "bike": 3.00, "truck": 8.00}

    pricing_peak = PeakOffPeakWeekendPricing(
        base_hourly_rates=base_rates,
        peak_start=time(8, 0),
        peak_end=time(18, 0),
        peak_multiplier=1.25,
        weekend_multiplier=1.20,
        minimum_fee=0.0,
    )

    pricing_flat = FlatHourlyPricing(base_hourly_rates=base_rates, minimum_fee=0.0)

    pass_manager = PassManager()
    lot = ParkingLot(capacity=300, pricing=pricing_peak, pass_manager=pass_manager)

    while True:
        print_menu()
        choice = input("Choose an option: ").strip()

        try:
            if choice == "1":
                vtype = read_choice("Select vehicle type:", ["Car", "Bike", "Truck"])
                plate = read_nonempty("Enter vehicle plate number: ").upper()
                entry_time = parse_dt(f"Enter entry time ({DATETIME_FMT}): ")

                vehicle = create_vehicle(vtype, plate)
                ticket = lot.check_in(vehicle, entry_time)

                print("\n✅ Check-in successful!")
                print(f"Plate: {ticket.vehicle.plate}")
                print(f"Type: {ticket.vehicle.vehicle_type}")
                print(f"Spot allocated: {ticket.spot_number}")
                print(f"Entry time: {ticket.entry_time.strftime(DATETIME_FMT)}")
                print(f"Available spaces now: {lot.available_count()}")

            elif choice == "2":
                plate = read_nonempty("Enter vehicle plate number: ").upper()
                exit_time = parse_dt(f"Enter exit time ({DATETIME_FMT}): ")

                use_pass = input("Use a single entry pass? (y/n): ").strip().lower()
                pass_id = None
                if use_pass == "y":
                    pass_id = read_nonempty("Enter single entry pass ID: ").upper()

                ticket = lot.check_out(plate=plate, exit_time=exit_time, single_pass_id=pass_id)

                print("\n✅ Check-out successful!")
                print(f"Plate: {ticket.vehicle.plate}")
                print(f"Type: {ticket.vehicle.vehicle_type}")
                print(f"Spot freed: {ticket.spot_number}")
                print(f"Entry: {ticket.entry_time.strftime(DATETIME_FMT)}")
                print(f"Exit:  {ticket.exit_time.strftime(DATETIME_FMT)}")
                print(f"Duration (min): {ticket.duration_minutes()}")
                print(f"Pass used: {ticket.pass_id_used or 'None'}")
                print(f"Base fee:  ${ticket.base_fee:.2f}")
                print(f"Final fee: ${ticket.final_fee:.2f}")
                print(f"Available spaces now: {lot.available_count()}")

            elif choice == "3":
                plate = read_nonempty("Enter vehicle plate for monthly pass: ").upper()
                pass_id = read_nonempty("Enter monthly pass ID: ").upper()
                valid_until = parse_dt(f"Enter valid-until datetime ({DATETIME_FMT}): ")

                mp = MonthlyPass(pass_id=pass_id, plate=plate, valid_until=valid_until)
                pass_manager.add_or_update_monthly(mp)

                print("\n✅ Monthly pass added/updated!")
                print(f"Plate: {plate}")
                print(f"PassID: {pass_id}")
                print(f"Valid until: {valid_until.strftime(DATETIME_FMT)}")

            elif choice == "4":
                pass_id = read_nonempty("Create single entry pass ID: ").upper()
                sp = pass_manager.create_single_entry(pass_id)
                print("\n✅ Single entry pass created!")
                print(f"PassID: {sp.pass_id}")
                print("Status: AVAILABLE")

            elif choice == "5":
                lot.status()

            elif choice == "6":
                pass_manager.list_passes()

            elif choice == "7":
                selected = read_choice(
                    "Select pricing strategy:",
                    ["PeakOffPeakWeekendPricing", "FlatHourlyPricing"],
                )
                if selected == "PeakOffPeakWeekendPricing":
                    lot.set_pricing_strategy(pricing_peak)
                    print("✅ Pricing strategy set to Peak/Off-Peak + Weekend.")
                else:
                    lot.set_pricing_strategy(pricing_flat)
                    print("✅ Pricing strategy set to Flat Hourly.")
                print("Tip: Mention this in your report under 'Different pricing strategies'.")

            elif choice == "8":
                lot.print_recent_history(n=5)

            elif choice == "0":
                print("Goodbye 👋")
                break

            else:
                print("❌ Invalid menu option. Please choose again.")

        except Exception as e:
            print(f"\n⚠️ Error: {e}")


if __name__ == "__main__":
    main()
