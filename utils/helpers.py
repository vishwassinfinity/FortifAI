"""
FortifAI - Utility Functions
Common helper functions used across the application.
"""

import os
import json
import logging
import hashlib
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Union
import uuid

import numpy as np
import pandas as pd


logger = logging.getLogger(__name__)


def generate_uuid() -> str:
    """Generate a unique UUID string."""
    return str(uuid.uuid4())


def generate_request_id() -> str:
    """Generate a request ID for tracing."""
    return f"req-{uuid.uuid4().hex[:16]}"


def parse_timestamp(timestamp: Union[str, datetime, None]) -> datetime:
    """
    Parse timestamp from various formats to datetime.
    
    Args:
        timestamp: String timestamp, datetime object, or None
        
    Returns:
        datetime object
    """
    if timestamp is None:
        return datetime.utcnow()
    
    if isinstance(timestamp, datetime):
        return timestamp
    
    # Try different formats
    formats = [
        "%Y-%m-%dT%H:%M:%S.%fZ",
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%dT%H:%M:%S.%f",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S.%f",
        "%Y-%m-%d %H:%M:%S",
    ]
    
    for fmt in formats:
        try:
            return datetime.strptime(timestamp, fmt)
        except ValueError:
            continue
    
    # Try ISO format parsing
    try:
        return datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
    except:
        pass
    
    logger.warning(f"Could not parse timestamp: {timestamp}, using current time")
    return datetime.utcnow()


def format_timestamp(dt: datetime, include_ms: bool = True) -> str:
    """
    Format datetime to ISO 8601 string.
    
    Args:
        dt: datetime object
        include_ms: Whether to include milliseconds
        
    Returns:
        ISO 8601 formatted string
    """
    if include_ms:
        return dt.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def time_ago(dt: datetime) -> str:
    """
    Get human-readable time ago string.
    
    Args:
        dt: datetime object
        
    Returns:
        Human-readable string like "2 hours ago"
    """
    now = datetime.utcnow()
    delta = now - dt
    
    seconds = delta.total_seconds()
    
    if seconds < 60:
        return "just now"
    elif seconds < 3600:
        minutes = int(seconds / 60)
        return f"{minutes} minute{'s' if minutes > 1 else ''} ago"
    elif seconds < 86400:
        hours = int(seconds / 3600)
        return f"{hours} hour{'s' if hours > 1 else ''} ago"
    else:
        days = int(seconds / 86400)
        return f"{days} day{'s' if days > 1 else ''} ago"


def calculate_percentile(values: List[float], percentile: float) -> float:
    """
    Calculate percentile from a list of values.
    
    Args:
        values: List of numeric values
        percentile: Percentile to calculate (0-100)
        
    Returns:
        Percentile value
    """
    if not values:
        return 0.0
    
    return float(np.percentile(values, percentile))


def calculate_statistics(values: List[float]) -> Dict[str, float]:
    """
    Calculate common statistics for a list of values.
    
    Args:
        values: List of numeric values
        
    Returns:
        Dictionary with statistics
    """
    if not values:
        return {
            'count': 0,
            'mean': 0.0,
            'std': 0.0,
            'min': 0.0,
            'max': 0.0,
            'p50': 0.0,
            'p95': 0.0,
            'p99': 0.0
        }
    
    arr = np.array(values)
    
    return {
        'count': len(values),
        'mean': float(np.mean(arr)),
        'std': float(np.std(arr)),
        'min': float(np.min(arr)),
        'max': float(np.max(arr)),
        'p50': float(np.percentile(arr, 50)),
        'p95': float(np.percentile(arr, 95)),
        'p99': float(np.percentile(arr, 99))
    }


def chunk_list(lst: List[Any], chunk_size: int) -> List[List[Any]]:
    """
    Split a list into chunks of specified size.
    
    Args:
        lst: List to split
        chunk_size: Size of each chunk
        
    Returns:
        List of chunks
    """
    return [lst[i:i + chunk_size] for i in range(0, len(lst), chunk_size)]


def safe_get(d: Dict[str, Any], *keys, default: Any = None) -> Any:
    """
    Safely get a nested value from a dictionary.
    
    Args:
        d: Dictionary to access
        keys: Keys to traverse
        default: Default value if not found
        
    Returns:
        Value or default
    """
    result = d
    for key in keys:
        if isinstance(result, dict):
            result = result.get(key, default)
        else:
            return default
    return result


def hash_string(s: str) -> str:
    """
    Create a SHA-256 hash of a string.
    
    Args:
        s: String to hash
        
    Returns:
        Hexadecimal hash string
    """
    return hashlib.sha256(s.encode()).hexdigest()


def truncate_string(s: str, max_length: int = 100, suffix: str = "...") -> str:
    """
    Truncate a string to a maximum length.
    
    Args:
        s: String to truncate
        max_length: Maximum length
        suffix: Suffix to add if truncated
        
    Returns:
        Truncated string
    """
    if len(s) <= max_length:
        return s
    return s[:max_length - len(suffix)] + suffix


def format_bytes(size: int) -> str:
    """
    Format byte size to human-readable string.
    
    Args:
        size: Size in bytes
        
    Returns:
        Human-readable string
    """
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size < 1024.0:
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{size:.2f} PB"


