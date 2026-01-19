-- FortifAI Log Monitoring Database Schema
-- Initialize PostgreSQL database for log storage and anomaly tracking

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Create enum for log levels
CREATE TYPE log_level AS ENUM ('DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL');

-- Create enum for anomaly types
CREATE TYPE anomaly_type AS ENUM ('SPIKE', 'RARE_MESSAGE', 'TIMING_ANOMALY', 'FREQUENCY_ANOMALY', 'PATTERN_ANOMALY');

-- Main logs table for storing incoming log entries
CREATE TABLE IF NOT EXISTS logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    service_name VARCHAR(255) NOT NULL,
    log_level log_level NOT NULL,
    message TEXT NOT NULL,
    source_ip VARCHAR(45),
    request_id VARCHAR(255),
    response_time_ms FLOAT,
    status_code INTEGER,
    user_id VARCHAR(255),
    endpoint VARCHAR(512),
    method VARCHAR(10),
    payload_size INTEGER,
    metadata JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Anomalies table for storing detected anomalies
CREATE TABLE IF NOT EXISTS anomalies (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    log_id UUID REFERENCES logs(id) ON DELETE CASCADE,
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    anomaly_type anomaly_type NOT NULL,
    anomaly_score FLOAT NOT NULL,
    is_anomaly BOOLEAN NOT NULL DEFAULT FALSE,
    severity VARCHAR(20) DEFAULT 'LOW',
    description TEXT,
    feature_values JSONB,
    model_version VARCHAR(50),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Metrics table for storing aggregated metrics
CREATE TABLE IF NOT EXISTS metrics (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    metric_name VARCHAR(255) NOT NULL,
    metric_value FLOAT NOT NULL,
    service_name VARCHAR(255),
    dimensions JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- System health table for tracking system status
CREATE TABLE IF NOT EXISTS system_health (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    service_name VARCHAR(255) NOT NULL,
    status VARCHAR(50) NOT NULL,
    cpu_usage FLOAT,
    memory_usage FLOAT,
    disk_usage FLOAT,
    active_connections INTEGER,
    error_rate FLOAT,
    throughput FLOAT,
    latency_p50 FLOAT,
    latency_p95 FLOAT,
    latency_p99 FLOAT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Alerts table for storing triggered alerts
CREATE TABLE IF NOT EXISTS alerts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    alert_type VARCHAR(100) NOT NULL,
    severity VARCHAR(20) NOT NULL,
    title VARCHAR(255) NOT NULL,
    message TEXT,
    service_name VARCHAR(255),
    is_acknowledged BOOLEAN DEFAULT FALSE,
    acknowledged_by VARCHAR(255),
    acknowledged_at TIMESTAMP WITH TIME ZONE,
    resolved_at TIMESTAMP WITH TIME ZONE,
    metadata JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Model metadata table for tracking ML models
CREATE TABLE IF NOT EXISTS model_metadata (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    model_name VARCHAR(255) NOT NULL,
    model_version VARCHAR(50) NOT NULL,
    model_type VARCHAR(100) NOT NULL,
    parameters JSONB,
    training_metrics JSONB,
    is_active BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(model_name, model_version)
);

-- Create indexes for optimized queries
CREATE INDEX idx_logs_timestamp ON logs(timestamp DESC);
CREATE INDEX idx_logs_service_name ON logs(service_name);
CREATE INDEX idx_logs_log_level ON logs(log_level);
CREATE INDEX idx_logs_created_at ON logs(created_at DESC);

CREATE INDEX idx_anomalies_timestamp ON anomalies(timestamp DESC);
CREATE INDEX idx_anomalies_log_id ON anomalies(log_id);
CREATE INDEX idx_anomalies_is_anomaly ON anomalies(is_anomaly);
CREATE INDEX idx_anomalies_anomaly_type ON anomalies(anomaly_type);
CREATE INDEX idx_anomalies_severity ON anomalies(severity);

CREATE INDEX idx_metrics_timestamp ON metrics(timestamp DESC);
CREATE INDEX idx_metrics_metric_name ON metrics(metric_name);
CREATE INDEX idx_metrics_service_name ON metrics(service_name);

CREATE INDEX idx_system_health_timestamp ON system_health(timestamp DESC);
CREATE INDEX idx_system_health_service_name ON system_health(service_name);

CREATE INDEX idx_alerts_timestamp ON alerts(timestamp DESC);
CREATE INDEX idx_alerts_severity ON alerts(severity);
CREATE INDEX idx_alerts_is_acknowledged ON alerts(is_acknowledged);

-- Create views for common queries
CREATE OR REPLACE VIEW v_recent_anomalies AS
SELECT 
    a.id,
    a.timestamp,
    a.anomaly_type,
    a.anomaly_score,
    a.severity,
    a.description,
    l.service_name,
    l.log_level,
    l.message
FROM anomalies a
JOIN logs l ON a.log_id = l.id
WHERE a.is_anomaly = TRUE
ORDER BY a.timestamp DESC
LIMIT 1000;

CREATE OR REPLACE VIEW v_service_health_summary AS
SELECT 
    service_name,
    COUNT(*) as total_logs,
    COUNT(*) FILTER (WHERE log_level = 'ERROR') as error_count,
    COUNT(*) FILTER (WHERE log_level = 'CRITICAL') as critical_count,
    AVG(response_time_ms) as avg_response_time,
    MAX(timestamp) as last_activity
FROM logs
WHERE timestamp > NOW() - INTERVAL '1 hour'
GROUP BY service_name;

CREATE OR REPLACE VIEW v_anomaly_trends AS
SELECT 
    DATE_TRUNC('hour', timestamp) as hour,
    anomaly_type,
    COUNT(*) as anomaly_count,
    AVG(anomaly_score) as avg_score
FROM anomalies
WHERE is_anomaly = TRUE
AND timestamp > NOW() - INTERVAL '24 hours'
GROUP BY DATE_TRUNC('hour', timestamp), anomaly_type
ORDER BY hour DESC;

-- Insert initial model metadata
INSERT INTO model_metadata (model_name, model_version, model_type, parameters, is_active)
VALUES (
    'isolation_forest',
    '1.0.0',
    'anomaly_detection',
    '{"n_estimators": 100, "contamination": 0.1, "max_samples": "auto", "random_state": 42}',
    TRUE
);

-- Create function to calculate anomaly statistics
CREATE OR REPLACE FUNCTION get_anomaly_stats(time_window INTERVAL)
RETURNS TABLE (
    total_anomalies BIGINT,
    avg_score FLOAT,
    max_score FLOAT,
    by_type JSONB
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        COUNT(*)::BIGINT as total_anomalies,
        AVG(anomaly_score)::FLOAT as avg_score,
        MAX(anomaly_score)::FLOAT as max_score,
        jsonb_object_agg(anomaly_type::TEXT, type_count) as by_type
    FROM (
        SELECT anomaly_type, COUNT(*) as type_count
        FROM anomalies
        WHERE is_anomaly = TRUE
        AND timestamp > NOW() - time_window
        GROUP BY anomaly_type
    ) type_counts,
    (
        SELECT COUNT(*), AVG(anomaly_score), MAX(anomaly_score)
        FROM anomalies
        WHERE is_anomaly = TRUE
        AND timestamp > NOW() - time_window
    ) stats;
END;
$$ LANGUAGE plpgsql;

-- Grant permissions
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO fortifai;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO fortifai;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO fortifai;
