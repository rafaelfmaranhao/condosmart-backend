"""renomeado_coluna_created_at

Revision ID: 4ac77a5359e6
Revises: 282afb24951c
Create Date: 2026-09-20 15:25:25.449691

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '4ac77a5359e6'
down_revision = '282afb24951c'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('condominios', schema=None) as batch_op:
        batch_op.alter_column('created_at', new_column_name='criado_em')

    with op.batch_alter_table('usuarios', schema=None) as batch_op:
        batch_op.alter_column('created_at', new_column_name='criado_em')


def downgrade():
    with op.batch_alter_table('condominios', schema=None) as batch_op:
        batch_op.alter_column('criado_em', new_column_name='created_at')

    with op.batch_alter_table('usuarios', schema=None) as batch_op:
        batch_op.alter_column('criado_em', new_column_name='created_at')
