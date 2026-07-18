import os
import time
import base64
import logging
from io import BytesIO
from typing import Dict, Any, Optional, Tuple, List

import pyautogui
import keyboard
import mouse
import pyperclip
import pygetwindow as gw
from PIL import Image

# Setup OCR if tesseract is installed
try:
    import pytesseract
    HAS_OCR = True
except ImportError:
    HAS_OCR = False

logger = logging.getLogger(__name__)

# Configure PyAutoGUI safety
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.5  # Add a small delay between PyAutoGUI actions

class DesktopService:
    _instance: Optional['DesktopService'] = None

    @classmethod
    def get_instance(cls) -> 'DesktopService':
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def open_application(self, app_name: str) -> Dict[str, Any]:
        """Attempt to open an application using Windows run (Win+R) or start command."""
        try:
            # We can use hotkeys to open run dialog, or just os.system
            os.system(f'start "" "{app_name}"')
            time.sleep(2)  # wait for it to open
            return {"status": "success", "message": f"Opened {app_name}"}
        except Exception as e:
            return {"status": "error", "message": f"Failed to open {app_name}: {str(e)}"}

    def click(self, x: int, y: int, button: str = 'left', clicks: int = 1) -> Dict[str, Any]:
        """Click at specific coordinates."""
        try:
            pyautogui.click(x=x, y=y, button=button, clicks=clicks)
            return {"status": "success", "message": f"Clicked {button} button at ({x}, {y})"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def drag(self, x_start: int, y_start: int, x_end: int, y_end: int, button: str = 'left', duration: float = 0.5) -> Dict[str, Any]:
        """Drag the mouse from one point to another."""
        try:
            pyautogui.moveTo(x_start, y_start)
            pyautogui.dragTo(x_end, y_end, duration, button=button)
            return {"status": "success", "message": f"Dragged from ({x_start}, {y_start}) to ({x_end}, {y_end})"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def type_text(self, text: str, interval: float = 0.05) -> Dict[str, Any]:
        """Type text simulating keyboard presses."""
        try:
            pyautogui.typewrite(text, interval=interval)
            return {"status": "success", "message": f"Typed text of length {len(text)}"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def hotkey(self, *keys) -> Dict[str, Any]:
        """Execute a hotkey combination (e.g. 'ctrl', 'c')."""
        try:
            pyautogui.hotkey(*keys)
            return {"status": "success", "message": f"Executed hotkey: {'+'.join(keys)}"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def take_screenshot(self, save_path: Optional[str] = None, return_base64: bool = False) -> Dict[str, Any]:
        """Take a screenshot of the entire screen or a specific region."""
        try:
            img = pyautogui.screenshot()
            
            result = {"status": "success"}
            
            if save_path:
                img.save(save_path)
                result["path"] = save_path
                
            if return_base64:
                buffered = BytesIO()
                img.save(buffered, format="PNG")
                img_str = base64.b64encode(buffered.getvalue()).decode("utf-8")
                result["base64"] = img_str
                
            return result
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def find_on_screen(self, image_path: str, confidence: float = 0.8) -> Dict[str, Any]:
        """Locate an image on the screen and return its center coordinates."""
        try:
            location = pyautogui.locateCenterOnScreen(image_path, confidence=confidence)
            if location:
                return {"status": "success", "x": location.x, "y": location.y}
            else:
                return {"status": "not_found", "message": "Image not found on screen"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def read_screen_text(self, region: Optional[Tuple[int, int, int, int]] = None) -> Dict[str, Any]:
        """Perform OCR on the screen or a specific region."""
        if not HAS_OCR:
            return {"status": "error", "message": "pytesseract is not installed or configured."}
            
        try:
            img = pyautogui.screenshot(region=region)
            text = pytesseract.image_to_string(img)
            return {"status": "success", "text": text.strip()}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def clipboard_read(self) -> Dict[str, Any]:
        """Read text from clipboard."""
        try:
            text = pyperclip.paste()
            return {"status": "success", "text": text}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def clipboard_write(self, text: str) -> Dict[str, Any]:
        """Write text to clipboard."""
        try:
            pyperclip.copy(text)
            return {"status": "success", "message": "Copied to clipboard"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_active_window(self) -> Dict[str, Any]:
        """Get the title of the currently active window."""
        try:
            window = gw.getActiveWindow()
            if window:
                return {"status": "success", "title": window.title, "box": (window.left, window.top, window.width, window.height)}
            return {"status": "error", "message": "No active window found"}
        except Exception as e:
            return {"status": "error", "message": str(e)}
