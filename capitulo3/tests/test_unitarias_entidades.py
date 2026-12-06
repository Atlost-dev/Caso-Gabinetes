"""Nivel unitario: validaciones de las entidades (RN-01).

Técnicas: partición de equivalencia y valores límite sobre las funciones validar_*.
"""
import pytest

from sistema import (Estacion, MateriaPrima, OrdenProduccion, Pedido, Producto, Cliente, Ruta,
                     validar_entero, validar_fecha, validar_si_no)


# --- Valores límite: cantidades enteras mayores que cero ---
@pytest.mark.parametrize("valor, valido", [
    (-1, False), (0, False), (1, True), (2, True),          # alrededor del límite 0/1
    ("20", True), ("2.5", False), (2.5, False), (True, False), ("abc", False),
])
def test_RN01_cantidad_entera_mayor_que_cero(valor, valido):
    if valido:
        assert validar_entero(valor, "cantidad") == int(valor)
    else:
        with pytest.raises(ValueError):
            validar_entero(valor, "cantidad")


# --- Valores límite: existencias no negativas (0 sí, -0.01 no) ---
@pytest.mark.parametrize("existencia, valido", [(-0.01, False), (0, True), (0.01, True), (450, True)])
def test_RN01_existencia_no_negativa(existencia, valido):
    if valido:
        assert MateriaPrima("MP-001", "Lámina", "kg", existencia, 200).inventario_actual == existencia
    else:
        with pytest.raises(ValueError):
            MateriaPrima("MP-001", "Lámina", "kg", existencia, 200)


# --- Valores límite: magnitudes mayores que cero (tiempo estándar) ---
@pytest.mark.parametrize("tiempo, valido", [(0, False), (0.1, True), (12, True), (float("inf"), False)])
def test_RN01_tiempo_estandar_mayor_que_cero(tiempo, valido):
    if valido:
        assert Estacion("EST-03", "Soldadura", 3, tiempo, "si").tiempo_estandar_min == tiempo
    else:
        with pytest.raises(ValueError):
            Estacion("EST-03", "Soldadura", 3, tiempo, "si")


# --- Partición de equivalencia: textos obligatorios ---
@pytest.mark.parametrize("texto", ["", "   ", None, 123])
def test_RN01_texto_obligatorio_invalido(texto):
    with pytest.raises(ValueError):
        Producto(texto, "Gabinete eléctrico")


def test_RN01_texto_obligatorio_se_recorta():
    assert Producto("  PROD-001 ", "Gabinete eléctrico").id_producto == "PROD-001"


# --- Partición de equivalencia: requiere_inspeccion ("si" / "no" / otro) ---
@pytest.mark.parametrize("valor, esperado", [("si", True), ("Sí", True), (" NO ", False), (True, True)])
def test_RN01_si_no_validos(valor, esperado):
    assert validar_si_no(valor, "requiere_inspeccion") is esperado


@pytest.mark.parametrize("valor", ["tal vez", "", 1, None])
def test_RN01_si_no_invalidos(valor):
    with pytest.raises(ValueError):
        validar_si_no(valor, "requiere_inspeccion")


# --- Partición de equivalencia: fecha AAAA-MM-DD ---
@pytest.mark.parametrize("fecha, valida", [
    ("2026-12-01", True), ("2028-02-29", True),             # bisiesto válido
    ("2026-02-29", False), ("01/12/2026", False), ("2026-13-01", False), ("", False),
])
def test_RN01_fecha(fecha, valida):
    if valida:
        assert validar_fecha(fecha, "fecha") == fecha
    else:
        with pytest.raises(ValueError):
            validar_fecha(fecha, "fecha")


# --- RN-14 y RN-15 en el constructor de la orden ---
@pytest.fixture
def base():
    producto = Producto("PROD-001", "Gabinete eléctrico")
    cliente = Cliente("CLI-010", "Constructora Guanajuato S.A.", "Guanajuato Capital", "473-100-2233")
    pedido = Pedido("PED-0101", cliente, producto, 20, "León", "Irapuato", "2026-12-01")
    estacion = Estacion("EST-01", "Corte de lámina", 1, 6, "no")
    return producto, pedido, estacion


def test_RN15_orden_y_pedido_de_distinto_producto(base):
    _, pedido, _ = base
    otro = Producto("PROD-002", "Gabinete doble")
    with pytest.raises(ValueError, match="mismo producto"):
        OrdenProduccion("OP-001", pedido, otro, 20, "2026-12-01")


def test_RN15_orden_sin_pedido_para_inventario(base):
    producto, _, _ = base
    assert OrdenProduccion("OP-001", None, producto, 5, "2026-12-01").pedido is None


@pytest.mark.parametrize("estado, con_estacion, valido", [
    ("en_proceso", True, True), ("en_proceso", False, False),
    ("pendiente", True, False), ("validada", True, False), ("pendiente", False, True),
])
def test_RN14_estacion_actual_solo_en_proceso(base, estado, con_estacion, valido):
    producto, pedido, estacion = base
    crear = lambda: OrdenProduccion("OP-001", pedido, producto, 20, "2026-12-01", estado,
                                    estacion if con_estacion else None)
    if valido:
        assert crear().estado == estado
    else:
        with pytest.raises(ValueError):
            crear()


def test_RN10_pedido_en_transito_sin_ruta_no_se_construye(base):
    producto, pedido, _ = base
    with pytest.raises(ValueError):
        Pedido("PED-0102", pedido.cliente, producto, 5, "León", "Irapuato", "2026-12-01", "en_transito")


def test_RN01_ruta_distancia_cero_invalida():
    with pytest.raises(ValueError):
        Ruta("RUTA-02", "León", "Celaya", 0, 1.5, "Chofer")
