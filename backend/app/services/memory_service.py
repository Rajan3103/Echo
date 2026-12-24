import asyncio
from functools import lru_cache
from typing import List, Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete
from app.core.chroma import ChromaDBClient
from app.models.memory import Memory

# We load the embedding model once, on first use. This uses CPU and downloads to ~/.cache/huggingface if not present.
# For production, consider OpenAI embeddings or running a dedicated inference container.
@lru_cache(maxsize=1)
def get_embedding_model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer('all-MiniLM-L6-v2')

def get_collection(user_id: int):
    client = ChromaDBClient.get_client()
    return client.get_or_create_collection(name=f"echo_memories_user_{user_id}")

async def add_memory(db: AsyncSession, user_id: int, content: str, memory_type: str, category: str) -> Memory:
    # 1. Save to Postgres
    db_memory = Memory(
        user_id=user_id,
        content=content,
        memory_type=memory_type,
        category=category
    )
    db.add(db_memory)
    await db.commit()
    await db.refresh(db_memory)

    # 2. Generate Embedding
    vector = get_embedding_model().encode(content).tolist()

    # 3. Save to ChromaDB
    collection = get_collection(user_id)
    collection.add(
        embeddings=[vector],
        documents=[content],
        metadatas=[{"id": db_memory.id, "type": memory_type, "category": category}],
        ids=[str(db_memory.id)]
    )

    return db_memory

async def search_memories(user_id: int, query: str, limit: int = 5) -> List[Dict[str, Any]]:
    # Chroma and the embedding model are synchronous, so keep them off the event loop
    return await asyncio.to_thread(_search_memories, user_id, query, limit)

def _search_memories(user_id: int, query: str, limit: int) -> List[Dict[str, Any]]:
    collection = get_collection(user_id)
    # Check if collection is empty
    if collection.count() == 0:
        return []
        
    query_vector = get_embedding_model().encode(query).tolist()
    results = collection.query(
        query_embeddings=[query_vector],
        n_results=limit
    )
    
    if not results['documents'] or not results['documents'][0]:
        return []
        
    memories = []
    for i in range(len(results['documents'][0])):
        memories.append({
            "id": int(results['metadatas'][0][i]['id']),
            "content": results['documents'][0][i],
            "type": results['metadatas'][0][i]['type'],
            "category": results['metadatas'][0][i]['category'],
            "distance": results['distances'][0][i] if 'distances' in results and results['distances'] else 0.0
        })
        
    return memories

async def delete_memory(db: AsyncSession, user_id: int, memory_id: int):
    # Check ownership
    result = await db.execute(select(Memory).where(Memory.id == memory_id, Memory.user_id == user_id))
    db_memory = result.scalar_one_or_none()
    if not db_memory:
        return False
        
    # Delete from ChromaDB
    collection = get_collection(user_id)
    try:
        collection.delete(ids=[str(memory_id)])
    except Exception as e:
        pass # Ignore if not found in chroma
        
    # Delete from Postgres
    await db.execute(delete(Memory).where(Memory.id == memory_id))
    await db.commit()
    return True
