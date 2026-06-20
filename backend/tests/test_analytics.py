import pytest
import uuid
from datetime import datetime, timezone, timedelta

from backend.models.database import Reading
from backend.analytics.nrw import NrwAnalyticsService

def test_trapezoidal_flow_integration():
    """
    Tests that integrating a list of variable rate readings using
    the trapezoidal rule yields the correct water volume.
    """
    now = datetime.now(timezone.utc)
    
    # Simulate constant flow of 10 m3/h for 1 hour
    # 2 readings separated by 1 hour
    r1 = Reading(reading_time=now, value=10.0, unit="m3/h")
    r2 = Reading(reading_time=now + timedelta(hours=1), value=10.0, unit="m3/h")
    
    vol = NrwAnalyticsService.integrate_flow_readings([r1, r2])
    assert vol == 10.0  # constant 10 m3/h for 1 hour = 10 m3
    
    # Simulate linear increase from 10 m3/h to 20 m3/h over 1 hour
    r3 = Reading(reading_time=now, value=10.0, unit="m3/h")
    r4 = Reading(reading_time=now + timedelta(hours=1), value=20.0, unit="m3/h")
    
    vol2 = NrwAnalyticsService.integrate_flow_readings([r3, r4])
    assert vol2 == 15.0  # average (10+20)/2 * 1 hour = 15 m3
    
    # Simulate variable flow curve: 10 m3/h at t=0, 30 m3/h at t=30m (0.5h), 20 m3/h at t=60m (1h)
    r5 = Reading(reading_time=now, value=10.0, unit="m3/h")
    r6 = Reading(reading_time=now + timedelta(minutes=30), value=30.0, unit="m3/h")
    r7 = Reading(reading_time=now + timedelta(hours=1), value=20.0, unit="m3/h")
    
    # Segment 1: (10 + 30)/2 * 0.5 = 10 m3
    # Segment 2: (30 + 20)/2 * 0.5 = 12.5 m3
    # Total = 22.5 m3
    vol3 = NrwAnalyticsService.integrate_flow_readings([r5, r6, r7])
    assert vol3 == 22.5
