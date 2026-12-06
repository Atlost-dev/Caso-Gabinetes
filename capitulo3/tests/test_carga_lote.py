"""Carga por lote con limpieza de datos (RN-17).

Técnicas: partición de equivalencia sobre cada columna de la fila (una clase inválida por caso)
y prueba de componente con el lote_ejemplo.csv del caso.
"""
import csv

import pytest

from sistema import FilaInvalidaError, limpiar_ciudad, limpiar_fila

FILA_VALIDA = {"id_pedido": "PED-0301", "id_cliente": "CLI-010", "id_producto": "PROD-001",
               "cantidad": "20", "origen": "León", "destino": "Irapuato",
               "fecha_pedido": "2026-12-01", "situacion": "pendiente", "id_ruta": ""}


# --- Partición de equivalencia de ciudades ---
@pytest.mark.parametrize("texto, esperado", [
    ("león", "León"), ("  CELAYA ", "Celaya"), ("guanajuato", "Guanajuato Capital"),
    ("guanajuato   capital", "Guanajuato Capital"), ("Salamanca", "Salamanca"), ("irapuato", "Irapuato"),
])
def test_RN17_ciudad_en_cobertura(texto, esperado):
    assert limpiar_ciudad(texto) == esperado


@pytest.mark.parametrize("texto", ["Mérida", "Leon", "", "Querétaro"])
def test_RN17_ciudad_fuera_de_cobertura(texto):
    with pytest.raises(FilaInvalidaError, match="cobertura"):
        limpiar_ciudad(texto)


def test_RN17_fila_valida_se_normaliza():
    sucia = dict(FILA_VALIDA, id_cliente=" cli-010 ", id_producto="prod-001", situacion="")
    limpia = limpiar_fila(sucia)
    assert (limpia["id_cliente"], limpia["id_producto"], limpia["situacion"], limpia["cantidad"]) == \
           ("CLI-010", "PROD-001", "pendiente", 20)


@pytest.mark.parametrize("campo, valor, motivo", [
    ("id_pedido", "  ", "Id de pedido vacío"),
    ("id_cliente", "", "Cliente"),
    ("id_producto", "", "Producto"),
    ("cantidad", "0", "Cantidad inválida"),
    ("cantidad", "-3", "Cantidad inválida"),
    ("cantidad", "2.5", "Cantidad inválida"),
    ("cantidad", "veinte", "Cantidad inválida"),
    ("destino", "Mérida", "cobertura"),
    ("fecha_pedido", "2026/12/01", "Fecha inválida"),
    ("situacion", "terminado", "Estado inválido"),
    ("situacion", "en_transito", "solo puede cargarse como pendiente"),
])
def test_RN17_clases_invalidas_de_fila(campo, valor, motivo):
    with pytest.raises(FilaInvalidaError, match=motivo):
        limpiar_fila(dict(FILA_VALIDA, **{campo: valor}))


def test_RN17_lote_ejemplo_del_caso(s):
    reporte = s.pedidos.cargar_lote(str(s.dir / "lote_ejemplo.csv"), str(s.dir / "rechazos.csv"))
    assert (reporte["leidas"], reporte["aceptadas"], len(reporte["rechazadas"])) == (9, 2, 7)
    assert sorted(p.id_pedido for p in s.pedidos.listar()) == ["PED-0201", "PED-0208"]
    with open(s.dir / "rechazos.csv", encoding="utf-8") as archivo:
        motivos = [fila["motivo"] for fila in csv.DictReader(archivo)]
    assert len(motivos) == 7 and len(set(motivos)) == 7          # cada rechazo con un motivo distinto


def test_RN17_lote_aceptado_persiste(s):
    from sistema import GestorPedidos
    s.pedidos.cargar_lote(str(s.dir / "lote_ejemplo.csv"))
    recargado = GestorPedidos(s.pedidos.ruta_archivo, s.clientes, s.rutas, s.productos)
    assert len(recargado.listar()) == 2


@pytest.mark.parametrize("contenido, error", [
    ("", ValueError),                                             # archivo vacío
    ("id_pedido,id_cliente\nPED-1,CLI-010\n", ValueError),        # faltan columnas
    (",".join(FILA_VALIDA) + "\n", ValueError),                   # solo encabezado
])
def test_RN17_lote_estructura_invalida_detiene(s, contenido, error):
    ruta = s.dir / "lote_malo.csv"
    ruta.write_text(contenido, encoding="utf-8")
    with pytest.raises(error):
        s.pedidos.cargar_lote(str(ruta))
    assert s.pedidos.listar() == []


def test_RN17_lote_inexistente(s):
    with pytest.raises(FileNotFoundError):
        s.pedidos.cargar_lote(str(s.dir / "no_existe.csv"))
