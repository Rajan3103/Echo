import os
import logging
import json
from typing import Dict, Any, List, Optional
from uuid import uuid4

from app.services.file_intelligence.parsers import extract_raw_text
from app.core.config import settings

# For vector DB (using existing ChromaDB if available)
import chromadb
from chromadb.utils import embedding_functions

# Setup Gemini GenAI for summarization, QA, tagging
try:
    from google import genai
    has_genai = True
except ImportError:
    has_genai = False

logger = logging.getLogger(__name__)

class FileIntelligenceService:
    _instance: Optional['FileIntelligenceService'] = None

    @classmethod
    def get_instance(cls) -> 'FileIntelligenceService':
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        # Setup Gemini
        if has_genai and settings.GEMINI_API_KEY:
            self.client = genai.Client(api_key=settings.GEMINI_API_KEY)
            self.model_name = "gemini-2.5-flash"
        else:
            self.client = None
            logger.warning("Gemini GenAI client could not be initialized for File Intelligence.")

        # Setup Vector DB for Embeddings and Search
        try:
            self.chroma_client = chromadb.HttpClient(
                host=settings.CHROMA_HOST, 
                port=settings.CHROMA_PORT
            )
            # Use default all-MiniLM-L6-v2 embeddings
            self.embedding_fn = embedding_functions.DefaultEmbeddingFunction()
            self.collection = self.chroma_client.get_or_create_collection(
                name="file_intelligence",
                embedding_function=self.embedding_fn
            )
        except Exception as e:
            logger.error(f"Failed to initialize ChromaDB for File Intelligence: {e}")
            self.collection = None

    def read_file(self, file_path: str) -> Dict[str, Any]:
        """Extract raw text from a file."""
        text = extract_raw_text(file_path)
        if text:
            return {"status": "success", "length": len(text), "text": text}
        return {"status": "error", "message": "Failed to read file or file is empty."}

    async def summarize(self, file_path: str) -> Dict[str, Any]:
        """Summarize the content of a file."""
        if not self.client:
            return {"status": "error", "message": "LLM client not initialized."}
            
        text = extract_raw_text(file_path)
        if not text:
            return {"status": "error", "message": "Failed to extract text for summarization."}
            
        # Truncate text if it's exceptionally long to fit context window
        max_chars = 100000 
        text_to_process = text[:max_chars]
        
        prompt = f"Summarize the following document comprehensively but concisely:\n\n{text_to_process}"
        
        try:
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=prompt
            )
            return {"status": "success", "summary": response.text}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def answer_question(self, file_path: str, question: str) -> Dict[str, Any]:
        """Answer a specific question based on the file content."""
        if not self.client:
            return {"status": "error", "message": "LLM client not initialized."}
            
        text = extract_raw_text(file_path)
        if not text:
            return {"status": "error", "message": "Failed to extract text for QA."}
            
        max_chars = 100000 
        text_to_process = text[:max_chars]
        
        prompt = f"Based ONLY on the following document, answer this question: '{question}'\n\nDocument:\n{text_to_process}"
        
        try:
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=prompt
            )
            return {"status": "success", "answer": response.text}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def tag_and_categorize(self, file_path: str) -> Dict[str, Any]:
        """Generate tags and categorize the file."""
        if not self.client:
            return {"status": "error", "message": "LLM client not initialized."}
            
        text = extract_raw_text(file_path)
        if not text:
            return {"status": "error", "message": "Failed to extract text."}
            
        text_to_process = text[:20000] # Need less text just to categorize
        
        prompt = f"""Analyze the following document snippet and provide:
1. A primary category (e.g. Finance, Code, Meeting Notes)
2. 3-5 relevant tags (comma separated).

Output strictly in JSON format like: {{"category": "X", "tags": ["y", "z"]}}

Document:
{text_to_process}"""

        try:
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=prompt
            )
            # Attempt to parse json from markdown block if present
            content = response.text.replace("```json", "").replace("```", "").strip()
            result = json.loads(content)
            return {"status": "success", "category": result.get("category"), "tags": result.get("tags")}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def generate_embeddings_and_store(self, file_path: str) -> Dict[str, Any]:
        """Chunk the file, generate embeddings, and store in vector DB."""
        if not self.collection:
            return {"status": "error", "message": "Vector Database not initialized."}
            
        text = extract_raw_text(file_path)
        if not text:
            return {"status": "error", "message": "Failed to extract text."}
            
        # Basic chunking by character count
        chunk_size = 1000
        overlap = 100
        chunks = []
        for i in range(0, len(text), chunk_size - overlap):
            chunk = text[i:i + chunk_size]
            if len(chunk) > 100: # Ignore tiny trailing chunks
                chunks.append(chunk)
                
        if not chunks:
            return {"status": "error", "message": "File too small to chunk."}
            
        try:
            ids = [f"{file_path}_{i}_{str(uuid4())[:8]}" for i in range(len(chunks))]
            metadatas = [{"file_path": file_path, "chunk_index": i} for i in range(len(chunks))]
            
            self.collection.add(
                documents=chunks,
                metadatas=metadatas,
                ids=ids
            )
            return {"status": "success", "chunks_stored": len(chunks)}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def search_files(self, query: str, n_results: int = 5) -> Dict[str, Any]:
        """Search across all indexed files using semantic search."""
        if not self.collection:
            return {"status": "error", "message": "Vector Database not initialized."}
            
        try:
            results = self.collection.query(
                query_texts=[query],
                n_results=n_results
            )
            
            formatted_results = []
            if results and results.get("documents") and len(results["documents"]) > 0:
                for i in range(len(results["documents"][0])):
                    doc = results["documents"][0][i]
                    meta = results["metadatas"][0][i]
                    dist = results["distances"][0][i]
                    formatted_results.append({
                        "file_path": meta.get("file_path"),
                        "snippet": doc,
                        "distance": dist
                    })
                    
            return {"status": "success", "matches": formatted_results}
        except Exception as e:
            return {"status": "error", "message": str(e)}
