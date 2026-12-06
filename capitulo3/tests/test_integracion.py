"""Nivel de integración: pedido -> orden -> inventario -> línea -> ruta.

RN-07 y RN-08 (todo o nada y reintegro), RN-10/11/12 (tabla de decisión de la salida y la
cancelación del pedido), RN-18 (la alerta no bloquea) y la capacidad de la línea.
"""
import pytest

from sistema import InventarioInsuficienteError, TransicionInvalidaError
from conftest import existencias, nuevo_pedido, nueva_orden, terminar_orden

INICIAL = {"MP-001": 450, "MP-002": 12000, "MP-003": 80, "MP-004": 300}


# --- RN-07 valores límite: la lámina (6 kg/u, 450 kg) limita a 75 gabinetes ---
@pytest.mark.parametrize("cantidad, liberada", [(1, True), (74, True), (75, True), (76, False), (80, False)])
def test_RN07_limite_de_liberacion(s, cantidad, liberada):
    nueva_orden(s, id_pedido=None, cantidad=cantidad)
    if liberada:
        assert s.ordenes.liberar_orden("OP-001") is True
        esperado = {"MP-001": 450 - 6 * cantidad, "MP-002": 12000 - 16 * cantidad,
                    "MP-003": 80 - 0.5 * cantidad, "MP-004": 300 - 3 * cantidad}
        assert existencias(s) == pytest.approx(esperado)
    else:
        with pytest.raises(InventarioInsuficienteError, match="MP-001"):
            s.ordenes.liberar_orden("OP-001")
        assert existencias(s) == INICIAL                    # todo o nada: nada se descontó
        assert s.ordenes.buscar("OP-001").estado == "pendiente"


def test_RN07_pedido_del_caso_20_gabinetes(s):
    nuevo_pedido(s)
    nueva_orden(s)
    s.ordenes.liberar_orden("OP-001")
    assert existencias(s) == {"MP-001": 330, "MP-002": 11680, "MP-003": 70, "MP-004": 240}


def test_RN07_falta_un_solo_material_no_descuenta_ninguno(s):
    s.materiales.retirar("MP-004", 290)                       # quedan 10 m de cable (alcanza para 3)
    antes = existencias(s)
    nueva_orden(s, id_pedido=None, cantidad=4)
    with pytest.raises(InventarioInsuficienteError, match="MP-004"):
        s.ordenes.liberar_orden("OP-001")
    assert existencias(s) == antes


def test_RN07_liberacion_persiste_inventario(s):
    from sistema import GestorMateriales
    nueva_orden(s, id_pedido=None, cantidad=10)
    s.ordenes.liberar_orden("OP-001")
    assert GestorMateriales(s.materiales.ruta_archivo).buscar("MP-001").inventario_actual == 390


def test_RN07_no_se_libera_dos_veces(s):
    nueva_orden(s, id_pedido=None, cantidad=10)
    s.ordenes.liberar_orden("OP-001")
    with pytest.raises(TransicionInvalidaError):
        s.ordenes.liberar_orden("OP-001")
    assert s.materiales.buscar("MP-001").inventario_actual == 390


# --- RN-08: cancelar reintegra solo si la orden estaba validada ---
def test_RN08_cancelar_validada_reintegra(s):
    nueva_orden(s, id_pedido=None, cantidad=10)
    s.ordenes.liberar_orden("OP-001")
    s.ordenes.cancelar_orden("OP-001")
    assert existencias(s) == INICIAL
    assert s.ordenes.buscar("OP-001").estado == "cancelada"


def test_RN08_cancelar_pendiente_no_altera_inventario(s):
    nueva_orden(s, id_pedido=None, cantidad=10)
    s.ordenes.cancelar_orden("OP-001")
    assert existencias(s) == INICIAL


@pytest.mark.parametrize("hasta", ["en_proceso", "terminada"])
def test_RN08_no_se_cancela_en_proceso_ni_terminada(s, hasta):
    nueva_orden(s, id_pedido=None, cantidad=10)
    if hasta == "terminada":
        terminar_orden(s, "OP-001")
    else:
        s.ordenes.liberar_orden("OP-001")
        s.ordenes.iniciar_produccion("OP-001")
    with pytest.raises(TransicionInvalidaError):
        s.ordenes.cancelar_orden("OP-001")
    assert s.materiales.buscar("MP-001").inventario_actual == 390   # no se reintegra


# --- RN-18: la pintura arranca bajo el mínimo y aun así se libera la orden ---
def test_RN18_alerta_no_bloquea_liberacion(s):
    assert s.materiales.buscar("MP-003").bajo_stock_minimo()
    nueva_orden(s, id_pedido=None, cantidad=10)
    assert s.ordenes.liberar_orden("OP-001") is True


