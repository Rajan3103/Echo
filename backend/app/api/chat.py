import json
import os
import shutil
from typing import List
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload
from app.api.auth_deps import get_current_active_user
from app.core.deps import get_db
from app.core.logging import logger
from app.models.user import User
from app.models.chat import Conversation, Message, Folder, Attachment
from app.schemas.chat import ConversationCreate, ConversationResponse, MessageCreate, MessageResponse, ChatStreamRequest
from app.services.llm import generate_chat_stream

router = APIRouter()

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.get("/conversations", response_model=List[ConversationResponse])
async def get_conversations(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    result = await db.execute(
        select(Conversation)
        .where(Conversation.user_id == current_user.id)
        .options(selectinload(Conversation.messages))
        .order_by(Conversation.updated_at.desc())
    )
    return result.scalars().all()

@router.post("/conversations", response_model=ConversationResponse)
async def create_conversation(
    conv_in: ConversationCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    db_conv = Conversation(
        **conv_in.model_dump(),
        user_id=current_user.id
    )
    db.add(db_conv)
    await db.commit()
    await db.refresh(db_conv)
    await db.refresh(db_conv, ["messages"])
    return db_conv

@router.get("/conversations/{conv_id}/messages", response_model=List[MessageResponse])
async def get_messages(
    conv_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    # Verify ownership
    result = await db.execute(select(Conversation).where(Conversation.id == conv_id, Conversation.user_id == current_user.id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Conversation not found")
        
    messages = await db.execute(select(Message).where(Message.conversation_id == conv_id).order_by(Message.created_at.asc(), Message.id.asc()))
    return messages.scalars().all()

@router.post("/stream")
async def chat_stream(
    request: ChatStreamRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    # 1. Verify conversation
    conv_result = await db.execute(select(Conversation).where(Conversation.id == request.conversation_id, Conversation.user_id == current_user.id))
    conv = conv_result.scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    # 2. Save user message
    user_msg = Message(conversation_id=conv.id, role="user", content=request.message)
    db.add(user_msg)
    
    # Update conversation timestamp
    conv.updated_at = func.now()
    await db.commit()

    # 3. Retrieve context for LLM
    msgs_result = await db.execute(
        select(Message)
        .where(Message.conversation_id == conv.id)
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(20) # Latest messages only
    )
    history = list(reversed(msgs_result.scalars().all())) # Oldest first for the LLM
    message_dicts = []
    
    # RAG Pipeline: Fetch relevant memories
    from app.services.memory_service import search_memories
    memories = []
    try:
        memories = await search_memories(current_user.id, request.message, limit=3)
    except Exception as e:
        logger.warning(f"Memory retrieval failed: {e}")

    system_prompt = conv.system_prompt
    if memories:
        memory_context = "\n".join([f"- {m['content']} (Type: {m['type']})" for m in memories])
        system_prompt = system_prompt or "You are Echo, a helpful AI operating system."
        system_prompt += f"\n\nContextual Memories Retrieved for this turn:\n{memory_context}"
    if system_prompt:
        message_dicts.append({"role": "system", "content": system_prompt})

    for m in history:
        message_dicts.append({"role": m.role, "content": m.content})

    # 4. Generate SSE Stream
    async def sse_generator():
        full_response = ""
        async for chunk in generate_chat_stream(request.provider, request.model, message_dicts, db, current_user.id):
            data = chunk.removeprefix("data: ").strip()
            if data == "[DONE]":
                # Save before signalling completion so the client can reload the conversation right away
                if full_response:
                    db.add(Message(conversation_id=conv.id, role="assistant", content=full_response))
                    await db.commit()
            else:
                full_response += json.loads(data).get("content") or ""
            yield chunk

    return StreamingResponse(sse_generator(), media_type="text/event-stream")

@router.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    message_id: int = Form(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    file_path = os.path.join(UPLOAD_DIR, file.filename)
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    db_attachment = Attachment(
        message_id=message_id,
        file_name=file.filename,
        file_type=file.content_type,
        file_path=file_path
    )
    db.add(db_attachment)
    await db.commit()
    return {"filename": file.filename, "id": db_attachment.id}
