"""
Integrated Risk Engine
Orchestrates all risk adapters and performs risk fusion.

This is the central coordinator that:
1. Manages all risk adapters (temporal, hazard, blindspot, driver, vehicle, V2V)
2. Collects normalized risk scores from each adapter
3. Delegates to MasterFusionEngine for weighted fusion
4. Provides unified risk assessment to the decision layer

Architecture Pattern: Facade + Coordinator
"""

from typing import Dict, Any, Optional
import logging


class IntegratedRiskEngine:
    """
    Central risk coordinator that integrates all domain-specific risk sources.
    
    This engine acts as a facade to the complex multi-domain risk assessment
    system, providing a single interface for the decision layer.
    
    Design Principles:
    - Single Responsibility: Coordinates risk collection and fusion only
    - Dependency Inversion: Depends on abstractions (adapters), not implementations
    - Open/Closed: Can add new adapters without modifying existing code
    """
    
    def __init__(self, master_fusion_engine, logger: Optional[logging.Logger] = None):
        """
        Initialize the integrated risk engine.
        
        Args:
            master_fusion_engine: Instance of MasterFusionEngine (production-locked)
            logger: Optional logger for diagnostics
        """
        self.fusion_engine = master_fusion_engine
        self.logger = logger or logging.getLogger(__name__)
        
        # Risk adapter registry (populated via register_adapter)
        self.adapters: Dict[str, Any] = {}
        
        # Default weights for each risk source (can be tuned)
        self.default_weights = {
            'temporal': 0.25,      # Temporal collision risk (camera-based)
            'hazard': 0.20,        # Static/dynamic hazard detection
            'blindspot': 0.20,     # Blind spot monitoring
            'driver': 0.15,        # Driver state monitoring
            'vehicle': 0.10,       # Vehicle behavior analysis
            'v2v': 0.10           # V2V communications
        }
        
        self.logger.info("IntegratedRiskEngine initialized")
    
    def register_adapter(self, risk_source: str, adapter: Any) -> None:
        """
        Register a risk adapter for a specific domain.
        
        Args:
            risk_source: Name of risk source (e.g., 'temporal', 'hazard')
            adapter: Adapter instance that implements process() method
        """
        if risk_source in self.adapters:
            self.logger.warning(f"Overwriting existing adapter for '{risk_source}'")
        
        self.adapters[risk_source] = adapter
        self.logger.info(f"Registered adapter: {risk_source}")
    
    def compute_integrated_risk(
        self,
        frame: Optional[Any] = None,
        sensor_data: Optional[Dict[str, Any]] = None,
        driver_frame: Optional[Any] = None,
        vehicle_data: Optional[Dict[str, Any]] = None,
        custom_weights: Optional[Dict[str, float]] = None
    ) -> Dict[str, Any]:
        """
        Compute integrated risk from all available sources.
        
        This is the main entry point for risk assessment. It:
        1. Calls each registered adapter to get normalized risk scores
        2. Passes scores to MasterFusionEngine for weighted fusion
        3. Returns comprehensive risk assessment
        
        Args:
            frame: Camera frame for temporal/hazard adapters
            sensor_data: Radar/lidar/ultrasonic data
            driver_frame: Driver-facing camera frame
            vehicle_data: CAN bus data
            custom_weights: Optional custom weights (overrides defaults)
        
        Returns:
            dict: {
                'fused_risk_score': float [0.0, 1.0],
                'risk_level': str ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL'),
                'individual_risks': dict of source->score,
                'fusion_metadata': dict with fusion details
            }
        """
        individual_risks = {}
        
        # 1. Collect risk scores from all adapters
        if 'temporal' in self.adapters and frame is not None and sensor_data is not None:
            try:
                individual_risks['temporal'] = self.adapters['temporal'].process(
                    frame, sensor_data
                )
            except Exception as e:
                self.logger.error(f"Temporal adapter error: {e}")
                individual_risks['temporal'] = 0.0
        
        if 'hazard' in self.adapters and frame is not None and sensor_data is not None:
            try:
                individual_risks['hazard'] = self.adapters['hazard'].process(
                    frame, sensor_data
                )
            except Exception as e:
                self.logger.error(f"Hazard adapter error: {e}")
                individual_risks['hazard'] = 0.0
        
        if 'blindspot' in self.adapters and sensor_data is not None:
            try:
                individual_risks['blindspot'] = self.adapters['blindspot'].process(
                    sensor_data
                )
            except Exception as e:
                self.logger.error(f"Blindspot adapter error: {e}")
                individual_risks['blindspot'] = 0.0
        
        if 'driver' in self.adapters and driver_frame is not None:
            try:
                individual_risks['driver'] = self.adapters['driver'].process(
                    driver_frame
                )
            except Exception as e:
                self.logger.error(f"Driver adapter error: {e}")
                individual_risks['driver'] = 0.0
        
        if 'vehicle' in self.adapters and vehicle_data is not None:
            try:
                individual_risks['vehicle'] = self.adapters['vehicle'].process(
                    vehicle_data
                )
            except Exception as e:
                self.logger.error(f"Vehicle adapter error: {e}")
                individual_risks['vehicle'] = 0.0
        
        if 'v2v' in self.adapters:
            try:
                individual_risks['v2v'] = self.adapters['v2v'].process()
            except Exception as e:
                self.logger.error(f"V2V adapter error: {e}")
                individual_risks['v2v'] = 0.0
        
        # 2. Prepare weights for fusion
        weights = custom_weights if custom_weights else self.default_weights
        
        # Filter weights to only include active risk sources
        active_weights = {
            source: weights.get(source, 0.0)
            for source in individual_risks.keys()
        }
        
        # Normalize weights to sum to 1.0
        weight_sum = sum(active_weights.values())
        if weight_sum > 0:
            active_weights = {
                source: w / weight_sum
                for source, w in active_weights.items()
            }
        
        # 3. Call MasterFusionEngine with normalized risk scores
        # The fusion engine expects keyword arguments for each risk source
        fusion_result = self.fusion_engine.fuse(**individual_risks)
        
        # 4. Package comprehensive result
        result = {
            'fused_risk_score': fusion_result['fused_risk_score'],
            'risk_level': fusion_result['risk_level'],
            'individual_risks': individual_risks,
            'fusion_metadata': {
                'weights_used': active_weights,
                'num_sources': len(individual_risks),
                'fusion_method': 'weighted_average'
            }
        }
        
        self.logger.debug(f"Integrated risk computed: {result['risk_level']} "
                         f"({result['fused_risk_score']:.3f})")
        
        return result
    
    def get_system_status(self) -> Dict[str, Any]:
        """
        Get comprehensive system status for diagnostics.
        
        Returns:
            dict: System status including registered adapters, weights, etc.
        """
        adapter_metadata = {
            source: adapter.get_metadata()
            for source, adapter in self.adapters.items()
        }
        
        return {
            'registered_adapters': list(self.adapters.keys()),
            'adapter_metadata': adapter_metadata,
            'default_weights': self.default_weights,
            'fusion_engine': self.fusion_engine.__class__.__name__
        }