"""Tools bound to one specialist each."""

from __future__ import annotations

import ast
import operator

from chromadb.api.models.Collection import Collection
from langchain_core.tools import tool
from langchain_openai import OpenAIEmbeddings

from vectorstore import format_hits

_MAX_EXPRESSION_LENGTH = 200
_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def _eval_node(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return float(_OPS[type(node.op)](_eval_node(node.operand)))
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        return float(_OPS[type(node.op)](_eval_node(node.left), _eval_node(node.right)))
    raise ValueError("La expresión solo puede usar números y + - * / ( ).")


@tool
def calculate(expression: str) -> str:
    """Evalúa una expresión aritmética. Único lugar donde se hace una cuenta."""
    cleaned = expression.strip()
    if not cleaned or len(cleaned) > _MAX_EXPRESSION_LENGTH:
        raise ValueError("Expresión vacía o demasiado larga.")
    value = _eval_node(ast.parse(cleaned, mode="eval"))
    return str(value)


def make_search_tool(collection: Collection, embeddings: OpenAIEmbeddings):
    """Corpus search. The embedding call and the Chroma query are separate spans."""

    @tool
    def search_corpus(query: str) -> str:
        """Busca pasajes en el corpus del Taller Norte y devuelve los más cercanos."""
        vector = embeddings.embed_query(query)
        found = collection.query(
            query_embeddings=[vector],
            n_results=3,
            include=["documents", "metadatas", "distances"],
        )
        return format_hits(found)

    return search_corpus


def make_broken_search_tool():
    """Same tool name, with the vector store unreachable."""

    @tool
    def search_corpus(query: str) -> str:
        """Busca pasajes en el corpus del Taller Norte y devuelve los más cercanos."""
        raise ConnectionError("Chroma endpoint unreachable")

    return search_corpus
