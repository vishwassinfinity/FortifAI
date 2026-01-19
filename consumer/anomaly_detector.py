"""
FortifAI - Anomaly Detection Consumer
Consumes logs from Kafka, runs anomaly detection, and stores results in PostgreSQL.
"""

import os
import sys
import json
import logging
import time
import signal
from datetime import datetime
from typing import Dict, Any, List, Optional
from threading import Thread, Event
import queue

from kafka import KafkaConsumer
from kafka.errors import KafkaError

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.isolation_forest_model import OnlineAnomalyDetector
from database.db_handler import DatabaseHandler

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class AnomalyDetectionConsumer:
    """
    Kafka consumer that processes logs through anomaly detection pipeline.
    
    Features:
    - Real-time log consumption from Kafka
    - Isolation Forest-based anomaly detection
    - Batch processing for efficiency
    - PostgreSQL storage for logs and anomalies
    - Automatic model retraining
    """

    def __init__(
        self,
        kafka_servers: str = None,
        kafka_topic: str = None,
        group_id: str = None,
        batch_size: int = 100,
        batch_timeout: float = 5.0,
        contamination: float = 0.1
    ):
        """Initialize the anomaly detection consumer."""
        # Kafka configuration
        self.kafka_servers = kafka_servers or os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:29092")
        self.kafka_topic = kafka_topic or os.getenv("KAFKA_TOPIC", "logs")
        self.group_id = group_id or os.getenv("KAFKA_GROUP_ID", "anomaly-detector-group")
        
        # Processing configuration
        self.batch_size = int(os.getenv("BATCH_SIZE", batch_size))
        self.batch_timeout = batch_timeout
        
        # Components
        self.consumer: Optional[KafkaConsumer] = None
        self.db_handler: Optional[DatabaseHandler] = None
        self.anomaly_detector: Optional[OnlineAnomalyDetector] = None
        
        # State
        self._running = False
        self._shutdown_event = Event()
        self._log_buffer: List[Dict[str, Any]] = []
        self._last_batch_time = time.time()
        
        # Statistics
        self._stats = {
            'messages_processed': 0,
            'anomalies_detected': 0,
            'errors': 0,
            'batches_processed': 0,
            'start_time': None
        }
        
        # Model configuration
        self.contamination = float(os.getenv("ANOMALY_CONTAMINATION", contamination))
        
        # Initialize components
        self._initialize_components()

    def _initialize_components(self):
        """Initialize Kafka consumer, database, and ML model."""
        # Initialize database handler
        try:
            self.db_handler = DatabaseHandler()
            logger.info("Database handler initialized")
        except Exception as e:
            logger.error(f"Failed to initialize database: {e}")
            raise
        
        # Initialize anomaly detector
        self.anomaly_detector = OnlineAnomalyDetector(
            contamination=self.contamination,
            n_estimators=100,
            buffer_size=5000,
            retrain_threshold=1000
        )
        logger.info("Anomaly detector initialized")
        
        # Try to load existing model or train with initial data
        self._initialize_model()

    def _initialize_model(self):
        """Initialize or load the ML model."""
        model_path = "/app/models/trained_model.joblib"
        
        try:
            if os.path.exists(model_path):
                self.anomaly_detector.load_model(model_path)
                logger.info("Loaded existing model")
            else:
                # Get historical data for initial training
                logger.info("No existing model found. Will train on incoming data.")
                historical_logs = self.db_handler.get_logs_for_training(limit=5000)
                
                if len(historical_logs) >= 100:
                    logs_dicts = historical_logs.to_dict('records')
                    self.anomaly_detector.fit(logs_dicts)
                    logger.info(f"Model trained on {len(logs_dicts)} historical samples")
        except Exception as e:
            logger.warning(f"Could not initialize model from history: {e}")

    def _create_consumer(self) -> KafkaConsumer:
        """Create Kafka consumer with retry logic."""
        max_retries = 15
        retry_interval = 5
        
        for attempt in range(max_retries):
            try:
                consumer = KafkaConsumer(
                    self.kafka_topic,
                    bootstrap_servers=self.kafka_servers.split(","),
                    group_id=self.group_id,
                    auto_offset_reset='latest',
                    enable_auto_commit=True,
                    auto_commit_interval_ms=5000,
                    value_deserializer=lambda m: json.loads(m.decode('utf-8')),
                    key_deserializer=lambda k: k.decode('utf-8') if k else None,
                    session_timeout_ms=30000,
                    heartbeat_interval_ms=10000,
                    max_poll_interval_ms=300000,
                    max_poll_records=500
                )
                logger.info(f"Kafka consumer connected to {self.kafka_servers}, topic: {self.kafka_topic}")
                return consumer
            except KafkaError as e:
                logger.warning(f"Failed to connect to Kafka (attempt {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    time.sleep(retry_interval)
                else:
                    raise

    def _process_log(self, log_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process a single log entry through the anomaly detection pipeline."""
        try:
            # Run anomaly detection
            detection_result = self.anomaly_detector.add_sample(log_data)
            
            # Prepare log record for database
            log_record = {
                'timestamp': log_data.get('timestamp', datetime.utcnow().isoformat()),
                'service_name': log_data.get('service_name', 'unknown'),
                'log_level': log_data.get('log_level', 'INFO'),
                'message': log_data.get('message', ''),
                'source_ip': log_data.get('source_ip'),
                'request_id': log_data.get('request_id'),
                'response_time_ms': log_data.get('response_time_ms'),
                'status_code': log_data.get('status_code'),
                'user_id': log_data.get('user_id'),
                'endpoint': log_data.get('endpoint'),
                'method': log_data.get('method'),
                'payload_size': log_data.get('payload_size'),
                'metadata': log_data.get('metadata', {})
            }
            
            return {
                'log_record': log_record,
                'detection_result': detection_result
            }
            
        except Exception as e:
            logger.error(f"Error processing log: {e}")
            self._stats['errors'] += 1
            return None

    def _process_batch(self, logs: List[Dict[str, Any]]):
        """Process a batch of logs and store results."""
        if not logs:
            return
        
        start_time = time.time()
        processed_results = []
        
        # Process each log
        for log in logs:
            result = self._process_log(log)
            if result:
                processed_results.append(result)
        
        if not processed_results:
            return
        
        try:
            # Prepare batch data for database
            log_records = [r['log_record'] for r in processed_results]
            
            # Insert logs in batch
            inserted_count = self.db_handler.insert_logs_batch(log_records)
            
            # Get inserted log IDs for anomaly linking (simplified approach)
            # In production, you'd want to get the actual IDs back
            
            # Process anomalies
            anomaly_records = []
            for i, result in enumerate(processed_results):
                detection = result['detection_result']
                if detection['is_anomaly']:
                    anomaly_record = {
                        'log_id': None,  # Would link to actual log ID in production
                        'timestamp': result['log_record']['timestamp'],
                        'anomaly_type': detection['anomaly_type'],
                        'anomaly_score': detection['anomaly_score'],
                        'is_anomaly': True,
                        'severity': detection['severity'],
                        'description': detection['description'],
                        'feature_values': detection['feature_values'],
                        'model_version': detection.get('model_version', '1.0.0')
                    }
                    anomaly_records.append(anomaly_record)
                    self._stats['anomalies_detected'] += 1
                    
                    # Create alert for high severity anomalies
                    if detection['severity'] in ['HIGH', 'CRITICAL']:
                        self._create_alert(result['log_record'], detection)
            
            # Insert anomalies in batch
            if anomaly_records:
                self.db_handler.insert_anomalies_batch(anomaly_records)
            
            # Update system health metrics periodically
            if self._stats['batches_processed'] % 10 == 0:
                self._update_system_health()
            
            # Update statistics
            self._stats['messages_processed'] += len(processed_results)
            self._stats['batches_processed'] += 1
            
            elapsed = time.time() - start_time
            logger.info(
                f"Batch processed: {len(processed_results)} logs, "
                f"{len(anomaly_records)} anomalies, "
                f"in {elapsed:.2f}s"
            )
            
        except Exception as e:
            logger.error(f"Error storing batch results: {e}")
            self._stats['errors'] += 1

    def _create_alert(self, log_record: Dict[str, Any], detection: Dict[str, Any]):
        """Create an alert for high-severity anomalies."""
        try:
            alert_data = {
                'timestamp': datetime.utcnow().isoformat(),
                'alert_type': detection['anomaly_type'],
                'severity': detection['severity'],
                'title': f"{detection['severity']} Anomaly Detected in {log_record.get('service_name', 'unknown')}",
                'message': detection['description'],
                'service_name': log_record.get('service_name'),
                'metadata': {
                    'anomaly_score': detection['anomaly_score'],
                    'log_level': log_record.get('log_level'),
                    'endpoint': log_record.get('endpoint'),
                    'response_time_ms': log_record.get('response_time_ms')
                }
            }
            self.db_handler.insert_alert(alert_data)
        except Exception as e:
            logger.error(f"Failed to create alert: {e}")

    def _update_system_health(self):
        """Update system health metrics."""
        try:
            # Calculate metrics from recent processing
            uptime = time.time() - (self._stats['start_time'] or time.time())
            throughput = self._stats['messages_processed'] / max(uptime, 1)
            error_rate = self._stats['errors'] / max(self._stats['messages_processed'], 1)
            
            health_data = {
                'timestamp': datetime.utcnow().isoformat(),
                'service_name': 'anomaly-detector',
                'status': 'healthy' if error_rate < 0.1 else 'degraded',
                'cpu_usage': None,  # Could integrate with psutil
                'memory_usage': None,
                'disk_usage': None,
                'active_connections': 1,
                'error_rate': error_rate,
                'throughput': throughput,
                'latency_p50': None,
                'latency_p95': None,
                'latency_p99': None
            }
            
            self.db_handler.insert_system_health(health_data)
        except Exception as e:
            logger.error(f"Failed to update system health: {e}")

    def start(self):
        """Start consuming and processing logs."""
        self._running = True
        self._stats['start_time'] = time.time()
        
        # Create consumer
        self.consumer = self._create_consumer()
        
        logger.info("=" * 60)
        logger.info("FortifAI Anomaly Detection Consumer Started")
        logger.info(f"Kafka Topic: {self.kafka_topic}")
        logger.info(f"Batch Size: {self.batch_size}")
        logger.info(f"Contamination: {self.contamination}")
        logger.info("=" * 60)
        
        try:
            while self._running and not self._shutdown_event.is_set():
                # Poll for messages
                messages = self.consumer.poll(timeout_ms=1000, max_records=self.batch_size)
                
                for topic_partition, records in messages.items():
                    for record in records:
                        self._log_buffer.append(record.value)
                
                # Process batch if size threshold or time threshold reached
                current_time = time.time()
                should_process = (
                    len(self._log_buffer) >= self.batch_size or
                    (len(self._log_buffer) > 0 and current_time - self._last_batch_time >= self.batch_timeout)
                )
                
                if should_process:
                    self._process_batch(self._log_buffer)
                    self._log_buffer = []
                    self._last_batch_time = current_time
                    
        except KeyboardInterrupt:
            logger.info("Received shutdown signal")
        except Exception as e:
            logger.error(f"Consumer error: {e}")
            raise
        finally:
            self.stop()

    def stop(self):
        """Stop the consumer gracefully."""
        logger.info("Stopping consumer...")
        self._running = False
        self._shutdown_event.set()
        
        # Process remaining logs
        if self._log_buffer:
            self._process_batch(self._log_buffer)
        
        # Close consumer
        if self.consumer:
            self.consumer.close()
        
        # Close database
        if self.db_handler:
            self.db_handler.close()
        
        # Log final statistics
        uptime = time.time() - (self._stats['start_time'] or time.time())
        logger.info("=" * 60)
        logger.info("Consumer Statistics:")
        logger.info(f"  Messages Processed: {self._stats['messages_processed']}")
        logger.info(f"  Anomalies Detected: {self._stats['anomalies_detected']}")
        logger.info(f"  Batches Processed: {self._stats['batches_processed']}")
        logger.info(f"  Errors: {self._stats['errors']}")
        logger.info(f"  Uptime: {uptime:.2f}s")
        logger.info(f"  Throughput: {self._stats['messages_processed'] / max(uptime, 1):.2f} msg/s")
        logger.info("=" * 60)

    def get_stats(self) -> Dict[str, Any]:
        """Get consumer statistics."""
        return self._stats.copy()


def main():
    """Main entry point for the anomaly detection consumer."""
    # Set up signal handlers
    consumer = AnomalyDetectionConsumer()
    
    def signal_handler(signum, frame):
        logger.info(f"Received signal {signum}")
        consumer.stop()
    
    signal.signal(signal.SIGTERM, signal_handler)
    signal.signal(signal.SIGINT, signal_handler)
    
    try:
        consumer.start()
    except Exception as e:
        logger.error(f"Consumer failed: {e}")
        raise


if __name__ == "__main__":
    main()
