from typing import Dict, Any

class AgentRegistry:
    """Central registry mapping agent names to their descriptions for the planner to use."""
    
    AGENTS = {
        "coding": {
            "description": "Writes, reviews, and modifies code. Can understand entire codebases.",
            "requires_db": True
        },
        "research": {
            "description": "Searches the web, academics, and news to gather information and summarize.",
            "requires_db": True
        },
        "email": {
            "description": "Reads, drafts, and sends emails.",
            "requires_db": True
        },
        "calendar": {
            "description": "Manages schedule, schedules meetings, and finds free time.",
            "requires_db": True
        },
        "github": {
            "description": "Manages repositories, reviews PRs, and generates release notes.",
            "requires_db": True
        },
        "vscode": {
            "description": "Manages local workspaces, edits files, and runs terminal commands.",
            "requires_db": True
        },
        "planner": {
            "description": "Creates step-by-step plans for complex autonomous workflows.",
            "requires_db": True
        },
        "memory": {
            "description": "Stores and retrieves context across sessions.",
            "requires_db": False
        },
        "file_intelligence": {
            "description": "Reads, summarizes, and answers questions about local files and documents.",
            "requires_db": True
        }
    }
    
    @classmethod
    def get_agent_descriptions(cls) -> str:
        desc = ""
        for name, info in cls.AGENTS.items():
            desc += f"- {name}: {info['description']}\n"
        return desc
