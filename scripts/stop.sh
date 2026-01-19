#!/bin/bash
# FortifAI - Shutdown Script

echo "🛑 Stopping FortifAI services..."

docker-compose down

echo "✅ All services stopped"

# Optional: Remove volumes
read -p "Do you want to remove data volumes? (y/N) " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    docker-compose down -v
    echo "✅ Data volumes removed"
fi
