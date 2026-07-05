import asyncio
import os
import logging
from typing import Dict, Any, Optional
from playwright.async_api import async_playwright, Playwright, BrowserContext, Page, Error as PlaywrightError

logger = logging.getLogger(__name__)

class BrowserService:
    _instance: Optional['BrowserService'] = None
    
    def __init__(self):
        self.playwright: Optional[Playwright] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self.user_data_dir = os.path.join(os.getcwd(), ".browser_data")
        
    @classmethod
    async def get_instance(cls) -> 'BrowserService':
        if cls._instance is None:
            cls._instance = cls()
            await cls._instance.start()
        return cls._instance

    async def start(self):
        """Starts the Playwright context persistently."""
        if self.playwright is None:
            logger.info("Starting Playwright browser service...")
            self.playwright = await async_playwright().start()
            
            # Use persistent context to maintain login sessions
            os.makedirs(self.user_data_dir, exist_ok=True)
            self.context = await self.playwright.chromium.launch_persistent_context(
                user_data_dir=self.user_data_dir,
                headless=True,
                viewport={"width": 1280, "height": 800},
                args=["--no-sandbox", "--disable-setuid-sandbox"]
            )
            
            pages = self.context.pages
            self.page = pages[0] if pages else await self.context.new_page()
            
    async def close(self):
        if self.context:
            await self.context.close()
        if self.playwright:
            await self.playwright.stop()

    async def _check_for_captcha(self) -> bool:
        """Heuristic check for common captchas on the page."""
        if not self.page:
            return False
            
        try:
            # Check for common captcha iframes
            captcha_selectors = [
                "iframe[src*='recaptcha']",
                "iframe[src*='hcaptcha']",
                "#cf-turnstile",
                "div.cf-browser-verification"
            ]
            for selector in captcha_selectors:
                if await self.page.locator(selector).count() > 0:
                    return True
        except Exception as e:
            logger.error(f"Error checking for captcha: {e}")
            
        return False

    async def navigate(self, url: str) -> Dict[str, Any]:
        """Navigate to a URL and return status."""
        if not self.page:
            return {"status": "error", "message": "Browser not initialized"}
            
        try:
            response = await self.page.goto(url, wait_until="domcontentloaded", timeout=30000)
            await self.page.wait_for_timeout(2000) # Wait for dynamic content
            
            if await self._check_for_captcha():
                return {"status": "blocked", "message": "Captcha detected. User intervention required."}
                
            return {
                "status": "success", 
                "url": self.page.url,
                "title": await self.page.title()
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def get_page_content(self) -> str:
        """Extract clean text content from the page for the LLM."""
        if not self.page:
            return "Error: Browser not initialized"
            
        try:
            # Extract main text, removing scripts and styles
            content = await self.page.evaluate('''() => {
                const scripts = document.querySelectorAll('script, style, nav, footer, iframe');
                scripts.forEach(s => s.remove());
                return document.body.innerText;
            }''')
            # Limit the size to avoid blowing up LLM context
            return content[:8000] if content else "Page is empty"
        except Exception as e:
            return f"Error extracting content: {str(e)}"

    async def click(self, selector: str) -> Dict[str, Any]:
        """Click an element on the page."""
        if not self.page:
            return {"status": "error", "message": "Browser not initialized"}
            
        try:
            await self.page.click(selector, timeout=5000)
            # wait network idle or load
            try:
                await self.page.wait_for_load_state("networkidle", timeout=5000)
            except:
                pass
            return {"status": "success", "url": self.page.url}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def type_text(self, selector: str, text: str) -> Dict[str, Any]:
        """Fill an input field."""
        if not self.page:
            return {"status": "error", "message": "Browser not initialized"}
            
        try:
            await self.page.fill(selector, text, timeout=5000)
            return {"status": "success"}
        except Exception as e:
            return {"status": "error", "message": str(e)}
