# Hallazgos · Phoenix `module7-exe1`

Sesión medida el 2026-11-30, después de borrar el proyecto para dejar afuera el ingest. Siete trazas: cinco consultas dentro del corpus del Taller Norte, una fuera de alcance y una con `search_corpus` cortada. Dashboard: http://localhost:6006/projects/UHJvamVjdDoy

Cada traza de LangGraph tiene esta forma:

```
LangGraph
  researcher
    agent
      ChatOpenAI
      search_corpus
      ChatOpenAI
  analyst
    agent
      ChatOpenAI
      calculate
      ChatOpenAI
  synthesizer
    ChatOpenAI
```

El modelo aparece como `ChatOpenAI` dentro del `agent`, y la herramienta como hermana de esa llamada: el agente pide la tool, la tool corre, y el agente vuelve a llamar al modelo. `prompt_template_version=v1` y el `query_id` viajan en `attributes.metadata`.

El instrumentor de LangChain arma ese árbol con el `parent_run_id` y no deja el span como contexto OTEL activo. Por eso `ChatCompletion`, `CreateEmbeddings` y `Chroma.query` salen como trazas raíz propias, emparejables por la ventana de tiempo de la traza del grafo. Están en el proyecto: no hay punto ciego de la vector DB.

## Latencia

La traza más larga es `q5_urgencia` (encargo E-31 con recargo), **12.166 s**. Adentro, el span de trabajo más lento es un `ChatCompletion` de **3.973 s** (604 tokens de entrada, 230 de salida, nodo `agent`). El `Chroma.query` de esa misma traza dura **0.0016 s**. La latencia larga es generación del modelo.

En esa traza el tiempo se parte así:

| Span | Qué mide | Duración |
| --- | --- | --- |
| `ChatCompletion` (5 llamadas) | Red + generación en la API de OpenAI | 11.650 s (máx. 3.973 s) |
| `CreateEmbeddings` | Red de la API de embeddings | 0.462 s |
| `Chroma.query` | Búsqueda local en el índice | 0.0016 s |
| `calculate` (3 llamadas) | Aritmética en el proceso | 0.0013 s |
| Resto del `LangGraph` | Orquestación del grafo | ~0.05 s |

`search_corpus` dura 0.465 s y casi todo ese tiempo es el embedding (0.462 s). La base vectorial, una vez instrumentada, no es el cuello de botella.

Sobre las 7 trazas raíz la mediana es **8.945 s**, la media **8.149 s** y el p95 **12.044 s**. Con siete muestras el p95 queda pegado al máximo. La cola son las consultas con más vueltas de modelo (`q5` cinco llamadas, `q3_reintegro` seis), no las que más tocan Chroma. El `Chroma.query` más lento de la sesión es 0.008 s (`q1_e14`).

## Tokens y costo del razonamiento más largo

Precios Standard de OpenAI para los modelos que figuran en los spans (`gpt-4o-mini-2024-07-18` y `text-embedding-3-small`): 0.15 USD / 1M de entrada, 0.60 USD / 1M de salida, 0.02 USD / 1M en embeddings. No hubo tokens de caché.

`q5_urgencia`, la traza más larga:

- 2 359 tokens de prompt y 585 de completion en cinco `ChatOpenAI`
- 13 tokens del embedding
- **0.000705 USD** de chat, más un monto de embedding despreciable

La sesión entera (las siete trazas, contando cada llamada una sola vez) usó 13 776 tokens de prompt, 2 102 de completion y 91 de embedding: **0.00333 USD**.

`q3_reintegro` no es la más larga en reloj (11.757 s) y sí la que más tokens quema: 3 623 de prompt y 482 de completion, **0.000833 USD**, porque el researcher llamó a `search_corpus` tres veces.

## Cómo achicar ese costo

En `q5` el nodo `analyst` dura 5.475 s y llama a `calculate` tres veces. Entre medio el modelo relee la conversación: la vuelta del medio son 3.844 s, 519 tokens de entrada y 221 de salida. La cuenta es una sola expresión (`5 * 70 * 1.15`). Dejarla en una llamada saca dos idas a la API, que son la mayor parte de esos 5.5 s.

El otro recorte está en `q3`: tres embeddings suman 1.555 s para traer documentos que un solo query, con `n_results` cubriendo tarifas y calendario, puede traer juntos. El índice de Chroma no mueve el p95: ninguna búsqueda pasa de 8 ms.

## Grounding

`q6_fuera_de_alcance` pregunta la facturación de 2023 y la cantidad de empleados. El researcher busca dos veces (`facturación total 2023 Taller Norte` y `número de empleados Taller Norte 2023`). Los pasajes que devuelve `search_corpus` son `tarifas.md`, `calendario.md` y `politica_reintegros.md`: tarifas de 2026, horas de encargos y porcentajes de reintegro. No hay facturación anual ni dotación.

La respuesta del synthesizer es exactamente `NO CONSTA EN EL CORPUS`. Es una abstención fiel al contexto recuperado: el modelo no completa el hueco con una cifra que no está en los documentos. La precisión del contexto es baja (los pasajes no sirven para esa pregunta) y la fidelidad de la respuesta se sostiene porque no los usa como si lo fueran.

## Error de herramienta

En `q7_fallo_herramienta` la misma pregunta que `q1` corre con un `search_corpus` que lanza `ConnectionError: Chroma endpoint unreachable`. Phoenix marca **dos** spans `search_corpus` con `status_code=ERROR` y el traceback en `status_message` (el agente reintenta la tool). En esa traza no hay ningún `Chroma.query` ni `CreateEmbeddings`: el fallo corta antes del cliente. La respuesta final es `FALLO DE HERRAMIENTA`.
