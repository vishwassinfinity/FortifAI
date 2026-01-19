"""
FortifAI - Real-Time Log Monitoring Dashboard
A beautifully designed Streamlit dashboard for visualizing logs, anomalies, and system health.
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
    page_title="FortifAI - Log Monitoring",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Modern Dark Theme CSS
st.markdown("""
<style>
    /* Import Google Fonts */
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');
    
    /* Root variables */
    :root {
        --bg-primary: #0f0f23;
        --bg-secondary: #1a1a2e;
        --bg-card: #16213e;
        --bg-card-hover: #1f2b4d;
        --accent-primary: #00d4ff;
        --accent-secondary: #7c3aed;
        --accent-success: #10b981;
        --accent-warning: #f59e0b;
        --accent-danger: #ef4444;
        --accent-info: #3b82f6;
        --text-primary: #ffffff;
        --text-secondary: #94a3b8;
        --text-muted: #64748b;
        --border-color: #334155;
        --gradient-1: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        --gradient-2: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
        --gradient-3: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%);
        --gradient-4: linear-gradient(135deg, #43e97b 0%, #38f9d7 100%);
        --gradient-5: linear-gradient(135deg, #fa709a 0%, #fee140 100%);
    }
    
    /* Global styles */
    .stApp {
        background: linear-gradient(180deg, #0f0f23 0%, #1a1a2e 50%, #0f0f23 100%);
        font-family: 'Inter', sans-serif;
    }
    
    /* Hide Streamlit branding */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}
    
    /* Main container */
    .main .block-container {
        padding: 2rem 3rem;
        max-width: 100%;
    }
    
    /* Header styling */
    .main-header {
        background: linear-gradient(135deg, rgba(124, 58, 237, 0.1) 0%, rgba(0, 212, 255, 0.1) 100%);
        border: 1px solid rgba(124, 58, 237, 0.3);
        border-radius: 20px;
        padding: 2rem 3rem;
        margin-bottom: 2rem;
        text-align: center;
        position: relative;
        overflow: hidden;
    }
    
    .main-header::before {
        content: '';
        position: absolute;
        top: 0;
        left: 0;
        right: 0;
        height: 3px;
        background: linear-gradient(90deg, #7c3aed, #00d4ff, #10b981);
    }
    
    .main-header h1 {
        font-size: 2.5rem;
        font-weight: 700;
        background: linear-gradient(135deg, #00d4ff 0%, #7c3aed 50%, #f59e0b 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
        margin: 0;
        letter-spacing: -0.5px;
    }
    
    .main-header p {
        color: #94a3b8;
        margin-top: 0.5rem;
        font-size: 1rem;
    }
    
    /* Metric cards */
    .metric-container {
        display: grid;
        grid-template-columns: repeat(6, 1fr);
        gap: 1rem;
        margin-bottom: 2rem;
    }
    
    .metric-card {
        background: linear-gradient(145deg, #16213e 0%, #1a1a2e 100%);
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 16px;
        padding: 1.5rem;
        position: relative;
        overflow: hidden;
        transition: all 0.3s ease;
        text-align: center;
    }
    
    .metric-card:hover {
        transform: translateY(-4px);
        border-color: rgba(0, 212, 255, 0.4);
        box-shadow: 0 20px 40px rgba(0, 0, 0, 0.3), 0 0 30px rgba(0, 212, 255, 0.1);
    }
    
    .metric-card::before {
        content: '';
        position: absolute;
        top: 0;
        left: 0;
        right: 0;
        height: 3px;
        border-radius: 16px 16px 0 0;
    }
    
    .metric-card.blue::before { background: var(--gradient-3); }
    .metric-card.purple::before { background: var(--gradient-1); }
    .metric-card.green::before { background: var(--gradient-4); }
    .metric-card.orange::before { background: var(--gradient-5); }
    .metric-card.red::before { background: var(--gradient-2); }
    
    .metric-icon {
        font-size: 2rem;
        margin-bottom: 0.5rem;
    }
    
    .metric-value {
        font-size: 2rem;
        font-weight: 700;
        color: #ffffff;
        font-family: 'JetBrains Mono', monospace;
    }
    
    .metric-label {
        font-size: 0.85rem;
        color: #94a3b8;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        margin-top: 0.25rem;
    }
    
    .status-badge {
        display: inline-block;
        padding: 0.2rem 0.6rem;
        border-radius: 12px;
        font-size: 0.7rem;
        font-weight: 600;
        text-transform: uppercase;
        margin-top: 0.5rem;
    }
    
    .status-healthy { background: rgba(16, 185, 129, 0.2); color: #10b981; }
    .status-warning { background: rgba(245, 158, 11, 0.2); color: #f59e0b; }
    .status-critical { background: rgba(239, 68, 68, 0.2); color: #ef4444; }
    
    .metric-trend {
        display: inline-flex;
        align-items: center;
        font-size: 0.8rem;
        padding: 0.25rem 0.5rem;
        border-radius: 20px;
        margin-top: 0.5rem;
    }
    
    .metric-trend.up { background: rgba(16, 185, 129, 0.2); color: #10b981; }
    .metric-trend.down { background: rgba(239, 68, 68, 0.2); color: #ef4444; }
    
    /* Chart containers */
    .chart-container {
        background: linear-gradient(145deg, #16213e 0%, #1a1a2e 100%);
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 16px;
        padding: 1.5rem;
        margin-bottom: 1.5rem;
    }
    
    .chart-title {
        font-size: 1.1rem;
        font-weight: 600;
        color: #ffffff;
        margin-bottom: 1rem;
        display: flex;
        align-items: center;
        gap: 0.5rem;
    }
    
    /* Sidebar styling */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0f0f23 0%, #16213e 100%);
        border-right: 1px solid rgba(255, 255, 255, 0.1);
    }
    
    [data-testid="stSidebar"] .stSelectbox label,
    [data-testid="stSidebar"] .stSlider label,
    [data-testid="stSidebar"] .stCheckbox label {
        color: #94a3b8 !important;
    }
    
    .sidebar-header {
        background: linear-gradient(135deg, rgba(124, 58, 237, 0.2) 0%, rgba(0, 212, 255, 0.2) 100%);
        border-radius: 12px;
        padding: 1rem;
        text-align: center;
        margin-bottom: 1.5rem;
        border: 1px solid rgba(124, 58, 237, 0.3);
    }
    
    .sidebar-header h2 {
        font-size: 1.5rem;
        font-weight: 700;
        background: linear-gradient(135deg, #00d4ff, #7c3aed);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin: 0;
    }
    
    .sidebar-section {
        background: rgba(255, 255, 255, 0.03);
        border-radius: 12px;
        padding: 1rem;
        margin-bottom: 1rem;
        border: 1px solid rgba(255, 255, 255, 0.05);
    }
    
    .sidebar-section-title {
        font-size: 0.8rem;
        font-weight: 600;
        color: #64748b;
        text-transform: uppercase;
        letter-spacing: 1px;
        margin-bottom: 0.75rem;
    }
    
    /* Alert cards */
    .alert-card {
        border-radius: 12px;
        padding: 1rem 1.25rem;
        margin-bottom: 0.75rem;
        border-left: 4px solid;
        background: rgba(255, 255, 255, 0.03);
        transition: all 0.2s ease;
    }
    
    .alert-card:hover {
        background: rgba(255, 255, 255, 0.06);
        transform: translateX(4px);
    }
    
    .alert-critical {
        border-color: #ef4444;
        background: linear-gradient(90deg, rgba(239, 68, 68, 0.15) 0%, transparent 100%);
    }
    
    .alert-high {
        border-color: #f59e0b;
        background: linear-gradient(90deg, rgba(245, 158, 11, 0.15) 0%, transparent 100%);
    }
    
    .alert-medium {
        border-color: #3b82f6;
        background: linear-gradient(90deg, rgba(59, 130, 246, 0.15) 0%, transparent 100%);
    }
    
    .alert-low {
        border-color: #10b981;
        background: linear-gradient(90deg, rgba(16, 185, 129, 0.15) 0%, transparent 100%);
    }
    
    .alert-title {
        font-weight: 600;
        color: #ffffff;
        font-size: 0.95rem;
    }
    
    .alert-meta {
        font-size: 0.8rem;
        color: #64748b;
        margin-top: 0.25rem;
    }
    
    .alert-message {
        font-size: 0.85rem;
        color: #94a3b8;
        margin-top: 0.5rem;
    }
    
    /* Data tables */
    .stDataFrame {
        border-radius: 12px;
        overflow: hidden;
    }
    
    [data-testid="stDataFrame"] > div {
        background: #16213e !important;
        border-radius: 12px;
    }
    
    /* Tabs */
    .stTabs [data-baseweb="tab-list"] {
        gap: 0.5rem;
        background: transparent;
    }
    
    .stTabs [data-baseweb="tab"] {
        background: rgba(255, 255, 255, 0.05);
        border-radius: 10px;
        color: #94a3b8;
        border: 1px solid transparent;
        padding: 0.75rem 1.5rem;
        transition: all 0.2s ease;
    }
    
    .stTabs [data-baseweb="tab"]:hover {
        background: rgba(255, 255, 255, 0.1);
        color: #ffffff;
    }
    
    .stTabs [aria-selected="true"] {
        background: linear-gradient(135deg, rgba(124, 58, 237, 0.3), rgba(0, 212, 255, 0.3)) !important;
        border-color: rgba(0, 212, 255, 0.5) !important;
        color: #ffffff !important;
    }
    
    /* Buttons */
    .stButton > button {
        background: linear-gradient(135deg, #7c3aed 0%, #00d4ff 100%);
        color: white;
        border: none;
        border-radius: 10px;
        padding: 0.75rem 1.5rem;
        font-weight: 600;
        transition: all 0.3s ease;
        box-shadow: 0 4px 15px rgba(124, 58, 237, 0.3);
    }
    
    .stButton > button:hover {
        transform: translateY(-2px);
        box-shadow: 0 8px 25px rgba(124, 58, 237, 0.4);
    }
    
    /* Select boxes */
    [data-testid="stSelectbox"] > div > div {
        background: #16213e;
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 10px;
    }
    
    /* Sliders */
    .stSlider > div > div > div > div {
        background: linear-gradient(135deg, #7c3aed, #00d4ff);
    }
    
    /* Status badges */
    .status-badge {
        display: inline-flex;
        align-items: center;
        padding: 0.35rem 0.75rem;
        border-radius: 20px;
        font-size: 0.75rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }
    
    .status-healthy { background: rgba(16, 185, 129, 0.2); color: #10b981; }
    .status-warning { background: rgba(245, 158, 11, 0.2); color: #f59e0b; }
    .status-critical { background: rgba(239, 68, 68, 0.2); color: #ef4444; }
    
    /* Pulse animation for live indicator */
    @keyframes pulse {
        0% { box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.7); }
        70% { box-shadow: 0 0 0 10px rgba(16, 185, 129, 0); }
        100% { box-shadow: 0 0 0 0 rgba(16, 185, 129, 0); }
    }
    
    .live-indicator {
        width: 10px;
        height: 10px;
        background: #10b981;
        border-radius: 50%;
        display: inline-block;
        animation: pulse 2s infinite;
        margin-right: 0.5rem;
    }
    
    /* Scrollbar */
    ::-webkit-scrollbar {
        width: 8px;
        height: 8px;
    }
    
    ::-webkit-scrollbar-track {
        background: #1a1a2e;
    }
    
    ::-webkit-scrollbar-thumb {
        background: #334155;
        border-radius: 4px;
    }
    
    ::-webkit-scrollbar-thumb:hover {
        background: #475569;
    }
    
    /* Footer */
    .footer {
        text-align: center;
        padding: 2rem;
        color: #64748b;
        font-size: 0.85rem;
        border-top: 1px solid rgba(255, 255, 255, 0.1);
        margin-top: 2rem;
    }
    
    .footer a {
        color: #00d4ff;
        text-decoration: none;
    }
    
    /* Animations */
    @keyframes fadeIn {
        from { opacity: 0; transform: translateY(10px); }
        to { opacity: 1; transform: translateY(0); }
    }
    
    .animate-fade-in {
        animation: fadeIn 0.5s ease forwards;
    }
    
    /* Glass effect */
    .glass {
        background: rgba(255, 255, 255, 0.05);
        backdrop-filter: blur(10px);
        -webkit-backdrop-filter: blur(10px);
        border: 1px solid rgba(255, 255, 255, 0.1);
    }
    
    /* Glow effects */
    .glow-blue { box-shadow: 0 0 20px rgba(0, 212, 255, 0.3); }
    .glow-purple { box-shadow: 0 0 20px rgba(124, 58, 237, 0.3); }
    .glow-green { box-shadow: 0 0 20px rgba(16, 185, 129, 0.3); }
</style>
""", unsafe_allow_html=True)

# Color schemes for charts
CHART_COLORS = {
    'primary': '#00d4ff',
    'secondary': '#7c3aed',
    'success': '#10b981',
    'warning': '#f59e0b',
    'danger': '#ef4444',
    'info': '#3b82f6',
    'pink': '#ec4899',
    'orange': '#f97316'
}

LOG_LEVEL_COLORS = {
    'DEBUG': '#64748b',
    'INFO': '#3b82f6',
    'WARNING': '#f59e0b',
    'ERROR': '#ef4444',
    'CRITICAL': '#dc2626'
}

ANOMALY_TYPE_COLORS = {
    'TIMING_ANOMALY': '#ef4444',
    'PATTERN_ANOMALY': '#8b5cf6',
    'FREQUENCY_ANOMALY': '#3b82f6',
    'RARE_MESSAGE': '#10b981',
    'SPIKE': '#f59e0b'
}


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
        # Logo and title
        st.markdown("""
        <div class="sidebar-header">
            <h2>🛡️ FortifAI</h2>
            <p style="color: #94a3b8; font-size: 0.85rem; margin: 0.5rem 0 0 0;">
                Intelligent Log Monitoring
            </p>
        </div>
        """, unsafe_allow_html=True)
        
        # Live status
        st.markdown("""
        <div style="display: flex; align-items: center; justify-content: center; margin-bottom: 1.5rem;">
            <span class="live-indicator"></span>
            <span style="color: #10b981; font-weight: 600;">System Online</span>
        </div>
        """, unsafe_allow_html=True)
        
        # Settings section
        st.markdown('<div class="sidebar-section">', unsafe_allow_html=True)
        st.markdown('<div class="sidebar-section-title">⚙️ Settings</div>', unsafe_allow_html=True)
        
        st.session_state.auto_refresh = st.checkbox(
            "🔄 Auto-refresh",
            value=st.session_state.auto_refresh,
            help="Automatically refresh dashboard data"
        )
        
        if st.session_state.auto_refresh:
            st.session_state.refresh_interval = st.slider(
                "Refresh interval",
                min_value=5,
                max_value=120,
                value=st.session_state.refresh_interval,
                format="%d sec"
            )
        
        if st.button("🔄 Refresh Now", use_container_width=True):
            st.session_state.last_refresh = datetime.now()
            st.rerun()
        
        st.markdown('</div>', unsafe_allow_html=True)
        
        # Filters section
        st.markdown('<div class="sidebar-section">', unsafe_allow_html=True)
        st.markdown('<div class="sidebar-section-title">🔍 Filters</div>', unsafe_allow_html=True)
        
        time_range = st.selectbox(
            "📅 Time Range",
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
        
        selected_service = st.selectbox("🖥️ Service", options=services)
        
        log_levels = ["All Levels", "DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        selected_level = st.selectbox("📊 Log Level", options=log_levels)
        
        anomaly_types = ["All Types", "TIMING_ANOMALY", "PATTERN_ANOMALY", "FREQUENCY_ANOMALY", "RARE_MESSAGE", "SPIKE"]
        selected_anomaly_type = st.selectbox("🚨 Anomaly Type", options=anomaly_types)
        
        st.markdown('</div>', unsafe_allow_html=True)
        
        # Info section
        st.markdown('<div class="sidebar-section">', unsafe_allow_html=True)
        st.markdown('<div class="sidebar-section-title">ℹ️ Information</div>', unsafe_allow_html=True)
        st.caption(f"Last refreshed: {st.session_state.last_refresh.strftime('%H:%M:%S')}")
        st.caption(f"Dashboard v1.0.0")
        st.markdown('</div>', unsafe_allow_html=True)
        
        return {
            'time_range': time_range,
            'service': None if selected_service == "All Services" else selected_service,
            'log_level': None if selected_level == "All Levels" else selected_level,
            'anomaly_type': None if selected_anomaly_type == "All Types" else selected_anomaly_type
        }


def render_header():
    """Render the main header."""
    st.markdown("""
    <div class="main-header">
        <h1>🛡️ FortifAI Dashboard</h1>
        <p>Real-Time Log Monitoring & Anomaly Detection powered by Apache Kafka & Isolation Forest</p>
    </div>
    """, unsafe_allow_html=True)


def render_metrics_row(db: DatabaseHandler, filters: Dict[str, Any]):
    """Render the top metrics row with beautiful cards."""
    try:
        stats = db.get_dashboard_stats(filters['time_range'])
        
        col1, col2, col3, col4, col5, col6 = st.columns(6)
        
        with col1:
            st.markdown(f"""
            <div class="metric-card blue">
                <div class="metric-icon">📋</div>
                <div class="metric-value">{stats['total_logs']:,}</div>
                <div class="metric-label">Total Logs</div>
            </div>
            """, unsafe_allow_html=True)
        
        with col2:
            anomaly_status = "critical" if stats['total_anomalies'] > 100 else "warning" if stats['total_anomalies'] > 10 else "healthy"
            st.markdown(f"""
            <div class="metric-card purple">
                <div class="metric-icon">🚨</div>
                <div class="metric-value">{stats['total_anomalies']:,}</div>
                <div class="metric-label">Anomalies</div>
                <span class="status-badge status-{anomaly_status}">{anomaly_status}</span>
            </div>
            """, unsafe_allow_html=True)
        
        with col3:
            error_status = "critical" if stats['error_rate'] > 5 else "warning" if stats['error_rate'] > 1 else "healthy"
            st.markdown(f"""
            <div class="metric-card red">
                <div class="metric-icon">⚠️</div>
                <div class="metric-value">{stats['error_rate']:.1f}%</div>
                <div class="metric-label">Error Rate</div>
                <span class="status-badge status-{error_status}">{error_status}</span>
            </div>
            """, unsafe_allow_html=True)
        
        with col4:
            latency_status = "critical" if stats['avg_response_time'] > 500 else "warning" if stats['avg_response_time'] > 200 else "healthy"
            st.markdown(f"""
            <div class="metric-card orange">
                <div class="metric-icon">⚡</div>
                <div class="metric-value">{stats['avg_response_time']:.0f}ms</div>
                <div class="metric-label">Avg Latency</div>
                <span class="status-badge status-{latency_status}">{latency_status}</span>
            </div>
            """, unsafe_allow_html=True)
        
        with col5:
            st.markdown(f"""
            <div class="metric-card green">
                <div class="metric-icon">🖥️</div>
                <div class="metric-value">{stats['active_services']}</div>
                <div class="metric-label">Active Services</div>
                <span class="status-badge status-healthy">online</span>
            </div>
            """, unsafe_allow_html=True)
        
        with col6:
            alert_status = "critical" if stats['unacked_alerts'] > 5 else "warning" if stats['unacked_alerts'] > 0 else "healthy"
            st.markdown(f"""
            <div class="metric-card purple">
                <div class="metric-icon">🔔</div>
                <div class="metric-value">{stats['unacked_alerts']}</div>
                <div class="metric-label">Active Alerts</div>
                <span class="status-badge status-{alert_status}">{alert_status}</span>
            </div>
            """, unsafe_allow_html=True)
            
    except Exception as e:
        st.error(f"Failed to load metrics: {e}")


def create_log_volume_chart(db: DatabaseHandler, filters: Dict[str, Any]):
    """Create log volume over time chart."""
    try:
        df = db.get_log_volume_trends(filters['time_range'], 'hour')
        
        if df.empty:
            return None
        
        fig = px.area(
            df,
            x='time_bucket',
            y='count',
            color='log_level',
            color_discrete_map=LOG_LEVEL_COLORS,
            labels={'time_bucket': '', 'count': 'Count', 'log_level': 'Level'}
        )
        
        fig.update_layout(
            template='plotly_dark',
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)',
            height=350,
            margin=dict(l=20, r=20, t=30, b=20),
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1,
                bgcolor='rgba(0,0,0,0)'
            ),
            xaxis=dict(
                gridcolor='rgba(255,255,255,0.05)',
                showgrid=True
            ),
            yaxis=dict(
                gridcolor='rgba(255,255,255,0.05)',
                showgrid=True
            ),
            hovermode='x unified'
        )
        
        return fig
        
    except Exception as e:
        st.error(f"Failed to create log volume chart: {e}")
        return None


def create_anomaly_trends_chart(db: DatabaseHandler, filters: Dict[str, Any]):
    """Create anomaly trends chart."""
    try:
        df = db.get_anomaly_trends(filters['time_range'], 'hour')
        
        if df.empty:
            return None
        
        fig = px.bar(
            df,
            x='time_bucket',
            y='count',
            color='anomaly_type',
            color_discrete_map=ANOMALY_TYPE_COLORS,
            labels={'time_bucket': '', 'count': 'Count', 'anomaly_type': 'Type'},
            barmode='stack'
        )
        
        fig.update_layout(
            template='plotly_dark',
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)',
            height=350,
            margin=dict(l=20, r=20, t=30, b=20),
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1,
                bgcolor='rgba(0,0,0,0)'
            ),
            xaxis=dict(
                gridcolor='rgba(255,255,255,0.05)',
                showgrid=True
            ),
            yaxis=dict(
                gridcolor='rgba(255,255,255,0.05)',
                showgrid=True
            ),
            hovermode='x unified'
        )
        
        fig.update_traces(marker_line_width=0)
        
        return fig
        
    except Exception as e:
        st.error(f"Failed to create anomaly trends chart: {e}")
        return None


def create_service_health_charts(db: DatabaseHandler, filters: Dict[str, Any]):
    """Create service health charts."""
    try:
        df = db.get_service_health_summary(filters['time_range'])
        
        if df.empty:
            return None, None
        
        # Donut chart for log distribution
        colors = [CHART_COLORS['primary'], CHART_COLORS['secondary'], CHART_COLORS['success'], 
                  CHART_COLORS['warning'], CHART_COLORS['danger'], CHART_COLORS['info'],
                  CHART_COLORS['pink'], CHART_COLORS['orange']]
        
        fig1 = go.Figure(data=[go.Pie(
            labels=df['service_name'],
            values=df['total_logs'],
            hole=0.6,
            marker=dict(colors=colors[:len(df)]),
            textposition='outside',
            textinfo='label+percent',
            textfont=dict(size=11, color='#94a3b8')
        )])
        
        fig1.update_layout(
            template='plotly_dark',
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)',
            height=300,
            margin=dict(l=20, r=20, t=20, b=20),
            showlegend=False,
            annotations=[dict(
                text='Services',
                x=0.5, y=0.5,
                font_size=14,
                font_color='#94a3b8',
                showarrow=False
            )]
        )
        
        # Bar chart for error rates
        df['error_rate'] = (df['error_count'] + df['critical_count']) / df['total_logs'] * 100
        
        colors = [CHART_COLORS['danger'] if rate > 5 
                  else CHART_COLORS['warning'] if rate > 1 
                  else CHART_COLORS['success'] for rate in df['error_rate']]
        
        fig2 = go.Figure(data=[go.Bar(
            x=df['service_name'],
            y=df['error_rate'],
            marker_color=colors,
            text=[f"{rate:.1f}%" for rate in df['error_rate']],
            textposition='outside',
            textfont=dict(color='#94a3b8')
        )])
        
        fig2.update_layout(
            template='plotly_dark',
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)',
            height=300,
            margin=dict(l=20, r=20, t=20, b=60),
            xaxis=dict(
                gridcolor='rgba(255,255,255,0.05)',
                tickangle=-45
            ),
            yaxis=dict(
                gridcolor='rgba(255,255,255,0.05)',
                title='Error Rate (%)'
            )
        )
        
        return fig1, fig2
        
    except Exception as e:
        st.error(f"Failed to create service health charts: {e}")
        return None, None


def create_response_time_chart(db: DatabaseHandler, filters: Dict[str, Any]):
    """Create response time distribution chart."""
    try:
        df = db.get_recent_logs(
            limit=1000,
            service_name=filters.get('service'),
            time_range_hours=filters['time_range']
        )
        
        if df.empty or df['response_time_ms'].isna().all():
            return None
        
        data = df[df['response_time_ms'].notna()]['response_time_ms']
        
        fig = go.Figure()
        
        fig.add_trace(go.Histogram(
            x=data,
            nbinsx=50,
            marker=dict(
                color='rgba(0, 212, 255, 0.6)',
                line=dict(color='#00d4ff', width=1)
            ),
            hovertemplate='%{x:.0f}ms: %{y} requests<extra></extra>'
        ))
        
        # Add percentile lines
        p50 = data.quantile(0.5)
        p95 = data.quantile(0.95)
        p99 = data.quantile(0.99)
        
        for val, name, color in [(p50, 'P50', '#10b981'), (p95, 'P95', '#f59e0b'), (p99, 'P99', '#ef4444')]:
            fig.add_vline(
                x=val,
                line_dash="dash",
                line_color=color,
                annotation_text=f"{name}: {val:.0f}ms",
                annotation_position="top",
                annotation_font_color=color
            )
        
        fig.update_layout(
            template='plotly_dark',
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)',
            height=300,
            margin=dict(l=20, r=20, t=40, b=20),
            xaxis=dict(
                title='Response Time (ms)',
                gridcolor='rgba(255,255,255,0.05)'
            ),
            yaxis=dict(
                title='Frequency',
                gridcolor='rgba(255,255,255,0.05)'
            ),
            showlegend=False
        )
        
        return fig
        
    except Exception as e:
        st.error(f"Failed to create response time chart: {e}")
        return None


def render_charts(db: DatabaseHandler, filters: Dict[str, Any]):
    """Render all charts."""
    st.markdown("### 📈 Real-Time Analytics")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("""
        <div class="chart-container">
            <div class="chart-title">📊 Log Volume Over Time</div>
        </div>
        """, unsafe_allow_html=True)
        fig = create_log_volume_chart(db, filters)
        if fig:
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No log data available for the selected time range.")
    
    with col2:
        st.markdown("""
        <div class="chart-container">
            <div class="chart-title">🚨 Anomaly Trends</div>
        </div>
        """, unsafe_allow_html=True)
        fig = create_anomaly_trends_chart(db, filters)
        if fig:
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No anomaly data available for the selected time range.")
    
    col1, col2, col3 = st.columns([1, 1, 1])
    
    with col1:
        st.markdown("""
        <div class="chart-container">
            <div class="chart-title">🖥️ Service Distribution</div>
        </div>
        """, unsafe_allow_html=True)
        fig1, _ = create_service_health_charts(db, filters)
        if fig1:
            st.plotly_chart(fig1, use_container_width=True)
    
    with col2:
        st.markdown("""
        <div class="chart-container">
            <div class="chart-title">⚠️ Error Rate by Service</div>
        </div>
        """, unsafe_allow_html=True)
        _, fig2 = create_service_health_charts(db, filters)
        if fig2:
            st.plotly_chart(fig2, use_container_width=True)
    
    with col3:
        st.markdown("""
        <div class="chart-container">
            <div class="chart-title">⚡ Response Time Distribution</div>
        </div>
        """, unsafe_allow_html=True)
        fig = create_response_time_chart(db, filters)
        if fig:
            st.plotly_chart(fig, use_container_width=True)


def render_alerts_section(db: DatabaseHandler):
    """Render active alerts section."""
    st.markdown("### 🔔 Active Alerts")
    
    try:
        df = db.get_alerts(acknowledged=False, limit=10)
        
        if df.empty:
            st.markdown("""
            <div style="text-align: center; padding: 2rem; background: rgba(16, 185, 129, 0.1); 
                        border-radius: 12px; border: 1px solid rgba(16, 185, 129, 0.3);">
                <div style="font-size: 2rem; margin-bottom: 0.5rem;">✅</div>
                <div style="color: #10b981; font-weight: 600;">All Clear</div>
                <div style="color: #64748b; font-size: 0.85rem;">No active alerts at this time</div>
            </div>
            """, unsafe_allow_html=True)
            return
        
        for _, alert in df.iterrows():
            severity_class = alert['severity'].lower()
            icon = {'CRITICAL': '🔴', 'HIGH': '🟠', 'MEDIUM': '🔵', 'LOW': '🟢'}.get(alert['severity'], '⚪')
            
            st.markdown(f"""
            <div class="alert-card alert-{severity_class}">
                <div class="alert-title">{icon} {alert['title']}</div>
                <div class="alert-meta">{alert['timestamp']} • {alert['service_name']} • {alert['severity']}</div>
                <div class="alert-message">{alert['message']}</div>
            </div>
            """, unsafe_allow_html=True)
                
    except Exception as e:
        st.error(f"Failed to load alerts: {e}")


def render_anomalies_table(db: DatabaseHandler, filters: Dict[str, Any]):
    """Render recent anomalies table."""
    try:
        df = db.get_recent_anomalies(
            limit=50,
            anomaly_type=filters.get('anomaly_type'),
            time_range_hours=filters['time_range']
        )
        
        if df.empty:
            st.markdown("""
            <div style="text-align: center; padding: 2rem; background: rgba(16, 185, 129, 0.1); 
                        border-radius: 12px; border: 1px solid rgba(16, 185, 129, 0.3);">
                <div style="font-size: 2rem; margin-bottom: 0.5rem;">🎉</div>
                <div style="color: #10b981; font-weight: 600;">No Anomalies Detected</div>
                <div style="color: #64748b; font-size: 0.85rem;">System is operating normally</div>
            </div>
            """, unsafe_allow_html=True)
            return
        
        # Format data
        df['Time'] = pd.to_datetime(df['timestamp']).dt.strftime('%m/%d %H:%M:%S')
        df['Score'] = df['anomaly_score'].apply(lambda x: f"{x:.3f}")
        
        severity_icons = {'CRITICAL': '🔴', 'HIGH': '🟠', 'MEDIUM': '🟡', 'LOW': '🟢'}
        df['Severity'] = df['severity'].apply(lambda x: f"{severity_icons.get(x, '⚪')} {x}")
        
        display_df = df[['Time', 'service_name', 'anomaly_type', 'Severity', 'Score', 'description']].copy()
        display_df.columns = ['Time', 'Service', 'Type', 'Severity', 'Score', 'Description']
        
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
                ),
                "Description": st.column_config.TextColumn(
                    "Description",
                    width="large"
                )
            }
        )
        
    except Exception as e:
        st.error(f"Failed to load anomalies: {e}")


def render_logs_table(db: DatabaseHandler, filters: Dict[str, Any]):
    """Render recent logs table."""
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
        
        # Format data
        df['Time'] = pd.to_datetime(df['timestamp']).dt.strftime('%m/%d %H:%M:%S')
        df['Latency'] = df['response_time_ms'].apply(lambda x: f"{x:.0f}ms" if pd.notna(x) else '-')
        
        level_icons = {'CRITICAL': '🔴', 'ERROR': '🟠', 'WARNING': '🟡', 'INFO': '🔵', 'DEBUG': '⚪'}
        df['Level'] = df['log_level'].apply(lambda x: f"{level_icons.get(x, '⚪')} {x}")
        
        display_df = df[['Time', 'service_name', 'Level', 'endpoint', 'Latency', 'status_code', 'message']].copy()
        display_df.columns = ['Time', 'Service', 'Level', 'Endpoint', 'Latency', 'Status', 'Message']
        
        st.dataframe(
            display_df,
            use_container_width=True,
            height=400,
            column_config={
                "Message": st.column_config.TextColumn(
                    "Message",
                    width="large"
                )
            }
        )
        
    except Exception as e:
        st.error(f"Failed to load logs: {e}")


def main():
    """Main dashboard entry point."""
    # Render sidebar and get filters
    filters = render_sidebar()
    
    # Render header
    render_header()
    
    # Get database connection
    db = get_database_connection()
    
    if db is None:
        st.markdown("""
        <div style="text-align: center; padding: 4rem 2rem; 
                    background: linear-gradient(135deg, rgba(239, 68, 68, 0.1), rgba(139, 69, 19, 0.1)); 
                    border-radius: 20px; border: 1px solid rgba(239, 68, 68, 0.3); margin: 2rem 0;">
            <div style="font-size: 4rem; margin-bottom: 1rem;">⚠️</div>
            <h2 style="color: #ef4444; margin-bottom: 1rem;">Database Connection Failed</h2>
            <p style="color: #94a3b8; max-width: 500px; margin: 0 auto;">
                Unable to connect to the database. Please ensure PostgreSQL is running and 
                properly configured. Run <code>docker-compose up -d</code> to start all services.
            </p>
        </div>
        """, unsafe_allow_html=True)
        return
    
    # Auto-refresh logic
    if st.session_state.auto_refresh:
        time_since_refresh = (datetime.now() - st.session_state.last_refresh).total_seconds()
        if time_since_refresh >= st.session_state.refresh_interval:
            st.session_state.last_refresh = datetime.now()
            st.rerun()
    
    # Render metrics row
    render_metrics_row(db, filters)
    
    # Spacer
    st.markdown("<div style='height: 2rem;'></div>", unsafe_allow_html=True)
    
    # Create tabs for different views
    tab1, tab2, tab3, tab4 = st.tabs(["📊 Overview", "🚨 Anomalies", "📜 Logs", "🔔 Alerts"])
    
    with tab1:
        render_charts(db, filters)
    
    with tab2:
        st.markdown("### 🚨 Detected Anomalies")
        st.markdown("""
        <p style="color: #64748b; margin-bottom: 1.5rem;">
            Real-time anomaly detection using Isolation Forest machine learning algorithm.
            Anomalies are scored from 0 (normal) to 1 (highly anomalous).
        </p>
        """, unsafe_allow_html=True)
        render_anomalies_table(db, filters)
    
    with tab3:
        st.markdown("### 📜 Recent Log Entries")
        st.markdown("""
        <p style="color: #64748b; margin-bottom: 1.5rem;">
            Live log stream from all connected microservices via Apache Kafka.
        </p>
        """, unsafe_allow_html=True)
        render_logs_table(db, filters)
    
    with tab4:
        render_alerts_section(db)
    
    # Footer
    st.markdown("""
    <div style="text-align: center; padding: 2rem 0; margin-top: 3rem; 
                border-top: 1px solid rgba(255,255,255,0.1);">
        <p style="color: #475569; font-size: 0.85rem;">
            🛡️ <strong>FortifAI</strong> • Real-Time Log Monitoring & Anomaly Detection<br>
            <span style="color: #64748b;">Powered by Apache Kafka • PostgreSQL • Isolation Forest ML</span>
        </p>
    </div>
    """, unsafe_allow_html=True)


if __name__ == "__main__":
    main()
