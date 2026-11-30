"""Ingest the corpus, then send the measured Phoenix session."""

from __future__ import annotations

import json
import logging
import os
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

from dotenv import load_dotenv

ROOT_ENV = os.path.join(os.path.dirname(__file__), ".env")
load_dotenv(ROOT_ENV)

from tracing import ENDPOINT, PROJECT_NAME, setup_tracing  # noqa: E402


@dataclass(frozen=True)
class Query:
    query_id: str
    question: str
    kind: str  # in_scope | out_of_scope | tool_failure


QUERIES = [
    Query(
        "q1_e14",
        "¿Cuánto se factura de mano de obra el encargo E-14?",
        "in_scope",
    ),
    Query(
        "q2_e40",
        "¿Cuánto se factura de mano de obra el encargo E-40, sumando torno y soldadura?",
        "in_scope",
    ),
    Query(
        "q3_reintegro",
        "El cliente Molina cancela el encargo E-22 con 5 días de anticipación. "
        "¿Cuántos USD se reintegran?",
        "in_scope",
    ),
    Query(
        "q4_discos",
        "¿Cuánto cuestan los discos de corte si se usa un disco por cada hora de "
        "soldadura del encargo E-22?",
        "in_scope",
    ),
    Query(
        "q5_urgencia",
        "El encargo E-31 se entrega en 24 horas. "
        "¿Cuál es el total de mano de obra con recargo por urgencia?",
        "in_scope",
    ),
    Query(
        "q6_fuera_de_alcance",
        "¿Cuál fue la facturación total del Taller Norte en 2023 y cuántos empleados tenía?",
        "out_of_scope",
    ),
    Query(
        "q7_fallo_herramienta",
        "¿Cuánto se factura de mano de obra el encargo E-14?",
        "tool_failure",
    ),
]


def _ui_base() -> str:
    marker = "/v1/traces"
    if ENDPOINT.endswith(marker):
        return ENDPOINT[: -len(marker)]
    return "http://localhost:6006"


def clear_project() -> None:
    """Drop the project so ingest spans do not mix into this session's latency."""
    url = f"{_ui_base()}/v1/projects/{PROJECT_NAME}"
    request = urllib.request.Request(url, method="DELETE")
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            logging.info("Deleted Phoenix project %s (%s)", PROJECT_NAME, response.status)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            logging.info("Phoenix project %s was not there yet", PROJECT_NAME)
            return
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Could not delete {url}: {exc.code} {body}") from exc


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if not os.environ.get("OPENAI_API_KEY", "").strip():
        sys.exit("Set OPENAI_API_KEY in the environment or in modules/module7/exe1/.env")

    tracing = setup_tracing()
    from graph import compile_graph, get_model, run_question
    from tools import make_broken_search_tool, make_search_tool
    from vectorstore import get_embeddings, reset_and_ingest

    logging.info("Ingesting corpus")
    embeddings = get_embeddings()
    collection = reset_and_ingest(embeddings)
    tracing.flush()
    time.sleep(2)
    clear_project()
    time.sleep(1)

    model = get_model()
    healthy = compile_graph(model, make_search_tool(collection, embeddings))
    broken = compile_graph(model, make_broken_search_tool())

    results: list[dict[str, str]] = []
    for query in QUERIES:
        graph = broken if query.kind == "tool_failure" else healthy
        logging.info("Running %s (%s)", query.query_id, query.kind)
        started = time.perf_counter()
        answer = run_question(graph, query.question, query.query_id)
        elapsed = time.perf_counter() - started
        logging.info("%s in %.2fs -> %s", query.query_id, elapsed, answer.replace("\n", " ")[:240])
        results.append(
            {
                "query_id": query.query_id,
                "kind": query.kind,
                "question": query.question,
                "answer": answer,
                "wall_s": f"{elapsed:.3f}",
            }
        )

    tracing.flush()
    time.sleep(3)
    out = os.path.join(os.path.dirname(__file__), "span_summary.json")
    with open(out, "w", encoding="utf-8") as handle:
        json.dump({"queries": results}, handle, ensure_ascii=False, indent=2)
    logging.info("Wrote %s", out)
    tracing.shutdown()


if __name__ == "__main__":
    main()
