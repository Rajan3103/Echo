import logging
import json
import os
from typing import Dict, Any, List, Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.planner.agent import PlannerAgent
from app.models.planner import Plan
from app.services.file_intelligence.service import FileIntelligenceService
from app.core.config import settings

try:
    from google import genai
    has_genai = True
except ImportError:
    has_genai = False

logger = logging.getLogger(__name__)

class CodingAgent:
    def __init__(self, db: AsyncSession, user_id: int):
        self.db = db
        self.user_id = user_id
        self.planner = PlannerAgent(db, user_id)
        self.file_intel = FileIntelligenceService.get_instance()
        
        if has_genai and settings.GEMINI_API_KEY:
            self.client = genai.Client(api_key=settings.GEMINI_API_KEY)
            self.model = "gemini-2.5-flash"
        else:
            self.client = None

    async def write_code(self, requirement: str) -> Plan:
        """Kicks off an autonomous planner loop to write code based on a requirement."""
        goal = f"As a senior AI software engineer, implement the following requirement: {requirement}. Use code_edit, code_execute, and git tools to complete the task."
        return await self.planner.generate_plan(goal)

    async def analyze_repository(self, repo_path: str) -> Dict[str, Any]:
        """Summarizes the architecture of a full codebase."""
        if not os.path.exists(repo_path):
            return {"status": "error", "message": "Repository not found."}
            
        # We will parse the directory structure, and read key files (README, main.py, package.json, etc.)
        structure = []
        for root, dirs, files in os.walk(repo_path):
            if '.git' in root or 'node_modules' in root or 'venv' in root or '__pycache__' in root:
                continue
            level = root.replace(repo_path, '').count(os.sep)
            indent = ' ' * 4 * (level)
            structure.append(f"{indent}{os.path.basename(root)}/")
            subindent = ' ' * 4 * (level + 1)
            for f in files:
                structure.append(f"{subindent}{f}")
                
        tree = "\n".join(structure[:200]) # Limit tree size
        
        if not self.client:
            return {"status": "success", "tree": tree, "analysis": "LLM not available."}
            
        prompt = f"Analyze the following repository structure and provide a high-level architectural summary.\n\nStructure:\n{tree}"
        
        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt
            )
            return {"status": "success", "tree": tree, "analysis": response.text}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def review_code(self, file_path: str) -> Dict[str, Any]:
        """Analyzes a source file to detect bugs and suggest optimizations."""
        res = self.file_intel.read_file(file_path)
        if res.get("status") != "success":
            return res
            
        text = res.get("text", "")
        
        if not self.client:
            return {"status": "error", "message": "LLM not available."}
            
        prompt = f"Review the following code. Provide: 1. A summary of what it does. 2. Any bugs detected. 3. Optimization suggestions.\n\nCode:\n{text[:50000]}"
        
        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt
            )
            return {"status": "success", "review": response.text}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def debug_error(self, file_path: str, error_trace: str) -> Dict[str, Any]:
        """Analyzes an error trace and the source file to propose a fix."""
        res = self.file_intel.read_file(file_path)
        text = res.get("text", "") if res.get("status") == "success" else "File could not be read."
        
        if not self.client:
            return {"status": "error", "message": "LLM not available."}
            
        prompt = f"I am getting the following error trace:\n{error_trace}\n\nHere is the relevant code:\n{text[:50000]}\n\nExplain why this error is happening and provide the exact fixed code snippet."
        
        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt
            )
            return {"status": "success", "explanation": response.text}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def generate_tests(self, file_path: str) -> Dict[str, Any]:
        """Generates unit tests for a given source file."""
        res = self.file_intel.read_file(file_path)
        if res.get("status") != "success":
            return res
            
        text = res.get("text", "")
        
        if not self.client:
            return {"status": "error", "message": "LLM not available."}
            
        prompt = f"Write comprehensive unit tests for the following code. Use the standard testing framework for the language (e.g. pytest for Python, Jest for JS/TS, JUnit for Java).\n\nCode:\n{text[:50000]}"
        
        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt
            )
            return {"status": "success", "tests_code": response.text}
        except Exception as e:
            return {"status": "error", "message": str(e)}
