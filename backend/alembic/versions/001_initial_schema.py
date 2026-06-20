"""Initial schema migration

Revision ID: 001_initial_schema
Revises: 
Create Date: 2026-06-20 14:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from geoalchemy2 import Geometry

# revision identifiers, used by Alembic.
revision: str = '001_initial_schema'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Enable PostGIS extension
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    
    # 2. Create Tenants table
    op.create_table(
        'tenants',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('slug', sa.String(length=100), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='active'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('slug')
    )

    # 3. Create Users table
    op.create_table(
        'users',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('tenant_id', sa.UUID(), nullable=False),
        sa.Column('email', sa.String(length=255), nullable=False),
        sa.Column('hashed_password', sa.String(length=255), nullable=True),
        sa.Column('role', sa.String(length=30), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('mfa_enabled', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('tenant_id', 'email', name='uq_users_tenant_email')
    )
    op.create_index('idx_users_tenant', 'users', ['tenant_id'], unique=False)

    # 4. Create DMA Zones table
    op.create_table(
        'dma_zones',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('tenant_id', sa.UUID(), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('boundary', Geometry(geometry_type='POLYGON', srid=4326, from_text='ST_GeomFromEWKT', name='geometry'), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='active'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_dma_zones_tenant', 'dma_zones', ['tenant_id'], unique=False)
    op.create_index('idx_dma_zones_boundary', 'dma_zones', ['boundary'], unique=False, postgresql_using='gist')

    # 5. Create Pipe Segments table
    op.create_table(
        'pipe_segments',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('tenant_id', sa.UUID(), nullable=False),
        sa.Column('dma_zone_id', sa.UUID(), nullable=True),
        sa.Column('geometry', Geometry(geometry_type='LINESTRING', srid=4326, from_text='ST_GeomFromEWKT', name='geometry'), nullable=False),
        sa.Column('material', sa.String(length=50), nullable=True),
        sa.Column('diameter_mm', sa.Numeric(precision=8, scale=2), nullable=True),
        sa.Column('install_year', sa.Integer(), nullable=True),
        sa.Column('last_maint_date', sa.Date(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['dma_zone_id'], ['dma_zones.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_pipe_segments_geom', 'pipe_segments', ['geometry'], unique=False, postgresql_using='gist')
    op.create_index('idx_pipe_segments_zone', 'pipe_segments', ['dma_zone_id'], unique=False)

    # 6. Create Meters table
    op.create_table(
        'meters',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('tenant_id', sa.UUID(), nullable=False),
        sa.Column('dma_zone_id', sa.UUID(), nullable=True),
        sa.Column('meter_type', sa.String(length=20), nullable=False),
        sa.Column('external_ref', sa.String(length=255), nullable=True),
        sa.Column('location', Geometry(geometry_type='POINT', srid=4326, from_text='ST_GeomFromEWKT', name='geometry'), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['dma_zone_id'], ['dma_zones.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_meters_tenant_zone', 'meters', ['tenant_id', 'dma_zone_id'], unique=False)

    # 7. Create Sensors table
    op.create_table(
        'sensors',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('tenant_id', sa.UUID(), nullable=False),
        sa.Column('dma_zone_id', sa.UUID(), nullable=True),
        sa.Column('pipe_segment_id', sa.UUID(), nullable=True),
        sa.Column('sensor_type', sa.String(length=20), nullable=False),
        sa.Column('device_id', sa.String(length=255), nullable=False),
        sa.Column('location', Geometry(geometry_type='POINT', srid=4326, from_text='ST_GeomFromEWKT', name='geometry'), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='active'),
        sa.Column('last_seen_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['dma_zone_id'], ['dma_zones.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['pipe_segment_id'], ['pipe_segments.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('device_id')
    )
    op.create_index('idx_sensors_tenant', 'sensors', ['tenant_id'], unique=False)

    # 8. Create Readings table
    op.create_table(
        'readings',
        sa.Column('id', sa.BigInteger(), nullable=False, autoincrement=True),
        sa.Column('tenant_id', sa.UUID(), nullable=False),
        sa.Column('source_type', sa.String(length=20), nullable=False),
        sa.Column('source_id', sa.UUID(), nullable=False),
        sa.Column('reading_time', sa.DateTime(timezone=True), nullable=False),
        sa.Column('ingested_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('value', sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column('unit', sa.String(length=10), nullable=False),
        sa.Column('quality_flag', sa.String(length=20), nullable=False, server_default='ok'),
        sa.PrimaryKeyConstraint('id', 'reading_time')
    )
    op.create_index('idx_readings_tenant_source', 'readings', ['tenant_id', 'source_id', 'reading_time'], unique=False)

    # 9. Create NRW Daily table
    op.create_table(
        'nrw_daily',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('tenant_id', sa.UUID(), nullable=False),
        sa.Column('dma_zone_id', sa.UUID(), nullable=False),
        sa.Column('calc_date', sa.Date(), nullable=False),
        sa.Column('system_input_volume', sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column('billed_volume', sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column('nrw_volume', sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column('nrw_percent', sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column('mnf_value', sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column('mnf_baseline', sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column('leak_probability', sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column('confidence', sa.String(length=20), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['dma_zone_id'], ['dma_zones.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('dma_zone_id', 'calc_date', name='uq_nrw_daily_zone_date')
    )

    # 10. Create Alerts table
    op.create_table(
        'alerts',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('tenant_id', sa.UUID(), nullable=False),
        sa.Column('dma_zone_id', sa.UUID(), nullable=False),
        sa.Column('pipe_segment_id', sa.UUID(), nullable=True),
        sa.Column('severity', sa.String(length=20), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='open'),
        sa.Column('score_at_trigger', sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column('triggered_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('acknowledged_by', sa.UUID(), nullable=True),
        sa.Column('acknowledged_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('resolved_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(['acknowledged_by'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['dma_zone_id'], ['dma_zones.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['pipe_segment_id'], ['pipe_segments.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_alerts_tenant_status', 'alerts', ['tenant_id', 'status'], unique=False)

    # 11. Create Work Orders table
    op.create_table(
        'work_orders',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('tenant_id', sa.UUID(), nullable=False),
        sa.Column('alert_id', sa.UUID(), nullable=True),
        sa.Column('dma_zone_id', sa.UUID(), nullable=False),
        sa.Column('pipe_segment_id', sa.UUID(), nullable=True),
        sa.Column('assigned_to', sa.UUID(), nullable=True),
        sa.Column('priority', sa.String(length=20), nullable=False, server_default='medium'),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='open'),
        sa.Column('leak_confirmed', sa.Boolean(), nullable=True),
        sa.Column('leak_type', sa.String(length=50), nullable=True),
        sa.Column('volume_recovered_est', sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column('target_date', sa.Date(), nullable=True),
        sa.Column('resolved_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['alert_id'], ['alerts.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['assigned_to'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['dma_zone_id'], ['dma_zones.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['pipe_segment_id'], ['pipe_segments.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_work_orders_tenant_status', 'work_orders', ['tenant_id', 'status'], unique=False)

    # 12. Create Citizen Reports table
    op.create_table(
        'citizen_reports',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('tenant_id', sa.UUID(), nullable=False),
        sa.Column('dma_zone_id', sa.UUID(), nullable=True),
        sa.Column('location', Geometry(geometry_type='POINT', srid=4326, from_text='ST_GeomFromEWKT', name='geometry'), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('photo_url', sa.String(length=500), nullable=True),
        sa.Column('contact_info', sa.String(length=255), nullable=True),
        sa.Column('cluster_id', sa.UUID(), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='new'),
        sa.Column('linked_work_order_id', sa.UUID(), nullable=True),
        sa.Column('submitted_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('submitter_ip', sa.String(length=45), nullable=True),
        sa.ForeignKeyConstraint(['dma_zone_id'], ['dma_zones.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['linked_work_order_id'], ['work_orders.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_citizen_reports_tenant_status', 'citizen_reports', ['tenant_id', 'status'], unique=False)

    # 13. Create Audit Log table
    op.create_table(
        'audit_log',
        sa.Column('id', sa.BigInteger(), nullable=False, autoincrement=True),
        sa.Column('tenant_id', sa.UUID(), nullable=False),
        sa.Column('user_id', sa.UUID(), nullable=True),
        sa.Column('action', sa.String(length=100), nullable=False),
        sa.Column('entity_type', sa.String(length=50), nullable=False),
        sa.Column('entity_id', sa.UUID(), nullable=True),
        sa.Column('details', sa.dialects.postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_audit_log_tenant', 'audit_log', ['tenant_id', 'created_at'], unique=False)


def downgrade() -> None:
    op.drop_table('audit_log')
    op.drop_table('citizen_reports')
    op.drop_table('work_orders')
    op.drop_table('alerts')
    op.drop_table('nrw_daily')
    op.drop_table('readings')
    op.drop_table('sensors')
    op.drop_table('meters')
    op.drop_table('pipe_segments')
    op.drop_table('dma_zones')
    op.drop_table('users')
    op.drop_table('tenants')
    op.execute("DROP EXTENSION IF EXISTS postgis")
