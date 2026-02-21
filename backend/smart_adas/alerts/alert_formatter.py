"""
Alert Formatter Module for ADAS System
Converts risk events into structured JSON alerts
"""

import json
from typing import List, Dict, Optional


class AlertFormatter:
    """Format risk events into structured JSON alerts"""
    
    # Action recommendations mapped to risk causes
    ACTION_MAP = {
        'drowsy driving detected': 'Pull over safely and rest. Consider taking a break.',
        'driver distraction detected': 'Focus attention on the road immediately. Minimize distractions.',
        'tailgating - following too closely': 'Increase following distance. Maintain 2-second rule.',
        'sudden braking by front vehicle': 'Prepare to brake. Increase vigilance.',
        'vehicle in blind spot': 'Check mirrors before changing lanes. Cancel lane change.',
        'poor visibility conditions': 'Reduce speed. Turn on headlights. Increase following distance.',
        'very close distance to front vehicle': 'Reduce speed immediately. Increase following distance.',
        'high speed operation': 'Reduce speed to safe level. Follow speed limits.',
        'driver drowsy and distracted': 'Pull over immediately. Do not continue driving.',
        'tailgating while drowsy': 'Increase distance immediately. Consider stopping to rest.'
    }
    
    # Alert titles mapped to risk causes
    TITLE_MAP = {
        'drowsy driving detected': 'DROWSINESS ALERT',
        'driver distraction detected': 'DISTRACTION ALERT',
        'tailgating - following too closely': 'FOLLOWING DISTANCE WARNING',
        'sudden braking by front vehicle': 'COLLISION WARNING',
        'vehicle in blind spot': 'BLIND SPOT WARNING',
        'poor visibility conditions': 'VISIBILITY WARNING',
        'very close distance to front vehicle': 'COLLISION RISK',
        'high speed operation': 'SPEED WARNING',
        'driver drowsy and distracted': 'CRITICAL DRIVER STATE',
        'tailgating while drowsy': 'CRITICAL HAZARD'
    }
    
    def __init__(self):
        """Initialize alert formatter"""
        pass
    
    def _get_alert_title(self, cause: str) -> str:
        """
        Get alert title for a given cause
        
        Args:
            cause: Risk cause description
            
        Returns:
            Alert title string
        """
        cause_lower = cause.lower()
        return self.TITLE_MAP.get(cause_lower, 'SAFETY ALERT')
    
    def _get_action_recommendation(self, cause: str) -> str:
        """
        Get action recommendation for a given cause
        
        Args:
            cause: Risk cause description
            
        Returns:
            Action recommendation string
        """
        cause_lower = cause.lower()
        return self.ACTION_MAP.get(cause_lower, 'Exercise caution and maintain safe driving.')
    
    def _format_probability(self, probability: float) -> str:
        """
        Format probability as percentage string
        
        Args:
            probability: Probability value (0.0 to 1.0)
            
        Returns:
            Formatted probability string
        """
        return f"{probability * 100:.1f}%"
    
    def format_single_alert(self, risk: Dict) -> Dict:
        """
        Format a single risk event into JSON alert
        
        Args:
            risk: Risk dictionary with keys:
                - cause: str
                - probability: float
                - priority: str
        
        Returns:
            Dictionary with alert structure:
                - alert_title: str
                - cause: str
                - probability: str
                - action: str
                - priority: str
        """
        alert = {
            'alert_title': self._get_alert_title(risk['cause']),
            'cause': risk['cause'],
            'probability': self._format_probability(risk['probability']),
            'action': self._get_action_recommendation(risk['cause']),
            'priority': risk['priority']
        }
        
        return alert
    
    def format_multiple_alerts(self, risks: List[Dict]) -> List[Dict]:
        """
        Format multiple risk events into JSON alerts
        
        Args:
            risks: List of risk dictionaries
        
        Returns:
            List of formatted alert dictionaries
        """
        alerts = []
        
        for risk in risks:
            alert = self.format_single_alert(risk)
            alerts.append(alert)
        
        return alerts
    
    def format_alert_json(self, risk: Dict, pretty: bool = False) -> str:
        """
        Format a single risk event into JSON string
        
        Args:
            risk: Risk dictionary
            pretty: If True, format with indentation
        
        Returns:
            JSON string
        """
        alert = self.format_single_alert(risk)
        
        if pretty:
            return json.dumps(alert, indent=2)
        else:
            return json.dumps(alert)
    
    def format_alerts_json(self, risks: List[Dict], pretty: bool = False) -> str:
        """
        Format multiple risk events into JSON string
        
        Args:
            risks: List of risk dictionaries
            pretty: If True, format with indentation
        
        Returns:
            JSON string containing array of alerts
        """
        alerts = self.format_multiple_alerts(risks)
        
        if pretty:
            return json.dumps(alerts, indent=2)
        else:
            return json.dumps(alerts)
    
    def get_highest_priority_alert(self, risks: List[Dict]) -> Optional[Dict]:
        """
        Get the highest priority alert from risks
        
        Args:
            risks: List of risk dictionaries
        
        Returns:
            Formatted alert dictionary for highest priority risk, or None
        """
        if not risks:
            return None
        
        # Priority order
        priority_order = {'HIGH': 0, 'MEDIUM': 1, 'LOW': 2}
        
        # Sort by priority, then by probability
        sorted_risks = sorted(
            risks,
            key=lambda r: (priority_order.get(r['priority'], 3), -r['probability'])
        )
        
        return self.format_single_alert(sorted_risks[0])
    
    def create_safe_alert(self) -> Dict:
        """
        Create an alert for safe driving conditions
        
        Returns:
            Safe driving alert dictionary
        """
        return {
            'alert_title': 'SAFE DRIVING',
            'cause': 'No significant risks detected',
            'probability': '0.0%',
            'action': 'Continue safe driving practices.',
            'priority': 'SAFE'
        }
    
    def create_alert_summary(self, risks: List[Dict]) -> Dict:
        """
        Create a summary alert from multiple risks
        
        Args:
            risks: List of risk dictionaries
        
        Returns:
            Summary alert dictionary
        """
        if not risks:
            return self.create_safe_alert()
        
        # Count risks by priority
        priority_counts = {'HIGH': 0, 'MEDIUM': 0, 'LOW': 0}
        for risk in risks:
            priority = risk.get('priority', 'LOW')
            priority_counts[priority] = priority_counts.get(priority, 0) + 1
        
        # Determine overall priority
        if priority_counts['HIGH'] > 0:
            overall_priority = 'HIGH'
        elif priority_counts['MEDIUM'] > 0:
            overall_priority = 'MEDIUM'
        else:
            overall_priority = 'LOW'
        
        # Get highest probability
        max_probability = max(risk['probability'] for risk in risks)
        
        # Create summary
        risk_count = len(risks)
        causes = [risk['cause'] for risk in risks]
        
        return {
            'alert_title': f'MULTIPLE RISKS DETECTED ({risk_count})',
            'cause': ', '.join(causes),
            'probability': self._format_probability(max_probability),
            'action': 'Exercise extreme caution. Address all identified risks.',
            'priority': overall_priority
        }