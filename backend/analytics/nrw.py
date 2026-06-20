import uuid
from datetime import datetime, date, time, timedelta, timezone
from typing import Dict, Any, List, Optional
from sqlalchemy import select, and_, func
from sqlalchemy.ext.asyncio import AsyncSession
from backend.models.database import NrwDaily, Reading, Meter, DMAZone

class NrwAnalyticsService:
    """
    Computes daily water balance and Non-Revenue Water (NRW) performance per DMA zone.
    """
    
    @staticmethod
    def integrate_flow_readings(readings: List[Reading]) -> float:
        """
        Integrates flow rates (in m3/h) over time using the trapezoidal rule
        to compute the total water volume (in m3).
        
        Args:
            readings: List of Reading objects sorted chronologically.
            
        Returns:
            float: Total volume in cubic meters (m3).
        """
        if len(readings) < 2:
            return 0.0
            
        total_volume = 0.0
        
        for i in range(len(readings) - 1):
            r1 = readings[i]
            r2 = readings[i+1]
            
            # Duration in hours between the two readings
            dt_hours = (r2.reading_time - r1.reading_time).total_seconds() / 3600.0
            
            # Average flow rate in m3/h
            avg_flow = float(r1.value + r2.value) / 2.0
            
            # Incremental volume = flow rate * time
            total_volume += avg_flow * dt_hours
            
        return round(total_volume, 2)

    @classmethod
    async def compute_daily_nrw(
        cls,
        db: AsyncSession,
        tenant_id: uuid.UUID,
        dma_zone_id: uuid.UUID,
        target_date: date
    ) -> Optional[NrwDaily]:
        """
        Computes the daily NRW balance for a DMA zone.
        
        - System Input Volume: integrated bulk inflow meters flow.
        - Billed Volume: sum of consumer billing meters consumption.
        - NRW Volume = Input Volume - Billed Volume.
        """
        # Define the timezone-aware day boundary (UTC)
        start_dt = datetime.combine(target_date, time.min).replace(tzinfo=timezone.utc)
        end_dt = datetime.combine(target_date, time.max).replace(tzinfo=timezone.utc)
        
        # 1. Fetch bulk inflow meters for the zone
        bulk_query = select(Meter.id).where(
            Meter.tenant_id == tenant_id,
            Meter.dma_zone_id == dma_zone_id,
            Meter.meter_type == "bulk"
        )
        result = await db.execute(bulk_query)
        bulk_meter_ids = result.scalars().all()
        
        if not bulk_meter_ids:
            return None  # No inflow meters defined, cannot compute balance
            
        # 2. Fetch and integrate bulk flow readings for the day
        system_input_volume = 0.0
        for meter_id in bulk_meter_ids:
            readings_query = select(Reading).where(
                Reading.tenant_id == tenant_id,
                Reading.source_id == meter_id,
                Reading.source_type == "meter",
                Reading.reading_time >= start_dt,
                Reading.reading_time <= end_dt,
                Reading.quality_flag != "rejected"
            ).order_by(Reading.reading_time)
            
            res = await db.execute(readings_query)
            readings = res.scalars().all()
            system_input_volume += cls.integrate_flow_readings(readings)
            
        # If no flow registered, avoid division-by-zero further down
        if system_input_volume <= 0.0:
            return None
            
        # 3. Fetch consumer meters billing consumption
        consumer_query = select(Meter.id).where(
            Meter.tenant_id == tenant_id,
            Meter.dma_zone_id == dma_zone_id,
            Meter.meter_type == "consumer"
        )
        result = await db.execute(consumer_query)
        consumer_meter_ids = result.scalars().all()
        
        billed_volume = 0.0
        if consumer_meter_ids:
            # Aggregate total value of billing entries for these meters on the target date
            billing_query = select(func.sum(Reading.value)).where(
                Reading.tenant_id == tenant_id,
                Reading.source_id.in_(consumer_meter_ids),
                Reading.source_type == "meter",
                Reading.reading_time >= start_dt,
                Reading.reading_time <= end_dt,
                Reading.quality_flag != "rejected"
            )
            res = await db.execute(billing_query)
            billed_sum = res.scalar()
            if billed_sum is not None:
                billed_volume = float(billed_sum)
                
        # 4. Perform water balance calculation
        # NRW Volume = System Input Volume - Billed Authorized Volume
        nrw_volume = max(0.0, system_input_volume - billed_volume)
        nrw_percent = (nrw_volume / system_input_volume) * 100.0
        
        # 5. Check if an entry already exists to perform idempotent updates
        nrw_exist_query = select(NrwDaily).where(
            NrwDaily.dma_zone_id == dma_zone_id,
            NrwDaily.calc_date == target_date
        )
        res = await db.execute(nrw_exist_query)
        nrw_entry = res.scalars().first()
        
        if nrw_entry:
            nrw_entry.system_input_volume = system_input_volume
            nrw_entry.billed_volume = billed_volume
            nrw_entry.nrw_volume = nrw_volume
            nrw_entry.nrw_percent = nrw_percent
            nrw_entry.created_at = datetime.now(timezone.utc)
        else:
            nrw_entry = NrwDaily(
                tenant_id=tenant_id,
                dma_zone_id=dma_zone_id,
                calc_date=target_date,
                system_input_volume=system_input_volume,
                billed_volume=billed_volume,
                nrw_volume=nrw_volume,
                nrw_percent=nrw_percent
            )
            db.add(nrw_entry)
            
        return nrw_entry
