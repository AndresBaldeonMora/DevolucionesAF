# Devoluciones: análisis funcional

**ES** · [EN](#english)

Sitio de documentación con el análisis funcional completo de un proceso ficticio: la devolución de un producto comprado en una tienda en línea («Tienda Mirador», una empresa inventada). Muestra cómo paso de un proceso confuso a requisitos que se pueden construir y probar, con todos los documentos enlazados entre sí. No es una aplicación: no hay código de negocio ni datos de mi trabajo, y no hubo entrevistas con usuarios reales.

## Qué contiene

| Lámina | Documento |
|---|---|
| DV-00 | Portada: índice de láminas con revisión, fecha y estado |
| DV-01 | Contexto y alcance: situación, objetivos, interesados, qué entra y qué no, supuestos |
| DV-02 | Procesos: BPMN AS-IS y TO-BE en SVG, con carriles, compuertas y llamadas; zoom, arrastre, ficha por tarea y vista de impresión en una lámina |
| DV-03 a DV-06 | Requisitos (12, MoSCoW), historias de usuario (8, Dado/Cuando/Entonces), reglas de negocio (10) y casos de prueba (14): tablas filtrables con fila expandible |
| DV-07 | Trazabilidad: matriz requisito × caso de prueba; los huecos se resaltan y la cobertura se calcula |
| DV-08 | Prototipo: tres wireframes de baja fidelidad con llamadas numeradas enlazadas a las historias |
| DV-09 | Decisiones y preguntas abiertas |
| DV-10 / DV-11 | Cómo lo hice y caso de estudio de una página |

Todo código es un enlace: de una tarea del diagrama se llega a su regla, de la regla al requisito y de ahí a la prueba. Los supuestos se rotulan como supuestos y las preguntas sin responder se muestran. Dos requisitos (`RF-009` y `RNF-002`) no tienen caso de prueba a propósito, para que se vea el hueco en la matriz. Español e inglés (`?lang=es|en`), claro y oscuro (`?theme=light|dark`).

## Cómo verlo

HTML, CSS y JavaScript sin compilar. Los textos viven en `data/*.json` (cada texto con `es` y `en`), así que hace falta un servidor local, no abrir el archivo directamente:

```
python -m http.server 8000
```

Abrir <http://localhost:8000/>. Sirve en cualquier hosting estático.

## Datos

| Archivo | Contenido |
|---|---|
| `process.json` | `tobe` y `asis`: carriles, nodos (`x`, `lane`, `type`) y flujos `[origen, destino, banderas, etiqueta]` (`m` = mensaje, `o` = rodea por arriba); llamadas por nodo |
| `requirements.json` | Requisitos con prioridad, estado, paso del proceso, reglas, historias y pruebas |
| `stories.json`, `rules.json`, `tests.json` | Historias, reglas y casos de prueba (`covers` lista los requisitos y reglas que verifica) |
| `decisions.json` | Decisiones (fecha, motivo, alternativa descartada) y preguntas abiertas |
| `sheets.json` | Revisión y fecha de cada lámina; el estado (aprobado o en revisión) se calcula de los datos |

La matriz de trazabilidad y la cobertura se calculan desde `requirements.json`; no hay una tabla aparte que se pueda desincronizar.

## Comprobaciones automáticas

`tools/validar.py` revisa que los datos sean coherentes antes de publicar: textos en los dos idiomas, códigos con formato válido y sin repetir, referencias que existan, trazabilidad simétrica (si una prueba cubre un requisito, el requisito la lista y al revés), reglas e historias huérfanas, diagramas (nodos, flujos, carriles, responsables), láminas que coincidan con las rutas de `app.js` y códigos mencionados en `app.js`.

```
python -m venv .venv
.venv\Scripts\pip install -e ".[dev]"
.venv\Scripts\python tools\validar.py
.venv\Scripts\python -m pytest
```

## Calidad

Verificado: 25 pruebas (incluyen datos corrompidos a propósito que el validador debe detectar); `ruff`, `bandit` y `gitleaks` sin hallazgos; en navegador real (Chromium) las 12 pantallas en claro y oscuro, español e inglés, a 1280 y 390 px sin desborde ni errores de consola; filtros, filas expandibles, enlaces entre documentos, código inexistente, filtro sin resultados, error de carga con «Reintentar», zoom y arrastre del diagrama, teclado en las tareas, la matriz que pasa a lista en móvil y la vista de impresión del proceso en una sola lámina A4 horizontal.

No verificado: CI en GitHub (no está subido); lector de pantalla; zoom con dos dedos en un móvil real (probado con ratón y con botones).

## Límites

Empresa y proceso ficticios, sin entrevistas ni datos reales: nada está validado con usuarios. No hay estimaciones de mejora; lo supuesto está rotulado («Supuesto»). El umbral de S/ 1 000 de la revisión de supervisor está pendiente de confirmar (pregunta abierta).

## Licencia

MIT.

---

## English

Documentation site with the complete functional analysis of a fictional process: returning a product bought from an online store ("Tienda Mirador", an invented company). It shows how I go from a muddled process to requirements that can be built and tested, with every document linked to the others. It is not an application: there is no business code or data from my job, and no interviews with real users took place.

**Contents:** cover and sheet index; context and scope; AS-IS and TO-BE BPMN diagrams (SVG, lanes, gateways, callouts, zoom, drag, per-task record, one-sheet print view); 12 requirements (MoSCoW), 8 user stories (Given/When/Then), 10 business rules and 14 test cases as filterable tables; a traceability matrix where gaps are highlighted and coverage is computed; three low-fidelity wireframes; decisions and open questions; method and a one-page case study. Every code is a link. Two requirements (`RF-009`, `RNF-002`) deliberately have no test case so the gap shows. Spanish and English (`?lang=es|en`), light and dark (`?theme=light|dark`).

**View it:** plain HTML, CSS and JavaScript. Text lives in `data/*.json` (each text has `es` and `en`), so serve it locally rather than opening the file: `python -m http.server 8000`, then <http://localhost:8000/>. Any static host works.

**Checks:** `tools/validar.py` verifies the data before publishing (both languages present, valid unique codes, existing references, symmetric traceability, orphan rules and stories, diagram integrity, sheets matching the routes in `app.js`). `python tools\validar.py` and `python -m pytest`.

**Verified:** 25 tests (including deliberately corrupted data the validator must catch); `ruff`, `bandit`, `gitleaks` clean; real-browser walkthrough of all 12 screens in light/dark, Spanish/English at 1280 and 390 px with no horizontal overflow or console errors; filters, expandable rows, cross-document links, missing code, empty filter, load error with retry, diagram zoom and drag, keyboard on tasks, the matrix turning into a list on mobile, and the process print view on a single landscape A4 sheet. **Not verified:** CI on GitHub (not pushed); screen reader; two-finger pinch on a real phone (tested with mouse and buttons).

**Limits:** fictional company and process, no interviews or real data, so nothing is validated with users; no improvement estimates (assumptions are labelled); the S/ 1,000 supervisor threshold is an open question.
