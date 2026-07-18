import os
import subprocess
import difflib
from typing import Dict, Any, Type, Optional
from pydantic import BaseModel, Field
import logging

from app.services.tools.base import BaseTool, RiskLevel

logger = logging.getLogger(__name__)

# Try to import docker
try:
    import docker
    has_docker = True
except ImportError:
    has_docker = False

class CodeEditParams(BaseModel):
    file_path: str = Field(..., description="Absolute path to the file to create or edit.")
    content: str = Field(..., description="The complete code content to write to the file.")
    mode: str = Field("write", description="Mode: 'write' (overwrite/create) or 'append'.")

class CodeEditTool(BaseTool):
    name = "code_edit"
    description = "Writes or appends code to a file on disk. Creates the file if it doesn't exist."
    parameters: Type[BaseModel] = CodeEditParams
    risk_level = RiskLevel.MEDIUM
    category = "coding"

    async def execute(self, file_path: str, content: str, mode: str = "write", **kwargs) -> str:
        try:
            # Ensure directory exists
            os.makedirs(os.path.dirname(os.path.abspath(file_path)), exist_ok=True)
            
            write_mode = "w" if mode == "write" else "a"
            with open(file_path, write_mode, encoding="utf-8") as f:
                f.write(content)
                
            return f"Successfully {mode}d file: {file_path}"
        except Exception as e:
            return f"Error editing file: {e}"

class CodeExecuteParams(BaseModel):
    command: str = Field(..., description="The command to run (e.g. 'python script.py', 'npm start')")
    cwd: str = Field(..., description="The working directory to run the command in")
    use_docker: bool = Field(default=False, description="Whether to sandbox this execution in a docker container")
    image: str = Field(default="python:3.11", description="Docker image to use if use_docker is true")

class CodeExecuteTool(BaseTool):
    name = "code_execute"
    description = "Executes a script or terminal command. Can run natively or sandboxed in Docker."
    parameters: Type[BaseModel] = CodeExecuteParams
    risk_level = RiskLevel.HIGH
    category = "coding"

    async def execute(self, command: str, cwd: str, use_docker: bool = False, image: str = "python:3.11", **kwargs) -> str:
        if use_docker and has_docker:
            try:
                client = docker.from_env()
                # Mount the cwd into the container
                volumes = {os.path.abspath(cwd): {'bind': '/app', 'mode': 'rw'}}
                
                # Pull image if not exists
                try:
                    client.images.get(image)
                except docker.errors.ImageNotFound:
                    logger.info(f"Pulling docker image {image}...")
                    client.images.pull(image)
                    
                logger.info(f"Running '{command}' in docker {image}")
                # Run command in container
                container = client.containers.run(
                    image, 
                    command, 
                    volumes=volumes,
                    working_dir='/app',
                    detach=False,
                    remove=True,
                    stderr=True,
                    stdout=True
                )
                return f"Docker Execution Output:\n{container.decode('utf-8')}"
            except Exception as e:
                return f"Error executing in Docker: {e}"
        else:
            # Native execution
            try:
                process = subprocess.Popen(
                    command,
                    cwd=cwd,
                    shell=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True
                )
                stdout, stderr = process.communicate(timeout=60)
                
                output = ""
                if stdout:
                    output += f"STDOUT:\n{stdout}\n"
                if stderr:
                    output += f"STDERR:\n{stderr}\n"
                    
                if process.returncode != 0:
                    output = f"Command failed with exit code {process.returncode}.\n{output}"
                return output.strip() if output else "Command executed successfully with no output."
            except subprocess.TimeoutExpired:
                process.kill()
                return "Error: Command timed out after 60 seconds."
            except Exception as e:
                return f"Error executing command: {e}"

class GitCommandParams(BaseModel):
    command: str = Field(..., description="The git command string to execute (e.g. 'status', 'add .', 'commit -m \"msg\"')")
    repo_path: str = Field(..., description="Absolute path to the git repository")

class GitTool(BaseTool):
    name = "git_command"
    description = "Executes a git command in a specific repository."
    parameters: Type[BaseModel] = GitCommandParams
    risk_level = RiskLevel.MEDIUM
    category = "coding"

    async def execute(self, command: str, repo_path: str, **kwargs) -> str:
        try:
            full_command = f"git {command}"
            process = subprocess.Popen(
                full_command,
                cwd=repo_path,
                shell=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            stdout, stderr = process.communicate(timeout=30)
            
            output = stdout
            if stderr:
                output += f"\nSTDERR:\n{stderr}"
            return output.strip() if output else "Command executed successfully with no output."
        except Exception as e:
            return f"Git Error: {e}"

class VSCodeOpenParams(BaseModel):
    path: str = Field(..., description="Absolute path to a file or directory to open in VS Code")

class VSCodeTool(BaseTool):
    name = "vscode_open"
    description = "Opens a file or directory in VS Code using the 'code' CLI."
    parameters: Type[BaseModel] = VSCodeOpenParams
    risk_level = RiskLevel.LOW
    category = "coding"

    async def execute(self, path: str, **kwargs) -> str:
        try:
            subprocess.Popen(["code", path], shell=True)
            return f"Requested VS Code to open {path}"
        except Exception as e:
            return f"Error launching VS Code: {e}"
