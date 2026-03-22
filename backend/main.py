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

# Variables de Entorno
load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

# Inicialización del cliente de Groq
client = Groq(api_key=GROQ_API_KEY)

app = FastAPI()

#Configuración de CORS para que tu HTML pueda comunicarse con el servidor
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# MODELOS DE DATOS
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

# 🛠 TOOL 1: Extractor de texto 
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
        
    
        os.unlink(tmp_path)
        return text.strip()

    else:
        raise Exception("Formato de archivo no compatible. Usa PDF o TXT.")

# 🛠 TOOL 2: Clasificador lógico simple
def classify_document(text: str):
    text_lower = text.lower()
    if "solicitud" in text_lower or "constancia" in text_lower or "universidad" in text_lower:
        return "academic_document"
    return "unknown"

# 🛠 TOOL 3: Extracción Estructurada con LLM 
def extract_with_groq(text: str):
    prompt = f"""
    Extrae la información del siguiente texto y devuélvela estrictamente en formato JSON.
    Campos requeridos: remitente, destinatario, fecha, asunto.
    Si un campo no se encuentra, usa "No especificado".

    Texto a analizar:
    {text}
    """

    # Forzamos a la IA a responder con un Objeto JSON puro
    response = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[
            {"role": "system", "content": "Eres un extractor de datos experto que solo responde en formato JSON."},
            {"role": "user", "content": prompt}
        ],
        response_format={"type": "json_object"}
    )

    return response.choices[0].message.content

# ENDPOINT PRINCIPAL
@app.post("/upload", response_model=ResponseModel)
async def upload_file(file: UploadFile = File(...)):
    tool_trace = []
    
    try:
        #  Extracción de texto
        text = await extract_text(file)
        if not text:
            raise Exception("El documento parece estar vacío o no es legible.")
            
        tool_trace.append({
            "tool": "extract_text",
            "reason": "Lectura de contenido del archivo",
            "success": True
        })

        # Clasificación
        doc_type = classify_document(text)
        tool_trace.append({
            "tool": "classify_document",
            "reason": f"Documento identificado como: {doc_type}",
            "success": True
        })

        # Manejo de documentos no reconocidos
        if doc_type == "unknown":
            return {
                "status": "needs_review",
                "document_type": "unknown",
                "summary": "El sistema no pudo clasificar el documento automáticamente.",
                "extracted_data": {},
                "warnings": ["Clasificación incierta"],
                "needs_clarification": True,
                "clarifying_questions": [
                    "¿Es este un documento académico oficial?",
                    "¿El archivo contiene firmas o sellos visibles?",
                    "¿Desea procesarlo de todos modos?"
                ],
                "tool_trace": tool_trace
            }

        # Procesamiento con Inteligencia Artificial
        llm_raw_response = extract_with_groq(text)
        
      
        try:
            extracted_json = json.loads(llm_raw_response)
        except json.JSONDecodeError:
       
            cleaned_text = llm_raw_response.replace("```json", "").replace("```", "").strip()
            extracted_json = json.loads(cleaned_text)

        tool_trace.append({
            "tool": "groq_llm",
            "reason": "Extracción de entidades mediante Llama 3.1",
            "success": True
        })

        return {
            "status": "success",
            "document_type": doc_type,
            "summary": "Documento procesado correctamente con IA.",
            "extracted_data": extracted_json,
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

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)