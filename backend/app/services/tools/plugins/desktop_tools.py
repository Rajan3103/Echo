from typing import Dict, Any, Type, Optional
from pydantic import BaseModel, Field
from app.services.tools.base import BaseTool, RiskLevel
from app.services.desktop.service import DesktopService

class DesktopOpenAppParams(BaseModel):
    app_name: str = Field(..., description="The name of the application to open (e.g. 'notepad', 'calc', 'chrome')")

class DesktopOpenAppTool(BaseTool):
    name = "desktop_open_app"
    description = "Opens a desktop application using the host OS command line."
    parameters: Type[BaseModel] = DesktopOpenAppParams
    risk_level = RiskLevel.MEDIUM
    category = "desktop"

    async def execute(self, app_name: str, **kwargs) -> str:
        service = DesktopService.get_instance()
        return str(service.open_application(app_name))

class DesktopClickParams(BaseModel):
    x: int = Field(..., description="The X coordinate to click on the screen")
    y: int = Field(..., description="The Y coordinate to click on the screen")
    button: str = Field(default="left", description="The mouse button to click ('left', 'right', 'middle')")
    clicks: int = Field(default=1, description="Number of clicks")

class DesktopClickTool(BaseTool):
    name = "desktop_click"
    description = "Clicks at specific X, Y coordinates on the user's desktop."
    parameters: Type[BaseModel] = DesktopClickParams
    risk_level = RiskLevel.HIGH
    category = "desktop"

    async def execute(self, x: int, y: int, button: str = 'left', clicks: int = 1, **kwargs) -> str:
        service = DesktopService.get_instance()
        return str(service.click(x, y, button, clicks))

class DesktopTypeParams(BaseModel):
    text: str = Field(..., description="The text to type using the keyboard")
    interval: float = Field(default=0.05, description="Interval in seconds between key presses")

class DesktopTypeTool(BaseTool):
    name = "desktop_type"
    description = "Types text on the user's desktop using virtual keyboard presses."
    parameters: Type[BaseModel] = DesktopTypeParams
    risk_level = RiskLevel.HIGH
    category = "desktop"

    async def execute(self, text: str, interval: float = 0.05, **kwargs) -> str:
        service = DesktopService.get_instance()
        return str(service.type_text(text, interval))

class DesktopHotkeyParams(BaseModel):
    keys: str = Field(..., description="Comma-separated list of keys for a hotkey combination (e.g. 'ctrl,c', 'win,r')")

class DesktopHotkeyTool(BaseTool):
    name = "desktop_hotkey"
    description = "Executes a hotkey combination on the user's desktop."
    parameters: Type[BaseModel] = DesktopHotkeyParams
    risk_level = RiskLevel.HIGH
    category = "desktop"

    async def execute(self, keys: str, **kwargs) -> str:
        service = DesktopService.get_instance()
        key_list = [k.strip() for k in keys.split(",")]
        return str(service.hotkey(*key_list))

class DesktopOCRParams(BaseModel):
    pass

class DesktopOCRTool(BaseTool):
    name = "desktop_ocr"
    description = "Takes a screenshot of the desktop and performs OCR to read the text."
    parameters: Type[BaseModel] = DesktopOCRParams
    risk_level = RiskLevel.LOW
    category = "desktop"

    async def execute(self, **kwargs) -> str:
        service = DesktopService.get_instance()
        return str(service.read_screen_text())

class DesktopClipboardWriteParams(BaseModel):
    text: str = Field(..., description="Text to write to the clipboard")

class DesktopClipboardWriteTool(BaseTool):
    name = "desktop_clipboard_write"
    description = "Writes text to the user's desktop clipboard."
    parameters: Type[BaseModel] = DesktopClipboardWriteParams
    risk_level = RiskLevel.LOW
    category = "desktop"

    async def execute(self, text: str, **kwargs) -> str:
        service = DesktopService.get_instance()
        return str(service.clipboard_write(text))

class DesktopClipboardReadParams(BaseModel):
    pass

class DesktopClipboardReadTool(BaseTool):
    name = "desktop_clipboard_read"
    description = "Reads text from the user's desktop clipboard."
    parameters: Type[BaseModel] = DesktopClipboardReadParams
    risk_level = RiskLevel.LOW
    category = "desktop"

    async def execute(self, **kwargs) -> str:
        service = DesktopService.get_instance()
        return str(service.clipboard_read())

class DesktopActiveWindowParams(BaseModel):
    pass

class DesktopActiveWindowTool(BaseTool):
    name = "desktop_active_window"
    description = "Gets the title and bounding box of the currently active window on the desktop."
    parameters: Type[BaseModel] = DesktopActiveWindowParams
    risk_level = RiskLevel.LOW
    category = "desktop"

    async def execute(self, **kwargs) -> str:
        service = DesktopService.get_instance()
        return str(service.get_active_window())
