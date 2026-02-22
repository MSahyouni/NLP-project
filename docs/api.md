# API Documentation

## Base URL

```
http://localhost:8000
```

## Authentication

Currently using session-based authentication. Future: JWT tokens.

## Endpoints

### Health Check

```http
GET /health
```

**Response:**
```json
{
  "status": "healthy"
}
```

### Chat Endpoint

```http
POST /api/ai/chat
Content-Type: application/json

{
  "message": "What is AI?",
  "conversation_id": "optional-uuid"
}
```

**Request Body:**
- `message` (string, required): User message
- `conversation_id` (string, optional): Existing conversation ID

**Response:**
```json
{
  "response": "AI stands for Artificial Intelligence...",
  "conversation_id": "uuid",
  "sources": []
}
```

**Error Response:**
```json
{
  "detail": "Error message"
}
```

### RAG Endpoint

```http
POST /api/ai/rag
Content-Type: application/json

{
  "query": "Find documents about machine learning",
  "top_k": 5
}
```

**Request Body:**
- `query` (string, required): Search query
- `top_k` (integer, default: 5): Number of results to return

**Response:**
```json
{
  "results": [
    {
      "id": "doc1",
      "content": "...",
      "metadata": {}
    }
  ],
  "scores": [0.95, 0.87]
}
```

### Conversation History

```http
GET /api/ai/history/{conversation_id}
```

**Response:**
```json
{
  "messages": [
    {
      "role": "user",
      "content": "Hello",
      "timestamp": "2024-01-01T12:00:00Z"
    },
    {
      "role": "assistant",
      "content": "Hi! How can I help?",
      "timestamp": "2024-01-01T12:00:01Z"
    }
  ]
}
```

## Error Codes

- `200` - Success
- `400` - Bad request (validation error)
- `401` - Unauthorized
- `404` - Not found
- `500` - Server error

## Rate Limiting

- 100 requests per minute per IP
- 1000 requests per hour per user

## Examples

### Python Client
```python
import httpx

async with httpx.AsyncClient() as client:
    response = await client.post(
        "http://localhost:8000/api/ai/chat",
        json={"message": "Hello"}
    )
    print(response.json())
```

### JavaScript/TypeScript
```typescript
const response = await fetch('http://localhost:8000/api/ai/chat', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ message: 'Hello' })
});
const data = await response.json();
console.log(data);
```

## Interactive API Docs

Swagger UI: `http://localhost:8000/docs`
ReDoc: `http://localhost:8000/redoc`
