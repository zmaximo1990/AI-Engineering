Escalabilidad Asíncrona con FastAPI y Redis

Resumir
Lo esencial en 3 líneas

Qué construís: una API con FastAPI que NO corre el agente dentro del request: lo encola en Redis y te devuelve un Job ID al instante.
Por qué: los flujos de agentes tardan 30–120s; mantener la conexión HTTP abierta se cae por timeout y satura el servidor.
El patrón: FastAPI (recibe y da el Job ID) → Redis (cola) → Worker (ejecuta el grafo) → el cliente consulta el estado por polling.
El problema de la latencia en IA
Cuando construimos sistemas multi-agente complejos, nos enfrentamos a un reto de ingeniería: el tiempo de respuesta. Un flujo de agentes que consulta herramientas, navega por internet y procesa datos en una base vectorial puede tardar 30, 60 o incluso 120 segundos.

Mantener una conexión HTTP abierta durante tanto tiempo es peligroso: los firewalls cortan la conexión por timeout, el usuario piensa que el sistema "se colgó" y tu servidor de API se queda sin recursos esperando a que el LLM termine.

La Solución: Arquitectura de Procesamiento Desacoplado
La técnica estándar en la industria para manejar tareas pesadas es el procesamiento asíncrono con colas de mensajes. En este esquema:

FastAPI (El Recepcionista): Recibe la petición, valida los datos, le da al usuario un "Ticket ID" (Job ID) y guarda la tarea en un buzón. Responde en milisegundos.
Redis (El Buzón): Actúa como Message Broker. Almacena las tareas pendientes de forma segura hasta que alguien las recoja.
Worker (El Especialista): Un proceso independiente (que puede escalar a múltiples instancias) que saca tareas de la cola, ejecuta el grafo de LangGraph y guarda el resultado final en Redis.
¿Por qué Redis?
Redis no es solo un caché. Gracias a sus estructuras de datos como Lists (para colas simples) o Streams (para arquitecturas de eventos), es el compañero ideal para FastAPI. Su velocidad en memoria permite coordinar miles de tareas con latencia casi nula.

Patrón: Polling (Sondeo)
En este nivel intermedio, implementaremos el patrón de Polling: el cliente pregunta periódicamente al endpoint /status/{job_id} si la tarea ya terminó. Es simple, robusto y fácil de implementar comparado con WebSockets en infraestructuras de nube complejas.

Errores Comunes
Ejecutar IA en el endpoint directamente: Bloqueas el hilo de ejecución y tu API deja de responder a otros usuarios.
No persistir el estado inicial: Si el worker es más rápido que la escritura del estado "pending", el cliente podría consultar el estado y recibir un error 404 porque el registro aún no existe. Siempre registra el estado antes de encolar la tarea.
Human-in-the-Loop con LangGraph: pausar, persistir y reanudar
¿Qué es y cuándo usarlo?
Human-in-the-Loop (HITL) es un patrón en el que el agente se detiene antes de una acción crítica y espera a que una persona la apruebe. No se aplica a todo, porque eso eliminaría la ventaja de automatizar: se aplica solo a lo que tiene un costo alto si sale mal. Por ejemplo, un reembolso grande, borrar datos, mandar un correo a un cliente o ejecutar una herramienta con efectos en el mundo real.

Técnicamente, HITL necesita dos cosas:

Un punto de pausa en el grafo, que detenga la ejecución en el nodo crítico.
Un checkpointer, que guarde el estado del hilo (thread_id) mientras se espera al humano. Pueden pasar minutos u horas, y el proceso no puede quedar en memoria esperando. Es el mismo mecanismo de persistencia que usaste en el Módulo 5.
HITL vs. Human-on-the-loop: en HITL el agente se detiene y espera la aprobación. En human-on-the-loop el agente actúa solo, y una persona supervisa y puede intervenir después.

Ejemplo mínimo: un reembolso que necesita aprobación
python


from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import interrupt, Command
class Estado(TypedDict):
    pedido: str
    monto: float
    aprobado: bool
    resultado: str
def evaluar(estado: Estado) -> dict:
    # Acá iría la lógica normal del agente (clasificar, consultar herramientas, etc.)
    return {}
def aprobacion_humana(estado: Estado) -> dict:
    if estado["monto"] < 1000:
        return {"aprobado": True}          # tarea no crítica: no hace falta un humano
    decision = interrupt({                 # pausa el grafo y guarda el estado
        "pregunta": f"¿Aprobás el reembolso de {estado['monto']} USD?",
        "pedido": estado["pedido"],
    })
    return {"aprobado": decision == "si"}
def ejecutar(estado: Estado) -> dict:
    if estado["aprobado"]:
        return {"resultado": "Reembolso ejecutado"}
    return {"resultado": "Reembolso rechazado por el revisor"}
builder = StateGraph(Estado)
builder.add_node("evaluar", evaluar)
builder.add_node("aprobacion_humana", aprobacion_humana)
builder.add_node("ejecutar", ejecutar)
builder.add_edge(START, "evaluar")
builder.add_edge("evaluar", "aprobacion_humana")
builder.add_edge("aprobacion_humana", "ejecutar")
builder.add_edge("ejecutar", END)
graph = builder.compile(checkpointer=MemorySaver())
Así se usa:

