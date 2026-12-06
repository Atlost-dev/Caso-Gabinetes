# Suite de pruebas (`tests/`)

Qué contiene cada archivo de pruebas y cómo trabajar con ellos. Índice general en [README.md](README.md).

## `conftest.py`: fixture y helpers

pytest carga este archivo automáticamente. Contiene:

| Nombre | Tipo | Qué hace |
|---|---|---|
| `s` | fixture | Copia `datos/*.csv` a una carpeta temporal y construye los 8 gestores en orden de dependencia. Devuelve un objeto con `s.productos`, `s.materiales`, `s.estaciones`, `s.lista`, `s.clientes`, `s.rutas`, `s.pedidos`, `s.ordenes` y `s.dir` (la carpeta temporal) |
| `nuevo_pedido(s, id_pedido="PED-0101", cantidad=20, origen="León", destino="Irapuato")` | helper | Registra el pedido del caso y lo devuelve |
| `nueva_orden(s, id_orden="OP-001", id_pedido="PED-0101", cantidad=20)` | helper | Registra una orden `pendiente`; con `id_pedido=None` produce para inventario |
| `terminar_orden(s, id_orden)` | helper | Libera, inicia y recorre EST-01 a EST-06 hasta dejar la orden `terminada` |
| `existencias(s)` | helper | Diccionario `{id_material: inventario_actual}`, útil para comparar el antes y el después |

Cada prueba que recibe `s` arranca con el inventario original (450 / 12,000 / 80 / 300) y sin pedidos ni órdenes. Ninguna prueba depende de otra.

## Archivos de prueba

| Archivo | Nivel | Casos | Qué contiene |
|---|---|---|---|
| `test_unitarias_entidades.py` | Unitario | 45 | Funciones `validar_*` y constructores **sin gestores ni archivos**: cantidades (−1, 0, 1, 2.5, `True`), existencias (−0.01, 0), tiempos, textos vacíos, `si`/`no`, fechas (incluye el 29 de febrero), RN-14 y RN-15 en el constructor de la orden |
| `test_crud_gestores.py` | Componente | 32 | Operaciones de `GestorBase` y gestores: carga de los CSV del caso, duplicados (RN-02), persistencia al recargar, registros inexistentes (`None`/`False`), `actualizar`, referencias (RN-03, RN-04), retiros e ingresos en el límite de 450 kg (RN-05), bloqueo de la edición de la existencia (RN-06) y alerta de stock mínimo (RN-18) |
| `test_transicion_estados.py` | Componente | 53 | Matriz completa de transiciones: 16 del pedido (RN-09) y 25 de la orden (RN-13). También el recorrido EST-01 a EST-06 (RN-14), avanzar o iniciar desde un estado inválido y la asignación de ruta (RN-16) |
| `test_carga_lote.py` | Componente | 28 | `limpiar_ciudad` (ciudades válidas e inválidas), `limpiar_fila` (una clase inválida por columna), el `lote_ejemplo.csv` del caso (9 → 2 aceptadas, 7 rechazadas, 7 motivos distintos) y lotes vacíos, sin columnas o inexistentes (RN-17) |
| `test_integracion.py` | Integración | 39 | Liberación todo o nada entre 74 y 80 gabinetes (RN-07), el pedido de 20, reintegro al cancelar (RN-08), alerta que no bloquea (RN-18), **tabla de decisión** de la salida R1 a R9 (RN-10, RN-11), cancelación del pedido (RN-12), salida completa del pedido en el límite de 19 y 20 gabinetes (RN-20), flujo de punta a punta de PED-0101 y capacidad de la línea |
| `test_defectos_abiertos.py` | Integración | 4 | DEF-01 a DEF-04 (DEF-05 se corrigió y pasó a RN-20). **Fallan a propósito** (ver sección 3.6 de [capitulo3.md](capitulo3.md)) |

## Convención de nombres

```text
test_RN07_limite_de_liberacion[75-True]
     │    │                     └─ parámetros del caso (los pone pytest)
     │    └─ qué se prueba
     └─ regla de la Tabla 2.12 (RN-xx) o defecto (DEFxx)
```

- Si un caso cubre dos reglas, lleva ambas: `test_RN10_RN11_...`.
- Las pruebas sin `RN` en el nombre verifican operaciones CRUD o la capacidad de la línea, que no tienen regla propia.
- La matriz de trazabilidad (Tabla 3.4) depende de esta convención; no hay que romperla.

## Comandos útiles

Todos se corren desde `capitulo3/`:

```bash
../.venv/bin/pytest                                  # suite completa
../.venv/bin/pytest tests/test_integracion.py        # un solo archivo
../.venv/bin/pytest -k RN07                          # todos los casos de una regla
../.venv/bin/pytest -k "not DEF"                     # todo menos los defectos abiertos
../.venv/bin/pytest --collect-only -q                # listar casos sin ejecutarlos
```

Para contar los casos por regla (sirve para revisar la Tabla 3.4):

```bash
../.venv/bin/pytest --collect-only -q | grep -oE "test_(RN[0-9_RN]+|DEF[0-9]+)" | sort | uniq -c
```

## Cómo agregar una prueba

1. Elige el archivo según el nivel (tabla de arriba).
2. Nómbrala `test_RNxx_que_se_prueba`.
3. Si usa gestores, recibe la fixture `s`; si solo usa entidades, no la necesita.
4. Para varios valores del mismo caso usa `@pytest.mark.parametrize`; cada valor cuenta como un caso en los totales.
5. Corre la suite y actualiza las Tablas 3.1, 3.4 y 3.5 de [capitulo3.md](capitulo3.md) con los totales nuevos.

## Cuando se corrija un defecto

Si el equipo corrige uno de los DEF en el notebook:

1. Regenerar: `python3 capitulo3/exportar.py`.
2. Su prueba en `test_defectos_abiertos.py` debe pasar. Si pasa, moverla al archivo que le corresponde y darle un identificador de regla (por ejemplo, RN-20).
3. En la Tabla 3.8, cambiar el estado del defecto a "Corregido" e indicar el commit.
