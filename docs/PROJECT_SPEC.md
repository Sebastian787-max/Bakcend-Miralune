# PROJECT_SPEC.md — Miralune

> **Etapa SDD:** 2. Especificación. **Propósito:** definir alcance, comportamiento, requisitos y condiciones de aceptación.

| Campo | Valor |
|---|---|
| Proyecto | Miralune |
| Versión | 1.0.0 |
| Responsables | Luz Karime - Sebastian Morelo |
| Fecha | 2026-11-25 |
| Metodología | Spec-Driven Development (SDD) |
| Estado | Borrador |

## 1. Descripción y objetivos

Miralune es una aplicación web que recomienda series estrenadas desde 2017 hasta el año en curso. Un chatbot permite pedir recomendaciones en lenguaje natural según géneros, años, temáticas y gustos personales. La información proviene de proveedores externos autorizados y se muestra en una interfaz adaptable a computadores y móviles.

**Necesidad:** la gran oferta de contenido y los filtros generales por género dificultan hallar series acordes con gustos concretos. **Usuarios:** personas que quieren descubrir series.

**Objetivo general:** desarrollar una aplicación web que entregue recomendaciones personalizadas y verificables de series de 2017 al año actual mediante un chatbot.

**Objetivos específicos:**
1. Ofrecer una interfaz conversacional para expresar preferencias en lenguaje natural.
2. Integrar proveedores externos para consultar y validar información real, incluidas las carátulas originales.
3. Relacionar las preferencias del usuario con las características de las series disponibles.
4. Diseñar una interfaz intuitiva, accesible y adaptable.
5. Conservar y eliminar localmente el historial sin almacenamiento centralizado.

## 2. Alcance

**Incluido:** acceso sin registro (propuesta para la primera versión); chatbot; filtros de género y año más texto libre; consulta y validación de datos externos y del rango temporal; tarjetas con título, año, géneros, sinopsis, carátula original y motivo de la recomendación; detalle de serie; historial local con eliminación; estados de carga, error y sin resultados; interfaz adaptable a computador, tableta y teléfono.

**Excluido:** películas u otros contenidos que no sean series; reproducción, descarga o alojamiento de episodios; suscripciones y pagos; registro, autenticación y perfiles (primera versión); base de datos propia o almacenamiento centralizado de conversaciones; sincronización entre dispositivos; funciones sociales y calificaciones propias; carátulas generadas artificialmente; aplicación móvil nativa (hasta que se apruebe).

## 3. Requisitos funcionales

| ID | Nombre | Descripción | Resultado |
|---|---|---|---|
| RF-01 | Acceso | Acceder a la interfaz principal y sus opciones. | Interfaz principal disponible. |
| RF-02 | Preferencias | Seleccionar géneros y años y expresar gustos con texto. | Criterios preparados para la consulta. |
| RF-03 | Chatbot | Responder considerando el contexto de la conversación. | Respuesta conversacional o solicitud de aclaración. |
| RF-04 | Validación | Validar tipos, longitudes, formatos y rangos en el backend. | Solicitud válida o error comprensible. |
| RF-05 | Consulta externa | Obtener información de series desde proveedores aprobados. | Datos externos validados y normalizados. |
| RF-06 | Recomendaciones | Seleccionar series reales acordes con criterios y reglas de negocio. | Recomendaciones o aviso de ausencia de resultados. |
| RF-07 | Filtrado temporal | Excluir series estrenadas antes de 2017 o después del año actual. | Solo candidatos dentro del rango. |
| RF-08 | Presentación | Mostrar datos verificables, carátulas originales y motivo. | Tarjetas de series y respuesta del chatbot. |
| RF-09 | Detalle | Consultar información adicional de una serie. | Vista de detalle o aviso de no disponible. |
| RF-10 | Historial local | Guardar y recuperar conversaciones en el navegador. | Historial disponible en el mismo navegador y perfil. |
| RF-11 | Eliminación | Eliminar el chat tras confirmación. | Historial y contexto activo eliminados. |
| RF-12 | Refinamiento | Ajustar recomendaciones con nuevos mensajes o filtros. | Resultados acordes con los criterios vigentes. |
| RF-13 | Errores | Informar fallos de validación, conexión, proveedores o falta de resultados. | Mensaje claro y reintento cuando corresponda. |

## 4. Requisitos no funcionales

Los umbrales son objetivos propuestos, sujetos a aprobación durante la planificación.

