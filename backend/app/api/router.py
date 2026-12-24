from fastapi import APIRouter
from app.api.auth import router as auth_router
from app.api.chat import router as chat_router
from app.api.memory import router as memory_router
from app.api.voice import router as voice_router
from app.api.planner import router as planner_router

from app.api import auth, users, tools, memory, voice, planner, coding, research, email, calendar, github, vscode, plugins, orchestrator, llm, workflow

api_router = APIRouter()

api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(tools.router, prefix="/tools", tags=["tools"])
api_router.include_router(chat_router, prefix="/chat", tags=["chat"])
api_router.include_router(memory_router, prefix="/memory", tags=["memory"])
api_router.include_router(voice_router, prefix="/voice", tags=["voice"])
api_router.include_router(planner_router, prefix="/planner", tags=["planner"])
api_router.include_router(coding.router, prefix="/coding", tags=["coding"])
api_router.include_router(research.router, prefix="/research", tags=["research"])
api_router.include_router(email.router, prefix="/email", tags=["email"])
api_router.include_router(calendar.router, prefix="/calendar", tags=["calendar"])
api_router.include_router(github.router, prefix="/github", tags=["github"])
api_router.include_router(vscode.router, prefix="/vscode", tags=["vscode"])
api_router.include_router(plugins.router, prefix="/plugins", tags=["plugins"])
api_router.include_router(orchestrator.router, prefix="/orchestrator", tags=["orchestrator"])
api_router.include_router(llm.router, prefix="/llm", tags=["llm"])
api_router.include_router(workflow.router, prefix="/workflow", tags=["workflow"])

@api_router.get("/health")
async def health_check():
    return {"status": "ok", "message": "Echo AI is operational"}
