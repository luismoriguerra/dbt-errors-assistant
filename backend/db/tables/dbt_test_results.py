from typing import Optional

from sqlalchemy import Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from db.tables.base import Base


class DbtTestResultsTable(Base):
    __tablename__ = "dbt_test_results"

    result_id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, nullable=False, index=True
    )
    run_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("dbt_runs.run_id"), nullable=False
    )
    test_name: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    failure_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    duration_secs: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    test_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    data_layer: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    domain: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    model_name: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sequence_num: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    timestamp: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    __table_args__ = (
        Index("idx_dbt_test_results_run_id", "run_id"),
        Index("idx_dbt_test_results_status", "status"),
        Index("idx_dbt_test_results_test_type", "test_type"),
        Index("idx_dbt_test_results_data_layer", "data_layer"),
        Index("idx_dbt_test_results_domain", "domain"),
    )
