import os
import cv2
import numpy as np
from PIL import Image
from typing import Dict, Any, List, Optional
import tempfile
import base64
import logging
from io import BytesIO

from app.services.desktop.service import DesktopService
from app.core.config import settings

# Setup Gemini GenAI
try:
    from google import genai
    from google.genai import types
    has_genai = True
except ImportError:
    has_genai = False

# Setup Tesseract OCR
try:
    import pytesseract
    has_ocr = True
except ImportError:
    has_ocr = False

logger = logging.getLogger(__name__)

class VisionService:
    _instance: Optional['VisionService'] = None

    @classmethod
    def get_instance(cls) -> 'VisionService':
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        if has_genai and settings.GEMINI_API_KEY:
            self.client = genai.Client(api_key=settings.GEMINI_API_KEY)
            # Default model for vision tasks
            self.vision_model = "gemini-2.5-flash"
        else:
            self.client = None
            logger.warning("Gemini GenAI client could not be initialized for Vision System. Missing API key or package.")

    async def analyze_image(self, image_path: str, prompt: str) -> Dict[str, Any]:
        """Analyze an image using Gemini Vision."""
        if not self.client:
            return {"status": "error", "message": "Gemini API client is not initialized."}
            
        try:
            if not os.path.exists(image_path):
                return {"status": "error", "message": f"Image not found at {image_path}"}
                
            pil_image = Image.open(image_path)
            
            response = self.client.models.generate_content(
                model=self.vision_model,
                contents=[
                    pil_image,
                    prompt
                ]
            )
            return {"status": "success", "result": response.text}
        except Exception as e:
            logger.error(f"Error in VisionService.analyze_image: {e}")
            return {"status": "error", "message": str(e)}

    async def read_screen(self, prompt: str = "Describe everything visible on this screen in detail.") -> Dict[str, Any]:
        """Take a screenshot and analyze it using Gemini."""
        if not self.client:
            return {"status": "error", "message": "Gemini API client is not initialized."}
            
        desktop = DesktopService.get_instance()
        
        # Save temp screenshot
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as temp_img:
            temp_path = temp_img.name
            
        try:
            res = desktop.take_screenshot(save_path=temp_path)
            if res.get("status") != "success":
                return {"status": "error", "message": "Failed to capture screen."}
                
            result = await self.analyze_image(temp_path, prompt)
            return result
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)

    async def extract_text(self, image_path: str) -> Dict[str, Any]:
        """Extract text from an image. Uses local OCR if available, else Gemini."""
        if not os.path.exists(image_path):
            return {"status": "error", "message": f"Image not found at {image_path}"}
            
        # Try local OCR first for speed
        if has_ocr:
            try:
                img = Image.open(image_path)
                text = pytesseract.image_to_string(img)
                if text and text.strip():
                    return {"status": "success", "text": text.strip(), "method": "local_ocr"}
            except Exception as e:
                logger.warning(f"Local OCR failed: {e}. Falling back to Gemini.")
                
        # Fallback to Gemini
        if self.client:
            result = await self.analyze_image(image_path, "Extract all text from this image exactly as it appears. Return only the text.")
            if result.get("status") == "success":
                return {"status": "success", "text": result.get("result", ""), "method": "gemini_vision"}
                
        return {"status": "error", "message": "Failed to extract text. Neither local OCR nor Gemini Vision succeeded."}

    async def detect_ui_elements(self, image_path: str) -> Dict[str, Any]:
        """Detect buttons/rectangular UI elements in an image using OpenCV."""
        if not os.path.exists(image_path):
            return {"status": "error", "message": f"Image not found at {image_path}"}
            
        try:
            # Read image
            image = cv2.imread(image_path)
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            
            # Edge detection
            edges = cv2.Canny(gray, 50, 150, apertureSize=3)
            
            # Dilate to connect edges
            kernel = np.ones((3,3), np.uint8)
            dilated = cv2.dilate(edges, kernel, iterations=1)
            
            # Find contours
            contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            elements = []
            for cnt in contours:
                area = cv2.contourArea(cnt)
                if area > 100: # Filter small noise
                    x, y, w, h = cv2.boundingRect(cnt)
                    # Filter for typical UI element shapes (not too thin/tall)
                    aspect_ratio = w / float(h)
                    if 0.2 < aspect_ratio < 10.0:
                        elements.append({
                            "x": int(x),
                            "y": int(y),
                            "width": int(w),
                            "height": int(h),
                            "center_x": int(x + w/2),
                            "center_y": int(y + h/2)
                        })
            
            return {"status": "success", "elements_found": len(elements), "elements": elements}
        except Exception as e:
            logger.error(f"Error detecting UI elements: {e}")
            return {"status": "error", "message": str(e)}
