import uuid
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from backend.models.database import Reading, Sensor, Meter
from backend.schemas.readings import ReadingCreate

# Constants for unit conversions
LPS_TO_M3H = 3.6  # 1 L/s = 3.6 m3/h
PSI_TO_BAR = 0.0689476  # 1 psi = 0.0689476 bar

CLOCK_SKEW_TOLERANCE = timedelta(minutes=5)
STALENESS_LIMIT = timedelta(days=30)

class IngestionService:
    """
    Ingest water network sensor/meter readings with strict sanitization, 
    unit normalization, bounds checking, and duplicate prevention.
    """
    
    @staticmethod
    def normalize_reading(
        value: float, 
        unit: str
    ) -> tuple[float, str]:
        """
        Normalizes flow and pressure values to system standard units:
        - Flow is normalized to 'm3/h' (converts from L/s).
        - Pressure is normalized to 'bar' (converts from psi).
        """
        u_lower = unit.lower()
        if u_lower in ["l/s", "lps"]:
            return value * LPS_TO_M3H, "m3/h"
        elif u_lower in ["psi"]:
            return value * PSI_TO_BAR, "bar"
        return value, unit

    @classmethod
    def validate_reading(
        cls, 
        data: ReadingCreate
    ) -> tuple[float, str, str]:
        """
        Validates reading bounds, units, and timestamps.
        
        Returns:
            Tuple[float, str, str]: (normalized_value, normalized_unit, quality_flag)
            
        Raises:
            ValueError: If the reading fails basic sanity checks (e.g. future timestamp).
        """
        now_utc = datetime.now(timezone.utc)
        
        # 1. Timestamp Sanity checks
        reading_time = data.timestamp
        if reading_time.tzinfo is None:
            reading_time = reading_time.replace(tzinfo=timezone.utc)
            
        if reading_time > now_utc + CLOCK_SKEW_TOLERANCE:
            raise ValueError(
                f"Future timestamp rejected (skew limit exceeded: {reading_time} vs now: {now_utc})"
            )
            
        if now_utc - reading_time > STALENESS_LIMIT:
            raise ValueError(
                f"Stale timestamp rejected (limit exceeded: {reading_time} vs now: {now_utc})"
            )
            
        # 2. Unit Normalization
        val_norm, unit_norm = cls.normalize_reading(data.value, data.unit)
        
        # 3. Range bounds & Quality checks
        quality_flag = "ok"
        
        # Flow negative value check (suspect)
        if unit_norm == "m3/h" and val_norm < 0.0:
            # Negative flow is suspect (reverse flow or sensor fault)
            quality_flag = "suspect"
            
        # Extreme pressure check
        if unit_norm == "bar" and (val_norm < 0.0 or val_norm > 25.0):
            # Pressure cannot be negative and exceeds max standard main pipe capacity
            quality_flag = "suspect"
            
        return val_norm, unit_norm, quality_flag

    @classmethod
    async def ingest_sensor_reading(
        cls, 
        db: AsyncSession, 
        tenant_id: uuid.UUID,
        data: ReadingCreate
    ) -> Reading:
        """
        Processes and stores a single sensor/meter reading.
        Applies unit conversions, sanitization, and performs an idempotent upsert.
        """
        # Validate and normalize
        val_norm, unit_norm, quality_flag = cls.validate_reading(data)
        
        # Determine source type and UUID (polymorphic relation)
        # Check if the device is a Sensor
        sensor_query = select(Sensor).where(Sensor.device_id == data.device_id)
        result = await db.execute(sensor_query)
        sensor = result.scalars().first()
        
        if sensor:
            source_type = "sensor"
            source_id = sensor.id
        else:
            # Fallback check if it maps to a Meter external reference
            meter_query = select(Meter).where(Meter.external_ref == data.device_id)
            result = await db.execute(meter_query)
            meter = result.scalars().first()
            if meter:
                source_type = "meter"
                source_id = meter.id
            else:
                raise ValueError(f"Unknown device or external reference ID: {data.device_id}")

        # Idempotent upsert logic
        reading_dict = {
            "tenant_id": tenant_id,
            "source_type": source_type,
            "source_id": source_id,
            "reading_time": data.timestamp,
            "value": val_norm,
            "unit": unit_norm,
            "quality_flag": quality_flag,
            "ingested_at": datetime.now(timezone.utc)
        }
        
        # Prepare postgresql ON CONFLICT insert statement
        stmt = insert(Reading).values(**reading_dict)
        # Update the value and quality flag if same composite primary key (id, reading_time)
        stmt = stmt.on_conflict_do_update(
            constraint="readings_pkey", # PRIMARY KEY (id, reading_time)
            set_={
                "value": stmt.excluded.value,
                "quality_flag": stmt.excluded.quality_flag,
                "ingested_at": stmt.excluded.ingested_at
            }
        )
        
        await db.execute(stmt)
        # Commit will be handled by caller or session middleware
        
        # Return populated ORM instance
        return Reading(
            tenant_id=tenant_id,
            source_type=source_type,
            source_id=source_id,
            reading_time=data.timestamp,
            value=val_norm,
            unit=unit_norm,
            quality_flag=quality_flag
        )
