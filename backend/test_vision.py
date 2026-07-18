import asyncio
import os
from app.services.vision.service import VisionService

async def test_vision():
    service = VisionService.get_instance()
    
    print("Testing Screen Reading...")
    res = await service.read_screen("Describe what is on the screen briefly.")
    print("Screen Reading Result:", res)
    
    # We will test OpenCV UI detection on a test image if one exists, otherwise we'll skip
    # (Since we don't have a specific test image, taking a screenshot and using it)
    from app.services.desktop.service import DesktopService
    desktop = DesktopService.get_instance()
    
    test_img = "test_ui.png"
    desktop.take_screenshot(test_img)
    print("Testing UI Detection on screenshot...")
    ui_res = await service.detect_ui_elements(test_img)
    print("UI Elements Found:", ui_res.get("elements_found", 0))
    
    if os.path.exists(test_img):
        os.remove(test_img)

if __name__ == "__main__":
    asyncio.run(test_vision())
