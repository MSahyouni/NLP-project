from fastapi import APIRouter, HTTPException
from .schema import ChatRequest, ChatResponse, RAGRequest, RAGResponse
from .service import AIService

router = APIRouter()
ai_service = AIService()


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """Chat endpoint with LLM."""
    try:
        response = await ai_service.chat(
            message=request.message,
            conversation_id=request.conversation_id
        )
        return response
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/rag", response_model=RAGResponse)
async def rag(request: RAGRequest):
    """RAG endpoint for retrieval."""
    try:
        results = await ai_service.retrieve(
            query=request.query,
            top_k=request.top_k
        )
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/history/{conversation_id}")
async def get_history(conversation_id: str):
    """Get conversation history."""
    try:
        history = await ai_service.get_conversation_history(conversation_id)
        return {"messages": history}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
