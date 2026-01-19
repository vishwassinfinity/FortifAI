FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY consumer/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY consumer/anomaly_detector.py ./anomaly_detector.py
COPY models/ ./models/
COPY database/ ./database/

# Create directory for trained models
RUN mkdir -p /app/models/trained

# Run the consumer
CMD ["python", "-u", "anomaly_detector.py"]
