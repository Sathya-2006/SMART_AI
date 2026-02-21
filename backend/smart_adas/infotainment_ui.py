"""
ADAS Infotainment Dashboard UI
Professional automotive-grade HMI for real-time ADAS visualization
"""

import cv2
import numpy as np
from typing import List, Dict, Tuple, Optional


class InfotainmentUI:
    """Production-grade ADAS Infotainment Dashboard UI"""
    
    # Color Palette - Modern Automotive Theme
    COLOR_BG_DARK = (20, 20, 20)
    COLOR_BG_PANEL = (35, 35, 35)
    COLOR_BG_CARD = (45, 45, 45)
    COLOR_TEXT_PRIMARY = (255, 255, 255)
    COLOR_TEXT_SECONDARY = (180, 180, 180)
    COLOR_ACCENT_BLUE = (255, 180, 0)
    
    # Status Colors
    COLOR_SAFE = (0, 255, 100)
    COLOR_WARNING = (0, 200, 255)
    COLOR_DANGER = (0, 0, 255)
    
    # Priority Colors
    COLOR_HIGH = (0, 0, 255)
    COLOR_MEDIUM = (0, 200, 255)
    COLOR_LOW = (255, 180, 0)
    COLOR_SAFE_PRIORITY = (0, 255, 100)
    
    def __init__(self, width: int = 1920, height: int = 1080):
        """
        Initialize Infotainment UI
        
        Args:
            width: Display width (default: 1920 for Full HD)
            height: Display height (default: 1080 for Full HD)
        """
        self.width = width
        self.height = height
        
        # Layout dimensions
        self.camera_width = int(width * 0.70)
        self.panel_width = width - self.camera_width
        
        # State
        self.alerts_muted = False
        
        # Create base canvas
        self.canvas = np.zeros((height, width, 3), dtype=np.uint8)
    
    def _draw_rounded_rectangle(self, img, pt1, pt2, color, thickness=-1, radius=15):
        """Draw rounded rectangle"""
        x1, y1 = pt1
        x2, y2 = pt2
        
        # Draw main rectangle
        cv2.rectangle(img, (x1 + radius, y1), (x2 - radius, y2), color, thickness)
        cv2.rectangle(img, (x1, y1 + radius), (x2, y2 - radius), color, thickness)
        
        # Draw corners
        cv2.circle(img, (x1 + radius, y1 + radius), radius, color, thickness)
        cv2.circle(img, (x2 - radius, y1 + radius), radius, color, thickness)
        cv2.circle(img, (x1 + radius, y2 - radius), radius, color, thickness)
        cv2.circle(img, (x2 - radius, y2 - radius), radius, color, thickness)
    
    def _draw_text_with_background(self, img, text, position, font_scale=0.7, 
                                   color=(255, 255, 255), bg_color=(45, 45, 45),
                                   thickness=2, padding=10):
        """Draw text with background"""
        font = cv2.FONT_HERSHEY_SIMPLEX
        text_size = cv2.getTextSize(text, font, font_scale, thickness)[0]
        
        x, y = position
        bg_pt1 = (x - padding, y - text_size[1] - padding)
        bg_pt2 = (x + text_size[0] + padding, y + padding)
        
        self._draw_rounded_rectangle(img, bg_pt1, bg_pt2, bg_color, -1, radius=8)
        cv2.putText(img, text, (x, y), font, font_scale, color, thickness, cv2.LINE_AA)
    
    def _draw_camera_view(self, canvas, frame, detections, features, alerts, fps):
        """Draw left panel - camera view with overlays"""
        # Resize camera frame to fit
        resized_frame = cv2.resize(frame, (self.camera_width, self.height))
        canvas[0:self.height, 0:self.camera_width] = resized_frame
        
        # Scale factors for bounding boxes
        scale_x = self.camera_width / frame.shape[1]
        scale_y = self.height / frame.shape[0]
        
        # Draw bounding boxes
        closest_vehicle = None
        min_distance = float('inf')
        
        for det in detections:
            if det['label'] in ['car', 'truck', 'bus', 'motorcycle']:
                bbox = det['bounding_box']
                x1 = int(bbox[0] * scale_x)
                y1 = int(bbox[1] * scale_y)
                x2 = int(bbox[2] * scale_x)
                y2 = int(bbox[3] * scale_y)
                
                # Determine if this is closest vehicle
                bbox_width = x2 - x1
                if bbox_width > 0:
                    # Larger bbox = closer (approximate)
                    if bbox_width > min_distance or closest_vehicle is None:
                        if features['distance_estimate'] < min_distance:
                            min_distance = features['distance_estimate']
                            closest_vehicle = (x1, y1, x2, y2, det['label'])
                
                # Draw bounding box
                cv2.rectangle(canvas, (x1, y1), (x2, y2), self.COLOR_ACCENT_BLUE, 3)
                
                # Label
                label_text = f"{det['label']} {det['confidence']:.0%}"
                cv2.putText(canvas, label_text, (x1, y1 - 10),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, self.COLOR_ACCENT_BLUE, 2, cv2.LINE_AA)
        
        # Draw distance near closest vehicle
        if closest_vehicle and features['distance_estimate'] < 100:
            x1, y1, x2, y2, label = closest_vehicle
            dist_text = f"{features['distance_estimate']:.1f}m"
            
            # Position at bottom of bbox
            text_pos = ((x1 + x2) // 2 - 40, y2 + 30)
            self._draw_text_with_background(canvas, dist_text, text_pos, 
                                           font_scale=0.9, color=self.COLOR_ACCENT_BLUE,
                                           bg_color=(20, 20, 20), thickness=2, padding=12)
        
        # FPS counter (top-left)
        fps_text = f"FPS: {fps:.1f}"
        cv2.putText(canvas, fps_text, (20, 40),
                   cv2.FONT_HERSHEY_SIMPLEX, 1.0, self.COLOR_ACCENT_BLUE, 2, cv2.LINE_AA)
        
        # Speed display (bottom-left)
        speed_text = f"{features['speed_estimate']:.0f}"
        speed_unit = "km/h"
        
        # Large speed number
        cv2.putText(canvas, speed_text, (30, self.height - 80),
                   cv2.FONT_HERSHEY_SIMPLEX, 2.5, self.COLOR_TEXT_PRIMARY, 4, cv2.LINE_AA)
        cv2.putText(canvas, speed_unit, (30, self.height - 30),
                   cv2.FONT_HERSHEY_SIMPLEX, 1.0, self.COLOR_TEXT_SECONDARY, 2, cv2.LINE_AA)
        
        # Warning icons overlay
        if alerts and not self.alerts_muted:
            high_priority_alerts = [a for a in alerts if a.get('priority') == 'HIGH']
            if high_priority_alerts:
                # Flashing warning icon (top-center)
                icon_x = self.camera_width // 2 - 50
                icon_y = 30
                cv2.circle(canvas, (icon_x, icon_y + 25), 40, self.COLOR_DANGER, -1)
                cv2.putText(canvas, "!", (icon_x - 15, icon_y + 45),
                           cv2.FONT_HERSHEY_SIMPLEX, 2.0, self.COLOR_TEXT_PRIMARY, 4, cv2.LINE_AA)
    
    def _draw_driver_status(self, canvas, driver_state, y_offset):
        """Draw driver status section"""
        x_start = self.camera_width + 20
        panel_width = self.panel_width - 40
        
        # Section header
        cv2.putText(canvas, "DRIVER STATUS", (x_start, y_offset),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, self.COLOR_TEXT_PRIMARY, 2, cv2.LINE_AA)
        y_offset += 50
        
        # Status card
        card_height = 120
        self._draw_rounded_rectangle(canvas, 
                                     (x_start, y_offset), 
                                     (x_start + panel_width, y_offset + card_height),
                                     self.COLOR_BG_CARD, -1, radius=15)
        
        # Determine status
        if driver_state['is_drowsy']:
            status_text = "DROWSY"
            status_color = self.COLOR_DANGER
            icon = "●"
        elif driver_state['is_distracted']:
            status_text = "DISTRACTED"
            status_color = self.COLOR_WARNING
            icon = "●"
        else:
            status_text = "NORMAL"
            status_color = self.COLOR_SAFE
            icon = "●"
        
        # Status icon
        cv2.circle(canvas, (x_start + 40, y_offset + 60), 25, status_color, -1)
        
        # Status text
        cv2.putText(canvas, status_text, (x_start + 80, y_offset + 70),
                   cv2.FONT_HERSHEY_SIMPLEX, 1.2, status_color, 3, cv2.LINE_AA)
        
        return y_offset + card_height + 30
    
    def _draw_speed_gauge(self, canvas, features, y_offset):
        """Draw speed gauge section"""
        x_start = self.camera_width + 20
        panel_width = self.panel_width - 40
        
        # Section header
        cv2.putText(canvas, "SPEED", (x_start, y_offset),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, self.COLOR_TEXT_PRIMARY, 2, cv2.LINE_AA)
        y_offset += 50
        
        # Speed card
        card_height = 100
        self._draw_rounded_rectangle(canvas, 
                                     (x_start, y_offset), 
                                     (x_start + panel_width, y_offset + card_height),
                                     self.COLOR_BG_CARD, -1, radius=15)
        
        # Large speed number
        speed_text = f"{features['speed_estimate']:.0f}"
        cv2.putText(canvas, speed_text, (x_start + 40, y_offset + 65),
                   cv2.FONT_HERSHEY_SIMPLEX, 2.0, self.COLOR_ACCENT_BLUE, 4, cv2.LINE_AA)
        
        # Unit
        cv2.putText(canvas, "km/h", (x_start + 180, y_offset + 65),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.8, self.COLOR_TEXT_SECONDARY, 2, cv2.LINE_AA)
        
        return y_offset + card_height + 30
    
    def _draw_distance_indicator(self, canvas, features, y_offset):
        """Draw distance indicator"""
        x_start = self.camera_width + 20
        panel_width = self.panel_width - 40
        
        # Section header
        cv2.putText(canvas, "DISTANCE", (x_start, y_offset),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, self.COLOR_TEXT_PRIMARY, 2, cv2.LINE_AA)
        y_offset += 50
        
        # Distance card
        card_height = 100
        self._draw_rounded_rectangle(canvas, 
                                     (x_start, y_offset), 
                                     (x_start + panel_width, y_offset + card_height),
                                     self.COLOR_BG_CARD, -1, radius=15)
        
        # Distance value
        dist = features['distance_estimate']
        if dist < 100:
            dist_text = f"{dist:.1f}"
            # Color based on distance
            if dist < 15:
                dist_color = self.COLOR_DANGER
            elif dist < 30:
                dist_color = self.COLOR_WARNING
            else:
                dist_color = self.COLOR_SAFE
        else:
            dist_text = "N/A"
            dist_color = self.COLOR_TEXT_SECONDARY
        
        cv2.putText(canvas, dist_text, (x_start + 40, y_offset + 65),
                   cv2.FONT_HERSHEY_SIMPLEX, 2.0, dist_color, 4, cv2.LINE_AA)
        
        # Unit
        if dist < 100:
            cv2.putText(canvas, "m", (x_start + 180, y_offset + 65),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.8, self.COLOR_TEXT_SECONDARY, 2, cv2.LINE_AA)
        
        return y_offset + card_height + 30
    
    def _draw_visibility_bar(self, canvas, features, y_offset):
        """Draw visibility bar"""
        x_start = self.camera_width + 20
        panel_width = self.panel_width - 40
        
        # Section header
        cv2.putText(canvas, "VISIBILITY", (x_start, y_offset),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, self.COLOR_TEXT_PRIMARY, 2, cv2.LINE_AA)
        y_offset += 50
        
        # Visibility card
        card_height = 80
        self._draw_rounded_rectangle(canvas, 
                                     (x_start, y_offset), 
                                     (x_start + panel_width, y_offset + card_height),
                                     self.COLOR_BG_CARD, -1, radius=15)
        
        # Progress bar
        bar_width = panel_width - 60
        bar_height = 30
        bar_x = x_start + 30
        bar_y = y_offset + 25
        
        # Background bar
        cv2.rectangle(canvas, (bar_x, bar_y), 
                     (bar_x + bar_width, bar_y + bar_height),
                     (60, 60, 60), -1)
        
        # Fill based on visibility score
        vis_score = features['visibility_score']
        fill_width = int(bar_width * vis_score)
        
        # Color gradient based on score
        if vis_score > 0.7:
            fill_color = self.COLOR_SAFE
        elif vis_score > 0.4:
            fill_color = self.COLOR_WARNING
        else:
            fill_color = self.COLOR_DANGER
        
        if fill_width > 0:
            cv2.rectangle(canvas, (bar_x, bar_y), 
                         (bar_x + fill_width, bar_y + bar_height),
                         fill_color, -1)
        
        # Percentage text
        vis_text = f"{vis_score * 100:.0f}%"
        cv2.putText(canvas, vis_text, (bar_x + bar_width // 2 - 30, bar_y + 22),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, self.COLOR_TEXT_PRIMARY, 2, cv2.LINE_AA)
        
        return y_offset + card_height + 30
    
    def _draw_alerts_section(self, canvas, alerts, y_offset):
        """Draw alerts section with top 2 alerts"""
        x_start = self.camera_width + 20
        panel_width = self.panel_width - 40
        
        # Section header
        header_text = "ALERTS" if not self.alerts_muted else "ALERTS (MUTED)"
        cv2.putText(canvas, header_text, (x_start, y_offset),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, self.COLOR_TEXT_PRIMARY, 2, cv2.LINE_AA)
        y_offset += 50
        
        # Show top 2 alerts
        display_alerts = alerts[:2] if alerts else []
        
        if not display_alerts:
            # No alerts - show safe status
            card_height = 80
            self._draw_rounded_rectangle(canvas, 
                                         (x_start, y_offset), 
                                         (x_start + panel_width, y_offset + card_height),
                                         self.COLOR_BG_CARD, -1, radius=15)
            
            cv2.putText(canvas, "ALL CLEAR", (x_start + 60, y_offset + 50),
                       cv2.FONT_HERSHEY_SIMPLEX, 1.2, self.COLOR_SAFE, 3, cv2.LINE_AA)
        else:
            for alert in display_alerts:
                priority = alert.get('priority', 'LOW')
                
                # Priority color
                if priority == 'HIGH':
                    border_color = self.COLOR_HIGH
                elif priority == 'MEDIUM':
                    border_color = self.COLOR_MEDIUM
                elif priority == 'LOW':
                    border_color = self.COLOR_LOW
                else:
                    border_color = self.COLOR_SAFE_PRIORITY
                
                # Alert card
                card_height = 120
                
                # Background
                self._draw_rounded_rectangle(canvas, 
                                             (x_start, y_offset), 
                                             (x_start + panel_width, y_offset + card_height),
                                             self.COLOR_BG_CARD, -1, radius=15)
                
                # Colored border
                self._draw_rounded_rectangle(canvas, 
                                             (x_start, y_offset), 
                                             (x_start + panel_width, y_offset + card_height),
                                             border_color, 3, radius=15)
                
                # Priority badge
                badge_text = priority
                cv2.putText(canvas, badge_text, (x_start + 15, y_offset + 30),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, border_color, 2, cv2.LINE_AA)
                
                # Alert title
                title = alert.get('alert_title', 'ALERT')
                if len(title) > 20:
                    title = title[:20] + "..."
                cv2.putText(canvas, title, (x_start + 15, y_offset + 65),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.7, self.COLOR_TEXT_PRIMARY, 2, cv2.LINE_AA)
                
                # Probability
                prob = alert.get('probability', '0%')
                cv2.putText(canvas, f"Risk: {prob}", (x_start + 15, y_offset + 95),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, self.COLOR_TEXT_SECONDARY, 2, cv2.LINE_AA)
                
                y_offset += card_height + 20
        
        return y_offset
    
    def _draw_info_panel(self, canvas, driver_state, features, alerts):
        """Draw right panel - information panel"""
        # Fill panel background
        canvas[0:self.height, self.camera_width:self.width] = self.COLOR_BG_PANEL
        
        y_offset = 50
        
        # Draw all sections
        y_offset = self._draw_driver_status(canvas, driver_state, y_offset)
        y_offset = self._draw_speed_gauge(canvas, features, y_offset)
        y_offset = self._draw_distance_indicator(canvas, features, y_offset)
        y_offset = self._draw_visibility_bar(canvas, features, y_offset)
        y_offset = self._draw_alerts_section(canvas, alerts, y_offset)
        
        # Footer
        footer_text = "Press 'q' to exit | 'm' to mute alerts"
        cv2.putText(canvas, footer_text, (self.camera_width + 20, self.height - 30),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, self.COLOR_TEXT_SECONDARY, 1, cv2.LINE_AA)
    
    def render(self, frame: np.ndarray, detections: List[Dict], 
               driver_state: Dict, features: Dict, alerts: List[Dict], 
               fps: float) -> np.ndarray:
        """
        Render complete infotainment dashboard
        
        Args:
            frame: Camera frame (BGR)
            detections: List of object detections
            driver_state: Driver monitoring state
            features: ADAS features
            alerts: List of formatted alerts
            fps: Current FPS
        
        Returns:
            Rendered dashboard canvas
        """
        # Create fresh canvas
        self.canvas = np.zeros((self.height, self.width, 3), dtype=np.uint8)
        self.canvas[:] = self.COLOR_BG_DARK
        
        # Draw camera view (left panel)
        self._draw_camera_view(self.canvas, frame, detections, features, alerts, fps)
        
        # Draw info panel (right panel)
        self._draw_info_panel(self.canvas, driver_state, features, alerts)
        
        return self.canvas
    
    def toggle_mute(self):
        """Toggle alert muting"""
        self.alerts_muted = not self.alerts_muted
        status = "MUTED" if self.alerts_muted else "UNMUTED"
        print(f"Alerts {status}")
    
    def is_muted(self) -> bool:
        """Check if alerts are muted"""
        return self.alerts_muted