class MemoryAgentStub:
    """A placeholder for the future Vector DB Memory Agent."""
    def __init__(self):
        self.short_term_memory = []
        
    async def store(self, key: str, value: str):
        self.short_term_memory.append({"key": key, "value": value})
        return {"status": "success", "message": f"Stored in memory: {key}"}
        
    async def retrieve(self, query: str):
        return {"status": "success", "results": self.short_term_memory}
