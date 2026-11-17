import asyncio
import uuid
import json
from fastapi import FastAPI, HTTPException
from redis import asyncio as aioredis
from pydantic import BaseModel

# Configuración de Redis
REDIS_URL = "redis://localhost:6379"
QUEUE_NAME = "tasks_queue"
STATUS_PREFIX = "status:"

app = FastAPI()
redis_client = aioredis.from_url(REDIS_URL, decode_responses=True)

class TaskRequest(BaseModel):
    query: str

@app.post("/process")
async def create_task(request: TaskRequest):
    """
    TODO: 
    1. Generar un job_id único.
    2. Guardar en Redis el estado inicial (status: pending).
    3. Poner el job_id en la lista (cola) de Redis para que el worker lo vea.
    4. Retornar el job_id al cliente inmediatamente.
    """
    pass

@app.get("/status/{job_id}")
async def get_status(job_id: str):
    """
    TODO: Consultar el estado y resultado del job_id en Redis.
    """
    pass

async def task_worker():
    """
    TODO: Implementar un bucle infinito que:
    1. Extraiga job_ids de la cola usando blpop.
    2. Simule el procesamiento de LangGraph (asyncio.sleep).
    3. Actualice el estado en Redis a 'completed' con el resultado final.
    """
    print("Worker iniciado...")
    while True:
        # Implementar lógica de consumo aquí
        await asyncio.sleep(1)
# El worker arranca junto con la API, en el mismo event loop que usa uvicorn
@app.on_event("startup")
async def start_worker():
    asyncio.create_task(task_worker())

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

