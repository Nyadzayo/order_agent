# Makefile for NLP Order Chatbot
# Provides convenient commands for development and deployment

.PHONY: help setup start stop restart logs clean test webhook health

# Default target
help:
	@echo "NLP Order Chatbot - Available Commands:"
	@echo ""
	@echo "  setup          - Initial setup and environment configuration"
	@echo "  start          - Start all services"
	@echo "  stop           - Stop all services"
	@echo "  restart        - Restart all services"
	@echo "  logs           - View logs from all services"
	@echo "  clean          - Stop services and remove containers/volumes"
	@echo "  test           - Run system integration tests"
	@echo "  webhook        - Setup Telegram webhook"
	@echo "  health         - Check system health"
	@echo "  db-shell       - Connect to PostgreSQL database"
	@echo "  api-docs       - Open API documentation"
	@echo "  admin          - Open admin dashboard"
	@echo ""

# Setup environment and start services
setup:
	@echo "🚀 Setting up NLP Order Chatbot..."
	@./scripts/setup.sh

# Start all services
start:
	@echo "▶️  Starting services..."
	@docker-compose up -d
	@echo "✅ Services started"
	@echo "   Admin Dashboard: http://localhost:3000"
	@echo "   API Docs: http://localhost:8000/docs"

# Stop all services
stop:
	@echo "⏹️  Stopping services..."
	@docker-compose down
	@echo "✅ Services stopped"

# Restart services
restart: stop start

# View logs
logs:
	@docker-compose logs -f

# Clean everything
clean:
	@echo "🧹 Cleaning up..."
	@docker-compose down -v --remove-orphans
	@docker system prune -f
	@echo "✅ Cleanup complete"

# Run tests
test:
	@echo "🧪 Running system tests..."
	@./scripts/test_system.sh

# Setup webhook
webhook:
	@echo "🔗 Setting up Telegram webhook..."
	@./scripts/setup_webhook.sh

# Check health
health:
	@echo "🏥 Checking system health..."
	@echo ""
	@echo "Database:"
	@curl -s http://localhost:8000/health | grep -o '"database":"[^"]*"' || echo "  ❌ Not responding"
	@echo ""
	@echo "Backend API:"
	@curl -s http://localhost:8000/health | grep -o '"status":"[^"]*"' || echo "  ❌ Not responding"
	@echo ""
	@echo "MCP Tools:"
	@curl -s http://localhost:8080/health | grep -o '"status":"[^"]*"' || echo "  ❌ Not responding"
	@echo ""
	@echo "Admin Dashboard:"
	@curl -s -o /dev/null -w "%{http_code}" http://localhost:3000 | grep -q "200" && echo "  ✅ Healthy" || echo "  ❌ Not responding"

# Database shell access
db-shell:
	@docker-compose exec postgres psql -U orderuser -d orders

# Open API documentation
api-docs:
	@echo "📖 Opening API documentation..."
	@open http://localhost:8000/docs 2>/dev/null || echo "Visit: http://localhost:8000/docs"

# Open admin dashboard
admin:
	@echo "🎛️  Opening admin dashboard..."
	@open http://localhost:3000 2>/dev/null || echo "Visit: http://localhost:3000"

# Development helpers
dev-logs:
	@docker-compose logs -f backend mcp-tools

dev-restart-backend:
	@docker-compose restart backend
	@echo "✅ Backend restarted"

dev-restart-mcp:
	@docker-compose restart mcp-tools
	@echo "✅ MCP Tools restarted"

# Production helpers
prod-deploy:
	@echo "🚀 Production deployment..."
	@docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build

# Backup database
backup-db:
	@echo "💾 Backing up database..."
	@mkdir -p backups
	@docker-compose exec -T postgres pg_dump -U orderuser -d orders > backups/backup-$(shell date +%Y%m%d-%H%M%S).sql
	@echo "✅ Database backup created in backups/"

# Show running services
status:
	@docker-compose ps