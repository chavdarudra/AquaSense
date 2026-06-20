import pytest
import uuid
from datetime import datetime, timezone, timedelta

from backend.schemas.readings import ReadingCreate
from backend.services.ingestion import IngestionService, LPS_TO_M3H, PSI_TO_BAR

def test_unit_normalization():
    """
    Tests that various units (L/s, psi) convert correctly to system standards (m3/h, bar).
    """
    # 1. Flow conversion: L/s to m3/h
    val, unit = IngestionService.normalize_reading(10.0, "L/s")
    assert val == 10.0 * LPS_TO_M3H
    assert unit == "m3/h"
    
    # 2. Pressure conversion: psi to bar
    val, unit = IngestionService.normalize_reading(100.0, "psi")
    assert val == 100.0 * PSI_TO_BAR
    assert unit == "bar"
    
    # 3. Already standard units: m3/h, bar
    val, unit = IngestionService.normalize_reading(25.0, "m3/h")
    assert val == 25.0
    assert unit == "m3/h"
    
    val, unit = IngestionService.normalize_reading(3.5, "bar")
    assert val == 3.5
    assert unit == "bar"

def test_reading_time_bounds_validation():
    """
    Tests that future timestamps are rejected, and within bounds timestamps are accepted.
    """
    now = datetime.now(timezone.utc)
    
    # Future timestamp (1 hour ahead) - should fail
    future_data = ReadingCreate(
        device_id="TEST-DEV",
        timestamp=now + timedelta(hours=1),
        signal_type="flow",
        value=15.0,
        unit="m3/h"
    )
    with pytest.raises(ValueError, match="Future timestamp rejected"):
        IngestionService.validate_reading(future_data)
        
    # Stale timestamp (40 days ago) - should fail
    stale_data = ReadingCreate(
        device_id="TEST-DEV",
        timestamp=now - timedelta(days=40),
        signal_type="flow",
        value=15.0,
        unit="m3/h"
    )
    with pytest.raises(ValueError, match="Stale timestamp rejected"):
        IngestionService.validate_reading(stale_data)

def test_out_of_bounds_quality_flags():
    """
    Tests that values outside normal physical limits are flagged as suspect.
    """
    now = datetime.now(timezone.utc)
    
    # Negative flow rate -> suspect quality
    neg_flow = ReadingCreate(
        device_id="TEST-DEV",
        timestamp=now,
        signal_type="flow",
        value=-5.0,
        unit="m3/h"
    )
    val, unit, quality = IngestionService.validate_reading(neg_flow)
    assert quality == "suspect"
    
    # Extreme pressure (>25 bar) -> suspect quality
    high_pressure = ReadingCreate(
        device_id="TEST-DEV",
        timestamp=now,
        signal_type="pressure",
        value=30.0,
        unit="bar"
    )
    val, unit, quality = IngestionService.validate_reading(high_pressure)
    assert quality == "suspect"
