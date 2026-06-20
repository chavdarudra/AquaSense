import uuid
from datetime import datetime, date
from typing import Dict, Any, List, Optional
from sqlalchemy import (
    Column, String, Boolean, DateTime, ForeignKey, Numeric, Integer, 
    Text, UniqueConstraint, PrimaryKeyConstraint, Date, Index, func, 
    ForeignKeyConstraint
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()

class Tenant(Base):
    """
    Tenant represents a municipal corporation, smart-city operator, or housing society account.
    """
    __tablename__ = "tenants"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    slug = Column(String(100), nullable=False, unique=True)
    status = Column(String(20), nullable=False, default="active")  # active, suspended, trial
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    # Relationships
    users = relationship("User", back_populates="tenant", cascade="all, delete-orphan")
    dma_zones = relationship("DMAZone", back_populates="tenant", cascade="all, delete-orphan")
    pipe_segments = relationship("PipeSegment", back_populates="tenant", cascade="all, delete-orphan")
    meters = relationship("Meter", back_populates="tenant", cascade="all, delete-orphan")
    sensors = relationship("Sensor", back_populates="tenant", cascade="all, delete-orphan")
    nrw_daily_records = relationship("NrwDaily", back_populates="tenant", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="tenant", cascade="all, delete-orphan")
    work_orders = relationship("WorkOrder", back_populates="tenant", cascade="all, delete-orphan")
    citizen_reports = relationship("CitizenReport", back_populates="tenant", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Tenant(id={self.id}, name='{self.name}', slug='{self.slug}')>"


class User(Base):
    """
    User account with Role-Based Access Control (RBAC).
    """
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False)
    email = Column(String(255), nullable=False)
    hashed_password = Column(String(255), nullable=True)  # Nullable for SSO-only users
    role = Column(String(30), nullable=False)  # super_admin, tenant_admin, manager, operator, viewer
    is_active = Column(Boolean, nullable=False, default=True)
    mfa_enabled = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    # Unique constraint per tenant for email
    __table_args__ = (
        UniqueConstraint("tenant_id", "email", name="uq_users_tenant_email"),
        Index("idx_users_tenant", "tenant_id"),
    )

    # Relationships
    tenant = relationship("Tenant", back_populates="users")
    acknowledged_alerts = relationship("Alert", back_populates="acknowledged_by_user")
    assigned_work_orders = relationship("WorkOrder", back_populates="assigned_user")

    def __repr__(self) -> str:
        return f"<User(id={self.id}, email='{self.email}', role='{self.role}')>"


# Note: We import Geometry here, or define a fallback string representation if PostGIS isn't installed.
# We will use GeoAlchemy2 for PostGIS database integration.
from geoalchemy2 import Geometry

class DMAZone(Base):
    """
    DMA (District Metered Area) boundary polygon mapping.
    """
    __tablename__ = "dma_zones"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(255), nullable=False)
    
    # Boundary represented as a PostGIS polygon (SRID 4326)
    boundary = Column(Geometry(geometry_type="POLYGON", srid=4326), nullable=False)
    
    status = Column(String(20), nullable=False, default="active")  # active, archived
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_dma_zones_tenant", "tenant_id"),
        Index("idx_dma_zones_boundary", "boundary", postgresql_using="gist"),
    )

    # Relationships
    tenant = relationship("Tenant", back_populates="dma_zones")
    pipe_segments = relationship("PipeSegment", back_populates="dma_zone")
    meters = relationship("Meter", back_populates="dma_zone")
    sensors = relationship("Sensor", back_populates="dma_zone")
    nrw_records = relationship("NrwDaily", back_populates="dma_zone", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="dma_zone", cascade="all, delete-orphan")
    work_orders = relationship("WorkOrder", back_populates="dma_zone", cascade="all, delete-orphan")
    citizen_reports = relationship("CitizenReport", back_populates="dma_zone")

    def __repr__(self) -> str:
        return f"<DMAZone(id={self.id}, name='{self.name}')>"


