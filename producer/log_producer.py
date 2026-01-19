"""
FortifAI - Log Producer Module
Generates synthetic log data and streams to Apache Kafka for testing and demonstration.
Simulates realistic microservices log patterns including normal operations and anomalies.
"""

import os
import json
import time
import random
import logging
import uuid
from datetime import datetime
from typing import Dict, Any, List, Optional
import threading

from kafka import KafkaProducer
from kafka.errors import KafkaError

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class LogGenerator:
    """Generates realistic synthetic log data for microservices."""

    # Service configurations
    SERVICES = [
        {"name": "api-gateway", "base_latency": 50, "error_rate": 0.02},
        {"name": "user-service", "base_latency": 30, "error_rate": 0.01},
        {"name": "order-service", "base_latency": 80, "error_rate": 0.03},
        {"name": "payment-service", "base_latency": 150, "error_rate": 0.05},
        {"name": "inventory-service", "base_latency": 40, "error_rate": 0.02},
        {"name": "notification-service", "base_latency": 20, "error_rate": 0.01},
        {"name": "analytics-service", "base_latency": 100, "error_rate": 0.02},
        {"name": "auth-service", "base_latency": 25, "error_rate": 0.02},
    ]

    # API endpoints per service
    ENDPOINTS = {
        "api-gateway": ["/api/v1/health", "/api/v1/route", "/api/v1/proxy"],
        "user-service": ["/users", "/users/{id}", "/users/profile", "/users/search"],
        "order-service": ["/orders", "/orders/{id}", "/orders/status", "/orders/history"],
        "payment-service": ["/payments", "/payments/process", "/payments/refund", "/payments/verify"],
        "inventory-service": ["/inventory", "/inventory/check", "/inventory/reserve", "/inventory/release"],
        "notification-service": ["/notify/email", "/notify/sms", "/notify/push", "/notify/webhook"],
        "analytics-service": ["/analytics/events", "/analytics/metrics", "/analytics/reports"],
        "auth-service": ["/auth/login", "/auth/logout", "/auth/refresh", "/auth/verify"],
    }

    # HTTP methods
    METHODS = ["GET", "POST", "PUT", "DELETE", "PATCH"]
    METHOD_WEIGHTS = [50, 25, 15, 5, 5]  # Weighted distribution

    # Log levels
    LOG_LEVELS = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
    NORMAL_LEVEL_WEIGHTS = [5, 80, 10, 4, 1]
    ANOMALY_LEVEL_WEIGHTS = [2, 20, 30, 35, 13]

    # Message templates
    INFO_MESSAGES = [
        "Request processed successfully",
        "Operation completed",
        "Cache hit for key: {key}",
        "Database query executed in {time}ms",
        "User authentication successful",
        "Session created for user {user_id}",
        "Resource fetched successfully",
        "Batch processing completed",
        "Scheduled task executed",
        "Health check passed",
    ]

    WARNING_MESSAGES = [
        "High latency detected: {latency}ms",
        "Rate limit approaching for client {client_id}",
        "Deprecated API version used",
        "Memory usage above 80%",
        "Connection pool running low",
        "Retry attempt {attempt} of 3",
        "Slow query detected: {query_time}ms",
        "Certificate expiring in {days} days",
    ]

    ERROR_MESSAGES = [
        "Database connection failed",
        "External service timeout",
        "Invalid request payload",
        "Authentication failed for user {user_id}",
        "Resource not found: {resource_id}",
        "Rate limit exceeded",
        "Internal server error",
        "Circuit breaker triggered",
        "Kafka producer error",
        "Cache miss and database timeout",
    ]

    CRITICAL_MESSAGES = [
        "Database cluster unreachable",
        "Out of memory error",
        "Disk space critically low",
        "Security breach detected",
        "Service crash detected",
        "Data corruption detected",
        "Payment processing system down",
    ]

    def __init__(self, anomaly_probability: float = 0.05):
        """Initialize the log generator."""
        self.anomaly_probability = anomaly_probability
        self.request_counter = 0
        self._anomaly_mode = False
        self._anomaly_start_time = None
        self._spike_multiplier = 1.0

    def _generate_ip(self) -> str:
        """Generate a random IP address."""
        return f"{random.randint(1, 255)}.{random.randint(0, 255)}.{random.randint(0, 255)}.{random.randint(1, 254)}"

    def _generate_user_id(self) -> str:
        """Generate a random user ID."""
        return f"user_{random.randint(10000, 99999)}"

    def _generate_request_id(self) -> str:
        """Generate a unique request ID."""
        return str(uuid.uuid4())

    def _select_weighted(self, items: List, weights: List[int]) -> Any:
        """Select an item based on weighted probability."""
        return random.choices(items, weights=weights, k=1)[0]

    def _should_generate_anomaly(self) -> bool:
        """Determine if an anomaly should be generated."""
        # Check for sustained anomaly mode (spike simulation)
        if self._anomaly_mode:
            if time.time() - self._anomaly_start_time > 30:  # 30 second spike
                self._anomaly_mode = False
                self._spike_multiplier = 1.0
            return True
        
        # Random anomaly probability
        if random.random() < self.anomaly_probability:
            # Occasionally trigger sustained anomaly mode
            if random.random() < 0.1:
                self._anomaly_mode = True
                self._anomaly_start_time = time.time()
                self._spike_multiplier = random.uniform(3.0, 10.0)
            return True
        
        return False

    def generate_log(self) -> Dict[str, Any]:
        """Generate a single log entry."""
        self.request_counter += 1
        
        # Select service
        service = random.choice(self.SERVICES)
        service_name = service["name"]
        
        # Determine if this is an anomaly
        is_anomaly = self._should_generate_anomaly()
        
        # Select log level based on anomaly status
        if is_anomaly:
            log_level = self._select_weighted(self.LOG_LEVELS, self.ANOMALY_LEVEL_WEIGHTS)
        else:
            log_level = self._select_weighted(self.LOG_LEVELS, self.NORMAL_LEVEL_WEIGHTS)
        
        # Generate response time (with anomaly patterns)
        base_latency = service["base_latency"]
        if is_anomaly and log_level in ["ERROR", "CRITICAL"]:
            # Timing anomaly - extremely high latency
            response_time = base_latency * random.uniform(5.0, 20.0) * self._spike_multiplier
        elif is_anomaly:
            # Moderate latency increase
            response_time = base_latency * random.uniform(2.0, 5.0)
        else:
            # Normal latency with some variance
            response_time = base_latency * random.uniform(0.5, 2.0)
        
        # Generate status code
        if log_level == "CRITICAL":
            status_code = random.choice([500, 502, 503, 504])
        elif log_level == "ERROR":
            status_code = random.choice([400, 401, 403, 404, 500, 502])
        elif log_level == "WARNING":
            status_code = random.choice([200, 201, 400, 408, 429])
        else:
            status_code = random.choice([200, 201, 204])
        
        # Generate message based on log level
        if log_level == "CRITICAL":
            message = random.choice(self.CRITICAL_MESSAGES)
        elif log_level == "ERROR":
            message = random.choice(self.ERROR_MESSAGES).format(
                user_id=self._generate_user_id(),
                resource_id=str(uuid.uuid4())[:8]
            )
        elif log_level == "WARNING":
            message = random.choice(self.WARNING_MESSAGES).format(
                latency=int(response_time),
                client_id=f"client_{random.randint(100, 999)}",
                attempt=random.randint(1, 3),
                query_time=int(response_time * 0.8),
                days=random.randint(1, 30)
            )
        else:
            message = random.choice(self.INFO_MESSAGES).format(
                key=f"cache_key_{random.randint(1000, 9999)}",
                time=int(response_time * 0.5),
                user_id=self._generate_user_id()
            )
        
        # Build log entry
        log_entry = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "service_name": service_name,
            "log_level": log_level,
            "message": message,
            "source_ip": self._generate_ip(),
            "request_id": self._generate_request_id(),
            "response_time_ms": round(response_time, 2),
            "status_code": status_code,
            "user_id": self._generate_user_id() if random.random() > 0.3 else None,
            "endpoint": random.choice(self.ENDPOINTS.get(service_name, ["/"])),
            "method": self._select_weighted(self.METHODS, self.METHOD_WEIGHTS),
            "payload_size": random.randint(100, 50000),
            "metadata": {
                "request_number": self.request_counter,
                "is_synthetic": True,
                "anomaly_injected": is_anomaly,
                "spike_multiplier": self._spike_multiplier if is_anomaly else 1.0
            }
        }
        
        return log_entry


