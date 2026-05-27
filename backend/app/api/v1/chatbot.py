"""Chatbot endpoints with multi-turn persistence.

Pattern: each /sessions/{id}/ask call:
  1. Load session messages (history kept in DB, not forwarded upstream)
  2. Forward query to Dietitian AI service (user_id + meal_query only)
  3. Persist user msg + assistant msg
  4. Return both

Note on multi-turn: the external Dietitian AI API accepts user_id + meal_query
only — it does not accept a history array. Chat history is stored in the DB
for the user's reference, but the upstream AI processes each turn independently.
"""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import CurrentUser
from app.models.chat import ChatMessage, ChatRole, ChatSession
from app.schemas.chat import (
    ChatAskIn, ChatAskOut, ChatMessageOut, ChatSessionCreate, ChatSessionOut, FridgeIn,
)
from app.services.dietitian_ai_client import DietitianAIClient
from app.services.ml_client import MLClient

router = APIRouter()


@router.post("/sessions", response_model=ChatSessionOut, status_code=status.HTTP_201_CREATED)
async def create_session(
    payload: ChatSessionCreate,
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    session = ChatSession(user_id=current.id, title=payload.title)
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return session


@router.get("/sessions", response_model=list[ChatSessionOut])
async def list_sessions(current: CurrentUser, db: Annotated[AsyncSession, Depends(get_db)]):
    rows = (await db.execute(
        select(ChatSession)
        .where(ChatSession.user_id == current.id)
        .order_by(ChatSession.updated_at.desc())
    )).scalars().all()
    return rows


@router.get("/sessions/{session_id}/messages", response_model=list[ChatMessageOut])
async def list_messages(
    session_id: int,
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    sess = await _own_session(session_id, current.id, db)
    rows = (await db.execute(
        select(ChatMessage)
        .where(ChatMessage.session_id == sess.id)
        .order_by(ChatMessage.id)
    )).scalars().all()
    return rows


@router.post("/sessions/{session_id}/ask", response_model=ChatAskOut)
async def ask(
    session_id: int,
    payload: ChatAskIn,
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    sess = await _own_session(session_id, current.id, db)

    # Persist user message FIRST so it's always saved even if upstream fails
    user_msg = ChatMessage(session_id=sess.id, role=ChatRole.USER, content=payload.query)
    db.add(user_msg)
    await db.flush()

    # Forward to Dietitian AI service
    async with DietitianAIClient() as ai:
        result = await ai.get_advice(
            user_id=str(current.id),
            meal_query=payload.query,
        )

    if not result:
        await db.commit()  # save user message
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Dịch vụ AI dinh dưỡng chưa sẵn sàng hoặc không phản hồi. Đã lưu câu hỏi của bạn.",
        )

    answer = result["ai_advice"]
    asst_msg = ChatMessage(session_id=sess.id, role=ChatRole.ASSISTANT, content=answer)
    db.add(asst_msg)
    await db.commit()
    await db.refresh(user_msg)
    await db.refresh(asst_msg)

    return ChatAskOut(
        user_message=user_msg,
        assistant_message=asst_msg,
        retrieved_context=None,
    )


@router.post("/fridge")
async def smart_fridge(payload: FridgeIn, current: CurrentUser):
    """Vietnamese NLP smart-fridge - không persist conversation."""
    async with MLClient() as ml:
        result = await ml.fridge(payload.text, payload.max_cal)
    if not result:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "ML Worker chưa sẵn sàng")
    return result


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(
    session_id: int,
    current: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    sess = await _own_session(session_id, current.id, db)
    await db.delete(sess)
    await db.commit()


# ----- helpers -----

async def _own_session(session_id: int, user_id: int, db: AsyncSession) -> ChatSession:
    sess = (await db.execute(
        select(ChatSession).where(
            ChatSession.id == session_id, ChatSession.user_id == user_id,
        )
    )).scalar_one_or_none()
    if not sess:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Chat session not found")
    return sess
