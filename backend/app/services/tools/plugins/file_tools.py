from typing import Dict, Any, Type, Optional
from pydantic import BaseModel, Field
from app.services.tools.base import BaseTool, RiskLevel
from app.services.file_intelligence.service import FileIntelligenceService

class FileReadParams(BaseModel):
    file_path: str = Field(..., description="The absolute path to the file to read")

class FileReadTool(BaseTool):
    name = "file_read"
    description = "Reads the raw text content of a file (supports PDF, DOCX, XLSX, PPTX, MD, ZIP, and code)."
    parameters: Type[BaseModel] = FileReadParams
    risk_level = RiskLevel.LOW
    category = "file_intelligence"

    async def execute(self, file_path: str, **kwargs) -> str:
        service = FileIntelligenceService.get_instance()
        return str(service.read_file(file_path))

class FileSummarizeParams(BaseModel):
    file_path: str = Field(..., description="The absolute path to the file to summarize")

class FileSummarizeTool(BaseTool):
    name = "file_summarize"
    description = "Generates a concise summary of a document using AI."
    parameters: Type[BaseModel] = FileSummarizeParams
    risk_level = RiskLevel.LOW
    category = "file_intelligence"

    async def execute(self, file_path: str, **kwargs) -> str:
        service = FileIntelligenceService.get_instance()
        return str(await service.summarize(file_path))

class FileQnAParams(BaseModel):
    file_path: str = Field(..., description="The absolute path to the file")
    question: str = Field(..., description="The question to ask about the file's content")

class FileQnATool(BaseTool):
    name = "file_qna"
    description = "Answers a specific question based on the contents of a file."
    parameters: Type[BaseModel] = FileQnAParams
    risk_level = RiskLevel.LOW
    category = "file_intelligence"

    async def execute(self, file_path: str, question: str, **kwargs) -> str:
        service = FileIntelligenceService.get_instance()
        return str(await service.answer_question(file_path, question))

class FileTagParams(BaseModel):
    file_path: str = Field(..., description="The absolute path to the file to categorize")

class FileTagTool(BaseTool):
    name = "file_tag"
    description = "Automatically categorizes a file and generates semantic tags for it."
    parameters: Type[BaseModel] = FileTagParams
    risk_level = RiskLevel.LOW
    category = "file_intelligence"

    async def execute(self, file_path: str, **kwargs) -> str:
        service = FileIntelligenceService.get_instance()
        return str(await service.tag_and_categorize(file_path))

class FileIndexParams(BaseModel):
    file_path: str = Field(..., description="The absolute path to the file to index")

class FileIndexTool(BaseTool):
    name = "file_index"
    description = "Parses a file, generates semantic embeddings, and stores it in the vector database for future searching."
    parameters: Type[BaseModel] = FileIndexParams
    risk_level = RiskLevel.LOW
    category = "file_intelligence"

    async def execute(self, file_path: str, **kwargs) -> str:
        service = FileIntelligenceService.get_instance()
        return str(service.generate_embeddings_and_store(file_path))

class FileSearchParams(BaseModel):
    query: str = Field(..., description="The semantic search query to look for inside indexed documents")

class FileSearchTool(BaseTool):
    name = "file_search"
    description = "Performs a semantic search across all indexed files in the vector database to find relevant information."
    parameters: Type[BaseModel] = FileSearchParams
    risk_level = RiskLevel.LOW
    category = "file_intelligence"

    async def execute(self, query: str, **kwargs) -> str:
        service = FileIntelligenceService.get_instance()
        return str(service.search_files(query))
