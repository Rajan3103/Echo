from pydantic import BaseModel, Field
from ..base import BaseTool, RiskLevel
import wikipedia

class WikipediaArgs(BaseModel):
    query: str = Field(..., description="The search query for Wikipedia.")

class WikipediaTool(BaseTool):
    name = "wikipedia"
    description = "Searches Wikipedia for a topic and returns a summary."
    parameters = WikipediaArgs
    risk_level = RiskLevel.LOW

    async def execute(self, query: str) -> str:
        try:
            summary = wikipedia.summary(query, sentences=3)
            return summary
        except wikipedia.exceptions.DisambiguationError as e:
            return f"Query is ambiguous. Did you mean: {', '.join(e.options[:3])}?"
        except wikipedia.exceptions.PageError:
            return "No matching Wikipedia page found."
        except Exception as e:
            return f"Wikipedia search error: {str(e)}"
