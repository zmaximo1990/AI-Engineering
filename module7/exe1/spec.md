Ejercicio

Opcional
Título del ejercicio: Instrumentación y Análisis de Trazas con Phoenix
Propósito del ejercicio
Este ejercicio tiene como objetivo que pases de la teoría a la práctica mediante la instrumentación real de un sistema de agentes. Aprenderás a "ver" lo que ocurre dentro de tus grafos de razonamiento y a tomar decisiones basadas en datos sobre la latencia y la calidad de las respuestas.

Pasos sugeridos
Preparación del entorno:
Lanza una instancia local de Arize Phoenix:
bash


pip install arize-phoenix
python -m phoenix.server.main serve
Verifica que puedes acceder al dashboard en http://localhost:6006.
Instrumentación de tu código:
Utiliza el código de tu sistema multi-agente desarrollado en el módulo anterior.
Configura el exportador de OpenInference para que apunte a tu servidor de Phoenix local. Asegúrate de instrumentar tanto el SDK del LLM como las llamadas a tu base de datos vectorial (Chroma o Pinecone).
Generación de Tráfico:
Ejecuta al menos 5 consultas complejas que requieran que tus agentes utilicen herramientas, realicen búsquedas RAG y colaboren entre sí.
Provoca intencionalmente un fallo (por ejemplo, desconecta el acceso a una herramienta o pide algo fuera del alcance de los documentos) para observar cómo se registra el error en la traza.
Análisis en el Dashboard:
Navega por las trazas en Phoenix.
Identifica el Span de mayor latencia: ¿Fue la generación del LLM o la recuperación de documentos?
Analiza el Costo: Revisa cuántos tokens consumió el agente en su proceso de razonamiento más largo.
Documentación de Hallazgos:
Crea un documento (URL compartible) con el análisis solicitado en el entregable.
Criterios de Aceptación
El dashboard de Phoenix debe mostrar trazas completas con jerarquía de spans (agente -> herramienta -> modelo).
El análisis debe distinguir claramente entre latencia de red (llamada API) y latencia de procesamiento.
Se debe identificar correctamente si una respuesta fue "grounded" (basada en el contexto) o si hubo evidencia de alucinación.
El análisis incluye el consumo de tokens/costos del proceso (al menos del razonamiento más largo) y una observación concreta de eficiencia (cómo reducirlo).
Errores comunes a evitar
No instrumentar la DB Vectorial: Si no instrumentas el cliente de la base de datos, verás una "mancha ciega" en tu traza y no sabrás cuánto tiempo toma la recuperación.
Mezclar datos: No limpiar el historial de Phoenix antes de una nueva sesión de pruebas, lo que puede confundir las métricas de latencia p95.