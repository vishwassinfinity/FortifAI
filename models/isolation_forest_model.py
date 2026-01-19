"""
FortifAI - Isolation Forest Anomaly Detection Model
Implements machine learning-based anomaly detection for log data using Isolation Forest algorithm.
"""

import os
import logging
import pickle
from datetime import datetime
from typing import Dict, Any, List, Tuple, Optional
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler, LabelEncoder
import joblib

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class LogFeatureExtractor:
    """Extracts numerical features from log data for ML processing."""

    # Log level encoding
    LOG_LEVEL_MAP = {
        'DEBUG': 0,
        'INFO': 1,
        'WARNING': 2,
        'ERROR': 3,
        'CRITICAL': 4
    }

    # HTTP method encoding
    METHOD_MAP = {
        'GET': 0,
        'POST': 1,
        'PUT': 2,
        'DELETE': 3,
        'PATCH': 4,
        'OPTIONS': 5,
        'HEAD': 6
    }

    def __init__(self):
        """Initialize the feature extractor."""
        self.service_encoder = LabelEncoder()
        self.endpoint_encoder = LabelEncoder()
        self._fitted = False
        self._service_classes = []
        self._endpoint_classes = []

    def fit(self, logs: List[Dict[str, Any]]) -> 'LogFeatureExtractor':
        """Fit the encoders on log data."""
        services = list(set(log.get('service_name', 'unknown') for log in logs))
        endpoints = list(set(log.get('endpoint', '/') for log in logs))
        
        self.service_encoder.fit(services + ['unknown'])
        self.endpoint_encoder.fit(endpoints + ['/'])
        
        self._service_classes = list(self.service_encoder.classes_)
        self._endpoint_classes = list(self.endpoint_encoder.classes_)
        self._fitted = True
        
        return self

    def _safe_encode_service(self, service: str) -> int:
        """Safely encode service name."""
        if service in self._service_classes:
            return self.service_encoder.transform([service])[0]
        return self.service_encoder.transform(['unknown'])[0]

    def _safe_encode_endpoint(self, endpoint: str) -> int:
        """Safely encode endpoint."""
        if endpoint in self._endpoint_classes:
            return self.endpoint_encoder.transform([endpoint])[0]
        return self.endpoint_encoder.transform(['/'])[0]

    def extract_features(self, log: Dict[str, Any]) -> np.ndarray:
        """Extract feature vector from a single log entry."""
        # Parse timestamp
        timestamp_str = log.get('timestamp', datetime.utcnow().isoformat())
        if isinstance(timestamp_str, str):
            try:
                timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
            except:
                timestamp = datetime.utcnow()
        else:
            timestamp = timestamp_str
        
        # Extract time-based features
        hour_of_day = timestamp.hour
        day_of_week = timestamp.weekday()
        minute_of_hour = timestamp.minute
        
        # Cyclical encoding for time features
        hour_sin = np.sin(2 * np.pi * hour_of_day / 24)
        hour_cos = np.cos(2 * np.pi * hour_of_day / 24)
        day_sin = np.sin(2 * np.pi * day_of_week / 7)
        day_cos = np.cos(2 * np.pi * day_of_week / 7)
        
        # Log level encoding
        log_level = log.get('log_level', 'INFO')
        log_level_encoded = self.LOG_LEVEL_MAP.get(log_level, 1)
        
        # Response time (handle None/missing)
        response_time = log.get('response_time_ms')
        if response_time is None:
            response_time = 0.0
        
        # Status code features
        status_code = log.get('status_code', 200)
        is_success = 1 if 200 <= status_code < 300 else 0
        is_client_error = 1 if 400 <= status_code < 500 else 0
        is_server_error = 1 if status_code >= 500 else 0
        
        # HTTP method encoding
        method = log.get('method', 'GET')
        method_encoded = self.METHOD_MAP.get(method, 0)
        
        # Payload size
        payload_size = log.get('payload_size', 0) or 0
        
        # Service and endpoint encoding
        service_encoded = self._safe_encode_service(log.get('service_name', 'unknown'))
        endpoint_encoded = self._safe_encode_endpoint(log.get('endpoint', '/'))
        
        # Build feature vector
        features = np.array([
            response_time,                    # Response latency
            log_level_encoded,                # Log severity
            status_code,                      # HTTP status
            is_success,                       # Success flag
            is_client_error,                  # Client error flag
            is_server_error,                  # Server error flag
            method_encoded,                   # HTTP method
            payload_size,                     # Request/response size
            service_encoded,                  # Service identifier
            endpoint_encoded,                 # Endpoint identifier
            hour_sin,                         # Hour of day (sin component)
            hour_cos,                         # Hour of day (cos component)
            day_sin,                          # Day of week (sin component)
            day_cos,                          # Day of week (cos component)
            minute_of_hour,                   # Minute within hour
        ], dtype=np.float64)
        
        return features

    def extract_features_batch(self, logs: List[Dict[str, Any]]) -> np.ndarray:
        """Extract features from multiple logs."""
        if not logs:
            return np.array([])
        
        features = [self.extract_features(log) for log in logs]
        return np.array(features)

    def get_feature_names(self) -> List[str]:
        """Get names of extracted features."""
        return [
            'response_time_ms',
            'log_level',
            'status_code',
            'is_success',
            'is_client_error',
            'is_server_error',
            'method',
            'payload_size',
            'service',
            'endpoint',
            'hour_sin',
            'hour_cos',
            'day_sin',
            'day_cos',
            'minute_of_hour'
        ]


