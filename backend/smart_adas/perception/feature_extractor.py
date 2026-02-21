"""
Feature Extraction Layer for ADAS System
Extracts safety features from YOLO detections and video frames
"""

import numpy as np
import cv2
from typing import List, Dict
from collections import deque


class FeatureExtractor:
    """Extract ADAS features using mathematical heuristics"""

    # Camera & vehicle assumptions
    FOCAL_LENGTH = 800
    REAL_CAR_WIDTH = 1.8  # meters

    # Safety thresholds
    SAFE_DISTANCE = 30.0
    TAILGATE_DISTANCE = 15.0

    def __init__(
        self,
        frame_buffer_size: int = 10,
        brake_threshold: float = 0.3,
        fps: float = 30.0
    ):
        self.frame_buffer_size = frame_buffer_size
        self.brake_threshold = brake_threshold
        self.fps = fps

        self.prev_detections = deque(maxlen=frame_buffer_size)
        self.prev_frames = deque(maxlen=frame_buffer_size)
        self.prev_speeds = deque(maxlen=frame_buffer_size)

    # ---------------------------------------------------
    # Distance Estimation
    # ---------------------------------------------------
    def estimate_distance(self, bbox_width: int) -> float:
        if bbox_width <= 0:
            return float("inf")

        distance = (self.REAL_CAR_WIDTH * self.FOCAL_LENGTH) / bbox_width
        return max(0.0, distance)

    # ---------------------------------------------------
    # Speed Estimation (NO CLAMP HERE – critical fix)
    # ---------------------------------------------------
    def estimate_speed(
        self,
        current_bbox: List[int],
        prev_bbox: List[int],
        time_delta: float
    ) -> float:

        if time_delta <= 0:
            return 0.0

        curr_center_y = (current_bbox[1] + current_bbox[3]) / 2
        prev_center_y = (prev_bbox[1] + prev_bbox[3]) / 2

        curr_height = current_bbox[3] - current_bbox[1]
        prev_height = prev_bbox[3] - prev_bbox[1]

        vertical_movement = curr_center_y - prev_center_y
        size_ratio = curr_height / prev_height if prev_height > 0 else 1.0

        pixel_velocity = (size_ratio - 1.0) * 1000 + vertical_movement
        speed = pixel_velocity * 3.6 * time_delta

        return speed

    # ---------------------------------------------------
    # IoU Calculation
    # ---------------------------------------------------
    def calculate_iou(self, bbox1, bbox2) -> float:
        x1_min, y1_min, x1_max, y1_max = bbox1
        x2_min, y2_min, x2_max, y2_max = bbox2

        inter_x_min = max(x1_min, x2_min)
        inter_y_min = max(y1_min, y2_min)
        inter_x_max = min(x1_max, x2_max)
        inter_y_max = min(y1_max, y2_max)

        if inter_x_max <= inter_x_min or inter_y_max <= inter_y_min:
            return 0.0

        inter_area = (inter_x_max - inter_x_min) * (inter_y_max - inter_y_min)
        union_area = (
            (x1_max - x1_min) * (y1_max - y1_min)
            + (x2_max - x2_min) * (y2_max - y2_min)
            - inter_area
        )

        return inter_area / union_area if union_area > 0 else 0.0

    def match_detections(self, current, previous):
        matches = []
        iou_threshold = 0.3

        for curr in current:
            best_iou = 0.0
            best_prev = None

            for prev in previous:
                iou = self.calculate_iou(
                    curr["bounding_box"], prev["bounding_box"]
                )
                if iou > best_iou and iou > iou_threshold:
                    best_iou = iou
                    best_prev = prev

            if best_prev:
                matches.append((curr, best_prev))

        return matches

    # ---------------------------------------------------
    # Event Detection
    # ---------------------------------------------------
    def detect_sudden_brake(self, speeds) -> bool:
        if len(speeds) < 3:
            return False

        recent = list(speeds)[-3:]
        delta = recent[0] - recent[-1]

        return delta > self.brake_threshold * abs(recent[0])

    def detect_tailgating(self, distance: float) -> bool:
        return distance < self.TAILGATE_DISTANCE

    def detect_unsafe_lane_change(self, detections, frame_width: int) -> bool:
        left = frame_width * 0.33
        right = frame_width * 0.67

        for det in detections:
            if det["label"] not in ["car", "truck", "bus", "motorcycle"]:
                continue

            cx = (det["bounding_box"][0] + det["bounding_box"][2]) / 2
            if cx < left or cx > right:
                return True

        return False

    # ---------------------------------------------------
    # Visibility Estimation
    # ---------------------------------------------------
    def calculate_visibility_score(self, frame) -> float:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        brightness = np.mean(gray) / 255.0
        contrast = np.std(gray) / 128.0

        edges = cv2.Canny(gray, 50, 150)
        sharpness = np.sum(edges > 0) / edges.size

        score = (
            (1 - abs(brightness - 0.5) * 2) * 0.4
            + min(contrast, 1.0) * 0.3
            + min(sharpness * 10, 1.0) * 0.3
        )

        return max(0.0, min(1.0, score))

    # ---------------------------------------------------
    # MAIN FEATURE EXTRACTION
    # ---------------------------------------------------
    def extract_features(self, frame, detections) -> Dict:
        features = {
            "speed_estimate": 0.0,
            "distance_estimate": float("inf"),
            "sudden_brake": False,
            "tailgating": False,
            "unsafe_lane_change": False,
            "visibility_score": 0.0,
        }

        h, w = frame.shape[:2]
        time_delta = 1.0 / self.fps

        features["visibility_score"] = self.calculate_visibility_score(frame)

        vehicles = [
            d for d in detections
            if d["label"] in ["car", "truck", "bus", "motorcycle"]
        ]

        if vehicles:
            closest = max(
                vehicles,
                key=lambda d: d["bounding_box"][2] - d["bounding_box"][0],
            )

            bbox_width = (
                closest["bounding_box"][2] - closest["bounding_box"][0]
            )
            features["distance_estimate"] = self.estimate_distance(bbox_width)

            if self.prev_detections:
                matches = self.match_detections(
                    vehicles, self.prev_detections[-1]
                )

                speeds = [
                    self.estimate_speed(
                        curr["bounding_box"],
                        prev["bounding_box"],
                        time_delta,
                    )
                    for curr, prev in matches
                ]

                if speeds:
                    speed = max(speeds)

                    # ✅ FINAL CLAMP (ONLY PLACE IT SHOULD EXIST)
                    speed = max(0.0, speed)

                    self.prev_speeds.append(speed)
                    features["speed_estimate"] = round(speed, 2)
                    features["sudden_brake"] = self.detect_sudden_brake(
                        self.prev_speeds
                    )

            features["tailgating"] = self.detect_tailgating(
                features["distance_estimate"]
            )
            features["unsafe_lane_change"] = self.detect_unsafe_lane_change(
                vehicles, w
            )

        self.prev_detections.append(detections)
        self.prev_frames.append(frame)

        return features

    # ---------------------------------------------------
    # RESET
    # ---------------------------------------------------
    def reset(self):
        self.prev_detections.clear()
        self.prev_frames.clear()
        self.prev_speeds.clear()
