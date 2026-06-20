from typing import Dict, Any, Tuple, Union, List
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

class IsolationForestAnomalyDetector:
    """
    Wrapper for scikit-learn's Isolation Forest model to detect pressure and flow anomalies
    in District Metered Area (DMA) telemetry data.
    """
    def __init__(self, contamination: float = 0.05, random_state: int = 42):
        """
        Initializes the Isolation Forest anomaly detector.
        
        Args:
            contamination: The proportion of outliers expected in the training data.
            random_state: Seed for repeatability.
        """
        self.model = IsolationForest(
            contamination=contamination,
            random_state=random_state,
            n_estimators=100
        )
        self.is_trained = False
        
    def fit(self, df: pd.DataFrame, features: List[str] = ["flow", "pressure"]) -> "IsolationForestAnomalyDetector":
        """
        Fits the Isolation Forest model on historical flow and pressure telemetry.
        
        Args:
            df: Historical telemetry data.
            features: List of column names to train on.
            
        Returns:
            self: The trained detector instance.
        """
        if len(df) < 50:
            # Not enough data to train a reliable model, fallback or raise warning
            raise ValueError(f"Insufficient training samples: expected >=50, got {len(df)}")
            
        X = df[features].values
        self.model.fit(X)
        self.is_trained = True
        return self

    def predict_anomaly(
        self, 
        flow: float, 
        pressure: float
    ) -> Tuple[bool, float, str]:
        """
        Predicts if a single flow/pressure reading is anomalous and determines severity.
        
        Args:
            flow: Current flow rate (m3/h or L/s).
            pressure: Current system pressure (bar or psi).
            
        Returns:
            Tuple[bool, float, str]: 
                - is_anomaly (True/False)
                - score (normalized anomaly score between 0.0 and 1.0, where higher is more anomalous)
                - severity ("Low", "Medium", "High", "Critical")
        """
        if not self.is_trained:
            # Fallback when model is not trained: score = 0, no anomaly, Low severity
            return False, 0.0, "Low"
            
        X_test = np.array([[flow, pressure]])
        
        # prediction: 1 = normal, -1 = anomaly
        pred = self.model.predict(X_test)[0]
        
        # decision_function: opposite of anomaly score (lower is more anomalous, < 0 represents anomalies)
        raw_score = self.model.decision_function(X_test)[0]
        
        # Normalize score to [0, 1] range for easier consumption
        # Since decision_function returns values roughly in [-0.5, 0.5], we can clamp and scale.
        # Typically, a value < 0 is an outlier.
        is_anomaly = bool(pred == -1)
        
        # Convert decision function score to a 0-1 scale where higher is more anomalous
        # decision_function value of -0.5 is extremely anomalous, +0.5 is extremely normal.
        anomaly_metric = -raw_score # higher is more anomalous, ranges from approx -0.5 (normal) to 0.5 (anomaly)
        
        # Shift and scale to [0, 1]
        normalized_score = float(np.clip((anomaly_metric + 0.2) / 0.7, 0.0, 1.0))
        
        # Map to severity bands
        if not is_anomaly:
            severity = "Low"
        else:
            if normalized_score < 0.4:
                severity = "Medium"
            elif normalized_score < 0.7:
                severity = "High"
            else:
                severity = "Critical"
                
        return is_anomaly, normalized_score, severity
