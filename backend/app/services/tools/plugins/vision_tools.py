from typing import Dict, Any, Type, Optional
from pydantic import BaseModel, Field
from app.services.tools.base import BaseTool, RiskLevel
from app.services.vision.service import VisionService

class VisionAnalyzeParams(BaseModel):
    image_path: str = Field(..., description="The absolute path to the image file to analyze")
    prompt: str = Field(..., description="The question or instruction about the image (e.g. 'What is this?', 'Extract the table data')")

class VisionAnalyzeTool(BaseTool):
    name = "vision_analyze"
    description = "Analyzes an image file using a Vision AI model to answer questions or describe it."
    parameters: Type[BaseModel] = VisionAnalyzeParams
    risk_level = RiskLevel.LOW
    category = "vision"

    async def execute(self, image_path: str, prompt: str, **kwargs) -> str:
        service = VisionService.get_instance()
        return str(await service.analyze_image(image_path, prompt))

class VisionReadScreenParams(BaseModel):
    prompt: str = Field(default="Describe everything visible on this screen in detail.", description="Specific instructions for what to look for on the screen")

class VisionReadScreenTool(BaseTool):
    name = "vision_read_screen"
    description = "Takes a live screenshot of the user's desktop and analyzes it with Vision AI to understand the current context."
    parameters: Type[BaseModel] = VisionReadScreenParams
    risk_level = RiskLevel.MEDIUM
    category = "vision"

    async def execute(self, prompt: str = "Describe everything visible on this screen in detail.", **kwargs) -> str:
        service = VisionService.get_instance()
        return str(await service.read_screen(prompt))

class VisionExtractTextParams(BaseModel):
    image_path: str = Field(..., description="The absolute path to the image file to extract text from")

class VisionExtractTextTool(BaseTool):
    name = "vision_extract_text"
    description = "Extracts all raw text from an image or document using OCR or Vision AI."
    parameters: Type[BaseModel] = VisionExtractTextParams
    risk_level = RiskLevel.LOW
    category = "vision"

    async def execute(self, image_path: str, **kwargs) -> str:
        service = VisionService.get_instance()
        return str(await service.extract_text(image_path))

class VisionDetectUIParams(BaseModel):
    image_path: str = Field(..., description="The absolute path to the image file to detect UI elements in")

class VisionDetectUITool(BaseTool):
    name = "vision_detect_ui"
    description = "Detects clickable UI elements (buttons, inputs) in an image and returns their coordinates."
    parameters: Type[BaseModel] = VisionDetectUIParams
    risk_level = RiskLevel.LOW
    category = "vision"

    async def execute(self, image_path: str, **kwargs) -> str:
        service = VisionService.get_instance()
        return str(await service.detect_ui_elements(image_path))