class KafkaLogProducer:
    """Produces log messages to Apache Kafka."""

    def __init__(
        self,
        bootstrap_servers: str = None,
        topic: str = None,
        client_id: str = "fortifai-log-producer"
    ):
        """Initialize Kafka producer."""
        self.bootstrap_servers = bootstrap_servers or os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:29092")
        self.topic = topic or os.getenv("KAFKA_TOPIC", "logs")
        self.client_id = client_id
        
        self.producer = None
        self.log_generator = LogGenerator()
        self._running = False
        self._stats = {
            "messages_sent": 0,
            "errors": 0,
            "last_send_time": None
        }

    def _create_producer(self) -> KafkaProducer:
        """Create Kafka producer with retry logic."""
        max_retries = 10
        retry_interval = 5
        
        for attempt in range(max_retries):
            try:
                producer = KafkaProducer(
                    bootstrap_servers=self.bootstrap_servers.split(","),
                    client_id=self.client_id,
                    value_serializer=lambda v: json.dumps(v).encode('utf-8'),
                    key_serializer=lambda k: k.encode('utf-8') if k else None,
                    acks='all',
                    retries=3,
                    retry_backoff_ms=1000,
                    max_in_flight_requests_per_connection=5,
                    compression_type='gzip',
                    linger_ms=10,
                    batch_size=16384
                )
                logger.info(f"Kafka producer connected to {self.bootstrap_servers}")
                return producer
            except KafkaError as e:
                logger.warning(f"Failed to connect to Kafka (attempt {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    time.sleep(retry_interval)
                else:
                    raise

    def _on_send_success(self, record_metadata):
        """Callback for successful message delivery."""
        self._stats["messages_sent"] += 1
        self._stats["last_send_time"] = datetime.utcnow()
        if self._stats["messages_sent"] % 100 == 0:
            logger.info(f"Messages sent: {self._stats['messages_sent']}")

    def _on_send_error(self, exception):
        """Callback for failed message delivery."""
        self._stats["errors"] += 1
        logger.error(f"Failed to send message: {exception}")

    def send_log(self, log_data: Dict[str, Any]) -> bool:
        """Send a single log message to Kafka."""
        try:
            # Use service name as partition key for ordering
            key = log_data.get("service_name", "unknown")
            
            future = self.producer.send(
                self.topic,
                key=key,
                value=log_data
            )
            future.add_callback(self._on_send_success)
            future.add_errback(self._on_send_error)
            return True
        except Exception as e:
            logger.error(f"Error sending log: {e}")
            self._stats["errors"] += 1
            return False

    def start(self, interval: float = None):
        """Start producing logs at specified interval."""
        interval = interval or float(os.getenv("LOG_INTERVAL", 0.5))
        
        self.producer = self._create_producer()
        self._running = True
        
        logger.info(f"Starting log production to topic '{self.topic}' with interval {interval}s")
        
        try:
            while self._running:
                # Generate and send log
                log_data = self.log_generator.generate_log()
                self.send_log(log_data)
                
                # Variable delay to simulate realistic traffic patterns
                jitter = random.uniform(0.8, 1.2)
                time.sleep(interval * jitter)
                
        except KeyboardInterrupt:
            logger.info("Received shutdown signal")
        finally:
            self.stop()

    def start_burst_mode(self, burst_size: int = 100, burst_interval: float = 0.01):
        """Generate a burst of logs (for testing spike detection)."""
        logger.info(f"Generating burst of {burst_size} logs")
        
        # Temporarily increase anomaly probability
        original_prob = self.log_generator.anomaly_probability
        self.log_generator.anomaly_probability = 0.3
        self.log_generator._anomaly_mode = True
        self.log_generator._anomaly_start_time = time.time()
        self.log_generator._spike_multiplier = 5.0
        
        for _ in range(burst_size):
            log_data = self.log_generator.generate_log()
            self.send_log(log_data)
            time.sleep(burst_interval)
        
        # Restore original settings
        self.log_generator.anomaly_probability = original_prob
        self.log_generator._anomaly_mode = False
        self.log_generator._spike_multiplier = 1.0
        
        self.producer.flush()
        logger.info(f"Burst complete: {burst_size} logs sent")

    def stop(self):
        """Stop the producer gracefully."""
        self._running = False
        if self.producer:
            self.producer.flush()
            self.producer.close()
            logger.info(f"Producer stopped. Total messages sent: {self._stats['messages_sent']}, Errors: {self._stats['errors']}")

    def get_stats(self) -> Dict[str, Any]:
        """Get producer statistics."""
        return self._stats.copy()


def main():
    """Main entry point for the log producer."""
    logger.info("=" * 60)
    logger.info("FortifAI Log Producer Starting")
    logger.info("=" * 60)
    
    producer = KafkaLogProducer()
    
    try:
        producer.start()
    except Exception as e:
        logger.error(f"Producer error: {e}")
        raise


if __name__ == "__main__":
    main()
