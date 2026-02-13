from datetime import datetime

from sqlalchemy import ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql.expression import text
from sqlalchemy.types import DateTime

from db.tables.base import Base


class SessionReportMapTable(Base):
    __tablename__ = "session_report_map"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, nullable=False
    )
    session_id: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False
    )
    report_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("dbt_runs.run_id"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), nullable=False
    )

    __table_args__ = (
        Index("idx_session_report_map_session_id", "session_id"),
        Index("idx_session_report_map_report_id", "report_id"),
    )