def format_duration(seconds: float) -> str:
    """
    Format duration in seconds to human-readable string.
    
    Args:
        seconds: Duration in seconds
        
    Returns:
        Human-readable string
    """
    if seconds < 1:
        return f"{seconds * 1000:.0f}ms"
    elif seconds < 60:
        return f"{seconds:.1f}s"
    elif seconds < 3600:
        minutes = int(seconds / 60)
        secs = int(seconds % 60)
        return f"{minutes}m {secs}s"
    else:
        hours = int(seconds / 3600)
        minutes = int((seconds % 3600) / 60)
        return f"{hours}h {minutes}m"


def sanitize_log_message(message: str, max_length: int = 1000) -> str:
    """
    Sanitize a log message by removing sensitive data and limiting length.
    
    Args:
        message: Log message to sanitize
        max_length: Maximum allowed length
        
    Returns:
        Sanitized message
    """
    # Remove common sensitive patterns
    import re
    
    patterns = [
        (r'password["\']?\s*[:=]\s*["\']?[^\s"\']+', 'password=***'),
        (r'token["\']?\s*[:=]\s*["\']?[^\s"\']+', 'token=***'),
        (r'api[_-]?key["\']?\s*[:=]\s*["\']?[^\s"\']+', 'api_key=***'),
        (r'secret["\']?\s*[:=]\s*["\']?[^\s"\']+', 'secret=***'),
        (r'\b\d{16}\b', '****-****-****-****'),  # Credit card
        (r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', '[email]'),
    ]
    
    sanitized = message
    for pattern, replacement in patterns:
        sanitized = re.sub(pattern, replacement, sanitized, flags=re.IGNORECASE)
    
    return truncate_string(sanitized, max_length)


def get_severity_color(severity: str) -> str:
    """
    Get color code for severity level.
    
    Args:
        severity: Severity string
        
    Returns:
        Color hex code
    """
    colors = {
        'CRITICAL': '#dc3545',
        'HIGH': '#fd7e14',
        'MEDIUM': '#ffc107',
        'LOW': '#28a745',
        'INFO': '#17a2b8',
        'DEBUG': '#6c757d'
    }
    return colors.get(severity.upper(), '#6c757d')


def get_log_level_priority(level: str) -> int:
    """
    Get numeric priority for log level.
    
    Args:
        level: Log level string
        
    Returns:
        Priority number (higher = more severe)
    """
    priorities = {
        'DEBUG': 0,
        'INFO': 1,
        'WARNING': 2,
        'ERROR': 3,
        'CRITICAL': 4
    }
    return priorities.get(level.upper(), 1)


def merge_dicts(*dicts: Dict[str, Any]) -> Dict[str, Any]:
    """
    Deep merge multiple dictionaries.
    
    Args:
        dicts: Dictionaries to merge
        
    Returns:
        Merged dictionary
    """
    result = {}
    for d in dicts:
        for key, value in d.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = merge_dicts(result[key], value)
            else:
                result[key] = value
    return result


def create_time_buckets(
    start_time: datetime,
    end_time: datetime,
    bucket_size: timedelta
) -> List[Dict[str, datetime]]:
    """
    Create time buckets for aggregation.
    
    Args:
        start_time: Start of time range
        end_time: End of time range
        bucket_size: Size of each bucket
        
    Returns:
        List of bucket dictionaries with start and end times
    """
    buckets = []
    current = start_time
    
    while current < end_time:
        bucket_end = min(current + bucket_size, end_time)
        buckets.append({
            'start': current,
            'end': bucket_end
        })
        current = bucket_end
    
    return buckets


def rate_limiter(max_calls: int, period: float):
    """
    Simple rate limiter decorator.
    
    Args:
        max_calls: Maximum number of calls allowed
        period: Time period in seconds
        
    Returns:
        Decorator function
    """
    import time
    from functools import wraps
    from collections import deque
    
    calls = deque()
    
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            now = time.time()
            
            # Remove old calls
            while calls and calls[0] < now - period:
                calls.popleft()
            
            # Check rate limit
            if len(calls) >= max_calls:
                sleep_time = calls[0] + period - now
                if sleep_time > 0:
                    time.sleep(sleep_time)
            
            calls.append(now)
            return func(*args, **kwargs)
        
        return wrapper
    
    return decorator


class MovingAverage:
    """Calculate moving average over a window of values."""
    
    def __init__(self, window_size: int = 100):
        self.window_size = window_size
        self.values = []
        self._sum = 0.0
    
    def add(self, value: float) -> float:
        """Add a value and return current average."""
        self.values.append(value)
        self._sum += value
        
        if len(self.values) > self.window_size:
            self._sum -= self.values.pop(0)
        
        return self.average
    
    @property
    def average(self) -> float:
        """Get current average."""
        if not self.values:
            return 0.0
        return self._sum / len(self.values)
    
    @property
    def count(self) -> int:
        """Get number of values in window."""
        return len(self.values)


class ExponentialMovingAverage:
    """Calculate exponential moving average."""
    
    def __init__(self, alpha: float = 0.1):
        self.alpha = alpha
        self._ema = None
    
    def add(self, value: float) -> float:
        """Add a value and return current EMA."""
        if self._ema is None:
            self._ema = value
        else:
            self._ema = self.alpha * value + (1 - self.alpha) * self._ema
        return self._ema
    
    @property
    def value(self) -> Optional[float]:
        """Get current EMA value."""
        return self._ema
