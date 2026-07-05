import subprocess
from pydantic import BaseModel, Field
from ..base import BaseTool, RiskLevel

class CalculatorArgs(BaseModel):
    expression: str = Field(..., description="The mathematical expression to evaluate (e.g., '2 + 2 * 3').")

class CalculatorTool(BaseTool):
    name = "calculator"
    description = "Evaluates a mathematical expression."
    parameters = CalculatorArgs
    risk_level = RiskLevel.LOW

    async def execute(self, expression: str) -> str:
        try:
            # For a production app, use a safer eval or a proper math parser
            # We restrict builtins heavily to mitigate risk
            result = eval(expression, {"__builtins__": None}, {})
            return str(result)
        except Exception as e:
            return f"Error evaluating expression: {str(e)}"

class TerminalArgs(BaseModel):
    command: str = Field(..., description="The shell command to execute.")

class TerminalTool(BaseTool):
    name = "terminal"
    description = "Executes a shell command on the host system."
    parameters = TerminalArgs
    risk_level = RiskLevel.HIGH

    async def execute(self, command: str) -> str:
        try:
            # We run it in a subprocess and capture output
            result = subprocess.run(
                command, shell=True, capture_output=True, text=True, timeout=10
            )
            output = result.stdout if result.returncode == 0 else result.stderr
            return output.strip() if output.strip() else "Command executed successfully with no output."
        except subprocess.TimeoutExpired:
            return "Error: Command timed out after 10 seconds."
        except Exception as e:
            return f"Error executing command: {str(e)}"
