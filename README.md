# NLP AI Platform

Advanced Natural Language Processing platform with Retrieval-Augmented Generation (RAG), built with Next.js, FastAPI, and modern LLM integrations.

## ✨ Features

- **Modern Stack**: Next.js (React) + FastAPI (Python)
- **LLM Agnostic**: Support for OpenAI, Anthropic, and local models
- **RAG Pipeline**: Vector embeddings + semantic search
- **Async First**: Fully async backend with proper concurrency
- **Production Ready**: Docker, testing, logging, monitoring
- **Feature-Based Architecture**: Scalable, maintainable structure

## 🚀 Quick Start

### Prerequisites

- Node.js 20+
- Python 3.11+
- Docker & Docker Compose
- PostgreSQL 16
- Redis 7
- Milvus Vector Store

### Installation

```bash
# Clone and setup
git clone <repo>
cd nlp-project

# Run setup script
bash scripts/setup_env.sh

# Start services
docker-compose up -d
```

### Access Points

- Frontend: http://localhost:3000
- Backend: http://localhost:8000
- API Docs: http://localhost:8000/docs

## 📁 Project Structure

```
nlp-project/
├── apps/
│   ├── web/              # Next.js frontend
│   └── api/              # FastAPI backend
├── docker/               # Dockerfiles
├── scripts/              # Utility scripts
├── docs/                 # Documentation
└── docker-compose.yml    # Infrastructure
```

## 🔧 Development

### Frontend Development

```bash
cd apps/web
npm install
npm run dev
```

### Backend Development

```bash
cd apps/api
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Running Tests

```bash
bash scripts/run_tests.sh
```

## 📚 Documentation

- [Architecture](docs/architecture.md) - System design and components
- [AI Design](docs/ai-design.md) - LLM & RAG implementation
- [API Docs](docs/api.md) - REST API reference

## 🛠️ Configuration

1. Copy `.env.example` to `.env`
2. Fill in your API keys:
   - OpenAI: `OPENAI_API_KEY`
   - Anthropic: `ANTHROPIC_API_KEY`
3. Configure LLM provider in `ai/config/model_config.yaml`

## 📦 Key Dependencies

### Frontend
- Next.js 14
- React 18
- TailwindCSS

### Backend
- FastAPI
- Pydantic
- SQLAlchemy
- Celery
- uvicorn

### AI Components
- Sentence Transformers
- Milvus
- OpenAI SDK
- Anthropic SDK

## 🚢 Deployment

### Docker Deployment

```bash
docker-compose up -d
```

### Environment-Specific

- Development: `docker-compose.yml`
- Production: `docker-compose.prod.yml` (create as needed)

## 🧪 Testing

```bash
# Backend tests
cd apps/api
pytest tests/ -v

# Coverage
pytest tests/ --cov=.
```

## 📝 Contributing

1. Create feature branch: `git checkout -b feature/name`
2. Commit changes: `git commit -am 'Add feature'`
3. Push to branch: `git push origin feature/name`
4. Open Pull Request

## 📄 License

MIT

## 🤝 Support

For issues and questions, please open a GitHub issue or contact the team.

---

**Built with ❤️ for advanced NLP applications**
