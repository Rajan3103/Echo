import asyncio
from app.services.desktop.service import DesktopService

async def test_desktop():
    service = DesktopService.get_instance()
    
    print("Testing active window...")
    print(service.get_active_window())
    
    print("Testing clipboard...")
    service.clipboard_write("Hello from Echo AI Desktop Automation!")
    print("Clipboard content:", service.clipboard_read())
    
    print("Testing screenshot...")
    res = service.take_screenshot("test_screenshot.png")
    print(f"Screenshot taken: {res}")

if __name__ == "__main__":
    asyncio.run(test_desktop())
