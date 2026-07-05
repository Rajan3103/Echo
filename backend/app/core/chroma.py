import chromadb
from chromadb.config import Settings
from app.core.config import settings

class ChromaDBClient:
    _instance = None
    
    @classmethod
    def get_client(cls):
        if cls._instance is None:
            # We connect to the Chroma container defined in docker-compose
            # Defaults to localhost:8000 when running outside docker, or 'chromadb:8000' inside
            host = "chromadb" if os.environ.get("DOCKER_ENV") else "localhost"
            cls._instance = chromadb.HttpClient(
                host=host,
                port=8000,
                settings=Settings(allow_reset=True, anonymized_telemetry=False)
            )
        return cls._instance

import os
