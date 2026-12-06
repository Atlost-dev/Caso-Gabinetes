# Capítulo 3. Estrategia y resultados de pruebas

> **Redactó:** [Nombre — Encargado de Pruebas] · **Revisó:** [Nombre — Arquitecto]
>
> *Nota (borrar antes de entregar): las cifras de este borrador provienen de la corrida del 2026-12-05 18:40 (Python 3.14.6, pytest 9.2.0, macOS). Antes de entregar, el Encargado de Pruebas vuelve a ejecutar la suite en su equipo, toma la captura con fecha visible para el Anexo B y confirma que los totales coinciden. Si no coinciden, se corrigen aquí: ninguna cifra se estima.*

El Capítulo 2 declaró los módulos del sistema como "implementados sin pruebas". Este capítulo documenta la suite automatizada que se construyó para cambiar ese estado: qué se probó, con qué técnica, qué resultados se obtuvieron y qué quedó fuera. La suite toma el código directamente del cuaderno `Proyecto_Final_CRUD_Gabinetes_Rutas.ipynb`, sin modificarlo, para que lo probado sea exactamente lo que se entrega.

## 3.1 Estrategia: niveles de prueba

Todo el código del sistema vive en un cuaderno de Colab, y `pytest` necesita importar el código desde un módulo. Se tenían tres opciones: ejecutar pytest dentro de Colab con `ipytest`, mover el código a módulos `.py` o exportar el cuaderno a un módulo de forma automática. Se eligió la tercera. El script `capitulo3/exportar.py` copia las celdas de clases y gestores a `sistema.py` y los CSV del caso (celdas `%%writefile`) a `datos/`. La primera opción se descartó porque obligaba a agregar celdas al entregable. La segunda se descartó porque cambiaba la estructura que el Capítulo 2 ya documentó. Con la exportación, el cuaderno sigue siendo la única fuente del código y la suite se vuelve a generar cada vez que este cambia.

Cada prueba trabaja sobre una copia temporal de los CSV (fixture `s` en `tests/conftest.py`). Los gestores se cargan en el mismo orden de dependencia que usa el recorrido de demostración del cuaderno. Gracias a esto, una prueba no altera los datos del caso ni los de otra prueba. La Tabla 3.1 resume los niveles.

**Tabla 3.1.** Niveles de prueba de la suite

| Nivel | Archivo | Qué se probó | Casos |
|---|---|---|---|
| Unitario | `test_unitarias_entidades.py` | Validaciones de constructores (`validar_*`), reglas del constructor de la orden | 45 |
| Componente | `test_crud_gestores.py` | CRUD de `GestorBase` y gestores, persistencia CSV, integridad referencial, retiros e ingresos | 32 |
| Componente | `test_transicion_estados.py` | Máquinas de estado del pedido y de la orden, recorrido de la línea, asignación de ruta | 53 |
| Componente | `test_carga_lote.py` | Limpieza de filas, cobertura de ciudades, `cargar_lote` con el lote del caso | 28 |
| Integración | `test_integracion.py` | Pedido → orden → inventario → línea → ruta; capacidad de la línea | 36 |
| Integración | `test_defectos_abiertos.py` | Comportamientos que exige el caso y que el CRUD no cumple (sección 3.6) | 5 |
| **Total** | | | **199** |

*Nota.* Un "caso" es cada ejecución parametrizada que pytest reporta como prueba independiente.

No se incluyó un nivel de sistema con interfaz porque el curso no desarrolla interfaces gráficas. El flujo de punta a punta (`test_flujo_punta_a_punta_PED_0101`) cumple ese papel desde el backend.

## 3.2 Técnicas de diseño aplicadas

Se aplicaron las cuatro técnicas que pide la guía. La Tabla 3.2 muestra dónde se usó cada una y con qué datos del caso.

**Tabla 3.2.** Técnicas de diseño de casos

