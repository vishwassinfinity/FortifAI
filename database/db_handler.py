"""
FortifAI - Database Handler Module
Handles all PostgreSQL database operations for log storage and anomaly tracking.
"""

import os
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from contextlib import contextmanager
import json

import psycopg2
from psycopg2 import pool, sql
from psycopg2.extras import RealDictCursor, execute_values, Json
import pandas as pd

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DatabaseHandler:
    """Handles all database operations for the FortifAI log monitoring system."""

    def __init__(
        self,
        host: str = None,
        port: int = None,
        user: str = None,
        password: str = None,
        database: str = None,
        min_connections: int = 1,
        max_connections: int = 10
    ):
        """Initialize database connection pool."""
        self.host = host or os.getenv("POSTGRES_HOST", "localhost")
        self.port = port or int(os.getenv("POSTGRES_PORT", 5432))
        self.user = user or os.getenv("POSTGRES_USER", "fortifai")
        self.password = password or os.getenv("POSTGRES_PASSWORD", "fortifai_secret_2024")
        self.database = database or os.getenv("POSTGRES_DB", "log_monitoring")
        
        self.connection_pool = None
        self._initialize_pool(min_connections, max_connections)

    def _initialize_pool(self, min_conn: int, max_conn: int):
        """Initialize the connection pool."""
        try:
            self.connection_pool = pool.ThreadedConnectionPool(
                min_conn,
                max_conn,
                host=self.host,
                port=self.port,
                user=self.user,
                password=self.password,
                database=self.database
            )
            logger.info(f"Database connection pool initialized: {self.host}:{self.port}/{self.database}")
        except Exception as e:
            logger.error(f"Failed to initialize connection pool: {e}")
            raise

    @contextmanager
    def get_connection(self):
        """Context manager for database connections."""
        conn = None
        try:
            conn = self.connection_pool.getconn()
            yield conn
            conn.commit()
        except Exception as e:
            if conn:
                conn.rollback()
            logger.error(f"Database error: {e}")
            raise
        finally:
            if conn:
                self.connection_pool.putconn(conn)

    def insert_log(self, log_data: Dict[str, Any]) -> Optional[str]:
        """Insert a single log entry into the database."""
        query = """
            INSERT INTO logs (
                timestamp, service_name, log_level, message, source_ip,
                request_id, response_time_ms, status_code, user_id,
                endpoint, method, payload_size, metadata
            ) VALUES (
                %(timestamp)s, %(service_name)s, %(log_level)s, %(message)s,
                %(source_ip)s, %(request_id)s, %(response_time_ms)s,
                %(status_code)s, %(user_id)s, %(endpoint)s, %(method)s,
                %(payload_size)s, %(metadata)s
            ) RETURNING id
        """
        
        # Ensure metadata is JSON serializable
        if 'metadata' in log_data and log_data['metadata']:
            log_data['metadata'] = Json(log_data['metadata'])
        
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, log_data)
                result = cur.fetchone()
                return str(result[0]) if result else None

    def insert_logs_batch(self, logs: List[Dict[str, Any]]) -> int:
        """Insert multiple log entries in batch."""
        if not logs:
            return 0

        columns = [
            'timestamp', 'service_name', 'log_level', 'message', 'source_ip',
            'request_id', 'response_time_ms', 'status_code', 'user_id',
            'endpoint', 'method', 'payload_size', 'metadata'
        ]
        
        values = []
        for log in logs:
            row = []
            for col in columns:
                val = log.get(col)
                if col == 'metadata' and val:
                    val = Json(val)
                row.append(val)
            values.append(tuple(row))

        query = sql.SQL("""
            INSERT INTO logs ({}) VALUES %s RETURNING id
        """).format(sql.SQL(', ').join(map(sql.Identifier, columns)))

        with self.get_connection() as conn:
            with conn.cursor() as cur:
                execute_values(cur, query.as_string(conn), values)
                return cur.rowcount

    def insert_anomaly(self, anomaly_data: Dict[str, Any]) -> Optional[str]:
        """Insert an anomaly detection result."""
        query = """
            INSERT INTO anomalies (
                log_id, timestamp, anomaly_type, anomaly_score, is_anomaly,
                severity, description, feature_values, model_version
            ) VALUES (
                %(log_id)s, %(timestamp)s, %(anomaly_type)s, %(anomaly_score)s,
                %(is_anomaly)s, %(severity)s, %(description)s,
                %(feature_values)s, %(model_version)s
            ) RETURNING id
        """
        
        if 'feature_values' in anomaly_data and anomaly_data['feature_values']:
            anomaly_data['feature_values'] = Json(anomaly_data['feature_values'])
        
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, anomaly_data)
                result = cur.fetchone()
                return str(result[0]) if result else None

    def insert_anomalies_batch(self, anomalies: List[Dict[str, Any]]) -> int:
        """Insert multiple anomaly records in batch."""
        if not anomalies:
            return 0

        columns = [
            'log_id', 'timestamp', 'anomaly_type', 'anomaly_score',
            'is_anomaly', 'severity', 'description', 'feature_values', 'model_version'
        ]
        
        values = []
        for anomaly in anomalies:
            row = []
            for col in columns:
                val = anomaly.get(col)
                if col == 'feature_values' and val:
                    val = Json(val)
                row.append(val)
            values.append(tuple(row))

        query = sql.SQL("""
            INSERT INTO anomalies ({}) VALUES %s
        """).format(sql.SQL(', ').join(map(sql.Identifier, columns)))

        with self.get_connection() as conn:
            with conn.cursor() as cur:
                execute_values(cur, query.as_string(conn), values)
                return cur.rowcount

    def insert_metric(self, metric_data: Dict[str, Any]) -> Optional[str]:
        """Insert a metric record."""
        query = """
            INSERT INTO metrics (timestamp, metric_name, metric_value, service_name, dimensions)
            VALUES (%(timestamp)s, %(metric_name)s, %(metric_value)s, %(service_name)s, %(dimensions)s)
            RETURNING id
        """
        
        if 'dimensions' in metric_data and metric_data['dimensions']:
            metric_data['dimensions'] = Json(metric_data['dimensions'])
        
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, metric_data)
                result = cur.fetchone()
                return str(result[0]) if result else None

    def insert_system_health(self, health_data: Dict[str, Any]) -> Optional[str]:
        """Insert a system health record."""
        query = """
            INSERT INTO system_health (
                timestamp, service_name, status, cpu_usage, memory_usage,
                disk_usage, active_connections, error_rate, throughput,
                latency_p50, latency_p95, latency_p99
            ) VALUES (
                %(timestamp)s, %(service_name)s, %(status)s, %(cpu_usage)s,
                %(memory_usage)s, %(disk_usage)s, %(active_connections)s,
                %(error_rate)s, %(throughput)s, %(latency_p50)s,
                %(latency_p95)s, %(latency_p99)s
            ) RETURNING id
        """
        
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, health_data)
                result = cur.fetchone()
                return str(result[0]) if result else None

    def insert_alert(self, alert_data: Dict[str, Any]) -> Optional[str]:
        """Insert an alert record."""
        query = """
            INSERT INTO alerts (
                timestamp, alert_type, severity, title, message,
                service_name, metadata
            ) VALUES (
                %(timestamp)s, %(alert_type)s, %(severity)s, %(title)s,
                %(message)s, %(service_name)s, %(metadata)s
            ) RETURNING id
        """
        
        if 'metadata' in alert_data and alert_data['metadata']:
            alert_data['metadata'] = Json(alert_data['metadata'])
        
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, alert_data)
                result = cur.fetchone()
                return str(result[0]) if result else None

    def get_recent_logs(
        self,
        limit: int = 100,
        service_name: Optional[str] = None,
        log_level: Optional[str] = None,
        time_range_hours: int = 24
    ) -> pd.DataFrame:
        """Retrieve recent logs with optional filters."""
        query = """
            SELECT id, timestamp, service_name, log_level, message,
                   source_ip, response_time_ms, status_code, endpoint, method
            FROM logs
            WHERE timestamp > NOW() - INTERVAL '%s hours'
        """
        params = [time_range_hours]
        
        if service_name:
            query += " AND service_name = %s"
            params.append(service_name)
        
        if log_level:
            query += " AND log_level = %s"
            params.append(log_level)
        
        query += " ORDER BY timestamp DESC LIMIT %s"
        params.append(limit)
        
        with self.get_connection() as conn:
            return pd.read_sql_query(query, conn, params=params)

    def get_recent_anomalies(
        self,
        limit: int = 100,
        anomaly_type: Optional[str] = None,
        severity: Optional[str] = None,
        time_range_hours: int = 24
    ) -> pd.DataFrame:
        """Retrieve recent anomalies with optional filters."""
        query = """
            SELECT a.id, a.timestamp, a.anomaly_type, a.anomaly_score,
                   a.severity, a.description, l.service_name, l.log_level,
                   l.message, l.endpoint
            FROM anomalies a
            JOIN logs l ON a.log_id = l.id
            WHERE a.is_anomaly = TRUE
            AND a.timestamp > NOW() - INTERVAL '%s hours'
        """
        params = [time_range_hours]
        
        if anomaly_type:
            query += " AND a.anomaly_type = %s"
            params.append(anomaly_type)
        
        if severity:
            query += " AND a.severity = %s"
            params.append(severity)
        
        query += " ORDER BY a.timestamp DESC LIMIT %s"
        params.append(limit)
        
        with self.get_connection() as conn:
            return pd.read_sql_query(query, conn, params=params)

    def get_anomaly_trends(self, time_range_hours: int = 24, interval: str = 'hour') -> pd.DataFrame:
        """Get anomaly trends over time."""
        query = """
            SELECT 
                DATE_TRUNC(%s, timestamp) as time_bucket,
                anomaly_type::TEXT as anomaly_type,
                COUNT(*) as count,
                AVG(anomaly_score) as avg_score
            FROM anomalies
            WHERE is_anomaly = TRUE
            AND timestamp > NOW() - INTERVAL '%s hours'
            GROUP BY DATE_TRUNC(%s, timestamp), anomaly_type
            ORDER BY time_bucket DESC
        """
        
        with self.get_connection() as conn:
            return pd.read_sql_query(query, conn, params=[interval, time_range_hours, interval])

    def get_log_volume_trends(self, time_range_hours: int = 24, interval: str = 'hour') -> pd.DataFrame:
        """Get log volume trends over time."""
        query = """
            SELECT 
                DATE_TRUNC(%s, timestamp) as time_bucket,
                service_name,
                log_level::TEXT as log_level,
                COUNT(*) as count
            FROM logs
            WHERE timestamp > NOW() - INTERVAL '%s hours'
            GROUP BY DATE_TRUNC(%s, timestamp), service_name, log_level
            ORDER BY time_bucket DESC
        """
        
        with self.get_connection() as conn:
            return pd.read_sql_query(query, conn, params=[interval, time_range_hours, interval])

    def get_service_health_summary(self, time_range_hours: int = 1) -> pd.DataFrame:
        """Get health summary for all services."""
        query = """
            SELECT 
                service_name,
                COUNT(*) as total_logs,
                COUNT(*) FILTER (WHERE log_level = 'ERROR') as error_count,
                COUNT(*) FILTER (WHERE log_level = 'CRITICAL') as critical_count,
                COUNT(*) FILTER (WHERE log_level = 'WARNING') as warning_count,
                AVG(response_time_ms) as avg_response_time,
                PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY response_time_ms) as p95_response_time,
                MAX(timestamp) as last_activity
            FROM logs
            WHERE timestamp > NOW() - INTERVAL '%s hours'
            GROUP BY service_name
            ORDER BY total_logs DESC
        """
        
        with self.get_connection() as conn:
            return pd.read_sql_query(query, conn, params=[time_range_hours])

    def get_system_health_metrics(self, service_name: Optional[str] = None, limit: int = 100) -> pd.DataFrame:
        """Get recent system health metrics."""
        query = """
            SELECT timestamp, service_name, status, cpu_usage, memory_usage,
                   disk_usage, active_connections, error_rate, throughput,
                   latency_p50, latency_p95, latency_p99
            FROM system_health
        """
        params = []
        
        if service_name:
            query += " WHERE service_name = %s"
            params.append(service_name)
        
        query += " ORDER BY timestamp DESC LIMIT %s"
        params.append(limit)
        
        with self.get_connection() as conn:
            return pd.read_sql_query(query, conn, params=params)

    def get_alerts(
        self,
        acknowledged: Optional[bool] = None,
        severity: Optional[str] = None,
        limit: int = 100
    ) -> pd.DataFrame:
        """Get recent alerts."""
        query = """
            SELECT id, timestamp, alert_type, severity, title, message,
                   service_name, is_acknowledged, acknowledged_at, resolved_at
            FROM alerts
            WHERE 1=1
        """
        params = []
        
        if acknowledged is not None:
            query += " AND is_acknowledged = %s"
            params.append(acknowledged)
        
        if severity:
            query += " AND severity = %s"
            params.append(severity)
        
        query += " ORDER BY timestamp DESC LIMIT %s"
        params.append(limit)
        
        with self.get_connection() as conn:
            return pd.read_sql_query(query, conn, params=params)

    def get_dashboard_stats(self, time_range_hours: int = 24) -> Dict[str, Any]:
        """Get aggregated statistics for dashboard."""
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                # Total logs
                cur.execute("""
                    SELECT COUNT(*) as total_logs
                    FROM logs
                    WHERE timestamp > NOW() - INTERVAL '%s hours'
                """, [time_range_hours])
                total_logs = cur.fetchone()['total_logs']
                
                # Total anomalies
                cur.execute("""
                    SELECT COUNT(*) as total_anomalies
                    FROM anomalies
                    WHERE is_anomaly = TRUE
                    AND timestamp > NOW() - INTERVAL '%s hours'
                """, [time_range_hours])
                total_anomalies = cur.fetchone()['total_anomalies']
                
                # Error rate
                cur.execute("""
                    SELECT 
                        COALESCE(
                            COUNT(*) FILTER (WHERE log_level IN ('ERROR', 'CRITICAL'))::FLOAT / 
                            NULLIF(COUNT(*)::FLOAT, 0) * 100, 0
                        ) as error_rate
                    FROM logs
                    WHERE timestamp > NOW() - INTERVAL '%s hours'
                """, [time_range_hours])
                error_rate = cur.fetchone()['error_rate']
                
                # Average response time
                cur.execute("""
                    SELECT COALESCE(AVG(response_time_ms), 0) as avg_response_time
                    FROM logs
                    WHERE timestamp > NOW() - INTERVAL '%s hours'
                    AND response_time_ms IS NOT NULL
                """, [time_range_hours])
                avg_response_time = cur.fetchone()['avg_response_time']
                
                # Active services
                cur.execute("""
                    SELECT COUNT(DISTINCT service_name) as active_services
                    FROM logs
                    WHERE timestamp > NOW() - INTERVAL '1 hour'
                """)
                active_services = cur.fetchone()['active_services']
                
                # Unacknowledged alerts
                cur.execute("""
                    SELECT COUNT(*) as unacked_alerts
                    FROM alerts
                    WHERE is_acknowledged = FALSE
                """)
                unacked_alerts = cur.fetchone()['unacked_alerts']
                
                return {
                    'total_logs': total_logs,
                    'total_anomalies': total_anomalies,
                    'error_rate': round(error_rate, 2),
                    'avg_response_time': round(avg_response_time, 2),
                    'active_services': active_services,
                    'unacked_alerts': unacked_alerts
                }

    def get_logs_for_training(self, limit: int = 10000) -> pd.DataFrame:
        """Get logs data for model training."""
        query = """
            SELECT 
                timestamp,
                service_name,
                log_level::TEXT as log_level,
                response_time_ms,
                status_code,
                payload_size,
                EXTRACT(HOUR FROM timestamp) as hour_of_day,
                EXTRACT(DOW FROM timestamp) as day_of_week
            FROM logs
            WHERE response_time_ms IS NOT NULL
            ORDER BY timestamp DESC
            LIMIT %s
        """
        
        with self.get_connection() as conn:
            return pd.read_sql_query(query, conn, params=[limit])

    def acknowledge_alert(self, alert_id: str, acknowledged_by: str) -> bool:
        """Acknowledge an alert."""
        query = """
            UPDATE alerts
            SET is_acknowledged = TRUE,
                acknowledged_by = %s,
                acknowledged_at = NOW()
            WHERE id = %s
            RETURNING id
        """
        
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, [acknowledged_by, alert_id])
                return cur.rowcount > 0

    def get_distinct_services(self) -> List[str]:
        """Get list of distinct service names."""
        query = "SELECT DISTINCT service_name FROM logs ORDER BY service_name"
        
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query)
                return [row[0] for row in cur.fetchall()]

    def close(self):
        """Close the connection pool."""
        if self.connection_pool:
            self.connection_pool.closeall()
            logger.info("Database connection pool closed")


# Singleton instance for shared access
_db_handler: Optional[DatabaseHandler] = None


def get_db_handler() -> DatabaseHandler:
    """Get or create the singleton database handler."""
    global _db_handler
    if _db_handler is None:
        _db_handler = DatabaseHandler()
    return _db_handler
