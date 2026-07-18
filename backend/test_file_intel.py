import asyncio
import os
from app.services.file_intelligence.service import FileIntelligenceService

async def test_file_intel():
    service = FileIntelligenceService.get_instance()
    
    # Create a dummy test file
    test_file = "test_doc.md"
    with open(test_file, "w") as f:
        f.write("# Echo AI\n\nEcho AI is an amazing modular AI system built by Rajan.")
        
    print("Testing read_file...")
    res = service.read_file(test_file)
    print("Read Result:", res)
    
    print("\nTesting summarize...")
    sum_res = await service.summarize(test_file)
    print("Summarize Result:", sum_res)
    
    print("\nTesting QnA...")
    qna_res = await service.answer_question(test_file, "Who built Echo AI?")
    print("QnA Result:", qna_res)
    
    print("\nTesting Tagging...")
    tag_res = await service.tag_and_categorize(test_file)
    print("Tag Result:", tag_res)
    
    if os.path.exists(test_file):
        os.remove(test_file)
        
if __name__ == "__main__":
    asyncio.run(test_file_intel())
