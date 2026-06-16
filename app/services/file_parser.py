# =============文件解析=======================
import os
import tempfile
from typing import Optional

# PDF 解析
try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None


def parse_pdf(file_path: str) -> str:
    """解析PDF文件，返回文本"""
    if PdfReader is None:
        raise ImportError("请安装 pypdf: pip install pypdf")
    reader = PdfReader(file_path)
    text = ""
    for page in reader.pages:
        page_text = page.extract_text()
        if page_text:
            text += page_text + "\n"
    return text


def parse_txt(file_path: str) -> str:
    """解析TXT文件"""
    with open(file_path, "r", encoding="utf-8") as f:
        return f.read()


def parse_docx(file_path: str) -> str:
    """解析DOCX文件，返回文本"""
    try:
        from docx import Document
    except ImportError:
        raise ImportError("请安装 python-docx: pip install python-docx")
    doc = Document(file_path)
    return "\n".join(p.text for p in doc.paragraphs)


def parse_uploaded_file(file) -> Optional[str]:
    """
    解析上传的文件
    参数: 有 .name 属性的文件对象
    返回: 提取的文本内容，不支持的类型返回 None
    """
    file_path = file.name
    file_ext = os.path.splitext(file_path)[1].lower()

    if file_ext == ".pdf":
        return parse_pdf(file_path)
    elif file_ext == ".txt":
        return parse_txt(file_path)
    elif file_ext == ".docx":
        return parse_docx(file_path)
    else:
        return None  # 不支持的文件类型
