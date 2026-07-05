from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.api.auth_deps import get_current_active_user
from app.core.deps import get_db
from app.models.user import User
from app.models.memory import Memory
from app.schemas.memory import MemoryCreate, MemoryResponse, MemorySearchRequest
from app.services.memory_service import add_memory, delete_memory, search_memories

router = APIRouter()

@router.get("/", response_model=List[MemoryResponse])
async def list_memories(
    category: str = None,
    memory_type: str = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    stmt = select(Memory).where(Memory.user_id == current_user.id)
    if category:
        stmt = stmt.where(Memory.category == category)
    if memory_type:
        stmt = stmt.where(Memory.memory_type == memory_type)
        
    stmt = stmt.order_by(Memory.created_at.desc())
    result = await db.execute(stmt)
    return result.scalars().all()

@router.post("/", response_model=MemoryResponse)
async def create_memory(
    mem_in: MemoryCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    return await add_memory(
        db=db,
        user_id=current_user.id,
        content=mem_in.content,
        memory_type=mem_in.memory_type,
        category=mem_in.category
    )

@router.delete("/{memory_id}")
async def remove_memory(
    memory_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    success = await delete_memory(db, current_user.id, memory_id)
    if not success:
        raise HTTPException(status_code=404, detail="Memory not found")
    return {"status": "success"}

@router.post("/search")
async def search_user_memories(
    req: MemorySearchRequest,
    current_user: User = Depends(get_current_active_user)
):
    results = await search_memories(current_user.id, req.query, req.limit)
    return {"results": results}
