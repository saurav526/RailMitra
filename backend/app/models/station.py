"""Station and StationAlias SQLAlchemy ORM models."""

from sqlalchemy import Boolean, Float, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class Station(Base):
    """Indian Railways station master record."""

    __tablename__ = "stations"

    code: Mapped[str] = mapped_column(String(10), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    name_hi: Mapped[str | None] = mapped_column(String(120), nullable=True)
    name_mr: Mapped[str | None] = mapped_column(String(120), nullable=True)
    state: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    zone: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_junction: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    aliases: Mapped[list["StationAlias"]] = relationship(
        back_populates="station",
        cascade="all, delete-orphan",
    )


class StationAlias(Base):
    """Lowercase alias mapping to a canonical station code."""

    __tablename__ = "station_aliases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    alias: Mapped[str] = mapped_column(String(120), nullable=False, unique=True, index=True)
    station_code: Mapped[str] = mapped_column(
        String(10),
        ForeignKey("stations.code", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    station: Mapped["Station"] = relationship(back_populates="aliases")


Index("ix_station_name_lower", Station.name)
