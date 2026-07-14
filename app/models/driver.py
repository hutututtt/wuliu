from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.mixins import TimestampMixin


class Driver(TimestampMixin, Base):
    __tablename__ = "drivers"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id"), index=True)
    driver_name: Mapped[str | None] = mapped_column(String(128))
    phone: Mapped[str | None] = mapped_column(String(32), index=True)
    credit_level: Mapped[str | None] = mapped_column(String(32), default="B")
    remark: Mapped[str | None] = mapped_column(Text)

    # 关系
    customer = relationship("Customer", back_populates="drivers")
    vehicles = relationship("Vehicle", back_populates="driver", cascade="all, delete-orphan")

    def _latest_vehicle(self):
        """获取最新的车辆"""
        if self.vehicles:
            return max(self.vehicles, key=lambda v: v.updated_at or v.created_at)
        return None

    def _ensure_vehicle(self):
        vehicle = self._latest_vehicle()
        if vehicle is None:
            from app.models.vehicle import Vehicle

            vehicle = Vehicle()
            self.vehicles.append(vehicle)
        return vehicle

    @property
    def status(self) -> str:
        """兼容性属性：返回司机最新车辆的状态"""
        vehicle = self._latest_vehicle()
        return vehicle.status if vehicle else "offline"

    @status.setter
    def status(self, value: str) -> None:
        """兼容性属性：设置司机最新车辆的状态"""
        self._ensure_vehicle().status = value

    @property
    def plate_number(self) -> str | None:
        """兼容性属性：车牌号"""
        vehicle = self._latest_vehicle()
        return vehicle.plate_number if vehicle else None

    @plate_number.setter
    def plate_number(self, value: str | None) -> None:
        if value is not None:
            self._ensure_vehicle().plate_number = value

    @property
    def truck_type(self) -> str | None:
        """兼容性属性：车型"""
        vehicle = self._latest_vehicle()
        return vehicle.truck_type if vehicle else None

    @truck_type.setter
    def truck_type(self, value: str | None) -> None:
        if value is not None:
            self._ensure_vehicle().truck_type = value

    @property
    def truck_length(self) -> str | None:
        """兼容性属性：车长"""
        vehicle = self._latest_vehicle()
        return vehicle.truck_length if vehicle else None

    @truck_length.setter
    def truck_length(self, value: str | None) -> None:
        if value is not None:
            self._ensure_vehicle().truck_length = value

    @property
    def capacity_ton(self):
        """兼容性属性：载重"""
        vehicle = self._latest_vehicle()
        return vehicle.capacity_ton if vehicle else None

    @capacity_ton.setter
    def capacity_ton(self, value) -> None:
        if value is not None:
            self._ensure_vehicle().capacity_ton = value

    @property
    def current_city(self) -> str | None:
        """兼容性属性：当前城市"""
        vehicle = self._latest_vehicle()
        return vehicle.current_city if vehicle else None

    @current_city.setter
    def current_city(self, value: str | None) -> None:
        if value is not None:
            self._ensure_vehicle().current_city = value

    @property
    def current_address(self) -> str | None:
        """兼容性属性：当前地址"""
        vehicle = self._latest_vehicle()
        return vehicle.current_address if vehicle else None

    @current_address.setter
    def current_address(self, value: str | None) -> None:
        if value is not None:
            self._ensure_vehicle().current_address = value

    @property
    def target_city(self) -> str | None:
        """兼容性属性：目标城市"""
        vehicle = self._latest_vehicle()
        return vehicle.target_city if vehicle else None

    @target_city.setter
    def target_city(self, value: str | None) -> None:
        if value is not None:
            self._ensure_vehicle().target_city = value

    @property
    def target_address(self) -> str | None:
        """兼容性属性：目标地址"""
        vehicle = self._latest_vehicle()
        return vehicle.target_address if vehicle else None

    @target_address.setter
    def target_address(self, value: str | None) -> None:
        if value is not None:
            self._ensure_vehicle().target_address = value

    @property
    def available_time(self):
        """兼容性属性：可用时间"""
        vehicle = self._latest_vehicle()
        return vehicle.available_time if vehicle else None

    @available_time.setter
    def available_time(self, value) -> None:
        if value is not None:
            self._ensure_vehicle().available_time = value

