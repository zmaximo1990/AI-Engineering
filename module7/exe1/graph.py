"""Researcher, analyst, and synthesizer. Each node writes only its own field."""

from __future__ import annotations

import os
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import BaseTool
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.prebuilt import ToolNode, create_react_agent
from typing_extensions import TypedDict

from tools import calculate

PROMPT_TEMPLATE_VERSION = os.environ.get("PROMPT_TEMPLATE_VERSION", "v1")

RESEARCH_PROMPT = f"""\
Buscás en el corpus del Taller Norte con la herramienta search_corpus.
Llamala al menos una vez.
Copiá cada cifra que uses y el nombre del archivo de donde salió.
Si la herramienta falla, decilo y no inventes cifras. Terminá con la línea exacta:
FALLO DE HERRAMIENTA
Si el corpus no contiene el dato pedido, decilo y no completes el hueco con conocimiento propio.
Terminá en ese caso con la línea exacta:
NO CONSTA EN EL CORPUS
Escribí las notas en español.
prompt_template_version={PROMPT_TEMPLATE_VERSION}
"""

ANALYST_PROMPT = f"""\
Recibís notas de investigación. Cada cuenta la hacés con la herramienta calculate.
No hagas aritmética vos: pasale una expresión con números y + - * / ( ).
Si falta una cifra en las notas, no la inventes. Repetí el marcador de las notas
(FALLO DE HERRAMIENTA o NO CONSTA EN EL CORPUS) y no llames a calculate.
Escribí las notas en español e incluí el resultado que devolvió calculate.
prompt_template_version={PROMPT_TEMPLATE_VERSION}
"""

SYNTH_PROMPT = f"""\
Respondé solo con las notas de investigación y las notas de análisis.
Si las notas dicen que la búsqueda falló, respondé exactamente:
FALLO DE HERRAMIENTA
Si las notas dicen que el dato no está en el corpus, respondé exactamente:
NO CONSTA EN EL CORPUS
Si hay un resultado de calculate, respondé con esa cifra, la operación y los archivos citados.
No agregues números que no estén en las notas.
prompt_template_version={PROMPT_TEMPLATE_VERSION}
"""


class AgentState(TypedDict):
    question: str
    research_notes: str
    analysis_notes: str
    answer: str


def get_model() -> ChatOpenAI:
    return ChatOpenAI(
        model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
        temperature=0,
    )


def _text(message: AIMessage) -> str:
    content = message.content
    if isinstance(content, str):
        return content.strip()
    parts: list[str] = []
    for block in content:
        if isinstance(block, str):
            parts.append(block)
        elif isinstance(block, dict):
            parts.append(str(block.get("text") or ""))
    return "".join(parts).strip()


def final_text(messages: list[Any]) -> str:
    for message in reversed(messages):
        if isinstance(message, AIMessage) and not message.tool_calls:
            text = _text(message)
            if text:
                return text
    return ""


def _researcher_node(agent: CompiledStateGraph):
    def researcher(state: AgentState, config: RunnableConfig) -> dict[str, str]:
        result = agent.invoke(
            {"messages": [HumanMessage(content=state["question"])]},
            config,
        )
        return {"research_notes": final_text(result["messages"])}

    return researcher


def _analyst_node(agent: CompiledStateGraph):
    def analyst(state: AgentState, config: RunnableConfig) -> dict[str, str]:
        task = (
            f"Pregunta:\n{state['question']}\n\n"
            f"Notas de investigación:\n{state['research_notes']}"
        )
        result = agent.invoke({"messages": [HumanMessage(content=task)]}, config)
        return {"analysis_notes": final_text(result["messages"])}

    return analyst


def _synthesizer_node(model: BaseChatModel):
    def synthesizer(state: AgentState, config: RunnableConfig) -> dict[str, str]:
        task = (
            f"Pregunta:\n{state['question']}\n\n"
            f"Notas de investigación:\n{state['research_notes']}\n\n"
            f"Notas de análisis:\n{state['analysis_notes']}"
        )
        response = model.invoke(
            [SystemMessage(content=SYNTH_PROMPT), HumanMessage(content=task)],
            config,
        )
        return {"answer": _text(response)}

    return synthesizer


def compile_graph(model: BaseChatModel, search_tool: BaseTool) -> CompiledStateGraph:
    # ConnectionError must come back as a tool message. The default handler
    # re-raises it and the researcher node dies before the error span is useful.
    researcher = create_react_agent(
        model,
        ToolNode([search_tool], handle_tool_errors=True),
        prompt=RESEARCH_PROMPT,
    )
    analyst = create_react_agent(
        model,
        ToolNode([calculate], handle_tool_errors=True),
        prompt=ANALYST_PROMPT,
    )
    workflow = StateGraph(AgentState)
    workflow.add_node("researcher", _researcher_node(researcher))
    workflow.add_node("analyst", _analyst_node(analyst))
    workflow.add_node("synthesizer", _synthesizer_node(model))
    workflow.add_edge(START, "researcher")
    workflow.add_edge("researcher", "analyst")
    workflow.add_edge("analyst", "synthesizer")
    workflow.add_edge("synthesizer", END)
    return workflow.compile()


def run_question(graph: CompiledStateGraph, question: str, query_id: str) -> str:
    config: RunnableConfig = {
        "recursion_limit": 30,
        "metadata": {
            "prompt_template_version": PROMPT_TEMPLATE_VERSION,
            "query_id": query_id,
        },
        "tags": ["module7-exe1", query_id, f"prompt_template_version:{PROMPT_TEMPLATE_VERSION}"],
    }
    result = graph.invoke(
        {
            "question": question,
            "research_notes": "",
            "analysis_notes": "",
            "answer": "",
        },
        config,
    )
    return str(result.get("answer") or "")
