"""merge learning and housing schema heads

Revision ID: de2fcaffc1f0
Revises: 20261205_learning_module, 20261205_route_cache
Create Date: 2026-12-10 15:14:43.955456
"""
from alembic import op
import sqlalchemy as sa
import geoalchemy2


revision = 'de2fcaffc1f0'
down_revision = ('20261205_learning_module', '20261205_route_cache')
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
