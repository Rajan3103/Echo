import subprocess
import psutil
from app.models.llm import HardwareProfile

def get_hardware_profile() -> HardwareProfile:
    profile = HardwareProfile()
    
    # Get RAM
    mem = psutil.virtual_memory()
    profile.ram_total_mb = int(mem.total / (1024 * 1024))
    
    # Try to detect GPU via nvidia-smi
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
            capture_output=True, text=True, check=True
        )
        output = result.stdout.strip()
        if output:
            parts = output.split(",")
            profile.has_gpu = True
            profile.gpu_name = parts[0].strip()
            # Extract memory (e.g., '8192 MiB')
            mem_str = parts[1].strip().split()[0]
            profile.vram_total_mb = int(mem_str)
    except (subprocess.CalledProcessError, FileNotFoundError):
        profile.has_gpu = False
        profile.gpu_name = "CPU Only"
        
    # Recommend quantization based on VRAM/RAM
    if profile.has_gpu:
        if profile.vram_total_mb >= 24000:
            profile.recommended_quantization = "q8_0 or fp16"
        elif profile.vram_total_mb >= 12000:
            profile.recommended_quantization = "q6_K"
        elif profile.vram_total_mb >= 8000:
            profile.recommended_quantization = "q4_K_M"
        else:
            profile.recommended_quantization = "q3_K_M"
    else:
        if profile.ram_total_mb >= 16000:
            profile.recommended_quantization = "q4_0"
        else:
            profile.recommended_quantization = "q2_K"
            
    return profile
