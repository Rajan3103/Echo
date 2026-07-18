import json
import logging
from typing import Dict, Any, Type, List
from pydantic import BaseModel, Field

from app.services.tools.base import BaseTool, RiskLevel

logger = logging.getLogger(__name__)

# Search dependencies
try:
    from duckduckgo_search import DDGS
    import arxiv
    from youtube_transcript_api import YouTubeTranscriptApi
    import requests
except ImportError as e:
    logger.warning(f"Research dependencies missing: {e}")

class WebSearchParams(BaseModel):
    query: str = Field(..., description="The search query")
    max_results: int = Field(default=5, description="Maximum number of results to return")

class WebSearchTool(BaseTool):
    name = "web_search"
    description = "Searches the web using DuckDuckGo to find information, articles, and news."
    parameters: Type[BaseModel] = WebSearchParams
    risk_level = RiskLevel.LOW
    category = "research"

    async def execute(self, query: str, max_results: int = 5, **kwargs) -> str:
        try:
            results = []
            with DDGS() as ddgs:
                for r in ddgs.text(query, max_results=max_results):
                    results.append({
                        "title": r.get("title"),
                        "href": r.get("href"),
                        "body": r.get("body")
                    })
            return json.dumps(results, indent=2)
        except Exception as e:
            return f"Error executing web search: {e}"

class ArxivSearchParams(BaseModel):
    query: str = Field(..., description="The search query for academic papers (e.g. 'transformers', 'quantum computing')")
    max_results: int = Field(default=3, description="Maximum number of papers to return")

class ArxivSearchTool(BaseTool):
    name = "arxiv_search"
    description = "Searches arXiv for academic papers and returns titles, authors, and abstracts."
    parameters: Type[BaseModel] = ArxivSearchParams
    risk_level = RiskLevel.LOW
    category = "research"

    async def execute(self, query: str, max_results: int = 3, **kwargs) -> str:
        try:
            client = arxiv.Client()
            search = arxiv.Search(
                query = query,
                max_results = max_results,
                sort_by = arxiv.SortCriterion.Relevance
            )
            
            results = []
            for r in client.results(search):
                results.append({
                    "title": r.title,
                    "authors": [a.name for a in r.authors],
                    "published": str(r.published),
                    "summary": r.summary,
                    "pdf_url": r.pdf_url
                })
            return json.dumps(results, indent=2)
        except Exception as e:
            return f"Error executing arxiv search: {e}"

class YoutubeTranscriptParams(BaseModel):
    video_id: str = Field(..., description="The YouTube video ID (the part after 'v=' in the URL)")

class YoutubeTranscriptTool(BaseTool):
    name = "youtube_transcript"
    description = "Extracts the transcript text from a YouTube video given its video ID."
    parameters: Type[BaseModel] = YoutubeTranscriptParams
    risk_level = RiskLevel.LOW
    category = "research"

    async def execute(self, video_id: str, **kwargs) -> str:
        try:
            transcript = YouTubeTranscriptApi.get_transcript(video_id)
            # Combine all chunks into a single text block
            full_text = " ".join([chunk['text'] for chunk in transcript])
            return full_text
        except Exception as e:
            return f"Error extracting YouTube transcript: {e}"

class GithubSearchParams(BaseModel):
    query: str = Field(..., description="The repository search query (e.g. 'language:python machine learning')")
    max_results: int = Field(default=3, description="Maximum number of repositories to return")

class GithubSearchTool(BaseTool):
    name = "github_search"
    description = "Searches GitHub for public repositories and returns metadata."
    parameters: Type[BaseModel] = GithubSearchParams
    risk_level = RiskLevel.LOW
    category = "research"

    async def execute(self, query: str, max_results: int = 3, **kwargs) -> str:
        try:
            url = f"https://api.github.com/search/repositories?q={query}&per_page={max_results}"
            response = requests.get(url, headers={"Accept": "application/vnd.github.v3+json"})
            response.raise_for_status()
            
            data = response.json()
            results = []
            for item in data.get("items", []):
                results.append({
                    "name": item.get("full_name"),
                    "description": item.get("description"),
                    "url": item.get("html_url"),
                    "stars": item.get("stargazers_count"),
                    "language": item.get("language")
                })
            return json.dumps(results, indent=2)
        except Exception as e:
            return f"Error executing GitHub search: {e}"
