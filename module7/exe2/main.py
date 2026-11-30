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
    """Encola la consulta y devuelve el job_id sin esperar el procesamiento."""
    job_id = str(uuid.uuid4())
    payload = {"status": "pending", "query": request.query, "result": None}
    # El estado se persiste antes de encolar: si el worker gana la carrera,
    # el cliente no consulta un job que todavía no existe.
    await redis_client.set(f"{STATUS_PREFIX}{job_id}", json.dumps(payload))
    await redis_client.rpush(QUEUE_NAME, job_id)
    return {"job_id": job_id, "status": "pending"}

@app.get("/status/{job_id}")
async def get_status(job_id: str):
    """Devuelve el JSON de estado del job, o 404 si no existe."""
    raw = await redis_client.get(f"{STATUS_PREFIX}{job_id}")
    if raw is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return json.loads(raw)

async def task_worker():
    """Saca jobs de la cola, simula el grafo y guarda el resultado en Redis."""
    print("Worker iniciado...")
    while True:
        item = await redis_client.blpop(QUEUE_NAME, timeout=0)
        _, job_id = item
        key = f"{STATUS_PREFIX}{job_id}"
        raw = await redis_client.get(key)
        data = json.loads(raw) if raw else {"query": None, "result": None}
        data["status"] = "processing"
        await redis_client.set(key, json.dumps(data))
        await asyncio.sleep(5)
        data["status"] = "completed"
        data["result"] = f"Procesado: {data.get('query')}"
        await redis_client.set(key, json.dumps(data))
# El worker arranca junto con la API, en el mismo event loop que usa uvicorn
@app.on_event("startup")
async def start_worker():
    asyncio.create_task(task_worker())

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

