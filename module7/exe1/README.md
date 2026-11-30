# Módulo 7 · Ejercicio 1 · Phoenix

Grafo chico (researcher → analyst → synthesizer) sobre un corpus cerrado del Taller Norte. Chroma corre en local (`.chroma`). Las trazas salen por OpenInference al Phoenix de `localhost:6006`, proyecto `module7-exe1`.

Se instrumentan LangChain (agente y herramientas), el SDK de OpenAI (llamada de red al modelo y a embeddings) y el cliente de Chroma (recuperación). El instrumentor de Chroma vive en `chroma_instrumentor.py`: PyPI no publica `openinference-instrumentation-chroma`.

## Setup

```bash
cd modules/module7/exe1
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.dist .env   # completar OPENAI_API_KEY
```

Phoenix, en otra terminal:

```bash
python -m phoenix.server.main serve
```

Dashboard: http://localhost:6006

Los pines de `fastapi`, `starlette` y `pandas` en `requirements.txt` son los que dejan en pie la UI y el export de spans de Phoenix 12.3.

## Corrida

```bash
python run_traffic.py
```

El script indexa el corpus, borra el proyecto `module7-exe1` (así el ingest no entra en la latencia de la sesión) y manda 5 consultas que cruzan dos documentos, una pregunta fuera del corpus y una corrida con `search_corpus` caída (`ConnectionError`).

El análisis de esa sesión está en [hallazgos.md](hallazgos.md).
