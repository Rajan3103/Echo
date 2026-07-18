import asyncio
import os
from app.services.llm_manager.hardware import get_hardware_profile
from app.services.llm_manager.ollama_client import OllamaClient
from app.services.llm_manager.benchmarker import ModelBenchmarker

async def test_llm_manager():
    print("--- 1. Testing Hardware Detection ---")
    profile = get_hardware_profile()
    print(f"Has GPU: {profile.has_gpu}")
    print(f"GPU Name: {profile.gpu_name}")
    print(f"VRAM: {profile.vram_total_mb} MB")
    print(f"RAM: {profile.ram_total_mb} MB")
    print(f"Recommended Quantization: {profile.recommended_quantization}")

    print("\n--- 2. Testing Ollama Client (List Models) ---")
    client = OllamaClient()
    models = await client.list_models()
    if models:
        print(f"Found {len(models)} models:")
        for m in models:
            print(f" - {m.name} ({m.size_gb} GB)")
    else:
        print("No models found or Ollama is not running.")
        
    print("\n--- 3. Testing Benchmarker (Fallback) ---")
    benchmarker = ModelBenchmarker()
    res = await benchmarker.benchmark_model("llama3")
    print(f"Benchmark Result: TTFT={res.time_to_first_token_ms}ms, TPS={res.tokens_per_second}")

if __name__ == "__main__":
    asyncio.run(test_llm_manager())
