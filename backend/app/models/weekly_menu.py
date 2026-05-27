"""Saved weekly menu snapshots."""
from datetime import date as date_type, datetime

from sqlalchemy import Date, DateTime, Float, ForeignKey, Integer, JSON, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class SavedWeeklyMenu(Base):
    """A user-approved snapshot of a generated weekly menu."""

    __tablename__ = "saved_weekly_menus"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    week_start: Mapped[date_type] = mapped_column(Date, nullable=False, index=True)
    target_cal: Mapped[float] = mapped_column(Float, nullable=False)
    blocked_unsafe_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    menu_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
