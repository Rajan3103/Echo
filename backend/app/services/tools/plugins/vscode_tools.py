import os
import subprocess
import logging
from typing import Dict, Any, Type, List, Optional
from pydantic import BaseModel, Field

from app.services.tools.base import BaseTool, RiskLevel

logger = logging.getLogger(__name__)

class VSCodeWorkspaceParams(BaseModel):
    action: str = Field(..., description="'open', 'create_file', 'read_file', 'delete_file'")
    path: str = Field(..., description="Path to the file or directory")
    content: Optional[str] = Field(None, description="Content for create_file")

class VSCodeWorkspaceTool(BaseTool):
    name = "vscode_workspace"
    description = "Manages files and opens folders in VS Code."
    parameters: Type[BaseModel] = VSCodeWorkspaceParams
    risk_level = RiskLevel.MEDIUM
    category = "vscode"

    async def execute(self, action: str, path: str, content: str = None, **kwargs) -> str:
        try:
            if action == "open":
                # Ensure the path exists
                if not os.path.exists(path):
                    os.makedirs(path, exist_ok=True)
                # Try to open in vscode
                try:
                    subprocess.Popen(["code", path], shell=True)
                    return f"Successfully executed `code {path}`"
                except Exception as e:
                    return f"Failed to run `code` command: {e}. Is VS Code CLI installed?"
            
            elif action == "create_file":
                with open(path, 'w', encoding='utf-8') as f:
                    f.write(content or "")
                return f"Successfully created/updated {path}"
                
            elif action == "read_file":
                with open(path, 'r', encoding='utf-8') as f:
                    return f.read()
                    
            elif action == "delete_file":
                os.remove(path)
                return f"Successfully deleted {path}"
                
            return "Invalid action."
        except Exception as e:
            return f"Error executing workspace tool: {e}"

class VSCodeExtensionParams(BaseModel):
    action: str = Field(..., description="'install' or 'uninstall'")
    extension_id: str = Field(..., description="e.g. 'ms-python.python'")

class VSCodeExtensionTool(BaseTool):
    name = "vscode_extension"
    description = "Installs or uninstalls VS Code extensions."
    parameters: Type[BaseModel] = VSCodeExtensionParams
    risk_level = RiskLevel.LOW
    category = "vscode"

    async def execute(self, action: str, extension_id: str, **kwargs) -> str:
        try:
            flag = "--install-extension" if action == "install" else "--uninstall-extension"
            process = subprocess.run(
                ["code", flag, extension_id], 
                capture_output=True, 
                text=True,
                shell=True
            )
            if process.returncode == 0:
                return f"Successfully {action}ed {extension_id}"
            else:
                return f"Failed to {action} {extension_id}: {process.stderr}"
        except Exception as e:
            return f"Error executing extension tool: {e}. Is VS Code CLI installed?"

class VSCodeTerminalParams(BaseModel):
    command: str = Field(..., description="The command to run")
    cwd: Optional[str] = Field(None, description="Working directory")

class VSCodeTerminalTool(BaseTool):
    name = "vscode_terminal"
    description = "Runs terminal commands for the workspace."
    parameters: Type[BaseModel] = VSCodeTerminalParams
    risk_level = RiskLevel.HIGH
    category = "vscode"

    async def execute(self, command: str, cwd: str = None, **kwargs) -> str:
        try:
            process = subprocess.run(
                command,
                cwd=cwd,
                capture_output=True,
                text=True,
                shell=True
            )
            return f"STDOUT:\n{process.stdout}\nSTDERR:\n{process.stderr}"
        except Exception as e:
            return f"Error executing terminal command: {e}"
