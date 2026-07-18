import logging
import json
from typing import Dict, Any, List, Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.planner.agent import PlannerAgent
from app.models.planner import Plan
from app.models.research import ResearchReport, Citation
from app.core.config import settings

try:
    from google import genai
    has_genai = True
except ImportError:
    has_genai = False

try:
    import networkx as nx
    has_networkx = True
except ImportError:
    has_networkx = False

logger = logging.getLogger(__name__)

class ResearchAgent:
    def __init__(self, db: AsyncSession, user_id: int):
        self.db = db
        self.user_id = user_id
        self.planner = PlannerAgent(db, user_id)
        
        if has_genai and settings.GEMINI_API_KEY:
            self.client = genai.Client(api_key=settings.GEMINI_API_KEY)
            self.model = "gemini-2.5-flash"
        else:
            self.client = None

    async def conduct_research(self, topic: str) -> Plan:
        """Kicks off an autonomous planner loop to research a topic."""
        goal = f"Conduct comprehensive research on '{topic}'. Use web_search, arxiv_search, youtube_transcript, and github_search to gather information from multiple sources. Synthesize the findings."
        return await self.planner.generate_plan(goal)

    async def fact_check(self, claim: str) -> Dict[str, Any]:
        """Fact checks a specific claim."""
        # For simplicity, we just trigger a search and an LLM evaluation here.
        # In a full system, this could also use the planner.
        from app.services.tools.plugins.research_tools import WebSearchTool
        
        search_tool = WebSearchTool()
        search_results = await search_tool.execute(query=claim, max_results=3)
        
        if not self.client:
            return {"status": "error", "message": "LLM not available for fact checking."}
            
        prompt = f"Verify the following claim against the provided search results.\nClaim: {claim}\n\nSearch Results:\n{search_results}\n\nDetermine if it is TRUE, FALSE, or PARTIALLY TRUE, and explain why with a citation."
        
        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt
            )
            return {"status": "success", "verification": response.text}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def generate_knowledge_graph(self, text: str) -> Dict[str, Any]:
        """Extracts entities and relationships into a NetworkX graph format."""
        if not self.client:
            return {"status": "error", "message": "LLM not available."}
            
        prompt = f"""Extract key entities and their relationships from the text below.
Output STRICTLY as a JSON object with 'nodes' (array of strings) and 'edges' (array of objects with 'source', 'target', 'relation').

Text: {text[:10000]}"""

        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt
            )
            
            content = response.text
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].strip()
                
            graph_data = json.loads(content)
            
            # Optionally build an actual networkx graph if needed for backend algorithms
            if has_networkx:
                G = nx.DiGraph()
                for node in graph_data.get("nodes", []):
                    G.add_node(node)
                for edge in graph_data.get("edges", []):
                    G.add_edge(edge.get("source"), edge.get("target"), relation=edge.get("relation"))
                    
            return {"status": "success", "graph": graph_data}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def generate_report(self, topic: str, gathered_data: str) -> ResearchReport:
        """Synthesizes gathered data into a final formatted report."""
        report = ResearchReport(topic=topic, content="Generating...")
        
        if not self.client:
            report.content = "LLM not available to synthesize report."
            return report
            
        prompt = f"Write a comprehensive research report on '{topic}' based on the following data. Include inline citations like [1], [2] referencing the source list at the bottom.\n\nData:\n{gathered_data[:50000]}"
        
        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=prompt
            )
            report.content = response.text
            # Optionally, we could parse the LLM output to extract structured citations
            # For MVP, they are embedded in the markdown content.
            
            # Also generate a quick knowledge graph for the report
            graph_res = await self.generate_knowledge_graph(response.text)
            if graph_res.get("status") == "success":
                report.knowledge_graph = graph_res.get("graph")
                
        except Exception as e:
            report.content = f"Error generating report: {e}"
            
        return report
