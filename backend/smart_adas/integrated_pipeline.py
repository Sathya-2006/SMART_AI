"""
Integrated ADAS Pipeline
Top-level orchestration of the complete ADAS system.

This module integrates all components into a single coherent pipeline:
1. Data acquisition from sensors
2. Multi-domain risk assessment
3. Decision making
4. Command execution

Design Pattern: Facade + Pipeline
Architecture: Layered architecture with clear separation of concerns
"""

from typing import Dict, Any, Optional
import logging
import time


class IntegratedADASPipeline:
    """
    Complete ADAS pipeline integrating all subsystems.
    
    This is the main entry point for the ADAS system. It coordinates:
    - Sensor data acquisition
    - Integrated risk assessment (via IntegratedRiskEngine)
    - Decision making (via DecisionEngine)
    - Command execution and telemetry
    
    Architecture Benefits:
    - Single point of control for the entire ADAS system
    - Clear data flow: sensors → risk → decision → action
    - Testable in isolation or as integrated system
    - Production-ready with logging and error handling
    """
    
    def __init__(
        self,
        integrated_risk_engine,
        decision_engine,
        logger: Optional[logging.Logger] = None
    ):
        """
        Initialize the integrated ADAS pipeline.
        
        Args:
            integrated_risk_engine: Instance of IntegratedRiskEngine
            decision_engine: Instance of DecisionEngine
            logger: Optional logger for system diagnostics
        """
        self.risk_engine = integrated_risk_engine
        self.decision_engine = decision_engine
        self.logger = logger or logging.getLogger(__name__)
        
        # Performance metrics
        self.metrics = {
            'total_frames_processed': 0,
            'average_processing_time_ms': 0.0,
            'max_processing_time_ms': 0.0
        }
        
        # System state
        self.is_active = False
        
        self.logger.info("IntegratedADASPipeline initialized")
    
    def process_frame(
        self,
        timestamp: float,
        camera_frame: Optional[Any] = None,
        sensor_data: Optional[Dict[str, Any]] = None,
        driver_camera_frame: Optional[Any] = None,
        vehicle_data: Optional[Dict[str, Any]] = None,
        custom_risk_weights: Optional[Dict[str, float]] = None
    ) -> Dict[str, Any]:
        """
        Process a single frame through the complete ADAS pipeline.
        
        This is the main processing loop that runs at each time step (e.g., 10 Hz).
        
        Args:
            timestamp: Frame timestamp (seconds since epoch)
            camera_frame: Forward-facing camera frame
            sensor_data: Radar/lidar/ultrasonic data
            driver_camera_frame: Driver-facing camera frame
            vehicle_data: CAN bus data (speed, acceleration, etc.)
            custom_risk_weights: Optional custom weights for risk fusion
        
        Returns:
            dict: {
                'timestamp': float,
                'risk_assessment': dict (from IntegratedRiskEngine),
                'adas_command': dict (from DecisionEngine),
                'processing_time_ms': float,
                'system_status': str
            }
        """
        start_time = time.time()
        
        try:
            # Step 1: Integrated risk assessment
            risk_assessment = self.risk_engine.compute_integrated_risk(
                frame=camera_frame,
                sensor_data=sensor_data,
                driver_frame=driver_camera_frame,
                vehicle_data=vehicle_data,
                custom_weights=custom_risk_weights
            )
            
            # Step 2: Decision making
            adas_command = self.decision_engine.decide(risk_assessment)
            
            # Step 3: Package results
            processing_time_ms = (time.time() - start_time) * 1000
            
            result = {
                'timestamp': timestamp,
                'risk_assessment': risk_assessment,
                'adas_command': adas_command.to_dict(),
                'processing_time_ms': processing_time_ms,
                'system_status': 'ACTIVE' if self.is_active else 'STANDBY'
            }
            
            # Update metrics
            self._update_metrics(processing_time_ms)
            
            self.logger.debug(
                f"Frame processed: {risk_assessment['risk_level']} risk, "
                f"{adas_command.intervention_level.name} intervention, "
                f"{processing_time_ms:.2f}ms"
            )
            
            return result
        
        except Exception as e:
            self.logger.error(f"Pipeline processing error: {e}", exc_info=True)
            
            # Return safe fallback command (no intervention)
            return {
                'timestamp': timestamp,
                'risk_assessment': None,
                'adas_command': {
                    'intervention_level': 'NONE',
                    'brake_request': 0.0,
                    'steering_request': 0.0,
                    'warning_type': None,
                    'priority': 0
                },
                'processing_time_ms': (time.time() - start_time) * 1000,
                'system_status': 'ERROR',
                'error': str(e)
            }
    
    def activate(self) -> None:
        """Activate the ADAS system (e.g., driver enables adaptive cruise)."""
        self.is_active = True
        self.logger.info("ADAS system ACTIVATED")
    
    def deactivate(self) -> None:
        """Deactivate the ADAS system (e.g., driver takes full control)."""
        self.is_active = False
        self.decision_engine.reset()
        self.logger.info("ADAS system DEACTIVATED")
    
    def _update_metrics(self, processing_time_ms: float) -> None:
        """Update performance metrics."""
        n = self.metrics['total_frames_processed']
        
        # Incremental average
        current_avg = self.metrics['average_processing_time_ms']
        new_avg = (current_avg * n + processing_time_ms) / (n + 1)
        
        self.metrics['total_frames_processed'] += 1
        self.metrics['average_processing_time_ms'] = new_avg
        self.metrics['max_processing_time_ms'] = max(
            self.metrics['max_processing_time_ms'],
            processing_time_ms
        )
    
    def get_system_diagnostics(self) -> Dict[str, Any]:
        """
        Get comprehensive system diagnostics.
        
        Returns:
            dict: System diagnostics including:
                - Performance metrics
                - Risk engine status
                - Decision engine statistics
                - System configuration
        """
        return {
            'pipeline_status': {
                'is_active': self.is_active,
                'frames_processed': self.metrics['total_frames_processed']
            },
            'performance_metrics': self.metrics,
            'risk_engine_status': self.risk_engine.get_system_status(),
            'decision_statistics': self.decision_engine.get_statistics()
        }
    
    def reset_metrics(self) -> None:
        """Reset performance metrics (for testing or calibration)."""
        self.metrics = {
            'total_frames_processed': 0,
            'average_processing_time_ms': 0.0,
            'max_processing_time_ms': 0.0
        }
        self.logger.info("Metrics reset")