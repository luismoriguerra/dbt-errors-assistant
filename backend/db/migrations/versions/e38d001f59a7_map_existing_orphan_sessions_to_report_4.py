"""map existing orphan sessions to report 4

Revision ID: e38d001f59a7
Revises: 900b84681b71
Create Date: 2026-02-13 11:16:03.022699

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e38d001f59a7'
down_revision: Union[str, None] = '900b84681b71'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Insert all existing AgentOS sessions that are not yet mapped
    # into session_report_map, associating them with report_id = 4.
    op.execute(
        sa.text("""
            INSERT INTO session_report_map (session_id, report_id)
            SELECT s.session_id, 4
            FROM agno_sessions s
            WHERE s.agent_id = 'dbt-assistant'
              AND s.session_id NOT IN (
                  SELECT session_id FROM session_report_map
              )
            ON CONFLICT (session_id) DO NOTHING
        """)
    )


def downgrade() -> None:
    # Remove the mappings added by this migration
    op.execute(
        sa.text("""
            DELETE FROM session_report_map
            WHERE report_id = 4
        """)
    )
