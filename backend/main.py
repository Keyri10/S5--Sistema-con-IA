from fastapi import FastAPI, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Any
import os
from dotenv import load_dotenv
from groq import Groq
from pypdf import PdfReader
import tempfile
import json

# 🔐 ENV
load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

client = Groq(api_key=GROQ_API_KEY)

app = FastAPI()

# 🔥 CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 🔹 MODELOS
class ToolTrace(BaseModel):
    tool: str
    reason: str
    success: bool

class ResponseModel(BaseModel):
    status: str
    document_type: str
    summary: str
    extracted_data: Dict[str, Any]
    warnings: List[str]
    needs_clarification: bool
    clarifying_questions: List[str]
    tool_trace: List[ToolTrace]

# 🛠 TOOL 1: extractor real (TXT + PDF)
async def extract_text(file: UploadFile):
    content = await file.read()

    if file.filename.endswith(".txt"):
        return content.decode(errors="ignore")

    elif file.filename.endswith(".pdf"):
        with tempfile.NamedTemporaryFile(delete=False) as tmp:
            tmp.write(content)
            tmp_path = tmp.name

        reader = PdfReader(tmp_path)
        text = ""

        for page in reader.pages:
            text += page.extract_text() or ""

        return text.strip()

    else:
        raise Exception("Tipo de archivo no soportado")

# 🛠 TOOL 2: clasificador
def classify_document(text: str):
    if "solicitud" in text.lower() or "constancia" in text.lower():
        return "academic_document"
    return "unknown"

# 🛠 TOOL 3: LLM REAL (Groq)
def extract_with_groq(text: str):
    prompt = f"""
    Devuelve SOLO JSON válido, sin texto adicional, sin explicaciones y sin usar ```.

    Formato:
    {{
        "remitente": "",
        "destinatario": "",
        "fecha": "",
        "asunto": ""
    }}

    Texto:
    {text}
    """

    response = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[
            {"role": "user", "content": prompt}
        ]
    )

    return response.choices[0].message.content

# 🔹 ENDPOINT
@app.post("/upload", response_model=ResponseModel)
async def upload_file(file: UploadFile = File(...)):

    tool_trace = []

    try:
        # TOOL 1
        text = await extract_text(file)
        tool_trace.append({
            "tool": "extract_text",
            "reason": "Extraer texto del archivo (PDF/TXT)",
            "success": True
        })

        # TOOL 2
        doc_type = classify_document(text)
        tool_trace.append({
            "tool": "classify_document",
            "reason": "Clasificar documento",
            "success": True
        })

        if doc_type == "unknown":
            return {
                "status": "needs_review",
                "document_type": "unknown",
                "summary": "Documento incompleto.",
                "extracted_data": {},
                "warnings": ["No se pudo clasificar"],
                "needs_clarification": True,
                "clarifying_questions": [
                    "¿Qué tipo de documento es?",
                    "¿El archivo es legible?",
                    "¿El documento está completo?"
                ],
                "tool_trace": tool_trace
            }

        # TOOL 3 (LLM)
        llm_response = extract_with_groq(text)

        tool_trace.append({
            "tool": "groq_llm",
            "reason": "Extracción estructurada con LLM",
            "success": True
        })

        cleaned = llm_response.replace("```json", "").replace("```", "").strip()

        try:
            extracted = json.loads(cleaned)
        except:
            extracted = {"raw": cleaned}

        return {
            "status": "success",
            "document_type": doc_type,
            "summary": "Documento procesado correctamente con IA.",
            "extracted_data": extracted,
            "warnings": [],
            "needs_clarification": False,
            "clarifying_questions": [],
            "tool_trace": tool_trace
        }

    except Exception as e:
        return {
            "status": "error",
            "document_type": "unknown",
            "summary": "Error al procesar el archivo.",
            "extracted_data": {},
            "warnings": [str(e)],
            "needs_clarification": False,
            "clarifying_questions": [],
            "tool_trace": tool_trace
        }