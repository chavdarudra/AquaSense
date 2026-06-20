import random
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Tuple
import pandas as pd
import numpy as np

def generate_zone_telemetry(
    dma_zone_id: uuid.UUID,
    days: int = 30,
    interval_minutes: int = 15,
    leak_start_days_ago: float = 7.0,
    leak_severity: float = 0.25, # 0.0 to 1.0 representing leak size relative to peak flow
    seed: int = 42
) -> pd.DataFrame:
    """
    Generates synthetic time-series telemetry data for a DMA zone.
    
    Models:
    - Diurnal consumption flow: peaks in morning (07:00-09:00) and evening (19:00-21:00).
    - Minimum Night Flow (MNF): lowest consumption occurs between 02:00 and 04:00 AM.
    - System Pressure: inversely proportional to flow (higher flow leads to pressure drop).
    - Acoustic RMS noise: baseline background noise + leakage acoustic signal.
    - Leak event: starting at a specific timestamp, baseline flow increases, pressure drops,
      and acoustic RMS rises.
    
    Args:
        dma_zone_id: The UUID of the DMA zone.
        days: Number of days of historical telemetry to generate.
        interval_minutes: Ingestion interval in minutes.
        leak_start_days_ago: When the leak event starts (e.g. 7.0 days ago).
        leak_severity: Volume of the leak relative to average peak consumption.
        seed: Random seed for repeatability.
        
    Returns:
        pd.DataFrame: Columns are ['timestamp', 'flow', 'pressure', 'acoustic_rms', 'is_leak']
    """
    np.random.seed(seed)
    random.seed(seed)
    
    start_time = datetime.now() - timedelta(days=days)
    num_intervals = int((days * 24 * 60) / interval_minutes)
    
    timestamps = [start_time + timedelta(minutes=i * interval_minutes) for i in range(num_intervals)]
    leak_cutoff_time = datetime.now() - timedelta(days=leak_start_days_ago)
    
    base_flow = 50.0  # Base water demand in m3/h for a small zone
    base_pressure = 4.0  # Target system pressure in bar (e.g. 40 meters of head)
    base_acoustic = 10.0  # Background noise dB
    
    flows: List[float] = []
    pressures: List[float] = []
    acoustics: List[float] = []
    is_leak_labels: List[int] = []
    
    for ts in timestamps:
        hour = ts.hour + ts.minute / 60.0
        
        # 1. Diurnal demand pattern modeling (double peak)
        # Normal consumption index (peaks at ~8 AM and ~8 PM)
        diurnal_factor = (
            0.3 * np.sin((hour - 2) * np.pi / 12) + # main 24h wave
            0.5 * np.cos((hour - 8) * np.pi / 6)  # 12h peak wave
        )
        # Scale to range [0.15, 1.0]
        diurnal_factor = 0.5 + 0.4 * diurnal_factor
        diurnal_factor = max(0.1, diurnal_factor)
        
        # Diurnal flow base
        normal_flow = base_flow * diurnal_factor
        
        # Add random consumption noise (high frequency variations)
        flow_noise = np.random.normal(0, base_flow * 0.05)
        flow = max(0.0, normal_flow + flow_noise)
        
        # 2. Pressure is inversely proportional to demand due to frictional head loss
        normal_pressure = base_pressure - (flow / base_flow) * 0.5
        pressure_noise = np.random.normal(0, 0.08)
        pressure = max(0.5, normal_pressure + pressure_noise)
        
        # 3. Acoustic noise baseline (normal pipe noise is proportional to flow rate)
        normal_acoustic = base_acoustic + (flow / base_flow) * 2.0
        acoustic_noise = np.random.normal(0, 0.5)
        acoustic = max(0.0, normal_acoustic + acoustic_noise)
        
        # 4. Inject Leak Event
        is_leak = int(ts >= leak_cutoff_time)
        if is_leak:
            # A leak adds constant continuous flow
            leak_flow = base_flow * leak_severity
            flow += leak_flow
            
            # A leak causes a pressure drop in the local zone
            leak_pressure_drop = 0.6 * leak_severity
            pressure -= leak_pressure_drop
            
            # A leak raises the acoustic sensor sound levels (e.g., continuous high-frequency vibration)
            leak_acoustic_lift = 15.0 * leak_severity
            acoustic += leak_acoustic_lift
            
        flows.append(round(flow, 4))
        pressures.append(round(pressure, 4))
        acoustics.append(round(acoustic, 4))
        is_leak_labels.append(is_leak)
        
    df = pd.DataFrame({
        "timestamp": timestamps,
        "flow": flows,
        "pressure": pressures,
        "acoustic_rms": acoustics,
        "is_leak": is_leak_labels
    })
    
    return df
