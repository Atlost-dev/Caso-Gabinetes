"""Exporta el código y los datos del notebook para que pytest los pueda usar.

- Celdas de código sin %%writefile, hasta antes del "Recorrido de demostración" -> sistema.py
- Celdas %%writefile (CSV del caso) -> datos/
El notebook no se modifica. Ejecutar de nuevo cada vez que cambie el notebook:
    python capitulo3/exportar.py
"""
import json
from pathlib import Path

AQUI = Path(__file__).parent
NOTEBOOK = AQUI.parent / "Proyecto_Final_CRUD_Gabinetes_Rutas.ipynb"

celdas = json.loads(NOTEBOOK.read_text(encoding="utf-8"))["cells"]
codigo = []
(AQUI / "datos").mkdir(exist_ok=True)

for celda in celdas:
    texto = "".join(celda["source"])
    if celda["cell_type"] == "markdown" and "Recorrido de demostración" in texto:
        break  # la demostración usa archivos y variables globales; las pruebas no la necesitan
    if celda["cell_type"] != "code":
        continue
    if texto.startswith("%%writefile"):
        primera, _, contenido = texto.partition("\n")
        nombre = primera.split()[1]
        (AQUI / "datos" / nombre).write_text(contenido.rstrip("\n") + "\n", encoding="utf-8")
    else:
        codigo.append(texto)

encabezado = "# ARCHIVO GENERADO por exportar.py desde el notebook. No editar a mano.\n\n"
(AQUI / "sistema.py").write_text(encabezado + "\n\n".join(codigo) + "\n", encoding="utf-8")
print(f"sistema.py: {len(codigo)} celdas | datos/: {sorted(p.name for p in (AQUI / 'datos').iterdir())}")
