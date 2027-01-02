from fastapi import APIRouter, Request

from core.domain.conversation import ConversationId
from core.domain.message import Message, MessageRole
from infrastructure.http.schemas import ChatRequest, ChatResponse
from infrastructure.http.time_limit import run_with_time_limit


router = APIRouter()


@router.post("/v1/chat")
async def chat(body: ChatRequest, request: Request) -> ChatResponse:
    """Traduz a solicitação, aciona a Application Layer e traduz a resposta."""
    message = Message(content=body.message, role=MessageRole.USER)
    conversation_id = (
        None if body.conversation_id is None else ConversationId(body.conversation_id)
    )

    response = await run_with_time_limit(
        request.state.chat_service.send(message, conversation_id),
        request.state.request_timeout,
    )

    return ChatResponse.from_response(response)
