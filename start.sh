#!/bin/bash

echo "🚀 Starting Finance Live Tracker..."
echo ""

# Check if .env exists, if not create from example
if [ ! -f .env ]; then
    echo "📝 Creating .env file from .env.example..."
    cat > .env << EOF
DATABASE_URL=postgresql://financeuser:financepass@db:5432/financedb
REDIS_URL=redis://redis:6379

# API Keys (optional - for enhanced features)
ZILLOW_API_KEY=
REDFIN_API_KEY=
EBAY_API_KEY=

# Application Settings
DEBUG=True
SECRET_KEY=change-this-secret-key-in-production-$(openssl rand -hex 32)
EOF
    echo "✅ .env file created"
fi

echo ""
echo "🐳 Starting Docker containers..."
docker-compose up -d

echo ""
echo "⏳ Waiting for services to be ready..."
sleep 10

echo ""
echo "✅ Finance Live Tracker is running!"
echo ""
echo "📊 Access the application:"
echo "   Web UI:              http://localhost:8000"
echo "   API Documentation:   http://localhost:8000/docs"
echo "   Health Check:        http://localhost:8000/health"
echo ""
echo "📝 To view logs:"
echo "   docker-compose logs -f"
echo ""
echo "🛑 To stop the application:"
echo "   docker-compose down"
echo ""

