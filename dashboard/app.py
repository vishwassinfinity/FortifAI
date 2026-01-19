"""
FortifAI - Real-Time Log Monitoring Dashboard
Streamlit-based dashboard for visualizing logs, anomalies, and system health.
"""

import os
import sys
import time
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import logging

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.db_handler import DatabaseHandler, get_db_handler

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Page configuration
st.set_page_config(
    page_title="FortifAI - Log Monitoring Dashboard",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f77b4;
        text-align: center;
        padding: 1rem 0;
        border-bottom: 2px solid #1f77b4;
        margin-bottom: 2rem;
    }
    .metric-card {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #1f77b4;
    }
    .alert-critical {
        background-color: #ffebee;
        border-left: 4px solid #f44336;
        padding: 1rem;
        border-radius: 0.5rem;
        margin: 0.5rem 0;
    }
    .alert-high {
        background-color: #fff3e0;
        border-left: 4px solid #ff9800;
        padding: 1rem;
        border-radius: 0.5rem;
        margin: 0.5rem 0;
    }
    .alert-medium {
        background-color: #fff8e1;
        border-left: 4px solid #ffc107;
        padding: 1rem;
        border-radius: 0.5rem;
        margin: 0.5rem 0;
    }
    .stMetric {
        background-color: #ffffff;
        padding: 1rem;
        border-radius: 0.5rem;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    }
    .sidebar .sidebar-content {
        background-color: #f0f2f6;
    }
