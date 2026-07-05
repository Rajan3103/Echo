import asyncio
from app.services.browser.service import BrowserService
from app.services.tools.plugins.browser_tools import BrowserNavigateTool, BrowserReadTool

async def main():
    print("Testing Autonomous Browser Agent...")
    
    navigate_tool = BrowserNavigateTool()
    read_tool = BrowserReadTool()
    
    print("Navigating to example.com...")
    nav_res = await navigate_tool.execute(url="https://example.com")
    print(f"Navigation Result: {nav_res}")
    
    print("Reading page content...")
    content = await read_tool.execute()
    print("--- PAGE CONTENT ---")
    print(content)
    print("--------------------")
    
    browser = await BrowserService.get_instance()
    await browser.close()
    print("Done!")

if __name__ == "__main__":
    asyncio.run(main())
