"""
Firebase Integration Module for ADAS System
Logs alert JSON data to Firestore in real-time
"""

import json
from datetime import datetime
from typing import Dict, List, Optional


class FirebaseLogger:
    """Optional Firebase Firestore logger for ADAS alerts"""
    
    def __init__(self, credentials_path: Optional[str] = None, 
                 collection_name: str = "adas_alerts",
                 enabled: bool = True):
        """
        Initialize Firebase logger
        
        Args:
            credentials_path: Path to Firebase service account JSON file
            collection_name: Firestore collection name
            enabled: Enable/disable Firebase logging
        """
        self.enabled = enabled
        self.collection_name = collection_name
        self.db = None
        self.initialized = False
        
        if self.enabled:
            self._initialize_firebase(credentials_path)
    
    def _initialize_firebase(self, credentials_path: Optional[str]):
        """Initialize Firebase connection"""
        try:
            import firebase_admin
            from firebase_admin import credentials, firestore
            
            # Initialize Firebase app
            if credentials_path:
                cred = credentials.Certificate(credentials_path)
                firebase_admin.initialize_app(cred)
            else:
                # Use default credentials (for cloud environments)
                firebase_admin.initialize_app()
            
            # Get Firestore client
            self.db = firestore.client()
            self.initialized = True
            print(f"Firebase initialized successfully. Collection: '{self.collection_name}'")
            
        except ImportError:
            print("Warning: firebase-admin not installed. Run: pip install firebase-admin")
            print("Firebase logging disabled.")
            self.enabled = False
            self.initialized = False
        except Exception as e:
            print(f"Warning: Firebase initialization failed: {e}")
            print("Firebase logging disabled.")
            self.enabled = False
            self.initialized = False
    
    def log_alert(self, alert: Dict, metadata: Optional[Dict] = None) -> bool:
        """
        Log a single alert to Firestore
        
        Args:
            alert: Formatted alert dictionary
            metadata: Optional metadata (frame_number, timestamp, etc.)
        
        Returns:
            True if logged successfully, False otherwise
        """
        if not self.enabled or not self.initialized:
            return False
        
        try:
            # Create document data
            document_data = {
                'alert_title': alert['alert_title'],
                'cause': alert['cause'],
                'probability': alert['probability'],
                'action': alert['action'],
                'priority': alert['priority'],
                'timestamp': datetime.utcnow().isoformat(),
            }
            
            # Add metadata if provided
            if metadata:
                document_data['metadata'] = metadata
            
            # Add to Firestore
            self.db.collection(self.collection_name).add(document_data)
            
            return True
            
        except Exception as e:
            print(f"Error logging alert to Firebase: {e}")
            return False
    
    def log_alerts_batch(self, alerts: List[Dict], metadata: Optional[Dict] = None) -> bool:
        """
        Log multiple alerts to Firestore in a batch
        
        Args:
            alerts: List of formatted alert dictionaries
            metadata: Optional metadata
        
        Returns:
            True if logged successfully, False otherwise
        """
        if not self.enabled or not self.initialized:
            return False
        
        try:
            # Use batch write for efficiency
            batch = self.db.batch()
            
            for alert in alerts:
                document_data = {
                    'alert_title': alert['alert_title'],
                    'cause': alert['cause'],
                    'probability': alert['probability'],
                    'action': alert['action'],
                    'priority': alert['priority'],
                    'timestamp': datetime.utcnow().isoformat(),
                }
                
                if metadata:
                    document_data['metadata'] = metadata
                
                doc_ref = self.db.collection(self.collection_name).document()
                batch.set(doc_ref, document_data)
            
            # Commit batch
            batch.commit()
            
            return True
            
        except Exception as e:
            print(f"Error logging alerts batch to Firebase: {e}")
            return False
    
    def log_system_state(self, 
                        detections: List[Dict],
                        driver_state: Dict,
                        features: Dict,
                        risks: List[Dict],
                        frame_number: int) -> bool:
        """
        Log complete system state to Firestore
        
        Args:
            detections: YOLO detections
            driver_state: Driver monitoring state
            features: Extracted features
            risks: Identified risks
            frame_number: Current frame number
        
        Returns:
            True if logged successfully, False otherwise
        """
        if not self.enabled or not self.initialized:
            return False
        
        try:
            document_data = {
                'frame_number': frame_number,
                'timestamp': datetime.utcnow().isoformat(),
                'detection_count': len(detections),
                'detections': [
                    {
                        'label': d['label'],
                        'confidence': d['confidence']
                    } for d in detections
                ],
                'driver_state': driver_state,
                'features': features,
                'risks': risks,
            }
            
            # Add to Firestore
            self.db.collection(f"{self.collection_name}_states").add(document_data)
            
            return True
            
        except Exception as e:
            print(f"Error logging system state to Firebase: {e}")
            return False
    
    def enable(self):
        """Enable Firebase logging"""
        self.enabled = True
        print("Firebase logging enabled")
    
    def disable(self):
        """Disable Firebase logging"""
        self.enabled = False
        print("Firebase logging disabled")
    
    def is_enabled(self) -> bool:
        """Check if Firebase logging is enabled and initialized"""
        return self.enabled and self.initialized
    
    def get_recent_alerts(self, limit: int = 10) -> List[Dict]:
        """
        Retrieve recent alerts from Firestore
        
        Args:
            limit: Number of recent alerts to retrieve
        
        Returns:
            List of alert documents
        """
        if not self.enabled or not self.initialized:
            return []
        
        try:
            docs = (self.db.collection(self.collection_name)
                   .order_by('timestamp', direction='DESCENDING')
                   .limit(limit)
                   .stream())
            
            alerts = []
            for doc in docs:
                alert_data = doc.to_dict()
                alert_data['id'] = doc.id
                alerts.append(alert_data)
            
            return alerts
            
        except Exception as e:
            print(f"Error retrieving alerts from Firebase: {e}")
            return []
    
    def clear_collection(self, confirm: bool = False) -> bool:
        """
        Clear all documents in the collection (use with caution)
        
        Args:
            confirm: Must be True to proceed
        
        Returns:
            True if cleared successfully, False otherwise
        """
        if not confirm:
            print("Warning: Set confirm=True to clear collection")
            return False
        
        if not self.enabled or not self.initialized:
            return False
        
        try:
            docs = self.db.collection(self.collection_name).stream()
            
            for doc in docs:
                doc.reference.delete()
            
            print(f"Collection '{self.collection_name}' cleared successfully")
            return True
            
        except Exception as e:
            print(f"Error clearing collection: {e}")
            return False