from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
from pydantic import BaseModel

class RiskLevel:
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"

class IntegrationNotSetUp(Exception):
    """The service behind a tool isn't connected. Raised instead of returning made-up data."""

class BaseTool(ABC):
    """
    Abstract base class for all Echo plugins/tools.
    """
    name: str = "BaseTool"
    description: str = "Base description"
    parameters: type[BaseModel] = BaseModel
    risk_level: str = RiskLevel.LOW

    @abstractmethod
    async def execute(self, **kwargs) -> Any:
        """
        Executes the tool with the provided arguments from the LLM.
        Returns the result as a string or dict.
        """
        pass

    @classmethod
    def get_openai_schema(cls) -> Dict[str, Any]:
        """
        Generates an OpenAI-compatible function calling schema.
        """
        return {
            "type": "function",
            "function": {
                "name": cls.name,
                "description": cls.description,
                "parameters": cls.parameters.model_json_schema()
            }
        }
