# Documentación interna de `capitulo3/`

Guía para el equipo: qué hay en cada archivo de esta carpeta y cómo se conectan. Esta documentación no se entrega; el texto que va al documento final está en [capitulo3.md](capitulo3.md).

## Contenido de esta carpeta (`Docs/`)

| Archivo | Para qué sirve |
|---|---|
| [README.md](README.md) | Este índice: mapa de la carpeta y flujo de trabajo |
| [codigo-y-datos.md](codigo-y-datos.md) | `exportar.py`, `sistema.py`, `pytest.ini` y los CSV de `datos/` |
| [pruebas.md](pruebas.md) | `tests/`: fixture, helpers, qué prueba cada archivo y cómo agregar pruebas |
| [capitulo3.md](capitulo3.md) | Borrador del Capítulo 3 para el documento técnico (este sí se entrega) |

## Mapa de la carpeta

```text
Caso-Gabinete/
├── Proyecto_Final_CRUD_Gabinetes_Rutas.ipynb   ← FUENTE ÚNICA del código (no se toca desde aquí)
├── .venv/                                      ← entorno con pytest (ignorado por git)
└── capitulo3/
    ├── exportar.py          ← lee el notebook y genera sistema.py + datos/
    ├── sistema.py           ← GENERADO: clases y gestores del notebook (no editar)
    ├── datos/               ← GENERADO: los 9 CSV del caso (celdas %%writefile)
    ├── pytest.ini           ← configuración de pytest
    ├── tests/               ← la suite (199 casos)
    │   ├── conftest.py
    │   ├── test_unitarias_entidades.py
    │   ├── test_crud_gestores.py
    │   ├── test_transicion_estados.py
    │   ├── test_carga_lote.py
    │   ├── test_integracion.py
    │   └── test_defectos_abiertos.py
    └── Docs/                ← esta documentación
```

## Flujo de trabajo

```text
notebook (.ipynb) ──exportar.py──► sistema.py + datos/*.csv ──pytest──► resultados (Anexo B)
```

1. El código se modifica **solo en el notebook**.
2. Después de cualquier cambio al notebook se regenera el código exportado:
   ```bash
   python3 capitulo3/exportar.py
   ```
3. Se corre la suite desde `capitulo3/`:
   ```bash
   cd capitulo3 && date && ../.venv/bin/pytest
   ```
4. Si cambian los totales, se actualizan las Tablas 3.4 y 3.5 de [capitulo3.md](capitulo3.md) y se toma una captura nueva para el Anexo B.

**Primera vez en otra computadora** (desde `Caso-Gabinete/`):

```bash
python3 -m venv .venv && .venv/bin/pip install pytest
```

## Reglas de la carpeta

- `sistema.py` y `datos/` **no se editan a mano**: `exportar.py` los sobrescribe en cada ejecución.
- Las pruebas nunca escriben en `datos/`. Trabajan sobre una copia temporal (ver [pruebas.md](pruebas.md)).
- Las 5 pruebas de `test_defectos_abiertos.py` **deben fallar** mientras los defectos sigan sin corregirse. Si una empieza a pasar, alguien corrigió el notebook y hay que actualizar la sección 3.6.
