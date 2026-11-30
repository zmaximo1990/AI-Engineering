"""OpenInference spans for the Chroma client.

PyPI has no ``openinference-instrumentation-chroma``. This wraps
``Collection.query``, ``Collection.upsert`` and ``Collection.add`` so a
retrieval call is its own span instead of a gap inside the tool.
"""

from __future__ import annotations

import json
from typing import Any, Callable

import wrapt
from opentelemetry import trace as trace_api
from opentelemetry.trace import Status, StatusCode
from openinference.semconv.trace import OpenInferenceSpanKindValues, SpanAttributes


def _jsonable(value: Any) -> str:
    try:
        return json.dumps(value, ensure_ascii=False, default=str)[:4000]
    except TypeError:
        return str(value)[:4000]


class ChromaInstrumentor:
    def __init__(self) -> None:
        self._tracer = None
        self._originals: list[tuple[type, str, Any]] = []

    def instrument(self, tracer_provider: trace_api.TracerProvider | None = None) -> None:
        if self._originals:
            return
        self._tracer = trace_api.get_tracer(
            "openinference.instrumentation.chroma",
            tracer_provider=tracer_provider,
        )
        from chromadb.api.models.Collection import Collection

        for name in ("query", "upsert", "add"):
            original = getattr(Collection, name)
            wrapped = wrapt.FunctionWrapper(original, self._wrapper(name))
            setattr(Collection, name, wrapped)
            self._originals.append((Collection, name, original))

    def uninstrument(self) -> None:
        for cls, name, original in self._originals:
            setattr(cls, name, original)
        self._originals.clear()

    def _wrapper(self, operation: str) -> Callable:
        def _traced(wrapped, instance, args, kwargs):
            tracer = self._tracer or trace_api.get_tracer("openinference.instrumentation.chroma")
            with tracer.start_as_current_span(f"Chroma.{operation}") as span:
                span.set_attribute(
                    SpanAttributes.OPENINFERENCE_SPAN_KIND,
                    OpenInferenceSpanKindValues.RETRIEVER.value,
                )
                span.set_attribute(SpanAttributes.INPUT_VALUE, _input_value(operation, args, kwargs))
                try:
                    result = wrapped(*args, **kwargs)
                except Exception as exc:
                    span.record_exception(exc)
                    span.set_status(Status(StatusCode.ERROR, str(exc)))
                    raise
                span.set_attribute(SpanAttributes.OUTPUT_VALUE, _output_value(operation, result))
                span.set_status(Status(StatusCode.OK))
                return result

        return _traced


def _input_value(operation: str, args: tuple, kwargs: dict) -> str:
    if operation == "query":
        payload = {
            "n_results": kwargs.get("n_results"),
            "query_texts": kwargs.get("query_texts"),
            "n_embeddings": _len(kwargs.get("query_embeddings")),
            "include": kwargs.get("include"),
        }
        return _jsonable(payload)
    ids = kwargs.get("ids")
    if ids is None and args:
        ids = args[0]
    return _jsonable({"operation": operation, "n_ids": _len(ids)})


def _output_value(operation: str, result: Any) -> str:
    if operation != "query" or not isinstance(result, dict):
        return _jsonable({"operation": operation, "ok": True})
    documents = (result.get("documents") or [[]])[0]
    metadatas = (result.get("metadatas") or [[]])[0]
    hits = []
    for document, metadata in zip(documents, metadatas):
        hits.append(
            {
                "source": (metadata or {}).get("source"),
                "document": document,
            }
        )
    return _jsonable(hits)


def _len(value: Any) -> int:
    if value is None:
        return 0
    try:
        return len(value)
    except TypeError:
        return 0
