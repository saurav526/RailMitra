"""Train and TrainAlias SQLAlchemy ORM models."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.route import Route

from sqlalchemy import Float, ForeignKey, Integer, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class Train(Base):
    """Indian Railways train master record."""

    __tablename__ = "trains"

    number: Mapped[str] = mapped_column(String(5), primary_key=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    name_hi: Mapped[str | None] = mapped_column(String(150), nullable=True)
    type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    source_code: Mapped[str] = mapped_column(
        String(10),
        ForeignKey("stations.code", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    destination_code: Mapped[str] = mapped_column(
        String(10),
        ForeignKey("stations.code", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    # 7-char Mon-Sun bitmask, e.g. "1111111" for daily or "1010100" for Mon/Wed/Fri
    runs_on: Mapped[str] = mapped_column(String(7), nullable=False, default="1111111")
    classes_available: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    avg_speed_kmph: Mapped[float] = mapped_column(Float, nullable=False, default=55.0)

    aliases: Mapped[list["TrainAlias"]] = relationship(
        back_populates="train",
        cascade="all, delete-orphan",
    )
    route_stops: Mapped[list["Route"]] = relationship(
        "Route",
        back_populates="train",
        order_by="Route.stop_sequence",
        cascade="all, delete-orphan",
    )


class TrainAlias(Base):
    """Lowercase alias mapping to a canonical train number."""

    __tablename__ = "train_aliases"
    __table_args__ = (UniqueConstraint("alias", "train_number", name="uq_train_alias"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    alias: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    train_number: Mapped[str] = mapped_column(
        String(5),
        ForeignKey("trains.number", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    train: Mapped["Train"] = relationship(back_populates="aliases")
