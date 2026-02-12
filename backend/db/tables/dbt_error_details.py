from typing import Optional

from sqlalchemy import ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from db.tables.base import Base


class DbtErrorDetailsTable(Base):
    __tablename__ = "dbt_error_details"

    detail_id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, nullable=False, index=True
    )
    run_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("dbt_runs.run_id"), nullable=False
    )
    test_name: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    source_file: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    failure_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    failure_config: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    compiled_sql: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    __table_args__ = (
        Index("idx_dbt_error_details_run_id", "run_id"),
    )
