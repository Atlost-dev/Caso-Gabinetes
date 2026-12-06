# Código y datos

Archivos que preparan el código del notebook para que pytest lo pueda usar. Índice general en [README.md](README.md).

## `exportar.py`

Script de ~35 líneas que lee `../Proyecto_Final_CRUD_Gabinetes_Rutas.ipynb` y recorre sus celdas en orden:

| Tipo de celda | Qué hace con ella |
|---|---|
| Código que empieza con `%%writefile nombre.csv` | Escribe el contenido en `datos/nombre.csv` |
| Cualquier otra celda de código | La agrega a `sistema.py` |
| Markdown "Recorrido de demostración" | **Se detiene ahí** |

La demostración (celdas 34 a 39 del notebook) no se exporta porque crea la carpeta `salida/`, usa variables globales y duplicaría lo que ya hacen las pruebas.

Al terminar imprime cuántas celdas exportó y qué CSV generó. La salida esperada es `sistema.py: 17 celdas | datos/: [9 archivos]`. Si sale otro número de celdas, alguien agregó o quitó celdas antes de la demostración.

## `sistema.py` (generado)

Es el código del notebook tal cual, unas 1,620 líneas. Conserva el estilo del notebook: cada clase se **reabre** con `class X(X)` para agregarle métodos en celdas posteriores. Por eso una misma clase aparece varias veces y la definición que vale es **la última**.

Al importarlo se imprimen algunos mensajes (las celdas `#Prueba de ...` del notebook). Es normal y no afecta a las pruebas, porque pytest oculta esa salida.

| Líneas aprox. | Celda | Contenido |
|---|---|---|
| 1–158 | 1, 3 | Imports, `CIUDADES_COBERTURA`, `ESTADOS_*`, `TRANSICIONES_*`, excepciones `TransicionInvalidaError` e `InventarioInsuficienteError`, funciones `validar_*` y `sin_decimales` |
| 160–262 | 4 | Entidades del catálogo: `Producto`, `MateriaPrima`, `Estacion`, `ComponenteLista` |
| 264–363 | 5 | Entidades de logística: `Cliente`, `Ruta`, `Pedido` |
| 365–413 | 6 | `OrdenProduccion` (constructor con RN-14 y RN-15) |
| 415–622 | 7 | `to_dict` / `from_dict` / `__str__` de todas las entidades (persistencia CSV) |
| 624–716 | 8 | Reglas en entidades: `hay_existencia`, `bajo_stock_minimo`, `cambiar_estado`, `asignar_ruta` |
| 718–897 | 9–13 | `GestorBase`: `cargar`, `guardar`, `buscar`, `crear`, `listar`, `actualizar`, `en_uso_por`, `eliminar` |
| 899–1094 | 15 | `GestorProductos`, `GestorMateriales` (`ingresar`, `retirar`), `GestorEstaciones` (cuello de botella, capacidad), `GestorListaMateriales` |
| 1096–1272 | 17 | `GestorClientes`, `GestorRutas`, `GestorPedidos` (reglas de integración RN-11 y RN-12, seguimiento) |
| 1274–1477 | 19 | `GestorOrdenes`: `liberar_orden` (todo o nada), `iniciar_produccion`, `avanzar_estacion`, `cancelar_orden` |
| 1479–1540 | 21 | Carga por lote: `FilaInvalidaError`, `limpiar_ciudad`, `limpiar_fila` |
| 1542–1624 | 22 | `GestorPedidos.cargar_lote` y `escribir_rechazos` |

Los números de línea son aproximados. Si el notebook cambia, se buscan por nombre de clase.

### Dependencias entre gestores

Los gestores se construyen en este orden, porque cada uno recibe a los que referencia:

```text
GestorProductos ─┬─► GestorListaMateriales ◄── GestorMateriales
                 │                                  │
GestorClientes ──┼─► GestorPedidos ◄── GestorRutas   │
                 │        │                         │
GestorEstaciones ┴────────┴──► GestorOrdenes ◄───────┘
```

Cada gestor se registra en la lista `dependientes` de los gestores que referencia; `eliminar` usa esa lista para aplicar RN-04. `GestorOrdenes` además se asigna a `pedidos.gestor_ordenes`. Sin ese enlace, `GestorPedidos.cambiar_estado` **no aplica** RN-11 ni RN-12. Por eso la fixture de las pruebas siempre crea el sistema completo.

## `pytest.ini`

```ini
pythonpath = .      # permite "from sistema import ..." desde tests/
testpaths = tests   # pytest solo busca pruebas en tests/
addopts = -v        # una línea por caso en la salida (útil para la captura)
```

## `datos/` (generado)

Son los CSV del caso, idénticos a las celdas `%%writefile` del notebook.

| Archivo | Filas | Contenido |
|---|---|---|
| `productos.csv` | 1 | PROD-001 Gabinete eléctrico |
| `materiales.csv` | 4 | MP-001 lámina 450 kg (mín. 200) · MP-002 tornillos 12,000 (mín. 5,000) · MP-003 pintura 80 L (mín. 100, **arranca bajo el mínimo**) · MP-004 cable 300 m (mín. 150) |
| `lista_materiales.csv` | 4 | Por gabinete: 6 kg lámina, 16 tornillos, 0.5 L pintura, 3 m cable |
| `estaciones.csv` | 6 | EST-01 a EST-06 (6, 8, **12**, 10, 9, 5 min); inspección en EST-03, 04 y 06 |
| `clientes.csv` | 1 | CLI-010 Constructora Guanajuato S.A. |
| `rutas.csv` | 1 | RUTA-01 León → Irapuato, 30 km, 0.6 h, Miguel Ángel Torres |
| `pedidos.csv` | 0 | Solo encabezado; las pruebas crean PED-0101 cuando lo necesitan |
| `ordenes.csv` | 0 | Solo encabezado |
| `lote_ejemplo.csv` | 9 | Lote con 2 filas válidas (PED-0201, PED-0208) y 7 inválidas, una por cada motivo de rechazo |

Cifras derivadas que usan las pruebas: la lámina alcanza para **75 gabinetes**, el cuello estándar es **EST-03 (12 min)**, un gabinete tarda **50 min** en total y la capacidad es **40 gabinetes por turno de 480 min**.
