"""
FortifAI - Configuration Module
Centralized configuration management for all services.
"""

import os
from dataclasses import dataclass, field
from typing import Dict, Any, Optional
import json


@dataclass
class KafkaConfig:
    """Kafka configuration settings."""
    bootstrap_servers: str = field(default_factory=lambda: os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:29092"))
    topic: str = field(default_factory=lambda: os.getenv("KAFKA_TOPIC", "logs"))
    group_id: str = field(default_factory=lambda: os.getenv("KAFKA_GROUP_ID", "anomaly-detector-group"))
    auto_offset_reset: str = "latest"
    enable_auto_commit: bool = True
    auto_commit_interval_ms: int = 5000
    session_timeout_ms: int = 30000
    heartbeat_interval_ms: int = 10000
    max_poll_interval_ms: int = 300000
    max_poll_records: int = 500


@dataclass
class PostgresConfig:
    """PostgreSQL configuration settings."""
    host: str = field(default_factory=lambda: os.getenv("POSTGRES_HOST", "localhost"))
    port: int = field(default_factory=lambda: int(os.getenv("POSTGRES_PORT", 5432)))
    user: str = field(default_factory=lambda: os.getenv("POSTGRES_USER", "fortifai"))
    password: str = field(default_factory=lambda: os.getenv("POSTGRES_PASSWORD", "fortifai_secret_2024"))
    database: str = field(default_factory=lambda: os.getenv("POSTGRES_DB", "log_monitoring"))
    min_connections: int = 1
    max_connections: int = 10


@dataclass
class AnomalyDetectionConfig:
    """Anomaly detection model configuration."""
    contamination: float = field(default_factory=lambda: float(os.getenv("ANOMALY_CONTAMINATION", 0.1)))
    n_estimators: int = 100
    max_samples: str = "auto"
    random_state: int = 42
    model_version: str = "1.0.0"
    buffer_size: int = 5000
    retrain_threshold: int = 1000


@dataclass
class ProducerConfig:
    """Log producer configuration."""
    log_interval: float = field(default_factory=lambda: float(os.getenv("LOG_INTERVAL", 0.5)))
    anomaly_probability: float = 0.05
    services: list = field(default_factory=lambda: [
        {"name": "api-gateway", "base_latency": 50, "error_rate": 0.02},
        {"name": "user-service", "base_latency": 30, "error_rate": 0.01},
        {"name": "order-service", "base_latency": 80, "error_rate": 0.03},
        {"name": "payment-service", "base_latency": 150, "error_rate": 0.05},
        {"name": "inventory-service", "base_latency": 40, "error_rate": 0.02},
        {"name": "notification-service", "base_latency": 20, "error_rate": 0.01},
        {"name": "analytics-service", "base_latency": 100, "error_rate": 0.02},
        {"name": "auth-service", "base_latency": 25, "error_rate": 0.02},
    ])


@dataclass
class ConsumerConfig:
    """Log consumer configuration."""
    batch_size: int = field(default_factory=lambda: int(os.getenv("BATCH_SIZE", 100)))
    batch_timeout: float = 5.0
    processing_threads: int = 4


@dataclass
class DashboardConfig:
    """Dashboard configuration."""
    refresh_interval: int = 30
    default_time_range: int = 24
    max_log_display: int = 100
    max_anomaly_display: int = 50


@dataclass
class AlertConfig:
    """Alerting configuration."""
    severity_thresholds: Dict[str, float] = field(default_factory=lambda: {
        "critical": 0.9,
        "high": 0.7,
        "medium": 0.5,
        "low": 0.3
    })
    enable_email: bool = False
    enable_slack: bool = False
    email_recipients: list = field(default_factory=list)
    slack_webhook: Optional[str] = None


class Config:
    """Main configuration class aggregating all configs."""
    
    def __init__(self):
        self.kafka = KafkaConfig()
        self.postgres = PostgresConfig()
        self.anomaly_detection = AnomalyDetectionConfig()
        self.producer = ProducerConfig()
        self.consumer = ConsumerConfig()
        self.dashboard = DashboardConfig()
        self.alert = AlertConfig()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary."""
        return {
            "kafka": {
                "bootstrap_servers": self.kafka.bootstrap_servers,
                "topic": self.kafka.topic,
                "group_id": self.kafka.group_id
            },
            "postgres": {
                "host": self.postgres.host,
                "port": self.postgres.port,
                "database": self.postgres.database
            },
            "anomaly_detection": {
                "contamination": self.anomaly_detection.contamination,
                "n_estimators": self.anomaly_detection.n_estimators,
                "model_version": self.anomaly_detection.model_version
            },
            "producer": {
                "log_interval": self.producer.log_interval,
                "anomaly_probability": self.producer.anomaly_probability
            },
            "consumer": {
                "batch_size": self.consumer.batch_size,
                "batch_timeout": self.consumer.batch_timeout
            },
            "dashboard": {
                "refresh_interval": self.dashboard.refresh_interval,
                "default_time_range": self.dashboard.default_time_range
            }
        }
    
    def __repr__(self) -> str:
        return json.dumps(self.to_dict(), indent=2)


# Global configuration instance
config = Config()
