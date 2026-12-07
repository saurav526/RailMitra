"""Route stop SQLAlchemy ORM model (local IST wall-clock times + day_offset)."""

from datetime import time
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.station import Station
    from app.models.train import Train

from sqlalchemy import Float, ForeignKey, Index, Integer, String, Time, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class Route(Base):
    """Scheduled stop along a train's route in local IST wall-clock time."""

    __tablename__ = "routes"
    __table_args__ = (
        UniqueConstraint("train_number", "stop_sequence", name="uq_route_train_seq"),
        Index("ix_route_station_train", "station_code", "train_number"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    train_number: Mapped[str] = mapped_column(
        String(5),
        ForeignKey("trains.number", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    station_code: Mapped[str] = mapped_column(
        String(10),
        ForeignKey("stations.code", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    stop_sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    arrival_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    departure_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    day_offset: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    distance_km: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    halt_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    default_platform: Mapped[str | None] = mapped_column(String(10), nullable=True)

    train: Mapped["Train"] = relationship("Train", back_populates="route_stops")
    station: Mapped["Station"] = relationship("Station")
