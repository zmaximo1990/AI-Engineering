from typing import TypedDict, List, Optional
from pydantic import BaseModel, Field, ValidationError
from langgraph.graph import StateGraph, END
import asyncio


class ResearchArtifact(BaseModel):
    topic: str
    findings: List[str]
    confidence_score: float = Field(ge=0, le=1)


class ReviewArtifact(BaseModel):
    is_approved: bool
    feedback: str


class AgentState(TypedDict):
    topic: str
    researcher_output: Optional[ResearchArtifact]
    reviewer_output: Optional[ReviewArtifact]


async def researcher_node(state: AgentState):
    print(f"--- Investigando: {state['topic']} ---")
    await asyncio.sleep(1)

    try:
        artifact = ResearchArtifact(
            topic=state["topic"],
            findings=[
                "Los agentes especializados necesitan contratos de estado validados.",
                "asyncio permite solapar latencia de LLMs con otras tareas.",
                "Cada nodo debe escribir solo su parcela del estado.",
            ],
            confidence_score=0.9,
            # Para probar validación: confidence_score=1.5
        )
    except ValidationError as e:
        print(f"ValidationError manejado: {e}")
        artifact = ResearchArtifact(
            topic=state["topic"],
            findings=["Investigación incompleta por datos inválidos."],
            confidence_score=0.0,
        )

    return {"researcher_output": artifact}


async def reviewer_node(state: AgentState):
    print("--- Revisando resultados ---")
    research = state.get("researcher_output")

    if research is None:
        review = ReviewArtifact(
            is_approved=False,
            feedback="No hay datos de investigación para revisar.",
        )
    elif research.confidence_score > 0.8:
        review = ReviewArtifact(
            is_approved=True,
            feedback="Resultados consistentes y con alta confianza.",
        )
    else:
        review = ReviewArtifact(
            is_approved=False,
            feedback=(
                f"Confianza insuficiente ({research.confidence_score}). "
                "Se requiere más evidencia."
            ),
        )

    return {"reviewer_output": review}


workflow = StateGraph(AgentState)
workflow.add_node("investigador", researcher_node)
workflow.add_node("revisor", reviewer_node)
workflow.set_entry_point("investigador")
workflow.add_edge("investigador", "revisor")
workflow.add_edge("revisor", END)

app = workflow.compile()


async def run_example():
    initial_state = {
        "topic": "Sistemas Multi-Agente",
        "researcher_output": None,
        "reviewer_output": None,
    }

    async for event in app.astream(initial_state):
        for node_name in event:
            print(f"Nodo '{node_name}' finalizado.")


if __name__ == "__main__":
    asyncio.run(run_example())