class IsolationForestAnomalyDetector:
    """Isolation Forest-based anomaly detection for log data."""

    ANOMALY_TYPES = {
        'response_time': 'TIMING_ANOMALY',
        'log_level': 'PATTERN_ANOMALY',
        'status_code': 'PATTERN_ANOMALY',
        'frequency': 'FREQUENCY_ANOMALY',
        'rare_message': 'RARE_MESSAGE',
        'spike': 'SPIKE'
    }

    def __init__(
        self,
        contamination: float = 0.1,
        n_estimators: int = 100,
        max_samples: str = 'auto',
        random_state: int = 42,
        model_version: str = '1.0.0'
    ):
        """Initialize the anomaly detector."""
        self.contamination = contamination
        self.n_estimators = n_estimators
        self.max_samples = max_samples
        self.random_state = random_state
        self.model_version = model_version
        
        self.model = IsolationForest(
            contamination=contamination,
            n_estimators=n_estimators,
            max_samples=max_samples,
            random_state=random_state,
            n_jobs=-1,
            warm_start=False
        )
        
        self.scaler = StandardScaler()
        self.feature_extractor = LogFeatureExtractor()
        self._is_fitted = False
        self._training_stats = {}

    def fit(self, logs: List[Dict[str, Any]]) -> 'IsolationForestAnomalyDetector':
        """Train the anomaly detection model on historical logs."""
        if len(logs) < 10:
            logger.warning("Insufficient data for training. Need at least 10 samples.")
            return self
        
        logger.info(f"Training Isolation Forest on {len(logs)} samples")
        
        # Fit feature extractor
        self.feature_extractor.fit(logs)
        
        # Extract features
        features = self.feature_extractor.extract_features_batch(logs)
        
        # Fit scaler and transform
        features_scaled = self.scaler.fit_transform(features)
        
        # Fit isolation forest
        self.model.fit(features_scaled)
        
        # Calculate training statistics
        scores = self.model.decision_function(features_scaled)
        self._training_stats = {
            'n_samples': len(logs),
            'n_features': features.shape[1],
            'mean_score': float(np.mean(scores)),
            'std_score': float(np.std(scores)),
            'min_score': float(np.min(scores)),
            'max_score': float(np.max(scores)),
            'trained_at': datetime.utcnow().isoformat()
        }
        
        self._is_fitted = True
        logger.info(f"Model trained. Training stats: {self._training_stats}")
        
        return self

    def predict(self, log: Dict[str, Any]) -> Dict[str, Any]:
        """Predict if a single log entry is an anomaly."""
        if not self._is_fitted:
            # Return default prediction if model is not fitted
            return {
                'is_anomaly': False,
                'anomaly_score': 0.0,
                'anomaly_type': None,
                'severity': 'LOW',
                'description': 'Model not yet trained',
                'feature_values': {}
            }
        
        # Extract and scale features
        features = self.feature_extractor.extract_features(log)
        features_scaled = self.scaler.transform(features.reshape(1, -1))
        
        # Get prediction and score
        prediction = self.model.predict(features_scaled)[0]
        anomaly_score = -self.model.decision_function(features_scaled)[0]  # Higher score = more anomalous
        
        # Normalize score to 0-1 range
        normalized_score = self._normalize_score(anomaly_score)
        
        is_anomaly = prediction == -1
        
        # Determine anomaly type and severity
        anomaly_type = None
        description = None
        severity = 'LOW'
        
        if is_anomaly:
            anomaly_type, description = self._classify_anomaly(log, features, normalized_score)
            severity = self._calculate_severity(normalized_score, log)
        
        # Build feature values dict
        feature_names = self.feature_extractor.get_feature_names()
        feature_values = dict(zip(feature_names, features.tolist()))
        
        return {
            'is_anomaly': is_anomaly,
            'anomaly_score': float(normalized_score),
            'anomaly_type': anomaly_type,
            'severity': severity,
            'description': description,
            'feature_values': feature_values,
            'model_version': self.model_version
        }

    def predict_batch(self, logs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Predict anomalies for multiple log entries."""
        return [self.predict(log) for log in logs]

    def _normalize_score(self, score: float) -> float:
        """Normalize anomaly score to 0-1 range."""
        # Use training stats for normalization
        if self._training_stats:
            mean_score = self._training_stats.get('mean_score', 0)
            std_score = self._training_stats.get('std_score', 1)
            
            # Z-score normalization then sigmoid
            z_score = (score - mean_score) / (std_score + 1e-6)
            normalized = 1 / (1 + np.exp(-z_score))
            return float(np.clip(normalized, 0, 1))
        
        return float(np.clip(score, 0, 1))

    def _classify_anomaly(
        self,
        log: Dict[str, Any],
        features: np.ndarray,
        score: float
    ) -> Tuple[str, str]:
        """Classify the type of anomaly detected."""
        response_time = log.get('response_time_ms', 0) or 0
        log_level = log.get('log_level', 'INFO')
        status_code = log.get('status_code', 200)
        
        # Check for timing anomaly (high latency)
        if response_time > 500:  # > 500ms is suspicious
            return 'TIMING_ANOMALY', f"Abnormally high response time: {response_time}ms"
        
        # Check for error pattern
        if log_level in ['ERROR', 'CRITICAL']:
            return 'PATTERN_ANOMALY', f"Error-level log detected: {log_level}"
        
        # Check for server errors
        if status_code >= 500:
            return 'PATTERN_ANOMALY', f"Server error detected: {status_code}"
        
        # Check for rare status codes
        if status_code in [418, 451, 503, 504]:
            return 'RARE_MESSAGE', f"Unusual status code: {status_code}"
        
        # Default to frequency anomaly if score is high
        if score > 0.7:
            return 'SPIKE', f"Unusual log pattern detected with score: {score:.2f}"
        
        return 'FREQUENCY_ANOMALY', f"Statistical anomaly detected with score: {score:.2f}"

    def _calculate_severity(self, score: float, log: Dict[str, Any]) -> str:
        """Calculate severity level based on score and log properties."""
        log_level = log.get('log_level', 'INFO')
        status_code = log.get('status_code', 200)
        
        # Critical conditions
        if log_level == 'CRITICAL' or status_code >= 500:
            return 'CRITICAL'
        
        # High severity
        if score > 0.8 or log_level == 'ERROR':
            return 'HIGH'
        
        # Medium severity
        if score > 0.6 or log_level == 'WARNING':
            return 'MEDIUM'
        
        # Low severity
        return 'LOW'

    def save_model(self, path: str) -> None:
        """Save the trained model to disk."""
        model_data = {
            'model': self.model,
            'scaler': self.scaler,
            'feature_extractor': self.feature_extractor,
            'training_stats': self._training_stats,
            'model_version': self.model_version,
            'contamination': self.contamination,
            'is_fitted': self._is_fitted
        }
        
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(model_data, path)
        logger.info(f"Model saved to {path}")

    def load_model(self, path: str) -> 'IsolationForestAnomalyDetector':
        """Load a trained model from disk."""
        model_data = joblib.load(path)
        
        self.model = model_data['model']
        self.scaler = model_data['scaler']
        self.feature_extractor = model_data['feature_extractor']
        self._training_stats = model_data['training_stats']
        self.model_version = model_data['model_version']
        self.contamination = model_data['contamination']
        self._is_fitted = model_data['is_fitted']
        
        logger.info(f"Model loaded from {path}, version: {self.model_version}")
        return self

    def get_model_info(self) -> Dict[str, Any]:
        """Get model information and statistics."""
        return {
            'model_version': self.model_version,
            'is_fitted': self._is_fitted,
            'contamination': self.contamination,
            'n_estimators': self.n_estimators,
            'training_stats': self._training_stats,
            'feature_names': self.feature_extractor.get_feature_names()
        }


class OnlineAnomalyDetector(IsolationForestAnomalyDetector):
    """Online learning variant that can incrementally update the model."""

    def __init__(
        self,
        contamination: float = 0.1,
        n_estimators: int = 100,
        buffer_size: int = 1000,
        retrain_threshold: int = 500,
        **kwargs
    ):
        """Initialize online anomaly detector."""
        super().__init__(contamination=contamination, n_estimators=n_estimators, **kwargs)
        
        self.buffer_size = buffer_size
        self.retrain_threshold = retrain_threshold
        self._buffer: List[Dict[str, Any]] = []
        self._samples_since_retrain = 0

    def add_sample(self, log: Dict[str, Any]) -> Dict[str, Any]:
        """Add a sample and potentially trigger retraining."""
        # Get prediction first
        prediction = self.predict(log)
        
        # Add to buffer
        self._buffer.append(log)
        if len(self._buffer) > self.buffer_size:
            self._buffer.pop(0)
        
        self._samples_since_retrain += 1
        
        # Check if retraining is needed
        if self._samples_since_retrain >= self.retrain_threshold and len(self._buffer) >= 100:
            logger.info(f"Retraining model with {len(self._buffer)} samples")
            self.fit(self._buffer)
            self._samples_since_retrain = 0
        
        return prediction

    def force_retrain(self) -> None:
        """Force model retraining with current buffer."""
        if len(self._buffer) >= 10:
            self.fit(self._buffer)
            self._samples_since_retrain = 0
