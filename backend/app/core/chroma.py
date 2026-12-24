from urllib.parse import urlparse
import chromadb
from chromadb.config import Settings
from app.core.config import settings

class ChromaDBClient:
    _instance = None
    
    @classmethod
    def get_client(cls):
        if cls._instance is None:
            url = urlparse(settings.CHROMADB_URL)
            cls._instance = chromadb.HttpClient(
                host=url.hostname,
                port=url.port or (443 if url.scheme == "https" else 8000),
                ssl=url.scheme == "https",
                settings=Settings(allow_reset=True, anonymized_telemetry=False)
            )
        return cls._instance