| Técnica | Dónde se aplicó | Ejemplo con datos del caso |
|---|---|---|
| Partición de equivalencia | Textos obligatorios, `si`/`no`, fechas, ciudades, columnas del lote | Ciudades: clase válida (León, Irapuato, Celaya, Salamanca, Guanajuato Capital, con espacios o minúsculas) y clase inválida (Mérida, "Leon" sin acento, vacío) |
| Valores límite | Cantidades, existencias, retiros, liberación, stock mínimo, capacidad | Lámina MP-001: 450 kg a 6 kg/gabinete → se liberan 75 gabinetes y se rechazan 76 |
| Tabla de decisión | Salida del pedido (RN-10, RN-11) y cancelación (RN-12) | 9 reglas que combinan ruta, existencia de orden y estado de cada orden (Tabla 3.3) |
| Transición de estados | `TRANSICIONES_PEDIDO` y `TRANSICIONES_ORDEN` | Matriz completa: 4×4 = 16 pares del pedido y 5×5 = 25 de la orden |

**Valores límite elegidos y por qué.** Cada límite sale de una cifra del caso, no de un número arbitrario:

- **Liberación de órdenes (RN-07):** 74, 75 y 76 gabinetes. La lámina es el material que se agota primero (450 / 6 = 75). Con los demás materiales alcanzarían 160 (pintura), 100 (cable) y 750 (tornillos).
- **Retiro de lámina (RN-05):** 449.99, 450, 450.01 y 451 kg, alrededor de la existencia exacta.
- **Alerta de stock mínimo (RN-18):** pintura en 99.5, 100 y 100.5 litros. En 100 L justos no hay alerta, porque la regla usa `<` y no `<=`.
- **Capacidad por turno:** 0, 11, 12, 479 y 480 minutos alrededor del ciclo del cuello EST-03 (12 min). En 480 minutos salen 40 gabinetes y en 479 salen 39.
- **Cantidades enteras (RN-01):** −1, 0, 1 y 2, además de 2.5 y `True`, que Python podría convertir sin avisar.

**Tabla de decisión de la salida del pedido.** Las condiciones son C1 (tiene ruta), C2 (tiene al menos una orden no cancelada) y C3 (todas sus órdenes no canceladas están terminadas). La Tabla 3.3 lista las reglas probadas.

**Tabla 3.3.** Tabla de decisión para `pendiente → en_transito` (PED-0101)

| Regla | C1 ruta | Órdenes del pedido | Resultado esperado | Obtenido |
|---|---|---|---|---|
| R1 | Sí | Ninguna | Rechaza | Rechaza |
| R2 | Sí | pendiente | Rechaza | Rechaza |
| R3 | Sí | validada | Rechaza | Rechaza |
| R4 | Sí | en_proceso | Rechaza | Rechaza |
| R5 | Sí | terminada | **Sale** | Sale |
| R6 | No | terminada | Rechaza | Rechaza |
| R7 | Sí | cancelada | Rechaza | Rechaza |
| R8 | Sí | terminada + cancelada | **Sale** | Sale |
| R9 | Sí | terminada + validada | Rechaza | Rechaza |

*Nota.* R7 y R8 comprueban que las órdenes canceladas se ignoran, tal como describe el Fragmento 3 del Capítulo 2.

## 3.3 Matriz de trazabilidad

La Tabla 3.4 relaciona cada regla de negocio de la Tabla 2.12 con sus casos y su resultado. El nombre de cada prueba empieza con el identificador de la regla (`test_RN07_...`), así que la matriz se reconstruye con `pytest --collect-only`.

**Tabla 3.4.** Matriz de trazabilidad regla → casos → resultado

