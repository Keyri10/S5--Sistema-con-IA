#  Sistema Inteligente de Análisis de Documentos con IA

Sistema web que permite subir documentos (TXT, PDF), analizarlos con IA y devolver resultados estructurados utilizando un flujo agentic con tools.

---

#  Arquitectura del sistema

![alt text](image.png)

#  Cómo ejecutar el proyecto
#  Backend
Ir a la carpeta
```bash 
cd backend
```
Dependencias: 
```bash 
pip install fastapi uvicorn python-multipart groq pypdf python-dotenv
```
Crear archivo .env
```bash 
GROQ_API_KEY=tu_api_key_aqui
```
Ejecutar servidor:
```bash 
uvicorn main:app --reload
```
Abrir en el navegador:

```bash 
http://127.0.0.1:8000/docs
```

# Frontend

Ir a la carpeta:
```bash 
cd frontend
```

Abrir con Live Server o navegador:
```bash 
index.html
```
#  Flujo del Sistema

![alt text](image-1.png)

#  Tools utilizadas
1. Extract Text
 - Extrae texto de archivos TXT y PDF.
 - Para PDF se utiliza pypdf.

2. Classify Document
Clasifica el documento como:
 - academic_document
 - unknown

3. LLM (Groq)
Modelo: llama-3.1-8b-instant
Extrae información estructurada:
 - remitente
 - destinatario
 - fecha
 - asunto

 # Ejemplos de Uso
 Caso 1: Documento válido

Entrada:

PDF con solicitud de constancia

Salida:
```bash 
{
  "status": "success",
  "document_type": "academic_document",
  "extracted_data": {
    "remitente": "Juan Pérez",
    "destinatario": "Universidad Mariano Gálvez",
    "fecha": "20 de marzo de 2026",
    "asunto": "Solicitud de constancia de estudios"
  }
}
```
Caso 2: Documento ambiguo

Entrada:

Texto: "Hola mundo"

Salida:
```bash 
{
  "status": "needs_review",
  "needs_clarification": true
}
```
Caso 3: Error

Entrada:

Archivo inválido o corrupto

Salida:
```bash 
{
  "status": "error",
  "warnings": ["Error al procesar el archivo"]
}
```