| ID | Categoría | Condición verificable |
|---|---|---|
| RNF-01 | Rendimiento | Interfaz principal utilizable en máximo 3 s en el entorno de prueba acordado. |
| RNF-02 | Tiempo de respuesta | Indicador de carga en menos de 1 s; finalizar o informar espera agotada en máximo 30 s (propuesto). |
| RNF-03 | Seguridad | Secretos solo en el backend, entradas validadas, CORS restringido a orígenes autorizados y HTTPS en producción. |
| RNF-04 | Usabilidad | Iniciar una consulta desde la pantalla principal sin navegación innecesaria; mensajes comprensibles. |
| RNF-05 | Mantenibilidad | Separar interfaz, lógica, recomendaciones e integraciones; aplicar CONSTITUTION.md. |
| RNF-06 | Compatibilidad | Chrome, Edge, Firefox y Safari, últimas dos versiones estables al momento de la prueba. |
| RNF-07 | Adaptabilidad | Sin desplazamiento horizontal involuntario a 360, 768 y 1280 px. |
| RNF-08 | Accesibilidad | Teclado, foco visible, etiquetas accesibles y contraste WCAG 2.2 AA en los componentes aplicables. |
| RNF-09 | Privacidad | No guardar conversaciones en servidores propios ni enviar datos personales innecesarios a terceros. |
| RNF-10 | Fiabilidad | Controlar fallos externos sin datos inventados ni interfaz bloqueada. |
| RNF-11 | Calidad de datos | Toda serie recomendada tiene identificador verificable y fecha de estreno original válida. |
| RNF-12 | Capacidad de prueba | Requisitos obligatorios con casos de prueba trazables y resultados documentados. |

## 5. Tecnologías y arquitectura

| Tecnología | Uso | Estado |
|---|---|---|
| React 19.3, Vite 8.1, Python | Interfaz, compilación frontend y backend | Obligatorias |
| TypeScript 6.0 | Lenguaje frontend | Seleccionada |
| Python 3.14, FastAPI, Uvicorn, Pydantic 2, httpx | Backend, API REST y cliente HTTP | Seleccionadas |
| API REST / JSON | Comunicación frontend-backend | Seleccionada |
| TMDB API v3 | Metadatos y carátulas | Seleccionada; condiciones por verificar |
| API de Claude (Anthropic), modelo `claude-haiku-5-5` | Interpretación del lenguaje natural | Seleccionada; costos y retención por verificar |
| localStorage | Historial local | Seleccionada |
| Git y GitHub, Pytest, Vitest, ESLint, Prettier, Ruff | Versiones, pruebas y calidad de código | Seleccionadas |

Versiones y dependencias completas: PLAN.md §3.

No se requiere PostgreSQL ni otra base de datos centralizada; incorporarla exigirá aprobación y actualizar los documentos. Antes de usar un proveedor se verifican licencias, atribuciones, términos y retención de datos.

**Arquitectura:** cliente-servidor. El frontend es una SPA React organizada por funcionalidades y capas; el backend es un monolito modular en capas con puertos y adaptadores (API, servicios, dominio de recomendaciones e integraciones). Se eligió porque separa la interfaz de la lógica, centraliza las consultas externas, protege credenciales y es sencilla para un equipo pequeño. Flujo: Usuario → Frontend → Backend → Proveedores externos → Validación y recomendaciones → Frontend. El historial permanece en el navegador y solo se envía el contexto necesario. La estructura de carpetas y los detalles técnicos están en PLAN.md.

| Módulo | Responsabilidad |
|---|---|
| Interfaz y navegación | Inicio, navegación, adaptación móvil y estados visuales. |
| Chatbot | Recibir mensajes, interpretar preferencias, aclarar y responder. |
| Preferencias | Géneros, años, texto libre y actualización de criterios. |
| Integraciones externas | Consultar proveedores, normalizar, controlar tiempos de espera y errores. |
| Recomendaciones | Filtrar fechas, aplicar preferencias, eliminar duplicados y ordenar. |
| Información de series | Tarjetas, carátulas originales, sinopsis y detalle. |
| Historial local | Guardar, recuperar y eliminar historial y contexto. |

## 6. Entidades de datos

Son modelos lógicos de intercambio y estado, no tablas. JSON usa camelCase; Python usa snake_case internamente. Los datos opcionales ausentes no se inventan.

| Entidad | Atributos |
|---|---|
| Serie | id, source, title, originalTitle (opc.), firstAirDate (fecha original verificada), genres, synopsis (opc.), posterUrl (opc.), rating (opc., con escala), sourceUrl (opc.) |
| Preferencias | genres, minYear y maxYear (opc., dentro del rango), description (opc.), excludedGenres (opc.) |
| Mensaje | id, role (user o assistant), content, createdAt, recommendations (opc.) |
| Recomendación | series (Serie verificada), reason (explicación fundamentada) |
| Conversación local | id, messages, preferences, updatedAt, schemaVersion |