| Regla | Descripción breve | Técnica | Casos | Pasan | Resultado |
|---|---|---|---|---|---|
| RN-01 | Validación de textos, enteros, magnitudes, fechas | PE, VL | 37 | 37 | Cumple |
| RN-02 | Identificador único | PE | 1 | 1 | Cumple |
| RN-03 | Referencias existentes al crear | PE | 3 | 3 | Cumple |
| RN-04 | No eliminar lo referenciado | PE | 6 | 6 | Cumple |
| RN-05 | Retiro ≤ existencia | VL | 7 | 7 | Cumple |
| RN-06 | Existencia solo por movimientos | PE | 2 | 2 | Cumple |
| RN-07 | Liberación todo o nada | VL, integración | 9 | 9 | Cumple |
| RN-08 | Cancelar validada reintegra | TE | 4 | 4 | Cumple |
| RN-09 | Transiciones del pedido | TE | 19 | 19 | Cumple |
| RN-10 | Sin ruta no hay tránsito | TD | 1 + 9* | 10 | Cumple |
| RN-11 | Sale solo con órdenes terminadas | TD | 9* | 9 | Cumple |
| RN-12 | No cancelar con orden en proceso o terminada | TD | 6 | 6 | Cumple |
| RN-13 | Transiciones de la orden | TE | 27 | 27 | Cumple |
| RN-14 | Estación solo en proceso, avance por secuencia | TE, VL | 8 | 8 | Cumple |
| RN-15 | Orden y pedido del mismo producto | PE | 2 | 2 | Cumple |
| RN-16 | Ruta solo a pedido pendiente | TE | 3 | 3 | Cumple |
| RN-17 | Limpieza y rechazo en carga por lote | PE | 28 | 28 | Cumple |
| RN-18 | Stock mínimo alerta y no bloquea | VL | 5 | 5 | Cumple |
| RN-19 | Inspección antes de avanzar | — | 0 | — | **Sin prueba ejecutable** (diseñada, ver 3.5) |

*Nota.* PE = partición de equivalencia; VL = valores límite; TD = tabla de decisión; TE = transición de estados. \*Los 9 casos de la Tabla 3.3 cubren RN-10 y RN-11 a la vez y se cuentan una sola vez en el total. Además de los 177 casos ligados a una regla, hay 17 casos de operaciones CRUD y de capacidad que no corresponden a una RN (carga inicial, persistencia, registro inexistente, `actualizar`, cuello de botella y capacidad por turno), y 5 casos de defectos abiertos.

## 3.4 Resultados de ejecución

La suite se ejecutó el 2026-12-05 a las 18:40 con Python 3.14.6 y pytest 9.2.0. La Tabla 3.5 resume los totales y la Figura 3.1 corresponde a la captura de la ejecución.

**Tabla 3.5.** Resultados de la ejecución

| Concepto | Cantidad |
|---|---|
| Casos ejecutados | 199 |
| Aprobados | 194 |
| Fallidos | 5 (todos en `test_defectos_abiertos.py`) |
| Tiempo de ejecución | 0.24 s |
| Reglas RN-01 a RN-18 con al menos un caso | 18 de 18 |
| Reglas RN-01 a RN-18 con algún caso fallido | 0 |

**Figura 3.1.** Salida de `pytest` (captura con fecha visible)

`[INSERTAR CAPTURA — Anexo B]`

*Nota.* La línea final de la corrida fue `5 failed, 194 passed in 0.24s`.

**Cómo reproducir la ejecución** (desde la carpeta `Caso-Gabinete`):

```bash
python3 -m venv .venv && .venv/bin/pip install pytest
python3 capitulo3/exportar.py
cd capitulo3 && date && ../.venv/bin/pytest
```

**Interpretación.** Las 18 reglas implementadas cumplen lo que el Capítulo 2 declara: los 194 casos que las verifican pasan. Las 5 fallas no son errores de la suite. Son pruebas que exigen comportamientos que el caso de estudio o los puntos de integración de la guía piden y que el código actual no implementa (sección 3.6). Con esta evidencia, los módulos de inventario, pedidos y producción pasan de "implementado sin pruebas" a "implementado y probado", con 5 defectos abiertos declarados. Ese cambio debe reflejarse en la Tabla 2.1.

## 3.5 Casos diseñados para lo no programado

Dos elementos de la Tabla 2.1 no tienen código: la inspección obligatoria (RN-19, "Diseñado") y el cuello de botella real con takt time ("Pendiente"). Para ambos se dejaron casos diseñados, listos para automatizarse cuando se programen. Las Tablas 3.6 y 3.7 los describen.

**Tabla 3.6.** Casos diseñados para RN-19 (inspección en EST-03, EST-04 y EST-06)