</style>
""", unsafe_allow_html=True)


# Initialize session state
if 'db_handler' not in st.session_state:
    st.session_state.db_handler = None
if 'last_refresh' not in st.session_state:
    st.session_state.last_refresh = datetime.now()
if 'auto_refresh' not in st.session_state:
    st.session_state.auto_refresh = True
if 'refresh_interval' not in st.session_state:
    st.session_state.refresh_interval = 30


def get_database_connection() -> Optional[DatabaseHandler]:
    """Get or create database connection."""
    try:
        if st.session_state.db_handler is None:
            st.session_state.db_handler = DatabaseHandler()
        return st.session_state.db_handler
    except Exception as e:
        st.error(f"Failed to connect to database: {e}")
        return None


def render_sidebar():
    """Render the sidebar with filters and settings."""
    with st.sidebar:
        st.image("https://via.placeholder.com/150x50?text=FortifAI", width=150)
        st.markdown("---")
        
        st.header("⚙️ Settings")
        
        # Auto-refresh toggle
        st.session_state.auto_refresh = st.checkbox(
            "Auto-refresh",
            value=st.session_state.auto_refresh,
            help="Automatically refresh data"
        )
        
        if st.session_state.auto_refresh:
            st.session_state.refresh_interval = st.slider(
                "Refresh interval (seconds)",
                min_value=5,
                max_value=120,
                value=st.session_state.refresh_interval
            )
        
        # Manual refresh button
        if st.button("🔄 Refresh Now", use_container_width=True):
            st.session_state.last_refresh = datetime.now()
            st.rerun()
        
        st.markdown("---")
        
        st.header("🔍 Filters")
        
        # Time range filter
        time_range = st.selectbox(
            "Time Range",
            options=[1, 6, 12, 24, 48, 72],
            index=3,
            format_func=lambda x: f"Last {x} hour{'s' if x > 1 else ''}"
        )
        
        # Service filter
        db = get_database_connection()
        services = ["All Services"]
        if db:
            try:
                services.extend(db.get_distinct_services())
            except:
                pass
        
        selected_service = st.selectbox("Service", options=services)
        
        # Log level filter
        log_levels = ["All Levels", "DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        selected_level = st.selectbox("Log Level", options=log_levels)
        
        # Anomaly type filter
        anomaly_types = ["All Types", "TIMING_ANOMALY", "PATTERN_ANOMALY", "FREQUENCY_ANOMALY", "RARE_MESSAGE", "SPIKE"]
        selected_anomaly_type = st.selectbox("Anomaly Type", options=anomaly_types)
        
        st.markdown("---")
        
        # Last refresh info
        st.caption(f"Last refreshed: {st.session_state.last_refresh.strftime('%H:%M:%S')}")
        
        return {
            'time_range': time_range,
            'service': None if selected_service == "All Services" else selected_service,
            'log_level': None if selected_level == "All Levels" else selected_level,
            'anomaly_type': None if selected_anomaly_type == "All Types" else selected_anomaly_type
        }


def render_metrics_row(db: DatabaseHandler, filters: Dict[str, Any]):
    """Render the top metrics row."""
    st.markdown("### 📊 Key Metrics")
    
    try:
        stats = db.get_dashboard_stats(filters['time_range'])
        
        col1, col2, col3, col4, col5, col6 = st.columns(6)
        
        with col1:
            st.metric(
                label="📋 Total Logs",
                value=f"{stats['total_logs']:,}",
                delta=None
            )
        
        with col2:
            anomaly_color = "🔴" if stats['total_anomalies'] > 100 else "🟡" if stats['total_anomalies'] > 10 else "🟢"
            st.metric(
                label=f"{anomaly_color} Anomalies",
                value=f"{stats['total_anomalies']:,}",
                delta=None
            )
        
        with col3:
            error_color = "🔴" if stats['error_rate'] > 5 else "🟡" if stats['error_rate'] > 1 else "🟢"
            st.metric(
                label=f"{error_color} Error Rate",
                value=f"{stats['error_rate']:.2f}%",
                delta=None
            )
        
        with col4:
            latency_color = "🔴" if stats['avg_response_time'] > 500 else "🟡" if stats['avg_response_time'] > 200 else "🟢"
            st.metric(
                label=f"{latency_color} Avg Latency",
                value=f"{stats['avg_response_time']:.0f}ms",
                delta=None
            )
        
        with col5:
            st.metric(
                label="🖥️ Active Services",
                value=stats['active_services'],
                delta=None
            )
        
        with col6:
            alert_color = "🔴" if stats['unacked_alerts'] > 5 else "🟡" if stats['unacked_alerts'] > 0 else "🟢"
            st.metric(
                label=f"{alert_color} Unacked Alerts",
                value=stats['unacked_alerts'],
                delta=None
            )
            
    except Exception as e:
        st.error(f"Failed to load metrics: {e}")


def render_log_volume_chart(db: DatabaseHandler, filters: Dict[str, Any]):
    """Render log volume over time chart."""
    try:
        df = db.get_log_volume_trends(filters['time_range'], 'hour')
        
        if df.empty:
            st.info("No log data available for the selected time range.")
            return
        
        # Pivot for stacked area chart
        pivot_df = df.pivot_table(
            index='time_bucket',
            columns='log_level',
            values='count',
            aggfunc='sum',
            fill_value=0
        ).reset_index()
        
        fig = px.area(
            df,
            x='time_bucket',
            y='count',
            color='log_level',
            color_discrete_map={
                'DEBUG': '#808080',
                'INFO': '#1f77b4',
                'WARNING': '#ff7f0e',
                'ERROR': '#d62728',
                'CRITICAL': '#9467bd'
            },
            title='Log Volume by Level Over Time',
            labels={'time_bucket': 'Time', 'count': 'Log Count', 'log_level': 'Level'}
        )
        
        fig.update_layout(
            height=350,
            xaxis_title="Time",
            yaxis_title="Log Count",
            legend_title="Log Level",
            hovermode='x unified'
        )
        
        st.plotly_chart(fig, use_container_width=True)
        
    except Exception as e:
        st.error(f"Failed to render log volume chart: {e}")


def render_anomaly_trends_chart(db: DatabaseHandler, filters: Dict[str, Any]):
    """Render anomaly trends chart."""
    try:
        df = db.get_anomaly_trends(filters['time_range'], 'hour')
        
        if df.empty:
            st.info("No anomaly data available for the selected time range.")
            return
        
        fig = px.bar(
            df,
            x='time_bucket',
            y='count',
            color='anomaly_type',
            color_discrete_map={
                'TIMING_ANOMALY': '#ff6b6b',
                'PATTERN_ANOMALY': '#4ecdc4',
                'FREQUENCY_ANOMALY': '#45b7d1',
                'RARE_MESSAGE': '#96ceb4',
                'SPIKE': '#ffeaa7'
            },
            title='Anomaly Trends by Type',
            labels={'time_bucket': 'Time', 'count': 'Anomaly Count', 'anomaly_type': 'Type'},
            barmode='stack'
        )
        
        fig.update_layout(
            height=350,
            xaxis_title="Time",
            yaxis_title="Anomaly Count",
            legend_title="Anomaly Type",
            hovermode='x unified'
        )
        
        st.plotly_chart(fig, use_container_width=True)
        
    except Exception as e:
        st.error(f"Failed to render anomaly trends chart: {e}")


def render_service_health_chart(db: DatabaseHandler, filters: Dict[str, Any]):
    """Render service health summary chart."""
    try:
        df = db.get_service_health_summary(filters['time_range'])
        
        if df.empty:
            st.info("No service health data available.")
            return
        
        # Create subplots
        fig = make_subplots(
            rows=1, cols=2,
            subplot_titles=('Log Distribution by Service', 'Error Rate by Service'),
            specs=[[{"type": "pie"}, {"type": "bar"}]]
        )
        
        # Pie chart for log distribution
        fig.add_trace(
            go.Pie(
                labels=df['service_name'],
                values=df['total_logs'],
                name="Logs",
                hole=0.4
            ),
            row=1, col=1
        )
        
        # Bar chart for error rate
        df['error_rate'] = (df['error_count'] + df['critical_count']) / df['total_logs'] * 100
        
        colors = ['#ff6b6b' if rate > 5 else '#ffa500' if rate > 1 else '#4ecdc4' for rate in df['error_rate']]
        
        fig.add_trace(
            go.Bar(
                x=df['service_name'],
                y=df['error_rate'],
                name="Error Rate",
                marker_color=colors,
                text=[f"{rate:.1f}%" for rate in df['error_rate']],
                textposition='auto'
            ),
            row=1, col=2
        )
        
        fig.update_layout(height=350, showlegend=False)
        
        st.plotly_chart(fig, use_container_width=True)
        
    except Exception as e:
        st.error(f"Failed to render service health chart: {e}")


def render_recent_anomalies_table(db: DatabaseHandler, filters: Dict[str, Any]):
    """Render recent anomalies table."""
    st.markdown("### 🚨 Recent Anomalies")
    
    try:
        df = db.get_recent_anomalies(
            limit=50,
            anomaly_type=filters.get('anomaly_type'),
            time_range_hours=filters['time_range']
        )
        
        if df.empty:
            st.success("✅ No anomalies detected in the selected time range.")
            return
        
        # Add severity badge
        def severity_badge(severity):
            colors = {
                'CRITICAL': '🔴',
                'HIGH': '🟠',
                'MEDIUM': '🟡',
                'LOW': '🟢'
            }
            return colors.get(severity, '⚪')
        
        df['Severity'] = df['severity'].apply(severity_badge) + ' ' + df['severity']
        
        # Format timestamp
        df['Time'] = pd.to_datetime(df['timestamp']).dt.strftime('%Y-%m-%d %H:%M:%S')
        
        # Select and rename columns
        display_df = df[['Time', 'service_name', 'anomaly_type', 'Severity', 'anomaly_score', 'description']].copy()
        display_df.columns = ['Time', 'Service', 'Type', 'Severity', 'Score', 'Description']
        display_df['Score'] = display_df['Score'].apply(lambda x: f"{x:.3f}")
        
        # Display with color coding
        st.dataframe(
            display_df,
            use_container_width=True,
            height=400,
            column_config={
                "Score": st.column_config.ProgressColumn(
                    "Score",
                    format="%.3f",
                    min_value=0,
                    max_value=1
                )
            }
        )
        
    except Exception as e:
        st.error(f"Failed to load anomalies: {e}")


def render_recent_logs_table(db: DatabaseHandler, filters: Dict[str, Any]):
    """Render recent logs table."""
    st.markdown("### 📜 Recent Logs")
    
    try:
        df = db.get_recent_logs(
            limit=100,
            service_name=filters.get('service'),
            log_level=filters.get('log_level'),
            time_range_hours=filters['time_range']
        )
        
        if df.empty:
            st.info("No logs available for the selected filters.")
            return
        
        # Add log level badge
        def level_badge(level):
            colors = {
                'CRITICAL': '🔴',
                'ERROR': '🟠',
                'WARNING': '🟡',
                'INFO': '🔵',
                'DEBUG': '⚪'
            }
            return colors.get(level, '⚪')
        
        df['Level'] = df['log_level'].apply(level_badge) + ' ' + df['log_level']
        
        # Format timestamp
        df['Time'] = pd.to_datetime(df['timestamp']).dt.strftime('%Y-%m-%d %H:%M:%S')
        
        # Format response time
        df['Latency'] = df['response_time_ms'].apply(lambda x: f"{x:.0f}ms" if pd.notna(x) else '-')
        
        # Select columns
        display_df = df[['Time', 'service_name', 'Level', 'endpoint', 'Latency', 'status_code', 'message']].copy()
        display_df.columns = ['Time', 'Service', 'Level', 'Endpoint', 'Latency', 'Status', 'Message']
        
        st.dataframe(
            display_df,
            use_container_width=True,
            height=400
        )
        
    except Exception as e:
        st.error(f"Failed to load logs: {e}")


def render_alerts_section(db: DatabaseHandler):
    """Render active alerts section."""
    st.markdown("### 🔔 Active Alerts")
    
    try:
        df = db.get_alerts(acknowledged=False, limit=10)
        
        if df.empty:
            st.success("✅ No active alerts.")
            return
        
        for _, alert in df.iterrows():
            severity = alert['severity']
            css_class = f"alert-{severity.lower()}"
            
            with st.container():
                st.markdown(f"""
                <div class="{css_class}">
                    <strong>{alert['severity']}</strong> - {alert['title']}<br>
                    <small>{alert['timestamp']} | {alert['service_name']}</small><br>
                    {alert['message']}
                </div>
                """, unsafe_allow_html=True)
                
    except Exception as e:
        st.error(f"Failed to load alerts: {e}")


def render_response_time_distribution(db: DatabaseHandler, filters: Dict[str, Any]):
    """Render response time distribution chart."""
    try:
        df = db.get_recent_logs(
            limit=1000,
            service_name=filters.get('service'),
            time_range_hours=filters['time_range']
        )
        
        if df.empty or df['response_time_ms'].isna().all():
            st.info("No response time data available.")
            return
        
        fig = px.histogram(
            df[df['response_time_ms'].notna()],
            x='response_time_ms',
            nbins=50,
            title='Response Time Distribution',
            labels={'response_time_ms': 'Response Time (ms)', 'count': 'Frequency'},
            color_discrete_sequence=['#1f77b4']
        )
        
        # Add percentile lines
        p50 = df['response_time_ms'].quantile(0.5)
        p95 = df['response_time_ms'].quantile(0.95)
        p99 = df['response_time_ms'].quantile(0.99)
        
        fig.add_vline(x=p50, line_dash="dash", line_color="green", annotation_text=f"P50: {p50:.0f}ms")
        fig.add_vline(x=p95, line_dash="dash", line_color="orange", annotation_text=f"P95: {p95:.0f}ms")
        fig.add_vline(x=p99, line_dash="dash", line_color="red", annotation_text=f"P99: {p99:.0f}ms")
        
        fig.update_layout(height=300, showlegend=False)
        
        st.plotly_chart(fig, use_container_width=True)
        
    except Exception as e:
        st.error(f"Failed to render response time distribution: {e}")


def main():
    """Main dashboard entry point."""
    # Header
    st.markdown('<h1 class="main-header">🛡️ FortifAI - Real-Time Log Monitoring</h1>', unsafe_allow_html=True)
    
    # Sidebar and filters
    filters = render_sidebar()
    
    # Get database connection
    db = get_database_connection()
    
    if db is None:
        st.error("⚠️ Cannot connect to database. Please ensure PostgreSQL is running.")
        st.info("Run `docker-compose up -d` to start all services.")
        return
    
    # Auto-refresh logic
    if st.session_state.auto_refresh:
        time_since_refresh = (datetime.now() - st.session_state.last_refresh).total_seconds()
        if time_since_refresh >= st.session_state.refresh_interval:
            st.session_state.last_refresh = datetime.now()
            st.rerun()
    
    # Main content
    try:
        # Metrics row
        render_metrics_row(db, filters)
        
        st.markdown("---")
        
        # Charts row 1
        col1, col2 = st.columns(2)
        
        with col1:
            render_log_volume_chart(db, filters)
        
        with col2:
            render_anomaly_trends_chart(db, filters)
        
        st.markdown("---")
        
        # Charts row 2
        col1, col2 = st.columns(2)
        
        with col1:
            render_service_health_chart(db, filters)
        
        with col2:
            render_response_time_distribution(db, filters)
        
        st.markdown("---")
        
        # Alerts section
        render_alerts_section(db)
        
        st.markdown("---")
        
        # Tables
        tab1, tab2 = st.tabs(["🚨 Anomalies", "📜 Logs"])
        
        with tab1:
            render_recent_anomalies_table(db, filters)
        
        with tab2:
            render_recent_logs_table(db, filters)
        
    except Exception as e:
        st.error(f"Dashboard error: {e}")
        logger.exception("Dashboard error")
    
    # Footer
    st.markdown("---")
    st.markdown(
        """
        <div style='text-align: center; color: #666;'>
            <small>FortifAI - Intelligent Log Monitoring & Anomaly Detection | 
            Built with Apache Kafka, Isolation Forest, and Streamlit</small>
        </div>
        """,
        unsafe_allow_html=True
    )


if __name__ == "__main__":
    main()