# --- Tabla de decisión RN-10/RN-11: ¿puede el pedido pasar a en_transito? ---
# Condiciones: C1 tiene ruta, C2 tiene orden activa, C3 todas las activas están terminadas.
TABLA_SALIDA = [
    # (id, ruta, ordenes,                       sale?)
    ("R1", True,  [],                           False),   # sin orden
    ("R2", True,  ["pendiente"],                False),
    ("R3", True,  ["validada"],                 False),
    ("R4", True,  ["en_proceso"],               False),
    ("R5", True,  ["terminada"],                True),
    ("R6", False, ["terminada"],                False),   # sin ruta
    ("R7", True,  ["cancelada"],                False),   # solo canceladas = sin orden activa
    ("R8", True,  ["terminada", "cancelada"],   True),    # la cancelada se ignora
    ("R9", True,  ["terminada", "validada"],    False),   # una activa sin terminar
]


def llevar_orden_a(s, id_orden, estado):
    if estado in ("validada", "en_proceso", "terminada", "cancelada"):
        s.ordenes.liberar_orden(id_orden)
    if estado == "en_proceso":
        s.ordenes.iniciar_produccion(id_orden)
    if estado == "terminada":
        s.ordenes.iniciar_produccion(id_orden)
        while s.ordenes.buscar(id_orden).estado == "en_proceso":
            s.ordenes.avanzar_estacion(id_orden)
    if estado == "cancelada":
        s.ordenes.cancelar_orden(id_orden)


@pytest.mark.parametrize("regla, con_ruta, estados, sale", TABLA_SALIDA, ids=[r[0] for r in TABLA_SALIDA])
def test_RN10_RN11_tabla_decision_salida(s, regla, con_ruta, estados, sale):
    nuevo_pedido(s)
    for i, estado in enumerate(estados, start=1):
        # cada orden cubre los 20 del pedido: así la tabla sigue válida cuando se corrija DEF-05
        nueva_orden(s, id_orden=f"OP-00{i}", cantidad=20)
        llevar_orden_a(s, f"OP-00{i}", estado)
    if con_ruta:
        s.pedidos.asignar_ruta("PED-0101", "RUTA-01")
    if sale:
        assert s.pedidos.cambiar_estado("PED-0101", "en_transito") is True
        assert s.pedidos.buscar("PED-0101").situacion == "en_transito"
    else:
        with pytest.raises(TransicionInvalidaError):
            s.pedidos.cambiar_estado("PED-0101", "en_transito")
        assert s.pedidos.buscar("PED-0101").situacion == "pendiente"


# --- Tabla de decisión RN-12: ¿puede cancelarse el pedido según el estado de su orden? ---
@pytest.mark.parametrize("estado_orden, cancela", [
    (None, True), ("pendiente", True), ("validada", True), ("cancelada", True),
    ("en_proceso", False), ("terminada", False),
])
def test_RN12_cancelacion_del_pedido(s, estado_orden, cancela):
    nuevo_pedido(s)
    if estado_orden:
        nueva_orden(s, cantidad=10)
        llevar_orden_a(s, "OP-001", estado_orden)
    if cancela:
        assert s.pedidos.cambiar_estado("PED-0101", "cancelado") is True
    else:
        with pytest.raises(TransicionInvalidaError):
            s.pedidos.cambiar_estado("PED-0101", "cancelado")


# --- RN-20 (antes DEF-05): el pedido sale solo si lo terminado cubre su cantidad (límite 19/20) ---
@pytest.mark.parametrize("producido, sale", [(5, False), (19, False), (20, True)])
def test_RN20_pedido_no_sale_incompleto(s, producido, sale):
    nuevo_pedido(s, cantidad=20)
    nueva_orden(s, cantidad=producido)
    terminar_orden(s, "OP-001")
    s.pedidos.asignar_ruta("PED-0101", "RUTA-01")
    if sale:
        assert s.pedidos.cambiar_estado("PED-0101", "en_transito") is True
    else:
        with pytest.raises(TransicionInvalidaError, match=f"suman {producido} de 20"):
            s.pedidos.cambiar_estado("PED-0101", "en_transito")
        assert s.pedidos.buscar("PED-0101").situacion == "pendiente"


def test_flujo_punta_a_punta_PED_0101(s):
    nuevo_pedido(s)
    nueva_orden(s)
    terminar_orden(s, "OP-001")
    s.pedidos.asignar_ruta("PED-0101", "RUTA-01")
    s.pedidos.cambiar_estado("PED-0101", "en_transito")
    s.pedidos.cambiar_estado("PED-0101", "entregado")
    seguimiento = s.pedidos.consultar_seguimiento("PED-0101")
    assert seguimiento == {"id_pedido": "PED-0101", "situacion": "entregado",
                           "cliente": "Constructora Guanajuato S.A.",
                           "transportista": "Miguel Ángel Torres", "ordenes": [("OP-001", "terminada")]}


# --- Capacidad de la línea (cuello de botella estándar) ---
def test_capacidad_cuello_de_botella_estandar(s):
    assert s.estaciones.cuello_de_botella().id_estacion == "EST-03"
    assert s.estaciones.tiempo_total_por_unidad() == 50


@pytest.mark.parametrize("minutos, gabinetes", [(0, 0), (11, 0), (12, 1), (479, 39), (480, 40)])
def test_capacidad_por_turno_limites(s, minutos, gabinetes):
    assert s.estaciones.capacidad_por_turno(minutos) == gabinetes
