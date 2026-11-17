---
name: Exe1 arquitectura MD
overview: "Crear un documento Markdown en `modules/module6/exe1/` con la propuesta de topología jerárquica para el sistema de quejas por Twitter: supervisor + 3 especialistas, tools, diagrama de flujo y justificación frente a topología cooperativa."
todos:
  - id: write-design-md
    content: Crear modules/module6/exe1/design.md con agentes, tools, flujo Mermaid y justificación jerárquica vs cooperativa
    status: pending
isProject: false
---

# Plan: Propuesta arquitectónica exe1 (Markdown)

## Qué se entrega

Un único archivo Markdown en [`modules/module6/exe1/design.md`](modules/module6/exe1/design.md), alineado con la entrega pedida en [`spec.md`](modules/module6/exe1/spec.md). No hay código ni PDF.

## Diseño concreto (topología jerárquica)

Supervisor único que rutea; los especialistas no se llaman entre sí.

| Rol | Responsabilidad | Tools |
|-----|-----------------|-------|
| **Supervisor** | Lee el estado, elige el siguiente especialista, pide reintento o aprueba el envío | Ninguna (solo ruteo estructurado) |
| **SentimentAnalyst** | Clasifica el sentimiento del Tweet (urgencia / tono) | `score_sentiment`, `extract_entities` (pedido, usuario, producto) |
| **OrderLookup** | Verifica el pedido en la base de datos | `query_order_status`, `get_customer_profile` |
| **ResponseWriter** | Redacta la respuesta personalizada y la publica | `draft_reply`, `post_twitter_reply` (o cola de aprobación humana si el sentimiento es muy negativo) |

Flujo lógico (paso a paso en el doc + diagrama Mermaid):

```mermaid
flowchart TD
  startNode([START]) --> supervisor
  supervisor -->|sentiment| SentimentAnalyst
  supervisor -->|order| OrderLookup
  supervisor -->|reply| ResponseWriter
  SentimentAnalyst --> supervisor
  OrderLookup --> supervisor
  ResponseWriter --> endNode([END])
```

Orden típico: Tweet → Supervisor → SentimentAnalyst → Supervisor → OrderLookup → Supervisor → ResponseWriter → envío/fin. El Supervisor puede reenviar a un especialista si falta dato o el borrador no cumple política.

## Secciones del Markdown

1. **Contexto** — escenario e-commerce / quejas por Twitter.
2. **Identificación de agentes** — Supervisor + 3 especialistas (tabla o lista).
3. **Responsabilidades y tools** — qué hace cada uno y qué herramientas usa.
4. **Diagrama de flujo lógico** — Mermaid + narrativa paso a paso (Tweet → respuesta).
5. **Justificación de topología** — por qué jerárquica y no cooperativa en soporte al cliente: control de tono/compliance, orden obligatorio (sentimiento → pedido → respuesta), un solo dueño del envío público, menos ruido entre agentes, auditoría y reintentos centralizados.

## Notas de estilo

- Español, tono de propuesta de arquitectura (como el resto del curso).
- Mermaid embebido en el Markdown (mismo patrón que el README de delivery6).
- Sin implementar LangGraph ni tocar [`deliveries/delivery6`](deliveries/delivery6); exe1 es solo diseño.