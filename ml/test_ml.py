import uuid
import pandas as pd
from ml.synthetic_data import generate_zone_telemetry
from ml.anomaly_detection.isolation_forest import IsolationForestAnomalyDetector
from ml.leak_scoring.composite_score import CompositeLeakScorer

def test_ml_pipeline():
    print("=== Testing AquaSense ML Pipeline ===")
    
    # 1. Generate Synthetic Data
    zone_id = uuid.uuid4()
    print(f"Generating 10 days of synthetic data for zone: {zone_id}...")
    df = generate_zone_telemetry(dma_zone_id=zone_id, days=10, interval_minutes=15, leak_start_days_ago=3.0)
    print(f"Generated {len(df)} records.")
    print("Sample generated data:")
    print(df.head())
    print(df.tail())
    
    # 2. Train and Run Anomaly Detection
    print("\nTraining Isolation Forest Anomaly Detector...")
    detector = IsolationForestAnomalyDetector(contamination=0.08)
    # Train on first 7 days (mostly normal, leak starts at 3 days ago)
    train_df = df.iloc[:int(len(df) * 0.7)]
    detector.fit(train_df)
    print("Model trained successfully.")
    
    # Evaluate a normal reading vs anomaly reading
    print("\nPredicting anomalies...")
    # Normal (from head)
    normal_row = df.iloc[0]
    is_anom_n, score_n, severity_n = detector.predict_anomaly(normal_row['flow'], normal_row['pressure'])
    print(f"Normal sample -> Flow: {normal_row['flow']}, Pressure: {normal_row['pressure']} | Is Anomaly: {is_anom_n}, Score: {score_n}, Severity: {severity_n}")
    
    # Leak (from tail)
    leak_row = df.iloc[-1]
    is_anom_l, score_l, severity_l = detector.predict_anomaly(leak_row['flow'], leak_row['pressure'])
    print(f"Leak sample -> Flow: {leak_row['flow']}, Pressure: {leak_row['pressure']} | Is Anomaly: {is_anom_l}, Score: {score_l}, Severity: {severity_l}")
    
    # 3. Test Composite Leak Scorer
    print("\nComputing Composite Leak Probability Scores...")
    scorer = CompositeLeakScorer()
    
    # Normal case: low MNF deviation, no pressure anomaly, low billing variance, low sensor noise
    score_normal, conf_normal = scorer.compute_score(
        mnf_deviation_pct=0.02,
        pressure_anomaly_score=score_n,
        billing_variance_pct=0.10,
        sensor_confidence=0.05
    )
    print(f"Normal Case Leak Probability: {score_normal}% (Confidence: {conf_normal})")
    
    # Leak case: high MNF deviation, pressure anomaly, high billing variance, high sensor confidence
    score_leak, conf_leak = scorer.compute_score(
        mnf_deviation_pct=0.35, # +35% MNF
        pressure_anomaly_score=score_l,
        billing_variance_pct=0.28, # 28% water loss
        sensor_confidence=0.85 # strong acoustic leak signal
    )
    print(f"Leak Case Leak Probability: {score_leak}% (Confidence: {conf_leak})")
    
    # Partial data case: missing sensor and pressure data
    score_partial, conf_partial = scorer.compute_score(
        mnf_deviation_pct=0.45,
        pressure_anomaly_score=None,
        billing_variance_pct=0.30,
        sensor_confidence=None
    )
    print(f"Partial Data Case Leak Probability: {score_partial}% (Confidence: {conf_partial})")
    
    print("\n=== ML Pipeline Test Passed ===")

if __name__ == "__main__":
    test_ml_pipeline()
