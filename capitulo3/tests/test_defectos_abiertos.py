"""Pruebas que exigen el comportamiento descrito en el caso (Cap. 1) y en los puntos de
integración de la guía, pero que el CRUD actual NO cumple. Fallan a propósito: son los
defectos abiertos de la sección 3.6 y NO se corrigieron en el notebook (decisión del equipo).
"""
import pytest

from conftest import existencias, nuevo_pedido, nueva_orden


def test_DEF01_ruta_debe_coincidir_con_destino_del_pedido(s):
    """Cap. 1.2: la ruta debe llevar al destino del pedido. RUTA-01 va León -> Irapuato."""
    nuevo_pedido(s, destino="Celaya")
    with pytest.raises(ValueError):
        s.pedidos.asignar_ruta("PED-0101", "RUTA-01")


def test_DEF02_crear_pedido_fuera_de_cobertura(s):
    """La carga por lote rechaza 'Mérida', pero el alta directa con crear() la acepta."""
    with pytest.raises(ValueError):
        nuevo_pedido(s, destino="Mérida")


def test_DEF03_cancelar_pedido_libera_su_materia_prima(s):
    """Al cancelar un pedido con orden validada, la orden sigue validada y el material queda apartado."""
    nuevo_pedido(s)
    nueva_orden(s)
    s.ordenes.liberar_orden("OP-001")
    s.pedidos.cambiar_estado("PED-0101", "cancelado")
    assert s.ordenes.buscar("OP-001").estado == "cancelada"
    assert existencias(s)["MP-001"] == 450


def test_DEF04_no_se_crea_orden_para_pedido_cancelado(s):
    nuevo_pedido(s)
    s.pedidos.cambiar_estado("PED-0101", "cancelado")
    with pytest.raises(ValueError):
        nueva_orden(s)


def test_DEF05_pedido_no_sale_incompleto(s):
    """Punto de integración 4: el pedido de 20 sale con una orden terminada de solo 5 gabinetes."""
    from conftest import terminar_orden
    nuevo_pedido(s, cantidad=20)
    nueva_orden(s, cantidad=5)
    terminar_orden(s, "OP-001")
    s.pedidos.asignar_ruta("PED-0101", "RUTA-01")
    with pytest.raises(ValueError):
        s.pedidos.cambiar_estado("PED-0101", "en_transito")
