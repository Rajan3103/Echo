import httpx
import time
from app.models.llm import BenchmarkResult
from app.services.llm_manager.ollama_client import OLLAMA_BASE_URL

class ModelBenchmarker:
    async def benchmark_model(self, model_name: str) -> BenchmarkResult:
        prompt = "Write a comprehensive 5 paragraph essay about the history of artificial intelligence."
        
        try:
            start_time = time.time()
            first_token_time = None
            
            async with httpx.AsyncClient(timeout=120.0) as client:
                async with client.stream("POST", f"{OLLAMA_BASE_URL}/generate", json={
                    "model": model_name,
                    "prompt": prompt,
                    "stream": True
                }) as response:
                    
                    if response.status_code != 200:
                        raise Exception("Failed to generate text.")
                        
                    token_count = 0
                    async for line in response.aiter_lines():
                        if line:
                            if not first_token_time:
                                first_token_time = time.time()
                            token_count += 1
            
            end_time = time.time()
            
            if not first_token_time:
                first_token_time = end_time
                
            ttft = (first_token_time - start_time) * 1000
            total_time = (end_time - start_time) * 1000
            eval_time = total_time - ttft
            tps = token_count / (eval_time / 1000) if eval_time > 0 else 0
            
            return BenchmarkResult(
                model=model_name,
                prompt_eval_time_ms=ttft,
                eval_time_ms=eval_time,
                tokens_per_second=tps,
                time_to_first_token_ms=ttft
            )
            
        except Exception as e:
            # Fallback for errors or if Ollama is missing
            return BenchmarkResult(
                model=model_name,
                prompt_eval_time_ms=0,
                eval_time_ms=0,
                tokens_per_second=0,
                time_to_first_token_ms=0
            )
