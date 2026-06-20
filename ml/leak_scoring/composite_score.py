from typing import Dict, Any, Optional, Tuple

class CompositeLeakScorer:
    """
    Computes a composite Leak Probability Score (0-100) for a DMA zone or pipe segment
    based on multiple signal inputs. Handles partial input availability by dynamically
    normalizing weights and outputs a score confidence level.
    """
    def __init__(
        self,
        weight_mnf: float = 0.40,
        weight_pressure: float = 0.25,
        weight_billing: float = 0.15,
        weight_sensor: float = 0.20
    ):
        """
        Initializes the composite leak scorer with default weights.
        """
        self.default_weights = {
            "mnf": weight_mnf,
            "pressure": weight_pressure,
            "billing": weight_billing,
            "sensor": weight_sensor
        }

    def compute_score(
        self,
        mnf_deviation_pct: Optional[float],
        pressure_anomaly_score: Optional[float],
        billing_variance_pct: Optional[float],
        sensor_confidence: Optional[float],
        is_baseline_establishing: bool = False
    ) -> Tuple[float, str]:
        """
        Computes the 0-100 leak probability score.
        
        Args:
            mnf_deviation_pct: Percentage increase of current MNF from baseline (e.g. 0.20 for +20%).
            pressure_anomaly_score: Normalized anomaly score from Isolation Forest (0.0 to 1.0).
            billing_variance_pct: NRW daily percentage loss (e.g. 0.18 for 18% loss).
            sensor_confidence: Confidence level from acoustic/pressure IoT sensors (0.0 to 1.0).
            is_baseline_establishing: Flag indicating if the zone is still establishing its baseline.
            
        Returns:
            Tuple[float, str]:
                - leak_probability (0.0 to 100.0)
                - confidence_status ("full", "partial", "baseline_establishing")
        """
        if is_baseline_establishing:
            return 0.0, "baseline_establishing"
            
        inputs = {}
        factors = {}
        
        # 1. Map MNF Deviation to a factor [0.0, 1.0]. A +50% MNF increase maps to 1.0 (max leak probability factor)
        if mnf_deviation_pct is not None:
            inputs["mnf"] = self.default_weights["mnf"]
            # Clamp between 0.0 and 1.0
            factors["mnf"] = min(max(mnf_deviation_pct, 0.0) / 0.50, 1.0)
            
        # 2. Map Pressure Anomaly Score directly (already in [0.0, 1.0])
        if pressure_anomaly_score is not None:
            inputs["pressure"] = self.default_weights["pressure"]
            factors["pressure"] = min(max(pressure_anomaly_score, 0.0), 1.0)
            
        # 3. Map Billing / NRW Variance. A 40% or higher NRW loss maps to 1.0
        if billing_variance_pct is not None:
            inputs["billing"] = self.default_weights["billing"]
            factors["billing"] = min(max(billing_variance_pct, 0.0) / 0.40, 1.0)
            
        # 4. Map IoT Sensor acoustic leak confidence directly (already in [0.0, 1.0])
        if sensor_confidence is not None:
            inputs["sensor"] = self.default_weights["sensor"]
            factors["sensor"] = min(max(sensor_confidence, 0.0), 1.0)
            
        if not inputs:
            # No data available at all
            return 0.0, "partial"
            
        # Dynamic Weight Normalization: ensure the weights of the active inputs sum to 1.0
        total_weight = sum(inputs.values())
        normalized_weights = {key: w / total_weight for key, w in inputs.items()}
        
        # Calculate the composite score
        composite_factor = sum(factors[key] * normalized_weights[key] for key in inputs)
        score = round(composite_factor * 100.0, 1)
        
        # Determine confidence level status based on inputs present
        # If we have both flow-related data (MNF/billing) and physical data (pressure/IoT sensors), it's "full".
        # Otherwise, if we have only some inputs, it's "partial".
        has_flow = ("mnf" in inputs) or ("billing" in inputs)
        has_physical = ("pressure" in inputs) or ("sensor" in inputs)
        
        if has_flow and has_physical:
            confidence_status = "full"
        else:
            confidence_status = "partial"
            
        return score, confidence_status
