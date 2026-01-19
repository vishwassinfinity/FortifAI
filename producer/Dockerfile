FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY producer/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Copy producer code
COPY producer/log_producer.py ./log_producer.py

# Run the producer
CMD ["python", "-u", "log_producer.py"]
