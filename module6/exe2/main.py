import asyncio
from pathlib import Path
from typing import Annotated, Literal, TypedDict

from dotenv import load_dotenv
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages

load_dotenv(Path(__file__).resolve().with_name(".env"))


class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    next: str


class SupervisorDecision(TypedDict):
    next_agent: Literal["Analista", "Escritor", "FINALIZAR"]


SYSTEM_PROMPT = """\
Sos el Supervisor de un equipo de dos especialistas. Coordinás; no analizás ni escribís el informe.

Especialistas:
- Analista: procesa los datos de ventas.
- Escritor: redacta el informe final a partir del análisis.

Orden obligatorio:
1. Si todavía no hay mensaje del Analista, elegí "Analista".
2. Si ya hay análisis pero no hay informe del Escritor, elegí "Escritor".
3. Si el Escritor ya dejó el informe listo, respondé "FINALIZAR".

No repitas un especialista que ya completó su tarea. No elijas "FINALIZAR" antes de que el informe esté listo.
"""


def supervisor_node(state: AgentState):
    llm = ChatOpenAI(model="gpt-4o-mini").with_structured_output(SupervisorDecision)
    decision = llm.invoke(
        [SystemMessage(content=SYSTEM_PROMPT), *state["messages"]]
    )
    return {"next": decision["next_agent"]}


def analyst_node(state: AgentState):
    return {"messages": [HumanMessage(content="Datos procesados: +20% incremento.", name="Analista")]}


def writer_node(state: AgentState):
    return {"messages": [HumanMessage(content="El informe está listo: Crecimiento positivo.", name="Escritor")]}


builder = StateGraph(AgentState)
builder.add_node("supervisor", supervisor_node)
builder.add_node("Analista", analyst_node)
builder.add_node("Escritor", writer_node)
builder.set_entry_point("supervisor")
builder.add_edge("Analista", "supervisor")
builder.add_edge("Escritor", "supervisor")
builder.add_conditional_edges(
    "supervisor",
    lambda s: s["next"],
    {"Analista": "Analista", "Escritor": "Escritor", "FINALIZAR": END},
)

graph = builder.compile()


async def main():
    async for event in graph.astream(
        {"messages": [HumanMessage(content="Necesito un reporte sobre ventas.")]}
    ):
        print(event)


if __name__ == "__main__":
    asyncio.run(main())
