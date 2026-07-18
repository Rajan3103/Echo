import logging
import json
import os
from typing import Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.tools.plugins.vscode_tools import VSCodeWorkspaceTool, VSCodeExtensionTool, VSCodeTerminalTool
from app.core.config import settings

try:
    from google import genai
    has_genai = True
except ImportError:
    has_genai = False

logger = logging.getLogger(__name__)

class VSCodeAgent:
    def __init__(self, db: AsyncSession, user_id: int):
        self.db = db
        self.user_id = user_id
        
        if has_genai and settings.GEMINI_API_KEY:
            self.client = genai.Client(api_key=settings.GEMINI_API_KEY)
            self.model = "gemini-2.5-pro"
        else:
            self.client = None

    async def setup_environment(self, project_path: str, project_type: str) -> Dict[str, Any]:
        """Sets up a workspace based on project type."""
        workspace_tool = VSCodeWorkspaceTool()
        ext_tool = VSCodeExtensionTool()
        
        results = []
        
        # 1. Open / Create folder
        res = await workspace_tool.execute(action="open", path=project_path)
        results.append(res)
        
        # 2. Install extensions based on type
        extensions = []
        if project_type.lower() == "python":
            extensions = ["ms-python.python", "ms-python.vscode-pylance"]
        elif project_type.lower() in ["react", "typescript", "javascript"]:
            extensions = ["esbenp.prettier-vscode", "dbaeumer.vscode-eslint"]
            
        for ext in extensions:
            res = await ext_tool.execute(action="install", extension_id=ext)
            results.append(res)
            
        return {"status": "success", "logs": results}

    async def detect_errors(self, file_path: str, content: str = None) -> Dict[str, Any]:
        """Uses LLM to detect logic or syntax errors in code."""
        if not content:
            # Try to read it
            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
            else:
                return {"status": "error", "message": "File not found and no content provided."}
                
        if not self.client:
            return {"status": "error", "message": "LLM not available."}
            
        prompt = f"Analyze the following code for syntax errors, logic bugs, or security issues. Provide a clear, bulleted list of problems found.\n\nFile: {file_path}\n\n```\n{content}\n```"
        
        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt
            )
            return {"status": "success", "analysis": response.text}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def suggest_edits(self, file_path: str, intent: str, content: str = None) -> Dict[str, Any]:
        """Uses LLM to suggest code edits based on intent."""
        if not content:
            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
            else:
                return {"status": "error", "message": "File not found and no content provided."}
                
        if not self.client:
            return {"status": "error", "message": "LLM not available."}
            
        prompt = f"File: {file_path}\nIntent: {intent}\n\nCurrent Code:\n```\n{content}\n```\n\nPlease provide the complete, updated code that fulfills the intent."
        
        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt
            )
            
            # Optionally, we could automatically apply it via VSCodeWorkspaceTool here.
            # For now, we return the suggestion.
            new_code = response.text
            if "```" in new_code:
                # Strip markdown blocks if present
                lines = new_code.split("```")
                if len(lines) >= 3:
                    new_code = lines[1]
                    if new_code.startswith("python\n") or new_code.startswith("ts\n") or new_code.startswith("js\n"):
                        new_code = new_code.split("\n", 1)[1]
            
            return {"status": "success", "suggested_code": new_code.strip()}
        except Exception as e:
            return {"status": "error", "message": str(e)}
