"""OpenInference tracing to a local Arize Phoenix collector."""

from __future__ import annotations

import logging
import os

from opentelemetry import trace as trace_api
from opentelemetry.sdk.trace import TracerProvider

logger = logging.getLogger(__name__)

PROJECT_NAME = os.environ.get("PHOENIX_PROJECT", "module7-exe1")
ENDPOINT = os.environ.get("PHOENIX_ENDPOINT", "http://localhost:6006/v1/traces")


class Tracing:
    """OTLP exporter plus the three instrumentors this exercise has to show."""

    def __init__(self, provider: TracerProvider, instrumentors: list[object]) -> None:
        self.provider = provider
        self._instrumentors = instrumentors

    def flush(self) -> None:
        self.provider.force_flush(timeout_millis=30_000)

    def shutdown(self) -> None:
        self.flush()
        for instrumentor in self._instrumentors:
            uninstrument = getattr(instrumentor, "uninstrument", None)
            if uninstrument is None:
                continue
            try:
                uninstrument()
            except Exception:
                logger.exception("uninstrument failed")
        self.provider.shutdown()


def setup_tracing() -> Tracing:
    """Register the exporter before LangChain, OpenAI, or Chroma are imported."""
    os.environ["LANGCHAIN_TRACING_V2"] = "false"

    from chroma_instrumentor import ChromaInstrumentor
    from openinference.instrumentation.langchain import LangChainInstrumentor
    from openinference.instrumentation.openai import OpenAIInstrumentor
    from phoenix.otel import register

    provider = register(
        project_name=PROJECT_NAME,
        endpoint=ENDPOINT,
        batch=True,
        auto_instrument=False,
        set_global_tracer_provider=True,
    )
    instrumentors = [
        LangChainInstrumentor(),
        OpenAIInstrumentor(),
        ChromaInstrumentor(),
    ]
    for instrumentor in instrumentors:
        instrumentor.instrument(tracer_provider=trace_api.get_tracer_provider())
    logger.info("Phoenix OTLP endpoint=%s project=%s", ENDPOINT, PROJECT_NAME)
    return Tracing(provider, instrumentors)