## 7. Estado, interfaz y flujo

**Estado:** mensajes, preferencias, recomendaciones, serie seleccionada, carga, errores y disponibilidad del almacenamiento. Se propone useState/useReducer y Context solo si es necesario, sin biblioteca global adicional. El backend procesa cada solicitud sin sesiones persistentes.

**Vistas** (aplicación web adaptable; la app nativa requiere confirmación):
1. **Inicio:** identidad de Miralune, explicación breve, acceso al chat, ejemplos y filtros opcionales.
2. **Chat y recomendaciones:** mensajes, campo de texto, filtros, estados de carga y error, tarjetas (carátula, título, año, géneros, motivo), acceso al detalle y eliminación del historial.
3. **Detalle de serie:** carátula original, título, estreno, géneros, sinopsis, valoración y fuente cuando existan; regreso al chat conservando el contexto.
4. **Información y privacidad:** almacenamiento local, procesamiento por terceros, atribuciones y eliminación del historial.

**Flujo:** el usuario escribe o filtra; el backend valida e interpreta (pide aclaración si falta información); consulta y verifica candidatos; el motor selecciona series del rango permitido; el frontend muestra los resultados y guarda la conversación localmente; el usuario consulta detalles, refina o elimina el historial. Sin coincidencias se informa y se propone ajustar criterios opcionales.

## 8. Persistencia

- Se guardan mensajes, respuestas, preferencias activas y referencias para recuperar el historial, en el almacenamiento local del navegador (localStorage propuesto), sin base de datos centralizada ni catálogo propio.
- Dura hasta que el usuario elimine el historial, borre los datos del sitio o el navegador lo retire. Cada navegador, perfil y origen es independiente; no hay sincronización.
- La eliminación requiere confirmación y borra historial y contexto activo; una respuesta pendiente no puede restaurarlo.
- No se guardan credenciales, tokens privados ni datos personales innecesarios. Si el almacenamiento falla, se continúa en memoria y se informa.
- El backend no persiste mensajes ni los incluye en registros técnicos.
- Los proveedores externos pueden retener información según sus condiciones, que deben verificarse y comunicarse; borrar el historial local no las elimina.

## 9. Reglas de negocio

| ID | Regla |
|---|---|
| RN-01 | Solo series con estreno original igual o posterior al 1 de enero de 2017. |
| RN-02 | No presentar datos inventados como información real. |
| RN-03 | Validar la información de servicios externos antes de usarla. |
| RN-04 | El año máximo es el año actual, calculado dinámicamente en el backend. |
| RN-05 | (Propuesta) Excluir series con estreno posterior a la fecha actual, incluso dentro del año en curso. |
| RN-06 | Una serie estrenada antes de 2017 no es elegible aunque tenga temporadas posteriores. |
| RN-07 | Excluir series sin fecha original verificable. |
| RN-08 | Solo carátulas originales de fuentes autorizadas; si no hay, un marcador neutro identificado. |
| RN-09 | Respetar los criterios vigentes y los filtros explícitos. |
| RN-10 | Ante criterios contradictorios, pedir aclaración en lugar de asumir. |
| RN-11 | No duplicar una serie en un conjunto de recomendaciones. |
| RN-12 | Sin coincidencias: informar y ofrecer ajustar criterios opcionales sin ampliar el rango obligatorio. |
| RN-13 | Verificar con datos de proveedores los títulos sugeridos por IA antes de mostrarlos. |
| RN-14 | Las explicaciones se basan en atributos disponibles y preferencias expresadas. |
| RN-15 | El historial es independiente por navegador, perfil y origen; su eliminación local debe ser efectiva. |
| RN-16 | Indicar la ausencia de datos opcionales sin generar valores ficticios. |
| RN-17 | No afirmar disponibilidad en plataformas de streaming sin fuente verificable y contexto regional. |

**Restricciones adicionales.** El sistema NO debe exponer credenciales ni configuraciones sensibles, pedir información personal innecesaria, distribuir contenido protegido, evadir límites o licencias de proveedores, ni permitir que instrucciones del usuario o de servicios externos anulen las reglas de negocio. Las demás restricciones están en CONSTITUTION.md §5.

## 10. Manejo de errores