python


config = {"configurable": {"thread_id": "pedido-42"}}
graph.invoke({"pedido": "42", "monto": 2500, "aprobado": False, "resultado": ""}, config)
print(graph.get_state(config).next)    # ('aprobacion_humana',) → el grafo quedó pausado
# ... más tarde, cuando el revisor decide:
graph.invoke(Command(resume="si"), config)
print(graph.get_state(config).values["resultado"])   # Reembolso ejecutado
Tres cosas para tener en cuenta:

interrupt() detiene el grafo y le pasa al exterior el diccionario con la pregunta. El estado queda guardado en el checkpointer, bajo ese thread_id.
Command(resume=...) reanuda el mismo hilo: el valor que pasás ("si" o "no") es lo que devuelve interrupt() dentro del nodo.
Al reanudar, el nodo se vuelve a ejecutar desde el principio. Por eso, no pongas antes del interrupt() código con efectos (cobrar, enviar un correo): ponelo en el nodo siguiente.
De memoria a Redis (lo que pide la pre-entrega)
MemorySaver sirve para probar, pero se borra si el proceso se reinicia. En producción, el estado tiene que vivir en Redis. Con el paquete langgraph-checkpoint-redis, se cambia solo el checkpointer:

python


from langgraph.checkpoint.redis import RedisSaver
with RedisSaver.from_conn_string("redis://localhost:6379") as checkpointer:
    checkpointer.setup()                       # crea los índices la primera vez
    graph = builder.compile(checkpointer=checkpointer)
Para usarlo dentro de endpoints async de FastAPI, el paquete tiene una versión asíncrona (AsyncRedisSaver), que se usa con await graph.ainvoke(...).

Dos endpoints: iniciar y aprobar
python


from fastapi import FastAPI
from pydantic import BaseModel
app = FastAPI()
class Decision(BaseModel):
    aprobado: bool
@app.post("/tasks/{task_id}/start")
def iniciar(task_id: str, monto: float):
    config = {"configurable": {"thread_id": task_id}}
    graph.invoke({"pedido": task_id, "monto": monto, "aprobado": False, "resultado": ""}, config)
    estado = graph.get_state(config)
    if estado.next:
        return {"status": "esperando_aprobacion"}
    return {"status": "completado", "resultado": estado.values["resultado"]}
@app.post("/tasks/{task_id}/approve")
def aprobar(task_id: str, decision: Decision):
    config = {"configurable": {"thread_id": task_id}}
    graph.invoke(Command(resume="si" if decision.aprobado else "no"), config)
    return {"status": "completado", "resultado": graph.get_state(config).values["resultado"]}
El task_id funciona como thread_id: así, el endpoint de aprobación reanuda exactamente la tarea que quedó pausada.

🧩 Ejercicio guiado
Copiá el ejemplo y ejecutá /tasks/A1/start?monto=500. Resultado esperado: completado, porque no es crítico.
Ejecutá /tasks/B2/start?monto=2500. Resultado esperado: esperando_aprobacion.
Ejecutá POST /tasks/B2/approve con {"aprobado": false}. Resultado esperado: "Reembolso rechazado por el revisor".
Desafío: reemplazá MemorySaver por RedisSaver, reiniciá la API entre el paso 2 y el paso 3, y comprobá que la tarea B2 se puede aprobar igual. Esa es la prueba de que el estado sobrevive al reinicio, como pide la Pre-entrega 7.
🛠️ Ejercicio: qué tenés que hacer
Objetivo: separar la API que recibe pedidos del worker que los procesa, usando Redis como cola y como registro del estado de cada tarea.

Qué necesitás: Redis corriendo en tu máquina, por ejemplo con docker run -d -p 6379:6379 redis.

Pasos:

create_task: generá job_id = str(uuid.uuid4()), guardá en Redis f"{STATUS_PREFIX}{job_id}" con un JSON {"status": "pending", "query": ..., "result": None}, encolá el job_id con rpush en QUEUE_NAME y devolvé enseguida {"job_id": ..., "status": "pending"}.
get_status: leé la clave del job. Si no existe, lanzá HTTPException(status_code=404); si existe, devolvé el JSON.
task_worker: en el bucle, sacá un job_id con await redis_client.blpop(QUEUE_NAME, timeout=0), marcá el estado como processing, simulá el trabajo con await asyncio.sleep(5) y guardá completed con un resultado de texto.
El worker arranca junto con la API gracias al bloque @app.on_event("startup") que ya está al final del código inicial. No hace falta tocarlo.
Para probar:

bash


curl -X POST localhost:8000/process -H "Content-Type: application/json" -d '{"query": "hola"}'
curl localhost:8000/status/<job_id>
Salida esperada: el POST responde al instante con un job_id y "status": "pending". Consultado enseguida, el estado pasa a processing, y a los 5 segundos a completed, con el resultado. Con un job_id inventado, la respuesta es 404.