| ID | Técnica | Precondición | Acción | Resultado esperado |
|---|---|---|---|---|
| CD-19-01 | TE | Orden en EST-02 (sin inspección) | `avanzar_estacion` | Avanza a EST-03 sin pedir inspección |
| CD-19-02 | TE | Orden en EST-03, inspección no registrada | `avanzar_estacion` | `TransicionInvalidaError`; sigue en EST-03 |
| CD-19-03 | TE | Orden en EST-03, inspección aprobada | `avanzar_estacion` | Avanza a EST-04 |
| CD-19-04 | TE | Orden en EST-04, inspección rechazada | `avanzar_estacion` | No avanza; la orden queda marcada para retrabajo |
| CD-19-05 | TE | Orden en EST-06 con inspección aprobada | `avanzar_estacion` | Orden `terminada` (habilita la salida del pedido) |
| CD-19-06 | PE | Orden en EST-01 (sin inspección) | Registrar inspección | `ValueError`: la estación no requiere inspección |
| CD-19-07 | TD | Pedido con orden en EST-06 sin inspección | `cambiar_estado(..., "en_transito")` | Rechaza: la orden no está terminada |

**Tabla 3.7.** Casos diseñados para el cuello de botella real y el takt time

| ID | Técnica | Datos | Resultado esperado |
|---|---|---|---|
| CD-CAP-01 | VL | Tiempos reales iguales a los estándar | Cuello real = cuello estándar = EST-03 |
| CD-CAP-02 | PE | EST-04 (pintura) real de 13 min, EST-03 real de 12 | Cuello real = EST-04, distinto del estándar |
| CD-CAP-03 | VL | Turno de 480 min, demanda de 30 gabinetes | Takt = 16 min/gabinete; la línea (12 min) cumple |
| CD-CAP-04 | VL | Turno de 480 min, demanda de 40 gabinetes | Takt = 12 min = ciclo del cuello; cumple al límite |
| CD-CAP-05 | VL | Turno de 480 min, demanda de 41 gabinetes | Takt ≈ 11.7 min < 12; reporta que no se puede prometer en un turno |
| CD-CAP-06 | PE | Demanda 0 o turno 0 | `ValueError` (takt indefinido) |
| CD-CAP-07 | Integración | PED-0101, 20 gabinetes | Promesa: 20 × 12 = 240 min más el llenado de la línea (50 − 12 = 38 min), es decir 278 min, dentro de un turno |

*Nota.* CD-CAP-07 supone una línea balanceada en flujo de una pieza. Si el Arquitecto usa otro modelo de promesa en el Capítulo 1, este caso se ajusta a ese modelo.

## 3.6 Defectos encontrados

La suite encontró cinco defectos. Todos vienen de reglas que el caso de estudio (Capítulo 1) o los puntos de integración de la guía exigen, y que no aparecen en la Tabla 2.12. Ninguno afecta a las reglas RN-01 a RN-18 tal como están escritas.

**Tabla 3.8.** Defectos abiertos

| ID | Prueba | Esperado | Obtenido | Severidad | Corrección propuesta |
|---|---|---|---|---|---|
| DEF-01 | `test_DEF01_ruta_debe_coincidir_con_destino_del_pedido` | Rechazar RUTA-01 (León → Irapuato) para un pedido con destino Celaya | La ruta se asigna | Alta: el pedido viajaría al destino equivocado | En `Pedido.asignar_ruta`, comparar `ruta.origen/destino` con `origen/destino` del pedido |
| DEF-02 | `test_DEF02_crear_pedido_fuera_de_cobertura` | Rechazar un pedido con destino Mérida | Se crea; solo `cargar_lote` valida la cobertura | Media: dos entradas aplican reglas distintas | Validar `CIUDADES_COBERTURA` en el constructor de `Pedido` |
| DEF-03 | `test_DEF03_cancelar_pedido_libera_su_materia_prima` | Al cancelar el pedido se cancela su orden validada y se reintegran 120 kg de lámina | La orden queda `validada` y el inventario sigue descontado | Alta: materia prima apartada para un pedido que ya no existe | En `GestorPedidos.cambiar_estado`, al cancelar llamar a `cancelar_orden` en sus órdenes pendientes o validadas |
| DEF-04 | `test_DEF04_no_se_crea_orden_para_pedido_cancelado` | Rechazar una orden para un pedido cancelado | Se crea; `liberar_orden` no revisa el estado del pedido, así que podría consumir inventario | Media | En `GestorOrdenes.crear`, exigir que el pedido esté `pendiente` |
| DEF-05 | `test_DEF05_pedido_no_sale_incompleto` | Un pedido de 20 no sale con órdenes que suman 5 | Sale en tránsito | Alta: rompe el punto de integración 4 | En la regla de salida, exigir que la suma de las órdenes terminadas sea ≥ `pedido.cantidad` |

