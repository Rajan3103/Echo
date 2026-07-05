from typing import Dict, Any, Type
from pydantic import BaseModel, Field
from app.services.tools.base import BaseTool, RiskLevel
from app.services.browser.service import BrowserService
import asyncio

class BrowserNavigateParams(BaseModel):
    url: str = Field(..., description="The fully qualified URL to navigate to (e.g. 'https://google.com')")

class BrowserNavigateTool(BaseTool):
    name = "browser_navigate"
    description = "Navigates the autonomous browser to a specific URL."
    parameters: Type[BaseModel] = BrowserNavigateParams
    risk_level = RiskLevel.MEDIUM
    category = "browser"

    async def execute(self, url: str, **kwargs) -> str:
        browser = await BrowserService.get_instance()
        result = await browser.navigate(url)
        return str(result)

class BrowserReadParams(BaseModel):
    pass # No params needed to read current page

class BrowserReadTool(BaseTool):
    name = "browser_read"
    description = "Reads the text content of the currently open webpage."
    parameters: Type[BaseModel] = BrowserReadParams
    risk_level = RiskLevel.LOW
    category = "browser"

    async def execute(self, **kwargs) -> str:
        browser = await BrowserService.get_instance()
        content = await browser.get_page_content()
        return content

class BrowserClickParams(BaseModel):
    selector: str = Field(..., description="The CSS selector or XPath of the element to click (e.g. 'button[type=submit]', 'text=Login')")

class BrowserClickTool(BaseTool):
    name = "browser_click"
    description = "Clicks an element on the current webpage using a selector."
    parameters: Type[BaseModel] = BrowserClickParams
    risk_level = RiskLevel.MEDIUM
    category = "browser"

    async def execute(self, selector: str, **kwargs) -> str:
        browser = await BrowserService.get_instance()
        result = await browser.click(selector)
        return str(result)

class BrowserTypeParams(BaseModel):
    selector: str = Field(..., description="The CSS selector or XPath of the input field.")
    text: str = Field(..., description="The text to type into the field.")

class BrowserTypeTool(BaseTool):
    name = "browser_type"
    description = "Fills an input form field on the current webpage."
    parameters: Type[BaseModel] = BrowserTypeParams
    risk_level = RiskLevel.MEDIUM
    category = "browser"

    async def execute(self, selector: str, text: str, **kwargs) -> str:
        browser = await BrowserService.get_instance()
        result = await browser.type_text(selector, text)
        return str(result)
