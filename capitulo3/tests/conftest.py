"""Fixtures compartidas: cada prueba trabaja sobre una copia temporal de los CSV del caso."""
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from sistema import (GestorClientes, GestorEstaciones, GestorListaMateriales, GestorMateriales,
                     GestorOrdenes, GestorPedidos, GestorProductos, GestorRutas,
                     OrdenProduccion, Pedido)

DATOS = Path(__file__).parent.parent / "datos"


@pytest.fixture
def s(tmp_path):
    """Sistema completo cargado en el orden de dependencia, igual que el recorrido del notebook."""
    for archivo in DATOS.glob("*.csv"):
        shutil.copy(archivo, tmp_path)
    p = lambda nombre: str(tmp_path / f"{nombre}.csv")
    productos = GestorProductos(p("productos"))
    materiales = GestorMateriales(p("materiales"))
    estaciones = GestorEstaciones(p("estaciones"))
    lista = GestorListaMateriales(p("lista_materiales"), productos, materiales)
    clientes = GestorClientes(p("clientes"))
    rutas = GestorRutas(p("rutas"))
    pedidos = GestorPedidos(p("pedidos"), clientes, rutas, productos)
    ordenes = GestorOrdenes(p("ordenes"), pedidos, productos, estaciones, lista, materiales)
    return SimpleNamespace(dir=tmp_path, productos=productos, materiales=materiales,
                           estaciones=estaciones, lista=lista, clientes=clientes, rutas=rutas,
                           pedidos=pedidos, ordenes=ordenes)


def nuevo_pedido(s, id_pedido="PED-0101", cantidad=20, origen="León", destino="Irapuato"):
    """Registra el pedido del caso (PED-0101, 20 gabinetes) y lo devuelve."""
    s.pedidos.crear(Pedido(id_pedido, s.clientes.buscar("CLI-010"), s.productos.buscar("PROD-001"),
                           cantidad, origen, destino, "2026-12-01"))
    return s.pedidos.buscar(id_pedido)


def nueva_orden(s, id_orden="OP-001", id_pedido="PED-0101", cantidad=20):
    """Registra una orden pendiente; id_pedido=None produce para inventario."""
    pedido = s.pedidos.buscar(id_pedido) if id_pedido else None
    s.ordenes.crear(OrdenProduccion(id_orden, pedido, s.productos.buscar("PROD-001"),
                                    cantidad, "2026-12-01"))
    return s.ordenes.buscar(id_orden)


def terminar_orden(s, id_orden):
    """Libera, inicia y recorre las seis estaciones hasta dejar la orden terminada."""
    s.ordenes.liberar_orden(id_orden)
    s.ordenes.iniciar_produccion(id_orden)
    while s.ordenes.buscar(id_orden).estado == "en_proceso":
        s.ordenes.avanzar_estacion(id_orden)


def existencias(s):
    return {m.id_material: m.inventario_actual for m in s.materiales.listar()}
