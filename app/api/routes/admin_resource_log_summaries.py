from app.models import Cargo, Customer, Driver, Vehicle


def _cargo_log_summary(prefix: str, cargo: Cargo) -> str:
    return f"{prefix}货源：{cargo.from_city or '-'}到{cargo.to_city or '-'}"


def _driver_log_summary(prefix: str, driver: Driver, vehicle: Vehicle | None) -> str:
    vehicle_label = vehicle.plate_number if vehicle else None
    return f"{prefix}车源：{driver.driver_name or vehicle_label or driver.id}"


def _customer_log_summary(prefix: str, customer: Customer) -> str:
    return f"{prefix}客户：{customer.name or customer.phone or customer.id}"
