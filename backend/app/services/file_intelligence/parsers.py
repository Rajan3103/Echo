import os
import zipfile
import tempfile
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)

def parse_pdf(file_path: str) -> str:
    try:
        from pypdf import PdfReader
        reader = PdfReader(file_path)
        text = ""
        for page in reader.pages:
            extracted = page.extract_text()
            if extracted:
                text += extracted + "\n"
        return text
    except Exception as e:
        logger.error(f"Failed to parse PDF {file_path}: {e}")
        return ""

def parse_docx(file_path: str) -> str:
    try:
        import docx
        doc = docx.Document(file_path)
        return "\n".join([para.text for para in doc.paragraphs])
    except Exception as e:
        logger.error(f"Failed to parse DOCX {file_path}: {e}")
        return ""

def parse_excel_csv(file_path: str) -> str:
    try:
        import pandas as pd
        if file_path.endswith('.csv'):
            df = pd.read_csv(file_path)
        else:
            df = pd.read_excel(file_path)
        return df.to_markdown(index=False)
    except Exception as e:
        logger.error(f"Failed to parse Excel/CSV {file_path}: {e}")
        return ""

def parse_pptx(file_path: str) -> str:
    try:
        from pptx import Presentation
        prs = Presentation(file_path)
        text = ""
        for slide in prs.slides:
            for shape in slide.shapes:
                if hasattr(shape, "text"):
                    text += shape.text + "\n"
        return text
    except Exception as e:
        logger.error(f"Failed to parse PPTX {file_path}: {e}")
        return ""

def parse_text(file_path: str) -> str:
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    except UnicodeDecodeError:
        try:
            # Fallback for some windows encodings
            with open(file_path, 'r', encoding='latin-1') as f:
                return f.read()
        except Exception as e:
            logger.error(f"Failed to parse text {file_path}: {e}")
            return ""

def parse_zip(file_path: str) -> str:
    try:
        text = ""
        with tempfile.TemporaryDirectory() as temp_dir:
            with zipfile.ZipFile(file_path, 'r') as zip_ref:
                zip_ref.extractall(temp_dir)
                for root, _, files in os.walk(temp_dir):
                    for file in files:
                        full_path = os.path.join(root, file)
                        extracted_text = extract_raw_text(full_path)
                        if extracted_text:
                            text += f"\n\n--- File: {file} ---\n{extracted_text}\n"
        return text
    except Exception as e:
        logger.error(f"Failed to parse ZIP {file_path}: {e}")
        return ""

def extract_raw_text(file_path: str) -> str:
    """Routes the file to the appropriate parser based on extension."""
    if not os.path.exists(file_path):
        return ""
        
    ext = file_path.lower().split('.')[-1]
    
    if ext == 'pdf':
        return parse_pdf(file_path)
    elif ext in ['doc', 'docx']:
        return parse_docx(file_path)
    elif ext in ['xls', 'xlsx', 'csv']:
        return parse_excel_csv(file_path)
    elif ext in ['ppt', 'pptx']:
        return parse_pptx(file_path)
    elif ext == 'zip':
        return parse_zip(file_path)
    elif ext in ['txt', 'md', 'py', 'js', 'java', 'json', 'html', 'css', 'ts', 'tsx', 'yml', 'yaml', 'ini']:
        return parse_text(file_path)
    else:
        # Fallback to plain text attempt
        return parse_text(file_path)
