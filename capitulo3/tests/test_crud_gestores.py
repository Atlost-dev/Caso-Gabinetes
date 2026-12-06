"""Nivel de componente: CRUD de los gestores con persistencia CSV (RN-02 a RN-06, RN-18).

Técnicas: partición de equivalencia (registro existe / no existe) y valores límite en retiros.
"""
import pytest

from sistema import (Cliente, ComponenteLista, GestorMateriales, InventarioInsuficienteError,
                     MateriaPrima, Pedido, Producto)
from conftest import nuevo_pedido, nueva_orden


def test_carga_inicial_datos_del_caso(s):
    assert len(s.productos.listar()) == 1
    assert [m.id_material for m in s.materiales.listar()] == ["MP-001", "MP-002", "MP-003", "MP-004"]
    assert len(s.estaciones.listar()) == 6
    assert len(s.lista.listar()) == 4


def test_RN02_id_duplicado_se_rechaza(s):
    with pytest.raises(ValueError, match="Ya existe"):
        s.materiales.crear(MateriaPrima("MP-001", "Repetido", "kg", 1, 1))
    assert len(s.materiales.listar()) == 4


def test_crear_persiste_en_csv(s):
    s.materiales.crear(MateriaPrima("MP-005", "Bisagra", "piezas", 100, 20))
    recargado = GestorMateriales(s.materiales.ruta_archivo)
    assert recargado.buscar("MP-005").inventario_actual == 100


@pytest.mark.parametrize("operacion, esperado", [
    (lambda s: s.materiales.buscar("MP-999"), None),
    (lambda s: s.materiales.actualizar("MP-999", unidad="kg"), False),
    (lambda s: s.materiales.eliminar("MP-999"), False),
])
def test_registro_inexistente_no_lanza(s, operacion, esperado):
    assert operacion(s) is esperado


def test_actualizar_no_cambia_el_id(s):
    with pytest.raises(ValueError, match="identificador"):
        s.clientes.actualizar("CLI-010", id_cliente="CLI-011")


def test_actualizar_valor_invalido_no_modifica(s):
    with pytest.raises(ValueError):
        s.estaciones.actualizar("EST-03", tiempo_estandar_min=0)
    assert s.estaciones.buscar("EST-03").tiempo_estandar_min == 12


def test_actualizar_campo_desconocido(s):
    with pytest.raises(ValueError, match="Campo desconocido"):
        s.clientes.actualizar("CLI-010", correo="x@y.com")


# --- RN-03: las referencias deben existir al crear ---
def test_RN03_pedido_con_cliente_inexistente(s):
    fantasma = Cliente("CLI-999", "No registrado", "León", "477-000-0000")
    with pytest.raises(ValueError, match="Cliente inexistente"):
        s.pedidos.crear(Pedido("PED-0101", fantasma, s.productos.buscar("PROD-001"), 20,
                               "León", "Irapuato", "2026-12-01"))


def test_RN03_componente_con_material_inexistente(s):
    material = MateriaPrima("MP-999", "No registrado", "kg", 1, 1)
    with pytest.raises(ValueError, match="Material inexistente"):
        s.lista.crear(ComponenteLista(s.productos.buscar("PROD-001"), material, 2))


def test_RN03_orden_con_producto_inexistente(s):
    from sistema import OrdenProduccion
    with pytest.raises(ValueError, match="Producto inexistente"):
        s.ordenes.crear(OrdenProduccion("OP-001", None, Producto("PROD-999", "X"), 5, "2026-12-01"))


# --- RN-04: no se elimina un registro referenciado ---
@pytest.mark.parametrize("gestor, id_registro", [
    ("productos", "PROD-001"), ("materiales", "MP-001"), ("clientes", "CLI-010"), ("rutas", "RUTA-01"),
])
def test_RN04_no_se_elimina_referenciado(s, gestor, id_registro):
    nuevo_pedido(s)
    s.pedidos.asignar_ruta("PED-0101", "RUTA-01")
    with pytest.raises(ValueError, match="No se puede eliminar"):
        getattr(s, gestor).eliminar(id_registro)


def test_RN04_pedido_con_orden_no_se_elimina(s):
    nuevo_pedido(s)
    nueva_orden(s)
    with pytest.raises(ValueError):
        s.pedidos.eliminar("PED-0101")


def test_RN04_eliminar_sin_referencias(s):
    s.materiales.crear(MateriaPrima("MP-005", "Bisagra", "piezas", 100, 20))
    assert s.materiales.eliminar("MP-005") is True
    assert s.materiales.buscar("MP-005") is None


# --- RN-05: valores límite del retiro (existencia de lámina = 450 kg) ---
@pytest.mark.parametrize("cantidad, permitido", [(449.99, True), (450, True), (450.01, False), (451, False)])
def test_RN05_retiro_limite_de_existencia(s, cantidad, permitido):
    if permitido:
        assert s.materiales.retirar("MP-001", cantidad) is True
        assert s.materiales.buscar("MP-001").inventario_actual == round(450 - cantidad, 6)
    else:
        with pytest.raises(InventarioInsuficienteError):
            s.materiales.retirar("MP-001", cantidad)
        assert s.materiales.buscar("MP-001").inventario_actual == 450


@pytest.mark.parametrize("cantidad", [0, -5, "diez"])
def test_RN05_cantidad_de_movimiento_invalida(s, cantidad):
    with pytest.raises(ValueError):
        s.materiales.retirar("MP-001", cantidad)
    with pytest.raises(ValueError):
        s.materiales.ingresar("MP-001", cantidad)


def test_ingresar_reabastece(s):
    s.materiales.ingresar("MP-003", 40)
    assert s.materiales.buscar("MP-003").inventario_actual == 120


# --- RN-06: la existencia no se edita con actualizar ---
def test_RN06_existencia_no_se_edita_directo(s):
    with pytest.raises(ValueError, match="ingresar o retirar"):
        s.materiales.actualizar("MP-001", inventario_actual=9999)
    assert s.materiales.buscar("MP-001").inventario_actual == 450


def test_RN06_otros_campos_del_material_si_se_editan(s):
    assert s.materiales.actualizar("MP-003", stock_minimo=60) is True
    assert s.materiales.buscar("MP-003").stock_minimo == 60


# --- RN-18: alerta de stock mínimo (límite: existencia == mínimo no alerta) ---
def test_RN18_alerta_inicial_solo_pintura(s):
    assert [m.id_material for m in s.materiales.bajo_stock_minimo()] == ["MP-003"]


@pytest.mark.parametrize("existencia, alerta", [(99.5, True), (100, False), (100.5, False)])
def test_RN18_limite_stock_minimo(existencia, alerta):
    assert MateriaPrima("MP-003", "Pintura", "litros", existencia, 100).bajo_stock_minimo() is alerta