| Situación | Comportamiento esperado |
|---|---|
| Mensaje vacío | Impedir el envío y pedir contenido válido. |
| Año fuera de rango | Informar el rango válido sin ejecutar la consulta. |
| Preferencias ambiguas o contradictorias | Pedir aclaración. |
| Sin coincidencias | Informar y sugerir ajustar criterios opcionales. |
| Proveedor no disponible, espera agotada o límite de solicitudes | Aviso temporal, fin de la carga y reintento sin abusar. |
| Respuesta externa inválida o serie sin fecha verificable | Descartar y mostrar solo resultados verificados. |
| Carátula no disponible | Marcador neutro, sin carátula falsa. |
| IA sugiere título inexistente o falla | Descartar el título; informar el fallo sin simular éxito. |
| Pérdida de conexión | Conservar el historial y permitir reintentar. |
| Almacenamiento bloqueado, lleno o corrupto | Informar, continuar en memoria o reiniciar el historial sin bloquear la app. |
| Error interno inesperado | Mensaje genérico; registro técnico sin secretos ni conversaciones. |

## 11. Criterios de aceptación

| ID | Requisito | Condición verificable |
|---|---|---|
| CA-01 | RF-01 | El usuario accede a la interfaz principal y ve las opciones. |
| CA-02 | RF-02 | Puede elegir criterios y expresar gustos con texto. |
| CA-03 | RF-04 | El backend recibe y valida los criterios enviados. |
| CA-04 | RF-06 | Las recomendaciones respetan los criterios explícitos y se basan en atributos verificables. |
| CA-05 | RF-07 | Ninguna serie anterior a 2017 aparece. |
| CA-06 | RF-07 | El límite superior se actualiza al cambiar el año del reloj de prueba. |
| CA-07 | RF-07 | Ninguna serie posterior al año actual aparece. |
| CA-08 | RF-05, RF-08 | Los datos mostrados provienen de fuentes verificables. |
| CA-09 | RF-03 | El chatbot interpreta lenguaje natural y pide aclaración ante contradicciones. |
| CA-10 | RF-08 | Se muestran carátulas originales o marcadores neutros. |
| CA-11 | RF-09 | Se consulta el detalle y se regresa al chat. |
| CA-12 | RF-10 | Al recargar se recupera el historial local. |
| CA-13 | RF-11 | Tras eliminar y recargar, el historial no reaparece. |
| CA-14 | RF-12 | Una nueva preferencia explícita cambia los resultados sin incumplir restricciones. |
| CA-15 | RF-13 | Ante un fallo o sin coincidencias hay mensaje claro y la carga termina. |
| CA-16 | RNF-07 | Las funciones principales están disponibles en los tres anchos definidos. |
| CA-17 | RNF-03, RNF-09 | No hay secretos en el frontend ni conversaciones persistidas en servidores propios. |
| CA-18 | RF-07 | Un estreno futuro dentro del año actual se excluye (RN-05, propuesta). |

## 12. Casos de prueba

Son especificaciones pendientes de ejecución, con datos controlados, proveedores simulados y pruebas de integración autorizadas.