class PipeSegment(Base):
    """
    Georeferenced section of pipeline between two network nodes.
    """
    __tablename__ = "pipe_segments"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False)
    dma_zone_id = Column(UUID(as_uuid=True), ForeignKey("dma_zones.id", ondelete="SET NULL"), nullable=True)
    
    # Pipe route geometry (SRID 4326 LineString)
    geometry = Column(Geometry(geometry_type="LINESTRING", srid=4326), nullable=False)
    
    material = Column(String(50), nullable=True)  # PVC, DI, CI, Steel, etc.
    diameter_mm = Column(Numeric(8, 2), nullable=True)
    install_year = Column(Integer, nullable=True)
    last_maint_date = Column(Date, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (
        Index("idx_pipe_segments_zone", "dma_zone_id"),
        Index("idx_pipe_segments_geom", "geometry", postgresql_using="gist"),
    )

    # Relationships
    tenant = relationship("Tenant", back_populates="pipe_segments")
    dma_zone = relationship("DMAZone", back_populates="pipe_segments")
    sensors = relationship("Sensor", back_populates="pipe_segment")
    alerts = relationship("Alert", back_populates="pipe_segment")
    work_orders = relationship("WorkOrder", back_populates="pipe_segment")

    def __repr__(self) -> str:
        return f"<PipeSegment(id={self.id}, material='{self.material}', diameter_mm={self.diameter_mm})>"


class Meter(Base):
    """
    Water flow meter, which can be either a bulk/DMA inflow meter or a consumer/billing meter.
    """
    __tablename__ = "meters"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False)
    dma_zone_id = Column(UUID(as_uuid=True), ForeignKey("dma_zones.id", ondelete="SET NULL"), nullable=True)
    meter_type = Column(String(20), nullable=False)  # bulk, consumer, scada_node
    external_ref = Column(String(255), nullable=True)  # ID in external billing / SCADA system
    location = Column(Geometry(geometry_type="POINT", srid=4326), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (
        Index("idx_meters_tenant_zone", "tenant_id", "dma_zone_id"),
    )

    # Relationships
    tenant = relationship("Tenant", back_populates="meters")
    dma_zone = relationship("DMAZone", back_populates="meters")

    def __repr__(self) -> str:
        return f"<Meter(id={self.id}, type='{self.meter_type}', ext_ref='{self.external_ref}')>"


class Sensor(Base):
    """
    IoT Sensor nodes: pressure sensors, acoustic loggers, or combined telemetry devices.
    """
    __tablename__ = "sensors"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False)
    dma_zone_id = Column(UUID(as_uuid=True), ForeignKey("dma_zones.id", ondelete="SET NULL"), nullable=True)
    pipe_segment_id = Column(UUID(as_uuid=True), ForeignKey("pipe_segments.id", ondelete="SET NULL"), nullable=True)
    sensor_type = Column(String(20), nullable=False)  # acoustic, pressure, combined
    device_id = Column(String(255), nullable=False, unique=True)
    location = Column(Geometry(geometry_type="POINT", srid=4326), nullable=True)
    status = Column(String(20), nullable=False, default="active")  # active, offline, maintenance
    last_seen_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (
        Index("idx_sensors_tenant", "tenant_id"),
    )

    # Relationships
    tenant = relationship("Tenant", back_populates="sensors")
    dma_zone = relationship("DMAZone", back_populates="sensors")
    pipe_segment = relationship("PipeSegment", back_populates="sensors")

    def __repr__(self) -> str:
        return f"<Sensor(id={self.id}, device_id='{self.device_id}', type='{self.sensor_type}')>"


class Reading(Base):
    """
    High-frequency time-series measurements (TimescaleDB hypertable).
    """
    __tablename__ = "readings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(UUID(as_uuid=True), nullable=False)
    source_type = Column(String(20), nullable=False)  # bulk_meter, consumer_meter, scada, acoustic_sensor, pressure_sensor
    source_id = Column(UUID(as_uuid=True), nullable=False)  # FK to meters.id or sensors.id (polymorphic, app-enforced)
    reading_time = Column(DateTime(timezone=True), primary_key=True, nullable=False)
    ingested_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    value = Column(Numeric(14, 4), nullable=False)
    unit = Column(String(10), nullable=False)
    quality_flag = Column(String(20), nullable=False, default="ok")  # ok, suspect, rejected

    __table_args__ = (
        Index("idx_readings_tenant_source", "tenant_id", "source_id", "reading_time"),
    )

    def __repr__(self) -> str:
        return f"<Reading(source_id={self.source_id}, time={self.reading_time}, value={self.value})>"


class NrwDaily(Base):
    """
    Daily computed NRW results and statistics per DMA zone.
    """
    __tablename__ = "nrw_daily"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False)
    dma_zone_id = Column(UUID(as_uuid=True), ForeignKey("dma_zones.id", ondelete="CASCADE"), nullable=False)
    calc_date = Column(Date, nullable=False)
    
    system_input_volume = Column(Numeric(14, 2), nullable=True)
    billed_volume = Column(Numeric(14, 2), nullable=True)
    nrw_volume = Column(Numeric(14, 2), nullable=True)
    nrw_percent = Column(Numeric(5, 2), nullable=True)
    mnf_value = Column(Numeric(14, 4), nullable=True)
    mnf_baseline = Column(Numeric(14, 4), nullable=True)
    leak_probability = Column(Numeric(5, 2), nullable=True)
    confidence = Column(String(20), nullable=True)  # full, partial, baseline_establishing
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (
        UniqueConstraint("dma_zone_id", "calc_date", name="uq_nrw_daily_zone_date"),
    )

    # Relationships
    tenant = relationship("Tenant", back_populates="nrw_daily_records")
    dma_zone = relationship("DMAZone", back_populates="nrw_records")

    def __repr__(self) -> str:
        return f"<NrwDaily(zone_id={self.dma_zone_id}, date={self.calc_date}, nrw_pct={self.nrw_percent})>"


