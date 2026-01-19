#!/bin/bash
# FortifAI - Startup Script

set -e

echo "======================================"
echo "  FortifAI Log Monitoring Pipeline"
echo "======================================"
echo ""

# Check Docker
if ! command -v docker &> /dev/null; then
    echo "❌ Docker is not installed. Please install Docker first."
    exit 1
fi

if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose is not installed. Please install Docker Compose first."
    exit 1
fi

echo "✅ Docker and Docker Compose are installed"

# Create .env if it doesn't exist
if [ ! -f .env ]; then
    echo "📝 Creating .env file from template..."
    cp .env.example .env
fi

# Build and start services
echo ""
echo "🚀 Starting all services..."
echo ""

docker-compose up --build -d

echo ""
echo "⏳ Waiting for services to be healthy..."
sleep 10

# Check service status
echo ""
echo "📊 Service Status:"
docker-compose ps

echo ""
echo "======================================"
echo "  FortifAI is now running! 🎉"
echo "======================================"
echo ""
echo "📊 Dashboard:    http://localhost:8501"
echo "📡 Kafka UI:     http://localhost:8080"
echo "🗄️  PostgreSQL:  localhost:5432"
echo ""
echo "To view logs:    docker-compose logs -f"
echo "To stop:         docker-compose down"
echo ""
