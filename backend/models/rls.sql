-- Enable Row-Level Security on all tenant-scoped tables
-- We also FORCE Row-Level Security to ensure the policies apply to the table owner (the application database user)

-- Tenants Table (isolation: a tenant can only query their own tenant metadata)
ALTER TABLE tenants ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenants FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_tenants ON tenants;
CREATE POLICY tenant_isolation_tenants ON tenants
    USING (id = NULLIF(current_setting('app.current_tenant_id', true), '')::UUID);

-- Users Table
ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE users FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_users ON users;
CREATE POLICY tenant_isolation_users ON users
    USING (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::UUID);

-- DMA Zones Table
ALTER TABLE dma_zones ENABLE ROW LEVEL SECURITY;
ALTER TABLE dma_zones FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_dma_zones ON dma_zones;
CREATE POLICY tenant_isolation_dma_zones ON dma_zones
    USING (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::UUID);

-- Pipe Segments Table
ALTER TABLE pipe_segments ENABLE ROW LEVEL SECURITY;
ALTER TABLE pipe_segments FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_pipe_segments ON pipe_segments;
CREATE POLICY tenant_isolation_pipe_segments ON pipe_segments
    USING (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::UUID);

-- Meters Table
ALTER TABLE meters ENABLE ROW LEVEL SECURITY;
ALTER TABLE meters FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_meters ON meters;
CREATE POLICY tenant_isolation_meters ON meters
    USING (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::UUID);

-- Sensors Table
ALTER TABLE sensors ENABLE ROW LEVEL SECURITY;
ALTER TABLE sensors FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_sensors ON sensors;
CREATE POLICY tenant_isolation_sensors ON sensors
    USING (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::UUID);

-- Readings Table (TimescaleDB hypertable)
ALTER TABLE readings ENABLE ROW LEVEL SECURITY;
ALTER TABLE readings FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_readings ON readings;
CREATE POLICY tenant_isolation_readings ON readings
    USING (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::UUID);

-- NRW Daily Table
ALTER TABLE nrw_daily ENABLE ROW LEVEL SECURITY;
ALTER TABLE nrw_daily FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_nrw_daily ON nrw_daily;
CREATE POLICY tenant_isolation_nrw_daily ON nrw_daily
    USING (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::UUID);

-- Alerts Table
ALTER TABLE alerts ENABLE ROW LEVEL SECURITY;
ALTER TABLE alerts FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_alerts ON alerts;
CREATE POLICY tenant_isolation_alerts ON alerts
    USING (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::UUID);

-- Work Orders Table
ALTER TABLE work_orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE work_orders FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_work_orders ON work_orders;
CREATE POLICY tenant_isolation_work_orders ON work_orders
    USING (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::UUID);

-- Citizen Reports Table
ALTER TABLE citizen_reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE citizen_reports FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_citizen_reports ON citizen_reports;
CREATE POLICY tenant_isolation_citizen_reports ON citizen_reports
    USING (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::UUID);

-- Audit Log Table
ALTER TABLE audit_log ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_log FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_audit_log ON audit_log;
CREATE POLICY tenant_isolation_audit_log ON audit_log
    USING (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::UUID);
