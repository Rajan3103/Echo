from fastapi import APIRouter
from app.api.auth import router as auth_router
from app.api.chat import router as chat_router
from app.api.memory import router as memory_router
from app.api.voice import router as voice_router

api_router = APIRouter()

api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(chat_router, prefix="/chat", tags=["chat"])
api_router.include_router(memory_router, prefix="/memory", tags=["memory"])
api_router.include_router(voice_router, prefix="/voice", tags=["voice"])

@api_router.get("/health")
async def health_check():
    return {"status": "ok", "message": "Echo AI is operational"}
