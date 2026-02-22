# NLP AI Platform Architecture

## System Overview

The NLP AI Platform is a modern, full-stack application combining:
- **Frontend**: Next.js React application
- **Backend**: FastAPI with async/await
- **AI Engine**: Modular LLM + RAG system
- **Infrastructure**: PostgreSQL, Redis, Milvus vector store

## Core Components

### 1. Frontend (apps/web/)
Next.js application with:
- Server-side rendering (SSR)
- API client for backend integration
- Feature-based architecture
- Tailwind CSS styling

### 2. Backend (apps/api/)
FastAPI application with:
- Async request handling
- LLM integration (OpenAI, Anthropic, Local)
- RAG pipeline
- Background job processing (Celery)

### 3. AI Engine (apps/api/ai/)
Advanced NLP components:
- **Core**: LLM abstraction layer
- **RAG**: Retrieval-Augmented Generation
- **Prompts**: Template system for prompt engineering
- **Processing**: Text chunking, tokenization
- **Memory**: Conversation state management

## Architecture Pattern

```
Request Flow:
Client (Next.js) 
  → FastAPI Router 
  → Feature Service 
  → AI Engine 
  → LLM/RAG Components 
  → Response
```

## Development

### Prerequisites
- Node.js 20+
- Python 3.11+
- Docker & Docker Compose
- PostgreSQL 16
- Redis 7
- Milvus Vector Store

### Quick Start

```bash
# Setup environment
./scripts/setup_env.sh

# Start services
docker-compose up -d

# Frontend: http://localhost:3000
# Backend: http://localhost:8000
# API Docs: http://localhost:8000/docs
```

### Running Tests

```bash
./scripts/run_tests.sh
```

## API Endpoints

### Chat API
- `POST /api/ai/chat` - Send message to AI
- `GET /api/ai/history/{conversation_id}` - Get conversation history

### RAG API
- `POST /api/ai/rag` - Retrieve relevant documents

## Configuration

Key configuration files:
- `apps/api/ai/config/model_config.yaml` - LLM & RAG settings
- `apps/api/ai/config/logging_config.yaml` - Logging configuration
- `docker-compose.yml` - Infrastructure setup

## Deployment

Production deployment via Docker:
```bash
docker-compose -f docker-compose.yml up -d
```

## License

MIT