class Alert(Base):
    """
    Anomalies and leaks detected in DMA zones or localized to pipe segments.
    """
    __tablename__ = "alerts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False)
    dma_zone_id = Column(UUID(as_uuid=True), ForeignKey("dma_zones.id", ondelete="CASCADE"), nullable=False)
    pipe_segment_id = Column(UUID(as_uuid=True), ForeignKey("pipe_segments.id", ondelete="SET NULL"), nullable=True)
    severity = Column(String(20), nullable=False)  # low, medium, high, critical
    status = Column(String(20), nullable=False, default="open")  # open, acknowledged, snoozed, resolved_auto, resolved_manual, dismissed
    
    score_at_trigger = Column(Numeric(5, 2), nullable=True)
    triggered_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    
    acknowledged_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    reason = Column(Text, nullable=True)

    __table_args__ = (
        Index("idx_alerts_tenant_status", "tenant_id", "status"),
    )

    # Relationships
    tenant = relationship("Tenant", back_populates="alerts")
    dma_zone = relationship("DMAZone", back_populates="alerts")
    pipe_segment = relationship("PipeSegment", back_populates="alerts")
    acknowledged_by_user = relationship("User", back_populates="acknowledged_alerts")
    work_orders = relationship("WorkOrder", back_populates="alert")

    def __repr__(self) -> str:
        return f"<Alert(id={self.id}, zone_id={self.dma_zone_id}, severity='{self.severity}', status='{self.status}')>"


class WorkOrder(Base):
    """
    Field technician repair assignments generated from leak alerts.
    """
    __tablename__ = "work_orders"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False)
    alert_id = Column(UUID(as_uuid=True), ForeignKey("alerts.id", ondelete="SET NULL"), nullable=True)
    dma_zone_id = Column(UUID(as_uuid=True), ForeignKey("dma_zones.id", ondelete="CASCADE"), nullable=False)
    pipe_segment_id = Column(UUID(as_uuid=True), ForeignKey("pipe_segments.id", ondelete="SET NULL"), nullable=True)
    assigned_to = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    
    priority = Column(String(20), nullable=False, default="medium")  # low, medium, high, critical
    status = Column(String(20), nullable=False, default="open")  # open, assigned, in_progress, resolved, verified_closed, cancelled
    
    # Feedback variables from resolved issues
    leak_confirmed = Column(Boolean, nullable=True)
    leak_type = Column(String(50), nullable=True)  # joint_failure, crack, puncture, corrosion, etc.
    volume_recovered_est = Column(Numeric(14, 2), nullable=True)
    
    target_date = Column(Date, nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (
        Index("idx_work_orders_tenant_status", "tenant_id", "status"),
    )

    # Relationships
    tenant = relationship("Tenant", back_populates="work_orders")
    alert = relationship("Alert", back_populates="work_orders")
    dma_zone = relationship("DMAZone", back_populates="work_orders")
    pipe_segment = relationship("PipeSegment", back_populates="work_orders")
    assigned_user = relationship("User", back_populates="assigned_work_orders")
    citizen_reports = relationship("CitizenReport", back_populates="linked_work_order")

    def __repr__(self) -> str:
        return f"<WorkOrder(id={self.id}, zone_id={self.dma_zone_id}, priority='{self.priority}', status='{self.status}')>"


class CitizenReport(Base):
    """
    Public submissions of observed leak events.
    """
    __tablename__ = "citizen_reports"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False)
    dma_zone_id = Column(UUID(as_uuid=True), ForeignKey("dma_zones.id", ondelete="SET NULL"), nullable=True)
    
    # Reported location coordinate
    location = Column(Geometry(geometry_type="POINT", srid=4326), nullable=False)
    
    description = Column(Text, nullable=False)
    photo_url = Column(String(500), nullable=True)
    contact_info = Column(String(255), nullable=True)
    
    # Used to cluster duplicate submissions together
    cluster_id = Column(UUID(as_uuid=True), nullable=True)
    
    status = Column(String(20), nullable=False, default="new")  # new, triaged, merged, resolved, spam
    linked_work_order_id = Column(UUID(as_uuid=True), ForeignKey("work_orders.id", ondelete="SET NULL"), nullable=True)
    
    submitted_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    submitter_ip = Column(String(45), nullable=True)  # Holds IPv4 or IPv6 string

    __table_args__ = (
        Index("idx_citizen_reports_tenant_status", "tenant_id", "status"),
    )

    # Relationships
    tenant = relationship("Tenant", back_populates="citizen_reports")
    dma_zone = relationship("DMAZone", back_populates="citizen_reports")
    linked_work_order = relationship("WorkOrder", back_populates="citizen_reports")

    def __repr__(self) -> str:
        return f"<CitizenReport(id={self.id}, status='{self.status}', submitted_at={self.submitted_at})>"


class AuditLog(Base):
    """
    Immutable ledger tracking administrative and operational updates (RLS-secured).
    """
    __tablename__ = "audit_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(UUID(as_uuid=True), nullable=False)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action = Column(String(100), nullable=False)
    entity_type = Column(String(50), nullable=False)
    entity_id = Column(UUID(as_uuid=True), nullable=True)
    details = Column(JSONB, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (
        Index("idx_audit_log_tenant", "tenant_id", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<AuditLog(id={self.id}, tenant={self.tenant_id}, action='{self.action}')>"
