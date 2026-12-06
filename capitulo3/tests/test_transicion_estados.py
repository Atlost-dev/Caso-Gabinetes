"""Transición de estados: todas las parejas (estado actual, estado destino) del pedido y de la orden.

RN-09 (pedido), RN-13 (orden), RN-14 (avance por secuencia), RN-16 (ruta solo a pendiente).
Se recorre la matriz completa: 4x4 = 16 casos del pedido y 5x5 = 25 casos de la orden.
"""
import itertools

import pytest

from sistema import (ESTADOS_ORDEN, ESTADOS_PEDIDO, TRANSICIONES_ORDEN, TRANSICIONES_PEDIDO,
                     Cliente, Estacion, OrdenProduccion, Pedido, Producto, Ruta,
                     TransicionInvalidaError)
from conftest import nuevo_pedido, nueva_orden

PRODUCTO = Producto("PROD-001", "Gabinete eléctrico")
CLIENTE = Cliente("CLI-010", "Constructora Guanajuato S.A.", "Guanajuato Capital", "473-100-2233")
RUTA = Ruta("RUTA-01", "León", "Irapuato", 30, 0.6, "Miguel Ángel Torres")
EST01 = Estacion("EST-01", "Corte de lámina", 1, 6, "no")


@pytest.mark.parametrize("desde, hacia", list(itertools.product(ESTADOS_PEDIDO, repeat=2)))
def test_RN09_matriz_transiciones_pedido(desde, hacia):
    pedido = Pedido("PED-0101", CLIENTE, PRODUCTO, 20, "León", "Irapuato", "2026-12-01", desde, RUTA)
    if hacia in TRANSICIONES_PEDIDO[desde]:
        pedido.cambiar_estado(hacia)
        assert pedido.situacion == hacia
    else:
        with pytest.raises(TransicionInvalidaError):
            pedido.cambiar_estado(hacia)
        assert pedido.situacion == desde          # una transición prohibida no deja rastro


@pytest.mark.parametrize("desde, hacia", list(itertools.product(ESTADOS_ORDEN, repeat=2)))
def test_RN13_matriz_transiciones_orden(desde, hacia):
    orden = OrdenProduccion("OP-001", None, PRODUCTO, 20, "2026-12-01", desde,
                            EST01 if desde == "en_proceso" else None)
    if hacia in TRANSICIONES_ORDEN[desde]:
        orden.cambiar_estado(hacia, EST01)
        assert orden.estado == hacia
        assert (orden.estacion_actual is not None) == (hacia == "en_proceso")   # RN-14
    else:
        with pytest.raises(TransicionInvalidaError):
            orden.cambiar_estado(hacia, EST01)
        assert orden.estado == desde


@pytest.mark.parametrize("estado", ["volando", "", "PENDIENTE"])
def test_RN09_estado_inexistente(estado):
    pedido = Pedido("PED-0101", CLIENTE, PRODUCTO, 20, "León", "Irapuato", "2026-12-01")
    with pytest.raises(ValueError):
        pedido.cambiar_estado(estado)


def test_RN13_en_proceso_exige_estacion_inicial():
    orden = OrdenProduccion("OP-001", None, PRODUCTO, 20, "2026-12-01", "validada")
    with pytest.raises(ValueError, match="estación inicial"):
        orden.cambiar_estado("en_proceso")


# --- RN-14: la orden recorre EST-01..EST-06 en orden y termina al salir de la última ---
def test_RN14_recorrido_completo_por_secuencia(s):
    nueva_orden(s, id_pedido=None, cantidad=5)
    s.ordenes.liberar_orden("OP-001")
    s.ordenes.iniciar_produccion("OP-001")
    visitadas = []
    while s.ordenes.buscar("OP-001").estado == "en_proceso":
        visitadas.append(s.ordenes.buscar("OP-001").estacion_actual.id_estacion)
        s.ordenes.avanzar_estacion("OP-001")
    assert visitadas == ["EST-01", "EST-02", "EST-03", "EST-04", "EST-05", "EST-06"]
    orden = s.ordenes.buscar("OP-001")
    assert orden.estado == "terminada" and orden.estacion_actual is None


@pytest.mark.parametrize("preparar", ["pendiente", "validada"])
def test_RN14_no_avanza_fuera_de_proceso(s, preparar):
    nueva_orden(s, id_pedido=None, cantidad=5)
    if preparar == "validada":
        s.ordenes.liberar_orden("OP-001")
    with pytest.raises(TransicionInvalidaError):
        s.ordenes.avanzar_estacion("OP-001")


def test_RN13_no_inicia_produccion_sin_liberar(s):
    nueva_orden(s, id_pedido=None, cantidad=5)
    with pytest.raises(TransicionInvalidaError):
        s.ordenes.iniciar_produccion("OP-001")


# --- RN-16: la ruta solo se asigna a un pedido pendiente ---
def test_RN16_ruta_a_pedido_pendiente(s):
    nuevo_pedido(s)
    assert s.pedidos.asignar_ruta("PED-0101", "RUTA-01") is True
    assert s.pedidos.buscar("PED-0101").ruta.id_ruta == "RUTA-01"


def test_RN16_ruta_a_pedido_cancelado(s):
    nuevo_pedido(s)
    s.pedidos.cambiar_estado("PED-0101", "cancelado")
    with pytest.raises(ValueError, match="pendiente"):
        s.pedidos.asignar_ruta("PED-0101", "RUTA-01")


def test_RN16_ruta_inexistente(s):
    nuevo_pedido(s)
    with pytest.raises(ValueError, match="Ruta inexistente"):
        s.pedidos.asignar_ruta("PED-0101", "RUTA-99")


def test_actualizar_pedido_no_cambia_estado_ni_ruta(s):
    nuevo_pedido(s)
    for campo, valor in [("situacion", "entregado"), ("id_ruta", "RUTA-01")]:
        with pytest.raises(ValueError):
            s.pedidos.actualizar("PED-0101", **{campo: valor})
