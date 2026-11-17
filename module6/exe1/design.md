# Propuesta arquitectónica: Análisis de sentimiento y respuesta automatizada

## Contexto

Sistema multi-agente para una empresa de e-commerce que recibe quejas de clientes por Twitter. El flujo debe analizar el sentimiento del Tweet, verificar el estado del pedido en una base de datos y generar una respuesta personalizada. La topología elegida es **jerárquica**: un Supervisor rutea el trabajo y los especialistas no se llaman entre sí.

## Identificación de agentes

| Rol | Tipo |
|-----|------|
| **Supervisor** | Orquestador (router) |
| **SentimentAnalyst** | Especialista |
| **OrderLookup** | Especialista |
| **ResponseWriter** | Especialista |

## Responsabilidades y tools

### Supervisor

Lee el estado compartido (Tweet, sentimiento, datos de pedido, borrador, errores) y decide el siguiente paso: qué especialista ejecutar, si pedir un reintento o si aprobar el envío. No ejecuta tools de negocio; solo produce una decisión de ruteo estructurada (`next_agent` + instrucción corta).

**Tools:** ninguna.

### SentimentAnalyst

Clasifica el tono y la urgencia del Tweet y extrae entidades útiles para el resto del pipeline (número de pedido, handle del usuario, producto mencionado).

**Tools:**

| Tool | Qué hace |
|------|----------|
| `score_sentiment` | Devuelve etiqueta (`positive`, `negative`, `mixed`, `neutral`) y score en [-1, 1] |
| `extract_entities` | Extrae pedido, usuario y producto del texto del Tweet |

### OrderLookup

Consulta sistemas internos para armar el contexto factual del caso antes de redactar.

**Tools:**

| Tool | Qué hace |
|------|----------|
| `query_order_status` | Busca el pedido por ID y devuelve estado, tracking y fechas |
| `get_customer_profile` | Obtiene perfil y historial breve del cliente (sin datos sensibles de pago) |

### ResponseWriter

Redacta la respuesta personalizada con el sentimiento y los datos del pedido. Publica el reply o, si el sentimiento es muy negativo / hay riesgo reputacional, deja el borrador en cola de aprobación humana.

**Tools:**

| Tool | Qué hace |
|------|----------|
| `draft_reply` | Genera el texto de respuesta a partir de sentimiento + pedido |
| `post_twitter_reply` | Publica el reply en Twitter (o encola aprobación humana) |

## Diagrama de flujo lógico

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

### Paso a paso

1. Llega el Tweet de queja y se inicializa el estado (texto, autor, timestamp). No se reutiliza estado de un caso anterior.
2. El **Supervisor** lee el estado vacío de artefactos y rutea a **SentimentAnalyst**.
3. **SentimentAnalyst** llama a `score_sentiment` y `extract_entities`, escribe sentimiento y entidades en el estado, y vuelve al Supervisor.
4. El **Supervisor** verifica que haya sentimiento (y, si aplica, un ID de pedido) y rutea a **OrderLookup**.
5. **OrderLookup** consulta `query_order_status` y, si hace falta, `get_customer_profile`. Escribe el estado del pedido en el estado compartido y vuelve al Supervisor.
6. El **Supervisor** comprueba que existan sentimiento y datos de pedido (o un hueco explícito: pedido no encontrado) y rutea a **ResponseWriter**.
7. **ResponseWriter** genera el borrador con `draft_reply`. Si el caso es de alto riesgo, encola aprobación humana; si no, publica con `post_twitter_reply`. El grafo termina.
8. Si falta un artefacto o el borrador no cumple política, el Supervisor puede **reenviar** a un especialista antes de permitir el envío. Los especialistas no se invocan entre sí.

Orden típico feliz: Tweet → Supervisor → SentimentAnalyst → Supervisor → OrderLookup → Supervisor → ResponseWriter → fin.

## Justificación de topología jerárquica

Se elige topología **jerárquica** (patrón Supervisor) en lugar de **cooperativa** (red peer-to-peer) por estas razones propias del servicio al cliente público:

1. **Orden obligatorio.** El flujo es sentimiento → pedido → respuesta. Una topología cooperativa permitiría que un agente de respuesta escriba sin datos de pedido, o que OrderLookup dispare otra búsqueda de sentimiento en paralelo sin un dueño claro del orden.
2. **Un solo dueño del envío público.** El reply en Twitter es irreversible y reputacional. El Supervisor es el único nodo que autoriza pasar a ResponseWriter; en una cooperativa, cualquier agente podría negociar el envío con otro y saltarse controles.
3. **Compliance y tono.** El Supervisor centraliza reintentos y rechazo de borradores fuera de política. En cooperativa, dos especialistas podrían “acordar” un tono agresivo sin un control de calidad externo.
4. **Menos ruido y más auditoría.** Sin aristas entre especialistas, cada artefacto (sentimiento, pedido, borrador) tiene un productor único y una traza clara. En cooperativa, el fan-out de mensajes crece con cada agente y complica el debug.
5. **Escalabilidad controlada.** Agregar un especialista (por ejemplo, escalamiento a humano) es un nodo nuevo más un valor nuevo en el `Literal` del Supervisor, sin rearmar una malla de peers.

En resumen: para quejas públicas donde el orden de pasos importa, el envío debe ser gateado y el tono debe ser auditable, la jerarquía con Supervisor es más predecible y segura que una topología cooperativa.