Durante el diseño de la suite no hizo falta corregir ningún error de la propia suite: los 194 casos de las reglas implementadas pasaron en la primera ejecución completa.

## 3.7 Qué no se probó y por qué

La suite no cubre todo el sistema, y los huecos se agrupan en tres tipos: lo que no está programado, los escenarios de falla que exigen simular el entorno y los supuestos de operación del sistema.

El primer grupo corresponde a lo que la Tabla 2.1 declara como diseñado o pendiente. La inspección obligatoria en EST-03, EST-04 y EST-06 (RN-19) no tiene código, por lo que no puede probarse de forma automática. Mientras no se programe, una orden puede recorrer la línea completa sin registrar ninguna de las tres inspecciones que exige el caso. Lo mismo ocurre con el cuello de botella real, el takt time y la promesa de entrega: el sistema solo calcula con tiempos estándar, de modo que cualquier compromiso con el cliente se basa en el supuesto de que la línea nunca se retrasa. Para ambos elementos se dejaron casos diseñados en las Tablas 3.6 y 3.7, que se automatizarán cuando el código exista.

El segundo grupo reúne escenarios que el código sí contempla, pero cuya prueba exige simular fallas que la suite no reproduce. El más relevante es una falla de escritura a la mitad de `liberar_orden`. El método guarda primero el inventario (`materiales.guardar()`) y después las órdenes (`self.guardar()`). Si la segunda escritura fallara, el archivo quedaría con la materia prima descontada y la orden todavía `pendiente`, y una nueva liberación descontaría el material por segunda vez. La suite verifica la regla todo o nada en memoria y en disco, pero no el caso en que el disco falla entre ambas escrituras. Tampoco se probó un cambio en la lista de materiales entre la liberación y la cancelación de una orden. Como `cancelar_orden` reintegra según la lista vigente y no según lo que realmente se descontó, un cambio en ese intervalo produciría una reintegración incorrecta. Ninguna regla documentada prohíbe ese cambio, por lo que se dejó fuera del alcance.

El tercer grupo corresponde a supuestos de operación que el equipo aceptó. No se probaron estaciones con secuencia repetida, porque el CSV del caso no las contiene y ninguna regla las prohíbe; en ese escenario, el orden de recorrido dependería del orden de carga del archivo. Tampoco se probó el acceso concurrente a los CSV, ya que el sistema es de un solo usuario; dos escrituras simultáneas perderían cambios. Por último, la suite se ejecuta fuera de Google Colab, sobre el código exportado del cuaderno, por lo que no se descarta alguna diferencia de comportamiento entre la versión de Python de Colab y la del equipo local.

**Respuestas a las preguntas de la sección para la defensa:**

- **¿Qué regla no tiene prueba?** RN-19 (inspección), porque solo está diseñada. Mientras no se programe, la línea puede terminar un gabinete sin las tres inspecciones que el caso exige.
- **¿Qué error no detectaría la suite actual?** Una falla de escritura entre los dos `guardar()` de `liberar_orden`. La suite verifica la regla todo o nada en memoria y en disco, pero no cuando el disco falla a la mitad. Tampoco detectaría una reintegración incorrecta si la lista de materiales cambia entre liberar y cancelar.
- **¿Qué valores límite se probaron y por qué?** Los 75 y 76 gabinetes que marca la lámina, el retiro de 450 kg contra 450.01, la alerta en 100 L de pintura exactos y la capacidad en 479 y 480 minutos. Cada uno sale de una cifra del caso y es el punto donde un `<` mal escrito como `<=` cambiaría el resultado.