| ID | Requisito | Escenario | Resultado esperado |
|---|---|---|---|
| CP-01 | RF-01 | Abrir la aplicación. | Se ve el inicio y el acceso al chat. |
| CP-02 | RF-02 | Elegir ciencia ficción y año 2020. | Los criterios se reflejan en la solicitud. |
| CP-03 | RF-03 | Escribir «Quiero series de misterio con viajes en el tiempo». | Se interpretan preferencias o se pide aclaración. |
| CP-04 | RF-04 | Enviar mensaje vacío o de tipo inválido al backend. | Error de validación. |
| CP-05 | RF-05 | Simular respuesta externa válida. | Datos normalizados con su origen. |
| CP-06 | RF-06 | Candidatos de varios géneros con filtro explícito de misterio. | Solo candidatos compatibles. |
| CP-07 | RF-07 | Serie estrenada el 31/12/2016. | Se excluye. |
| CP-08 | RF-07 | Serie estrenada el 01/01/2017 que cumple lo demás. | Es elegible. |
| CP-09 | RF-07 | Candidato estrenado el próximo año. | Se excluye. |
| CP-10 | RF-07 | Simular cambio de año de 2026 a 2027. | El máximo pasa a 2027 sin tocar el código. |
| CP-11 | RF-07 | Serie sin fecha original verificable. | Se excluye. |
| CP-12 | RF-08 | Carátula original válida. | Se muestra la carátula autorizada. |
| CP-13 | RF-08 | Serie sin carátula. | Marcador neutro. |
| CP-14 | RF-06 | Título inventado por el chatbot. | Se descarta. |
| CP-15 | RF-09 | Abrir una tarjeta y regresar al chat. | Detalle visible y conversación conservada. |
| CP-16 | RF-10 | Conversar y recargar el mismo navegador. | Se recupera el historial. |
| CP-17 | RF-10 | Abrir otro perfil o dispositivo sin datos locales. | No aparece el historial anterior. |
| CP-18 | RF-11 | Confirmar eliminación y recargar. | No reaparecen mensajes ni contexto. |
| CP-19 | RF-11 | Eliminar con una respuesta pendiente. | La respuesta tardía no restaura el historial. |
| CP-20 | RF-12 | Cambiar el género en un nuevo mensaje. | Las recomendaciones se ajustan. |
| CP-21 | RF-13 | Proveedor que no responde. | Error informado y carga terminada. |
| CP-22 | RF-13 | Búsqueda sin coincidencias. | Aviso y opción de ajustar preferencias. |
| CP-23 | RF-10, RF-13 | Bloquear el almacenamiento local. | Aviso y continuidad en memoria. |
| CP-24 | RNF-07 | Probar a 360, 768 y 1280 px. | Usable sin desbordamiento horizontal. |
| CP-25 | RNF-03 | Inspeccionar código compilado, solicitudes y almacenamiento local. | Sin credenciales privadas. |
| CP-26 | RNF-09 | Revisar registros y almacenamiento del backend tras una conversación. | No se persisten mensajes ni respuestas. |
| CP-27 | RF-07 | Estreno futuro dentro del año actual. | Se excluye (RN-05, propuesta). |
| CP-28 | RNF-01, RNF-02 | Medir carga inicial, indicador y tiempo máximo. | Se cumplen los umbrales aprobados. |
| CP-29 | RNF-06, RNF-08 | Probar navegadores, teclado, foco, etiquetas y contraste. | Cumple compatibilidad y accesibilidad. |
| CP-30 | RF-03 | Preferencias mutuamente contradictorias. | El chatbot pide aclaración. |
| CP-31 | RF-06 | Dos candidatos con el mismo identificador de origen. | Sin duplicados. |

## 13. Instrucciones para la IA

Aplican las reglas de CONSTITUTION.md §8. En particular: leer completos CONSTITUTION.md y este documento antes de implementar; consultar PLAN.md y TASKS.md; relacionar cada cambio con sus requisitos, reglas y criterios de aceptación; no usar datos inventados ni omitir la validación externa; no declarar éxito sin evidencia; e informar archivos modificados, pruebas, errores, riesgos y limitaciones. Orden de implementación y tareas: PLAN.md y TASKS.md.

## 14. Resultado esperado y definición de terminado

Una persona podrá entrar desde un computador o móvil, expresar sus preferencias por chat o filtros y recibir recomendaciones de series reales de 2017 al año actual, con información verificable, carátulas originales cuando existan y la razón de cada recomendación. Podrá ver detalles, refinar la búsqueda y conservar o eliminar su historial local sin cuenta. La aplicación gestionará fallos externos sin inventar información y respetará las restricciones de seguridad, privacidad y licenciamiento.

- [ ] Decisiones técnicas pendientes y alcance móvil aprobados.
- [ ] Requisitos funcionales obligatorios implementados y no funcionales aprobados verificados.
- [ ] Reglas de negocio y restricciones respetadas; criterios de aceptación verificados.
- [ ] Casos de prueba aplicables ejecutados y documentados, incluido el rango temporal dinámico.
- [ ] Recuperación y eliminación del historial local comprobadas; ausencia de persistencia centralizada confirmada.
- [ ] Condiciones, licencias, atribuciones y privacidad de proveedores verificadas.
- [ ] Errores conocidos documentados y bloqueantes resueltos.
- [ ] Instalación y ejecución posibles con README.md; documentación actualizada y código conforme a CONSTITUTION.md.
- [ ] Ambos responsables revisaron y aprobaron el resultado.

## 15. Registro de cambios

| Versión | Fecha | Cambio | Responsable |
|---|---|---|---|
| 1.0.0 | 2026-11-25 | Creación inicial; pendiente de revisión y aprobación. | Luz Karime - Sebastian Morelo |

---

**Estado final:** Borrador. **Decisiones pendientes:** aprobación formal de la matriz de tecnologías (PLAN.md §3), verificación de condiciones de TMDB y del proveedor de IA, estrategia de recomendaciones, almacenamiento local concreto, límites de mensajes y contexto, objetivos de rendimiento, control de versiones, alcance móvil, exclusión de estrenos futuros del año actual (RN-05) y ausencia de cuentas de usuario en la primera versión.
