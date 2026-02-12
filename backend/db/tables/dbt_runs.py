from datetime import datetime
from typing import Optional

from sqlalchemy import Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql.expression import text
from sqlalchemy.types import DateTime

from db.tables.base import Base


class DbtRunsTable(Base):
    __tablename__ = "dbt_runs"

    run_id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, nullable=False, index=True
    )
    log_file: Mapped[str] = mapped_column(Text, nullable=False)
    run_timestamp: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    dbt_target: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    total_models: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    total_tests: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    total_pass: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    total_fail: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    total_warn: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    total_error: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    total_skip: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    execution_secs: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    imported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), nullable=False
    )
