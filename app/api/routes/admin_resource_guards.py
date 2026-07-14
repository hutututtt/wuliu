from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Cargo, Customer, Driver


def _cargo_or_404(db: Session, cargo_id: int) -> Cargo:
    cargo = db.get(Cargo, cargo_id)
    if cargo is None:
        raise HTTPException(status_code=404, detail="Cargo not found")
    return cargo


def _driver_or_404(db: Session, driver_id: int) -> Driver:
    driver = db.get(Driver, driver_id)
    if driver is None:
        raise HTTPException(status_code=404, detail="Driver not found")
    return driver


def _customer_or_404(db: Session, customer_id: int) -> Customer:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return customer
