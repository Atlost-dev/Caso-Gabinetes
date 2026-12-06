# ARCHIVO GENERADO por exportar.py desde el notebook. No editar a mano.

#Importar librerias
import os
import sys
import csv
import shutil
from typing import Optional
from datetime import datetime

print("Versión de Python en este entorno de Colab:")
print(sys.version)
print("\nMódulos disponibles: csv ->", csv.__name__, "| typing -> OK")

#Catálogos y reglas del caso: ciudades de cobertura, estados y transiciones
CIUDADES_COBERTURA = ("León", "Irapuato", "Celaya", "Salamanca", "Guanajuato Capital")

#Máquina de estados del pedido: estado actual -> estados a los que SÍ puede pasar.
ESTADOS_PEDIDO = ("pendiente", "en_transito", "entregado", "cancelado")
TRANSICIONES_PEDIDO = {
    "pendiente": ("en_transito", "cancelado"),
    "en_transito": ("entregado",),
    "entregado": (),
    "cancelado": (),
}

#Máquina de estados de la orden de producción.
ESTADOS_ORDEN = ("pendiente", "validada", "en_proceso", "terminada", "cancelada")
TRANSICIONES_ORDEN = {
    "pendiente": ("validada", "cancelada"),
    "validada": ("en_proceso", "cancelada"),
    "en_proceso": ("terminada",),
    "terminada": (),
    "cancelada": (),
}


class TransicionInvalidaError(ValueError):
    """Se intentó un cambio de estado que la máquina de estados no permite."""


class InventarioInsuficienteError(ValueError):
    """No hay materia prima suficiente para la operación; no se modificó nada."""


def validar_texto(valor, nombre: str) -> str:
    """Devuelve el texto sin espacios en los extremos.

    Raises:
        ValueError: Si el valor no es texto o está vacío.
    """
    if not isinstance(valor, str) or valor.strip() == "":
        raise ValueError(f"{nombre} es obligatorio")
    return valor.strip()


def validar_texto_opcional(valor, nombre: str) -> str:
    """Devuelve el texto sin espacios; un valor ausente se guarda como cadena vacía.

    Raises:
        ValueError: Si el valor no es texto.
    """
    if valor is None:
        return ""
    if not isinstance(valor, str):
        raise ValueError(f"{nombre} debe ser texto")
    return valor.strip()


def validar_entero(valor, nombre: str) -> int:
    """Convierte el valor a un entero mayor que cero (acepta texto leído de un CSV).

    Raises:
        ValueError: Si el valor no es un entero positivo.
    """
    if isinstance(valor, (bool, float)):
        raise ValueError(f"{nombre} debe ser un entero positivo: {valor!r}")
    try:
        numero = int(valor)
    except (TypeError, ValueError):
        raise ValueError(f"{nombre} debe ser un entero positivo: {valor!r}")
    if numero <= 0:
        raise ValueError(f"{nombre} debe ser un entero positivo: {valor!r}")
    return numero


def convertir_decimal(valor, nombre: str) -> float:
    """Convierte el valor a número finito (acepta texto leído de un CSV)."""
    if isinstance(valor, bool):
        raise ValueError(f"{nombre} debe ser numérico: {valor!r}")
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        raise ValueError(f"{nombre} debe ser numérico: {valor!r}")
    if numero != numero or numero == float("inf") or numero == float("-inf"):
        raise ValueError(f"{nombre} debe ser un número finito: {valor!r}")
    return numero


def validar_decimal(valor, nombre: str) -> float:
    """Número mayor que cero.

    Raises:
        ValueError: Si el valor no es un número mayor que cero.
    """
    numero = convertir_decimal(valor, nombre)
    if numero <= 0:
        raise ValueError(f"{nombre} debe ser mayor que cero: {valor!r}")
    return numero


def validar_no_negativo(valor, nombre: str) -> float:
    """Número mayor o igual a cero (existencias y stock mínimo).

    Raises:
        ValueError: Si el valor no es un número o es negativo.
    """
    numero = convertir_decimal(valor, nombre)
    if numero < 0:
        raise ValueError(f"{nombre} no puede ser negativo: {valor!r}")
    return numero


def validar_fecha(valor, nombre: str) -> str:
    """Devuelve la fecha como texto AAAA-MM-DD.

    Raises:
        ValueError: Si la fecha no tiene el formato AAAA-MM-DD.
    """
    if isinstance(valor, str):
        try:
            datetime.strptime(valor.strip(), "%Y-%m-%d")
            return valor.strip()
        except ValueError:
            pass
    raise ValueError(f"{nombre} inválida: {valor!r} (formato AAAA-MM-DD)")


def validar_si_no(valor, nombre: str) -> bool:
    """Convierte "si"/"no" (o un booleano) a booleano.

    Raises:
        ValueError: Si el valor no es "si" ni "no".
    """
    if isinstance(valor, bool):
        return valor
    if isinstance(valor, str):
        texto = valor.strip().lower()
        if texto in ("si", "sí"):
            return True
        if texto == "no":
            return False
    raise ValueError(f"{nombre} debe ser 'si' o 'no': {valor!r}")


def sin_decimales(numero: float):
    """Devuelve 30 en lugar de 30.0 para que el CSV conserve el formato original."""
    return int(numero) if numero == int(numero) else numero

#Crear las clases del catálogo: atributos, constructores, docstrings y tipos
class Producto:
    """Representa el producto que se fabrica y se entrega (el gabinete eléctrico).

    Attributes:
        id_producto (str): Identificador único del producto.
        nombre (str): Nombre del producto.
        dimensiones (str): Dimensiones del producto (opcional).
        color (str): Color del producto (opcional).
    """
    def __init__(self, id_producto: str, nombre: str, dimensiones: str = "", color: str = "") -> None:
        """Se inicializa una instancia del producto.

        Raises:
            ValueError: Si el identificador o el nombre están vacíos.
        """
        self.id_producto = validar_texto(id_producto, "id_producto")
        self.nombre = validar_texto(nombre, "nombre")
        self.dimensiones = validar_texto_opcional(dimensiones, "dimensiones")
        self.color = validar_texto_opcional(color, "color")


class MateriaPrima:
    """Representa un material del inventario (por ejemplo, lámina de acero calibre 20).

    Attributes:
        id_material (str): Identificador único (por ejemplo, "MP-001").
        nombre_material (str): Nombre del material.
        unidad (str): Unidad de medida (kg, piezas, litros, metros).
        inventario_actual (float): Existencia actual, mayor o igual a cero.
        stock_minimo (float): Existencia mínima deseada, mayor o igual a cero.
    """
    def __init__(self, id_material: str, nombre_material: str, unidad: str,
                 inventario_actual: float, stock_minimo: float) -> None:
        """Se inicializa una instancia del material.

        Raises:
            ValueError: Si un texto está vacío o una cantidad es inválida o negativa.
        """
        self.id_material = validar_texto(id_material, "id_material")
        self.nombre_material = validar_texto(nombre_material, "nombre_material")
        self.unidad = validar_texto(unidad, "unidad")
        self.inventario_actual = validar_no_negativo(inventario_actual, "inventario_actual")
        self.stock_minimo = validar_no_negativo(stock_minimo, "stock_minimo")


class Estacion:
    """Representa una estación de la línea de ensamblaje.

    Attributes:
        id_estacion (str): Identificador único (por ejemplo, "EST-03").
        nombre (str): Nombre de la estación.
        secuencia (int): Orden de la estación dentro de la línea (1, 2, 3...).
        tiempo_estandar_min (float): Minutos por unidad, mayor que cero.
        requiere_inspeccion (bool): True si la estación requiere inspección manual.
    """
    def __init__(self, id_estacion: str, nombre: str, secuencia: int,
                 tiempo_estandar_min: float, requiere_inspeccion) -> None:
        """Se inicializa una instancia de la estación.

        Raises:
            ValueError: Si un dato está vacío o es inválido.
        """
        self.id_estacion = validar_texto(id_estacion, "id_estacion")
        self.nombre = validar_texto(nombre, "nombre")
        self.secuencia = validar_entero(secuencia, "secuencia")
        self.tiempo_estandar_min = validar_decimal(tiempo_estandar_min, "tiempo_estandar_min")
        self.requiere_inspeccion = validar_si_no(requiere_inspeccion, "requiere_inspeccion")


class ComponenteLista:
    """Una línea de la lista de materiales: cuánto material lleva una unidad de un producto.

    Guarda los OBJETOS Producto y MateriaPrima; el CSV conserva solo sus identificadores.

    Attributes:
        clave (str): Identificador compuesto "id_producto/id_material".
        producto (Producto): Producto que se fabrica.
        material (MateriaPrima): Material que consume.
        cantidad_por_unidad (float): Cantidad de material por unidad, mayor que cero.
    """
    def __init__(self, producto: Producto, material: MateriaPrima, cantidad_por_unidad: float) -> None:
        """Se inicializa una instancia del componente.

        Raises:
            ValueError: Si producto o material no son instancias válidas o la cantidad no es mayor que cero.
        """
        if not isinstance(producto, Producto):
            raise ValueError("producto debe ser una instancia de Producto")
        if not isinstance(material, MateriaPrima):
            raise ValueError("material debe ser una instancia de MateriaPrima")
        self.producto = producto
        self.material = material
        self.cantidad_por_unidad = validar_decimal(cantidad_por_unidad, "cantidad_por_unidad")
        self.clave = f"{producto.id_producto}/{material.id_material}"

#Prueba de los constructores del catálogo
producto_prueba = Producto("PROD-001", "Gabinete eléctrico")
material_prueba = MateriaPrima("MP-001", "Lámina de acero calibre 20", "kg", 450, 200)
estacion_prueba = Estacion("EST-03", "Soldadura y armado", 3, 12, "si")
print(producto_prueba.id_producto, producto_prueba.nombre)
print(material_prueba.id_material, material_prueba.inventario_actual, material_prueba.unidad)
print(estacion_prueba.id_estacion, estacion_prueba.tiempo_estandar_min, estacion_prueba.requiere_inspeccion)

#Crear las clases de pedidos y logística: Cliente, Ruta y Pedido
class Cliente:
    """Representa al cliente que solicita el pedido de gabinetes.

    Attributes:
        id_cliente (str): Identificador único (por ejemplo, "CLI-010").
        nombre (str): Nombre del cliente.
        ciudad (str): Ciudad del cliente.
        telefono (str): Teléfono de contacto (texto, para conservar los guiones).
    """
    def __init__(self, id_cliente: str, nombre: str, ciudad: str, telefono: str) -> None:
        """Se inicializa una instancia del cliente.

        Raises:
            ValueError: Si algún atributo está vacío.
        """
        self.id_cliente = validar_texto(id_cliente, "id_cliente")
        self.nombre = validar_texto(nombre, "nombre")
        self.ciudad = validar_texto(ciudad, "ciudad")
        self.telefono = validar_texto(telefono, "telefono")


class Ruta:
    """Representa un trayecto de transporte disponible para entregar pedidos.

    Attributes:
        id_ruta (str): Identificador de la ruta (por ejemplo, "RUTA-01").
        origen (str): Ciudad de salida.
        destino (str): Ciudad de llegada.
        distancia_km (float): Distancia del trayecto, mayor que cero.
        tiempo_estimado_horas (float): Duración estimada, mayor que cero.
        transportista (str): Persona responsable del transporte.
    """
    def __init__(self, id_ruta: str, origen: str, destino: str, distancia_km: float,
                 tiempo_estimado_horas: float, transportista: str) -> None:
        """Se inicializa una instancia de la ruta.

        Raises:
            ValueError: Si algún texto está vacío o alguna magnitud no es mayor que cero.
        """
        self.id_ruta = validar_texto(id_ruta, "id_ruta")
        self.origen = validar_texto(origen, "origen")
        self.destino = validar_texto(destino, "destino")
        self.distancia_km = validar_decimal(distancia_km, "distancia_km")
        self.tiempo_estimado_horas = validar_decimal(tiempo_estimado_horas, "tiempo_estimado_horas")
        self.transportista = validar_texto(transportista, "transportista")


class Pedido:
    """Representa la solicitud de gabinetes de un cliente.

    El pedido guarda los OBJETOS Cliente, Producto y Ruta; el CSV conserva solo sus ids.

    Attributes:
        id_pedido (str): Identificador único (por ejemplo, "PED-0101").
        cliente (Cliente): Cliente que realiza el pedido.
        producto (Producto): Producto solicitado.
        cantidad (int): Número entero de unidades, mayor que cero.
        origen (str): Ciudad de salida.
        destino (str): Ciudad de entrega.
        fecha_pedido (str): Fecha de registro, formato AAAA-MM-DD.
        situacion (str): "pendiente", "en_transito", "entregado" o "cancelado".
        ruta (Ruta | None): Ruta asignada, o None si todavía no tiene.
    """
    def __init__(self, id_pedido: str, cliente: Cliente, producto: Producto, cantidad: int,
                 origen: str, destino: str, fecha_pedido: str, situacion: str = "pendiente",
                 ruta: Optional[Ruta] = None) -> None:
        """Se inicializa una instancia del pedido.

        Raises:
            ValueError: Si algún dato es inválido o si el pedido está en tránsito o
            entregado sin ruta asignada.
        """
        if not isinstance(cliente, Cliente):
            raise ValueError("cliente debe ser una instancia de Cliente")
        if not isinstance(producto, Producto):
            raise ValueError("producto debe ser una instancia de Producto")
        if ruta is not None and not isinstance(ruta, Ruta):
            raise ValueError("ruta debe ser una instancia de Ruta o None")
        if situacion not in ESTADOS_PEDIDO:
            raise ValueError(f"Estado inválido: {situacion!r}")
        if situacion in ("en_transito", "entregado") and ruta is None:
            raise ValueError(f"Un pedido {situacion!r} debe tener ruta asignada")
        self.id_pedido = validar_texto(id_pedido, "id_pedido")
        self.cliente = cliente
        self.producto = producto
        self.cantidad = validar_entero(cantidad, "cantidad")
        self.origen = validar_texto(origen, "origen")
        self.destino = validar_texto(destino, "destino")
        self.fecha_pedido = validar_fecha(fecha_pedido, "fecha_pedido")
        self.situacion = situacion
        self.ruta = ruta

#Prueba de los constructores de pedidos y logística
cliente_prueba = Cliente("CLI-010", "Constructora Guanajuato S.A.", "Guanajuato Capital", "473-100-2233")
ruta_prueba = Ruta("RUTA-01", "León", "Irapuato", 30, 0.6, "Miguel Ángel Torres")
pedido_prueba = Pedido("PED-0900", cliente_prueba, producto_prueba, 10, "León", "Irapuato", "2026-12-01")
print(cliente_prueba.id_cliente, cliente_prueba.nombre)
print(ruta_prueba.id_ruta, ruta_prueba.origen, "->", ruta_prueba.destino)
print(pedido_prueba.id_pedido, pedido_prueba.cliente.nombre, pedido_prueba.cantidad, pedido_prueba.situacion)

#Crear la clase de la orden de producción
class OrdenProduccion:
    """Representa una orden para fabricar gabinetes en la línea de ensamblaje.

    Una orden puede vincularse a un pedido o quedar sin pedido (producción para inventario).

    Attributes:
        id_orden (str): Identificador único (por ejemplo, "OP-001").
        pedido (Pedido | None): Pedido al que atiende, o None.
        producto (Producto): Producto que se fabrica.
        cantidad (int): Unidades a fabricar, mayor que cero.
        fecha_orden (str): Fecha de la orden, formato AAAA-MM-DD.
        estado (str): "pendiente", "validada", "en_proceso", "terminada" o "cancelada".
        estacion_actual (Estacion | None): Estación en la que va; solo si está en_proceso.
    """
    def __init__(self, id_orden: str, pedido: Optional[Pedido], producto: Producto, cantidad: int,
                 fecha_orden: str, estado: str = "pendiente",
                 estacion_actual: Optional[Estacion] = None) -> None:
        """Se inicializa una instancia de la orden.

        Raises:
            ValueError: Si algún dato es inválido, si el pedido es de otro producto o si
            la estación no corresponde al estado.
        """
        if pedido is not None and not isinstance(pedido, Pedido):
            raise ValueError("pedido debe ser una instancia de Pedido o None")
        if not isinstance(producto, Producto):
            raise ValueError("producto debe ser una instancia de Producto")
        if pedido is not None and pedido.producto.id_producto != producto.id_producto:
            raise ValueError("La orden y el pedido deben ser del mismo producto")
        if estado not in ESTADOS_ORDEN:
            raise ValueError(f"Estado inválido: {estado!r}")
        if estacion_actual is not None and not isinstance(estacion_actual, Estacion):
            raise ValueError("estacion_actual debe ser una instancia de Estacion o None")
        if estado == "en_proceso" and estacion_actual is None:
            raise ValueError("Una orden en_proceso debe tener estación actual")
        if estado != "en_proceso" and estacion_actual is not None:
            raise ValueError("Solo una orden en_proceso puede tener estación actual")
        self.id_orden = validar_texto(id_orden, "id_orden")
        self.pedido = pedido
        self.producto = producto
        self.cantidad = validar_entero(cantidad, "cantidad")
        self.fecha_orden = validar_fecha(fecha_orden, "fecha_orden")
        self.estado = estado
        self.estacion_actual = estacion_actual

#Prueba del constructor de la orden
orden_prueba = OrdenProduccion("OP-001", pedido_prueba, producto_prueba, 10, "2026-12-01")
print(orden_prueba.id_orden, orden_prueba.pedido.id_pedido, orden_prueba.cantidad, orden_prueba.estado)

#Se retoman las clases, para prepararlas para que se puedan exportar a un archivo csv.
#Se extienden con class X(X), igual que se hace más adelante con el gestor.
class Producto(Producto):
    """Producto que será agrupado en un archivo CSV."""

    def to_dict(self) -> dict:
        """Convierte la instancia del producto en un diccionario."""
        return {"id_producto": self.id_producto, "nombre": self.nombre,
                "dimensiones": self.dimensiones, "color": self.color}

    @classmethod
    def from_dict(cls, data: dict) -> "Producto":
        """Reconstruye un producto a partir de una fila leída con csv.DictReader."""
        return cls(data["id_producto"], data["nombre"], data["dimensiones"], data["color"])

    def __str__(self) -> str:
        """Representación legible del producto."""
        return f"[{self.id_producto}] {self.nombre}"

    def __repr__(self) -> str:
        """Representación del producto para el programador."""
        return f"Producto(id_producto={self.id_producto!r}, nombre={self.nombre!r})"


class MateriaPrima(MateriaPrima):
    """Materia prima que será agrupada en un archivo CSV."""

    def to_dict(self) -> dict:
        """Convierte la instancia del material en un diccionario."""
        return {"id_material": self.id_material, "nombre_material": self.nombre_material,
                "unidad": self.unidad,
                "inventario_actual": sin_decimales(self.inventario_actual),
                "stock_minimo": sin_decimales(self.stock_minimo)}

    @classmethod
    def from_dict(cls, data: dict) -> "MateriaPrima":
        """Reconstruye un material; las cantidades llegan como texto y se convierten."""
        return cls(data["id_material"], data["nombre_material"], data["unidad"],
                   data["inventario_actual"], data["stock_minimo"])

    def __str__(self) -> str:
        """Representación legible del material."""
        return f"[{self.id_material}] {self.nombre_material}: {sin_decimales(self.inventario_actual)} {self.unidad}"

    def __repr__(self) -> str:
        """Representación del material para el programador."""
        return f"MateriaPrima(id_material={self.id_material!r}, inventario_actual={self.inventario_actual!r})"


class Estacion(Estacion):
    """Estación que será agrupada en un archivo CSV."""

    def to_dict(self) -> dict:
        """Convierte la instancia de la estación en un diccionario."""
        return {"id_estacion": self.id_estacion, "nombre": self.nombre,
                "secuencia": self.secuencia,
                "tiempo_estandar_min": sin_decimales(self.tiempo_estandar_min),
                "requiere_inspeccion": "si" if self.requiere_inspeccion else "no"}

    @classmethod
    def from_dict(cls, data: dict) -> "Estacion":
        """Reconstruye una estación; secuencia y tiempo se convierten a número."""
        return cls(data["id_estacion"], data["nombre"], data["secuencia"],
                   data["tiempo_estandar_min"], data["requiere_inspeccion"])

    def __str__(self) -> str:
        """Representación legible de la estación."""
        return f"[{self.id_estacion}] {self.nombre} - {sin_decimales(self.tiempo_estandar_min)} min"

    def __repr__(self) -> str:
        """Representación de la estación para el programador."""
        return f"Estacion(id_estacion={self.id_estacion!r}, secuencia={self.secuencia!r})"


class ComponenteLista(ComponenteLista):
    """Componente de la lista de materiales que será agrupado en un archivo CSV."""

    def to_dict(self) -> dict:
        """Convierte el componente en un diccionario; guarda solo los identificadores."""
        return {"id_producto": self.producto.id_producto, "id_material": self.material.id_material,
                "cantidad_por_unidad": sin_decimales(self.cantidad_por_unidad)}

    @classmethod
    def from_dict(cls, data: dict, producto: Producto, material: MateriaPrima) -> "ComponenteLista":
        """Reconstruye un componente a partir de una fila y de los objetos ya resueltos."""
        return cls(producto, material, data["cantidad_por_unidad"])

    def __str__(self) -> str:
        """Representación legible del componente."""
        return f"{self.producto.id_producto}: {sin_decimales(self.cantidad_por_unidad)} {self.material.unidad} de {self.material.nombre_material}"

    def __repr__(self) -> str:
        """Representación del componente para el programador."""
        return f"ComponenteLista(clave={self.clave!r})"


class Cliente(Cliente):
    """Cliente que será agrupado en un archivo CSV."""

    def to_dict(self) -> dict:
        """Convierte la instancia del cliente en un diccionario."""
        return {"id_cliente": self.id_cliente, "nombre": self.nombre,
                "ciudad": self.ciudad, "telefono": self.telefono}

    @classmethod
    def from_dict(cls, data: dict) -> "Cliente":
        """Reconstruye un cliente a partir de una fila leída con csv.DictReader."""
        return cls(data["id_cliente"], data["nombre"], data["ciudad"], data["telefono"])

    def __str__(self) -> str:
        """Representación legible del cliente."""
        return f"[{self.id_cliente}] {self.nombre} - ciudad: {self.ciudad}"

    def __repr__(self) -> str:
        """Representación del cliente para el programador."""
        return f"Cliente(id_cliente={self.id_cliente!r}, nombre={self.nombre!r})"


class Ruta(Ruta):
    """Ruta que será agrupada en un archivo CSV."""

    def to_dict(self) -> dict:
        """Convierte la instancia de la ruta en un diccionario."""
        return {"id_ruta": self.id_ruta, "origen": self.origen, "destino": self.destino,
                "distancia_km": sin_decimales(self.distancia_km),
                "tiempo_estimado_horas": sin_decimales(self.tiempo_estimado_horas),
                "transportista": self.transportista}

    @classmethod
    def from_dict(cls, data: dict) -> "Ruta":
        """Reconstruye una ruta; distancia y tiempo se convierten a número."""
        return cls(data["id_ruta"], data["origen"], data["destino"], data["distancia_km"],
                   data["tiempo_estimado_horas"], data["transportista"])

    def __str__(self) -> str:
        """Representación legible de la ruta."""
        return f"[{self.id_ruta}] {self.origen} -> {self.destino} - transportista: {self.transportista}"

    def __repr__(self) -> str:
        """Representación de la ruta para el programador."""
        return f"Ruta(id_ruta={self.id_ruta!r}, origen={self.origen!r}, destino={self.destino!r})"


class Pedido(Pedido):
    """Pedido que será agrupado en un archivo CSV."""

    def to_dict(self) -> dict:
        """Convierte el pedido en un diccionario; cliente, producto y ruta se guardan solo como id."""
        return {"id_pedido": self.id_pedido, "id_cliente": self.cliente.id_cliente,
                "id_producto": self.producto.id_producto, "cantidad": self.cantidad,
                "origen": self.origen, "destino": self.destino,
                "fecha_pedido": self.fecha_pedido, "situacion": self.situacion,
                "id_ruta": self.ruta.id_ruta if self.ruta is not None else ""}

    @classmethod
    def from_dict(cls, data: dict, cliente: Cliente, producto: Producto,
                  ruta: Optional[Ruta] = None) -> "Pedido":
        """Reconstruye un pedido a partir de una fila y de los objetos ya resueltos."""
        return cls(data["id_pedido"], cliente, producto, data["cantidad"], data["origen"],
                   data["destino"], data["fecha_pedido"], data["situacion"], ruta)

    def __str__(self) -> str:
        """Representación legible del pedido."""
        return f"[{self.id_pedido}] {self.producto.nombre} x{self.cantidad} - estado: {self.situacion}"

    def __repr__(self) -> str:
        """Representación del pedido para el programador."""
        return f"Pedido(id_pedido={self.id_pedido!r}, situacion={self.situacion!r})"


class OrdenProduccion(OrdenProduccion):
    """Orden de producción que será agrupada en un archivo CSV."""

    def to_dict(self) -> dict:
        """Convierte la orden en un diccionario; pedido, producto y estación se guardan solo como id."""
        return {"id_orden": self.id_orden,
                "id_pedido": self.pedido.id_pedido if self.pedido is not None else "",
                "id_producto": self.producto.id_producto, "cantidad": self.cantidad,
                "fecha_orden": self.fecha_orden, "estado": self.estado,
                "id_estacion_actual": self.estacion_actual.id_estacion if self.estacion_actual is not None else ""}

    @classmethod
    def from_dict(cls, data: dict, pedido: Optional[Pedido], producto: Producto,
                  estacion: Optional[Estacion] = None) -> "OrdenProduccion":
        """Reconstruye una orden a partir de una fila y de los objetos ya resueltos."""
        return cls(data["id_orden"], pedido, producto, data["cantidad"], data["fecha_orden"],
                   data["estado"], estacion)

    def __str__(self) -> str:
        """Representación legible de la orden."""
        destino = self.pedido.id_pedido if self.pedido is not None else "inventario"
        return f"[{self.id_orden}] {self.cantidad} x {self.producto.nombre} para {destino} - estado: {self.estado}"

    def __repr__(self) -> str:
        """Representación de la orden para el programador."""
        return f"OrdenProduccion(id_orden={self.id_orden!r}, estado={self.estado!r})"

#Prueba de to_dict y from_dict (se vuelven a crear las instancias, porque las anteriores
#pertenecen a las clases sin to_dict)
producto_prueba = Producto("PROD-001", "Gabinete eléctrico")
material_prueba = MateriaPrima("MP-003", "Pintura industrial gris RAL 7035", "litros", 80, 100)
print("to_dict():", material_prueba.to_dict())
material_leido = MateriaPrima.from_dict({"id_material": "MP-003", "nombre_material": "Pintura industrial gris RAL 7035",
                                         "unidad": "litros", "inventario_actual": "80", "stock_minimo": "100"})
print("from_dict() + __str__:", material_leido)
print("cantidad convertida a número:", material_leido.inventario_actual + 1)
componente_prueba = ComponenteLista(producto_prueba, material_prueba, 0.5)
print(componente_prueba.clave, "->", componente_prueba.to_dict())

#Reglas de negocio de las entidades: estados, existencias y estación inicial
class MateriaPrima(MateriaPrima):
    """Extiende MateriaPrima con las consultas de existencia."""

    def hay_existencia(self, cantidad: float) -> bool:
        """Indica si la existencia actual cubre la cantidad solicitada."""
        return self.inventario_actual >= cantidad

    def bajo_stock_minimo(self) -> bool:
        """Indica si la existencia actual está por debajo del stock mínimo."""
        return self.inventario_actual < self.stock_minimo


class Pedido(Pedido):
    """Extiende Pedido con el cambio de estado y la asignación de ruta."""

    def puede_pasar_a(self, nuevo: str) -> bool:
        """Indica si la tabla de transiciones permite pasar del estado actual a ``nuevo``."""
        return nuevo in TRANSICIONES_PEDIDO[self.situacion]

    def cambiar_estado(self, nuevo: str) -> None:
        """Cambia el estado del pedido si la transición está permitida.

        Raises:
            ValueError: Si el estado no existe.
            TransicionInvalidaError: Si la transición no está permitida, o si se intenta
            pasar a "en_transito" sin ruta asignada. El estado no cambia.
        """
        if nuevo not in ESTADOS_PEDIDO:
            raise ValueError(f"Estado inválido: {nuevo!r}")
        if not self.puede_pasar_a(nuevo):
            raise TransicionInvalidaError(f"No se puede pasar de {self.situacion!r} a {nuevo!r}")
        if nuevo == "en_transito" and self.ruta is None:
            raise TransicionInvalidaError("No se puede pasar a 'en_transito' sin ruta asignada")
        self.situacion = nuevo

    def asignar_ruta(self, ruta: Ruta) -> None:
        """Asigna una ruta al pedido. Solo se permite mientras el pedido está pendiente.

        Raises:
            ValueError: Si no es una Ruta o si el pedido ya no está pendiente.
        """
        if not isinstance(ruta, Ruta):
            raise ValueError("ruta debe ser una instancia de Ruta")
        if self.situacion != "pendiente":
            raise ValueError(f"Solo se asigna ruta a un pedido pendiente, no a uno {self.situacion!r}")
        self.ruta = ruta


class OrdenProduccion(OrdenProduccion):
    """Extiende OrdenProduccion con su máquina de estados."""

    def puede_pasar_a(self, nuevo: str) -> bool:
        """Indica si la tabla de transiciones permite pasar del estado actual a ``nuevo``."""
        return nuevo in TRANSICIONES_ORDEN[self.estado]

    def cambiar_estado(self, nuevo: str, estacion: Optional[Estacion] = None) -> None:
        """Cambia el estado de la orden si la transición está permitida.

        Args:
            nuevo: Estado al que se desea pasar.
            estacion: Estación inicial; es obligatoria al pasar a "en_proceso".

        Raises:
            ValueError: Si el estado no existe o falta la estación inicial.
            TransicionInvalidaError: Si la transición no está permitida. El estado no cambia.
        """
        if nuevo not in ESTADOS_ORDEN:
            raise ValueError(f"Estado inválido: {nuevo!r}")
        if not self.puede_pasar_a(nuevo):
            raise TransicionInvalidaError(f"No se puede pasar de {self.estado!r} a {nuevo!r}")
        if nuevo == "en_proceso" and estacion is None:
            raise ValueError("Se requiere la estación inicial para pasar a 'en_proceso'")
        self.estacion_actual = estacion if nuevo == "en_proceso" else None
        self.estado = nuevo

#Prueba de las máquinas de estado
cliente_prueba = Cliente("CLI-010", "Constructora Guanajuato S.A.", "Guanajuato Capital", "473-100-2233")
ruta_prueba = Ruta("RUTA-01", "León", "Irapuato", 30, 0.6, "Miguel Ángel Torres")
pedido = Pedido("PED-0900", cliente_prueba, producto_prueba, 10, "León", "Irapuato", "2026-12-01")
for destino in ["entregado", "en_transito"]:
    try:
        pedido.cambiar_estado(destino)
        print("Pedido OK ->", destino)
    except ValueError as e:
        print("Pedido rechazado:", e)
orden = OrdenProduccion("OP-001", pedido, producto_prueba, 10, "2026-12-01")
try:
    orden.cambiar_estado("terminada")
except ValueError as e:
    print("Orden rechazada:", e)
material_prueba = MateriaPrima("MP-003", "Pintura industrial gris RAL 7035", "litros", 80, 100)
print("¿La pintura (80 L) está bajo el stock mínimo (100 L)?", material_prueba.bajo_stock_minimo())

#Desarrollar el gestor base, tomando en cuenta el constructor
# y generando persistencia en un archivo CSV.
class GestorBase:
    """Administra una colección de registros con persistencia en un archivo CSV.

    Attributes:
        ruta_archivo (str): Ruta del archivo CSV donde se guardan los registros.
        registros (list): Lista en memoria de los registros cargados.
        dependientes (list): Pares (gestor, atributo) de los registros que referencian a este gestor.
    """
    ENTIDAD = ""
    ATRIBUTO_ID = ""
    CAMPOS_CSV = []

    def __init__(self, ruta_archivo: str) -> None:
        """Inicializa el gestor y carga los registros existentes, si los hay."""
        self.ruta_archivo = ruta_archivo
        self.registros: list = []
        self.dependientes: list = []
        self.cargar()

    def construir_registro(self, fila: dict):
        """Convierte una fila del CSV en un registro (lo define cada gestor)."""
        raise NotImplementedError

    def cargar(self) -> None:
        """Carga los registros desde el archivo CSV hacia la memoria.

        Si el archivo todavía no existe, se inicia con una lista vacía en
        vez de lanzar un error.

        Raises:
            ValueError: Si faltan columnas en el encabezado o una fila está mal formada.
        """
        try:
            with open(self.ruta_archivo, "r", encoding="utf-8", newline="") as archivo:
                lector = csv.DictReader(archivo)
                registros = []
                if lector.fieldnames is not None:
                    faltantes = [c for c in self.CAMPOS_CSV if c not in lector.fieldnames]
                    if faltantes:
                        raise ValueError(f"Faltan columnas en {self.ruta_archivo}: {faltantes}")
                    for fila in lector:
                        if None in fila or None in fila.values():
                            raise ValueError(f"{self.ruta_archivo}, fila {lector.line_num}: número de columnas incorrecto")
                        registros.append(self.construir_registro(fila))
                self.registros = registros
        except FileNotFoundError:
            self.registros = []

    def guardar(self) -> None:
        """Escribe el estado actual de la lista de registros en el archivo CSV."""
        with open(self.ruta_archivo, "w", encoding="utf-8", newline="") as archivo:
            escritor = csv.DictWriter(archivo, fieldnames=self.CAMPOS_CSV)
            escritor.writeheader()
            for registro in self.registros:
                escritor.writerow(registro.to_dict())

#CRUD
#Crear registros, en la cual se realizará una validación de los registros existentes
#confirmando que no exista un registro con el mismo ID
class GestorBase(GestorBase):
    """Extiende GestorBase con la operación CREATE del CRUD."""

    def buscar(self, id_registro: str):
        """Busca un registro por su identificador (se usa desde crear).

        Args:
            id_registro: Identificador del registro a buscar.

        Returns:
            Registro | None: el registro encontrado, o None si no existe.
        """
        for registro in self.registros:
            if getattr(registro, self.ATRIBUTO_ID) == id_registro:
                return registro
        return None

    def crear(self, registro) -> None:
        """Agrega un nuevo registro a la colección y persiste el cambio.

        Args:
            registro: Instancia a agregar.

        Raises:
            ValueError: Si ya existe un registro con el mismo identificador.
        """
        id_registro = getattr(registro, self.ATRIBUTO_ID)
        if self.buscar(id_registro) is not None:
            raise ValueError(f"Ya existe {self.ENTIDAD} con {self.ATRIBUTO_ID} {id_registro}")
        self.registros.append(registro)
        self.guardar()

#CRUD READ
#Crear la operación de lectura, para listar todos los registros
class GestorBase(GestorBase):
    """Extiende GestorBase con la operación READ del CRUD."""

    def listar(self) -> list:
        """Devuelve todos los registros guardados.

        Returns:
            list: lista completa de registros de memoria.
        """
        return self.registros

#CRUD Update
#Esta operación nos genera la actualización de un registro
#Permitiendo actualizar cualquiera de los atributos, menos el identificador
class GestorBase(GestorBase):
    """Extiende GestorBase con la operación UPDATE del CRUD"""

    def actualizar(self, id_registro: str, **cambios) -> bool:
        """Actualizar uno o más atributos de un registro existente.

        Args:
            id_registro: Identificador del registro a actualizar.
            **cambios: Pares atributo=valor a modificar (por ejemplo, ciudad="Celaya").

        Returns:
            bool: True si el registro existía y se actualizó; False si no se
            encontró ningún registro con ese id.

        Raises:
            ValueError: Si se intenta cambiar el identificador, un campo que no
            existe o un valor inválido. En ese caso no se modifica nada.
        """
        registro = self.buscar(id_registro)
        if registro is None:
            return False
        for atributo in cambios:
            if atributo == self.ATRIBUTO_ID:
                raise ValueError("El identificador no se puede modificar")
            if atributo not in self.CAMPOS_CSV:
                raise ValueError(f"Campo desconocido: {atributo}")
        datos = registro.to_dict()
        datos.update(cambios)
        validado = self.construir_registro(datos)
        for atributo in cambios:
            setattr(registro, atributo, getattr(validado, atributo))
        self.guardar()
        return True

#CRUD Delete
#Se crea la operación que nos permite eliminar algún registro del listado,
#siempre que ningún otro registro lo referencie
class GestorBase(GestorBase):
    """Extiende GestorBase con la operación DELETE del CRUD"""

    def en_uso_por(self, id_registro: str) -> Optional[str]:
        """Indica qué entidad referencia al registro, o None si nadie lo usa."""
        for gestor, atributo in self.dependientes:
            for registro in gestor.registros:
                referencia = getattr(registro, atributo)
                if referencia is not None and getattr(referencia, self.ATRIBUTO_ID) == id_registro:
                    return gestor.ENTIDAD
        return None

    def eliminar(self, id_registro: str) -> bool:
        """Elimina un registro de la colección.

        Args:
            id_registro: Identificador del registro a eliminar.

        Returns:
            bool: True si el registro existía y se eliminó; False si no se
            encontró ningún registro con ese id.

        Raises:
            ValueError: Si otro registro (por ejemplo, un pedido) referencia al registro.
        """
        registro = self.buscar(id_registro)
        if registro is None:
            return False
        usuario = self.en_uso_por(id_registro)
        if usuario is not None:
            raise ValueError(f"No se puede eliminar {self.ENTIDAD} {id_registro}: lo usan registros de {usuario}")
        self.registros.remove(registro)
        self.guardar()
        return True

#Gestores de productos, materiales (inventario), estaciones y lista de materiales
class GestorProductos(GestorBase):
    """Administra los productos con persistencia en un archivo CSV."""
    ENTIDAD = "producto"
    ATRIBUTO_ID = "id_producto"
    CAMPOS_CSV = ["id_producto", "nombre", "dimensiones", "color"]

    def construir_registro(self, fila: dict) -> Producto:
        """Convierte una fila del CSV en un Producto."""
        return Producto.from_dict(fila)


class GestorMateriales(GestorBase):
    """Administra el inventario de materia prima con persistencia en un archivo CSV."""
    ENTIDAD = "material"
    ATRIBUTO_ID = "id_material"
    CAMPOS_CSV = ["id_material", "nombre_material", "unidad", "inventario_actual", "stock_minimo"]

    def construir_registro(self, fila: dict) -> MateriaPrima:
        """Convierte una fila del CSV en una MateriaPrima."""
        return MateriaPrima.from_dict(fila)

    def actualizar(self, id_registro: str, **cambios) -> bool:
        """Actualiza atributos del material, salvo la existencia.

        Raises:
            ValueError: Si se intenta cambiar inventario_actual directamente; para eso
            existen ingresar y retirar.
        """
        if "inventario_actual" in cambios:
            raise ValueError("inventario_actual no se modifica con actualizar; use ingresar o retirar")
        return super().actualizar(id_registro, **cambios)

    def ingresar(self, id_material: str, cantidad: float) -> bool:
        """Suma materia prima a la existencia (reabastecimiento) y persiste.

        Returns:
            bool: True si se ingresó; False si el material no existe.

        Raises:
            ValueError: Si la cantidad no es un número mayor que cero.
        """
        cantidad = validar_decimal(cantidad, "cantidad")
        material = self.buscar(id_material)
        if material is None:
            return False
        material.inventario_actual = round(material.inventario_actual + cantidad, 6)
        self.guardar()
        return True

    def retirar(self, id_material: str, cantidad: float) -> bool:
        """Resta materia prima de la existencia y persiste.

        Returns:
            bool: True si se retiró; False si el material no existe.

        Raises:
            ValueError: Si la cantidad no es un número mayor que cero.
            InventarioInsuficienteError: Si la cantidad supera la existencia. No se modifica nada.
        """
        cantidad = validar_decimal(cantidad, "cantidad")
        material = self.buscar(id_material)
        if material is None:
            return False
        if not material.hay_existencia(cantidad):
            raise InventarioInsuficienteError(
                f"{id_material}: se piden {sin_decimales(cantidad)} y hay {sin_decimales(material.inventario_actual)} {material.unidad}")
        material.inventario_actual = round(material.inventario_actual - cantidad, 6)
        self.guardar()
        return True

    def bajo_stock_minimo(self) -> list:
        """Materiales cuya existencia está por debajo del stock mínimo (alerta de reabastecimiento)."""
        return [material for material in self.registros if material.bajo_stock_minimo()]


def clave_secuencia(estacion: Estacion) -> int:
    """Devuelve la secuencia de la estación (sirve para ordenar la línea)."""
    return estacion.secuencia


class GestorEstaciones(GestorBase):
    """Administra las estaciones de la línea de ensamblaje y calcula su capacidad."""
    ENTIDAD = "estacion"
    ATRIBUTO_ID = "id_estacion"
    CAMPOS_CSV = ["id_estacion", "nombre", "secuencia", "tiempo_estandar_min", "requiere_inspeccion"]

    def construir_registro(self, fila: dict) -> Estacion:
        """Convierte una fila del CSV en una Estacion."""
        return Estacion.from_dict(fila)

    def listar_ordenadas(self) -> list:
        """Devuelve las estaciones en el orden de la línea (por secuencia)."""
        return sorted(self.registros, key=clave_secuencia)

    def primera(self) -> Optional[Estacion]:
        """Primera estación de la línea, o None si no hay estaciones."""
        ordenadas = self.listar_ordenadas()
        return ordenadas[0] if len(ordenadas) > 0 else None

    def siguiente(self, estacion: Estacion) -> Optional[Estacion]:
        """Estación que sigue a la indicada, o None si era la última."""
        ordenadas = self.listar_ordenadas()
        for posicion in range(len(ordenadas)):
            if ordenadas[posicion].id_estacion == estacion.id_estacion:
                if posicion + 1 < len(ordenadas):
                    return ordenadas[posicion + 1]
                return None
        return None

    def cuello_de_botella(self) -> Optional[Estacion]:
        """Estación con el mayor tiempo estándar (cuello de botella estándar)."""
        mayor = None
        for estacion in self.registros:
            if mayor is None or estacion.tiempo_estandar_min > mayor.tiempo_estandar_min:
                mayor = estacion
        return mayor

    def tiempo_total_por_unidad(self) -> float:
        """Suma de los tiempos estándar de todas las estaciones (minutos por gabinete)."""
        total = 0.0
        for estacion in self.registros:
            total += estacion.tiempo_estandar_min
        return total

    def capacidad_por_turno(self, minutos_turno: float = 480) -> int:
        """Gabinetes que la línea puede terminar en un turno, limitada por el cuello de botella."""
        cuello = self.cuello_de_botella()
        if cuello is None:
            return 0
        return int(minutos_turno // cuello.tiempo_estandar_min)


class GestorListaMateriales(GestorBase):
    """Administra la lista de materiales (cuánta materia prima lleva cada producto)."""
    ENTIDAD = "componente"
    ATRIBUTO_ID = "clave"
    CAMPOS_CSV = ["id_producto", "id_material", "cantidad_por_unidad"]

    def __init__(self, ruta_archivo: str, productos: GestorProductos, materiales: GestorMateriales) -> None:
        """Recibe los gestores de los que depende y carga la lista existente."""
        self.productos = productos
        self.materiales = materiales
        super().__init__(ruta_archivo)
        productos.dependientes.append((self, "producto"))
        materiales.dependientes.append((self, "material"))

    def construir_registro(self, fila: dict) -> ComponenteLista:
        """Convierte una fila del CSV en un componente, resolviendo los ids a objetos.

        Raises:
            ValueError: Si el producto o el material de la fila no existen.
        """
        producto = self.productos.buscar(fila["id_producto"])
        if producto is None:
            raise ValueError(f"Producto inexistente: {fila['id_producto']}")
        material = self.materiales.buscar(fila["id_material"])
        if material is None:
            raise ValueError(f"Material inexistente: {fila['id_material']}")
        return ComponenteLista.from_dict(fila, producto, material)

    def crear(self, registro: ComponenteLista) -> None:
        """Agrega un componente solo si su producto y su material están registrados.

        Raises:
            ValueError: Si el producto o el material no existen, o si el componente ya existe.
        """
        if self.productos.buscar(registro.producto.id_producto) is None:
            raise ValueError(f"Producto inexistente: {registro.producto.id_producto}")
        if self.materiales.buscar(registro.material.id_material) is None:
            raise ValueError(f"Material inexistente: {registro.material.id_material}")
        super().crear(registro)

    def actualizar(self, id_registro: str, **cambios) -> bool:
        """Actualiza la cantidad por unidad de un componente.

        Raises:
            ValueError: Si se intenta cambiar otro campo.
        """
        for campo in cambios:
            if campo != "cantidad_por_unidad":
                raise ValueError("Solo se puede actualizar cantidad_por_unidad")
        return super().actualizar(id_registro, **cambios)

    def componentes_de(self, id_producto: str) -> list:
        """Componentes de la lista de materiales de un producto."""
        return [c for c in self.registros if c.producto.id_producto == id_producto]

    def requerimientos(self, id_producto: str, cantidad: int) -> list:
        """Materia prima total que requiere fabricar ``cantidad`` unidades del producto.

        Returns:
            list: tuplas (material, cantidad_total).
        """
        return [(c.material, round(c.cantidad_por_unidad * cantidad, 6))
                for c in self.componentes_de(id_producto)]

#Gestores de clientes, rutas y pedidos
class GestorClientes(GestorBase):
    """Administra los clientes con persistencia en un archivo CSV."""
    ENTIDAD = "cliente"
    ATRIBUTO_ID = "id_cliente"
    CAMPOS_CSV = ["id_cliente", "nombre", "ciudad", "telefono"]

    def construir_registro(self, fila: dict) -> Cliente:
        """Convierte una fila del CSV en un Cliente."""
        return Cliente.from_dict(fila)


class GestorRutas(GestorBase):
    """Administra las rutas con persistencia en un archivo CSV."""
    ENTIDAD = "ruta"
    ATRIBUTO_ID = "id_ruta"
    CAMPOS_CSV = ["id_ruta", "origen", "destino", "distancia_km", "tiempo_estimado_horas", "transportista"]

    def construir_registro(self, fila: dict) -> Ruta:
        """Convierte una fila del CSV en una Ruta (distancia y tiempo se convierten a número)."""
        return Ruta.from_dict(fila)


class GestorPedidos(GestorBase):
    """Administra los pedidos: CRUD, composición, cambio de estado y seguimiento.

    Attributes:
        clientes (GestorClientes): Gestor del que se obtienen los clientes.
        rutas (GestorRutas): Gestor del que se obtienen las rutas.
        productos (GestorProductos): Gestor del que se obtienen los productos.
        gestor_ordenes (GestorOrdenes | None): Lo asigna GestorOrdenes; permite aplicar las
            reglas que conectan al pedido con la producción.
    """
    ENTIDAD = "pedido"
    ATRIBUTO_ID = "id_pedido"
    CAMPOS_CSV = ["id_pedido", "id_cliente", "id_producto", "cantidad", "origen", "destino",
                  "fecha_pedido", "situacion", "id_ruta"]
    gestor_ordenes = None

    def __init__(self, ruta_archivo: str, clientes: GestorClientes, rutas: GestorRutas,
                 productos: GestorProductos) -> None:
        """Recibe los gestores de los que depende y carga los pedidos existentes."""
        self.clientes = clientes
        self.rutas = rutas
        self.productos = productos
        super().__init__(ruta_archivo)
        clientes.dependientes.append((self, "cliente"))
        rutas.dependientes.append((self, "ruta"))
        productos.dependientes.append((self, "producto"))

    def construir_registro(self, fila: dict) -> Pedido:
        """Convierte una fila del CSV en un Pedido, resolviendo los ids a objetos.

        Raises:
            ValueError: Si el cliente, el producto o la ruta de la fila no existen.
        """
        cliente = self.clientes.buscar(fila["id_cliente"])
        if cliente is None:
            raise ValueError(f"Cliente inexistente: {fila['id_cliente']}")
        producto = self.productos.buscar(fila["id_producto"])
        if producto is None:
            raise ValueError(f"Producto inexistente: {fila['id_producto']}")
        ruta = None
        id_ruta = (fila["id_ruta"] or "").strip()
        if id_ruta != "":
            ruta = self.rutas.buscar(id_ruta)
            if ruta is None:
                raise ValueError(f"Ruta inexistente: {id_ruta}")
        return Pedido.from_dict(fila, cliente, producto, ruta)

    def crear(self, registro: Pedido) -> None:
        """Agrega un pedido solo si su cliente, su producto (y su ruta, si la tiene) están registrados.

        Raises:
            ValueError: Si alguna referencia no existe o si el id_pedido ya existe.
        """
        if self.clientes.buscar(registro.cliente.id_cliente) is None:
            raise ValueError(f"Cliente inexistente: {registro.cliente.id_cliente}")
        if self.productos.buscar(registro.producto.id_producto) is None:
            raise ValueError(f"Producto inexistente: {registro.producto.id_producto}")
        if registro.ruta is not None and self.rutas.buscar(registro.ruta.id_ruta) is None:
            raise ValueError(f"Ruta inexistente: {registro.ruta.id_ruta}")
        super().crear(registro)

    def actualizar(self, id_registro: str, **cambios) -> bool:
        """Actualiza atributos del pedido, salvo estado, cliente, producto y ruta.

        Raises:
            ValueError: Si se intenta cambiar situacion, cliente, producto o ruta directamente.
        """
        for campo in ("situacion", "id_cliente", "id_producto", "id_ruta"):
            if campo in cambios:
                raise ValueError(f"{campo} no se modifica con actualizar; use cambiar_estado o asignar_ruta")
        return super().actualizar(id_registro, **cambios)

    def ordenes_del_pedido(self, id_pedido: str) -> list:
        """Órdenes de producción vinculadas al pedido (vacío si aún no se conecta el gestor de órdenes)."""
        if self.gestor_ordenes is None:
            return []
        return [o for o in self.gestor_ordenes.registros
                if o.pedido is not None and o.pedido.id_pedido == id_pedido]

    def cambiar_estado(self, id_pedido: str, nuevo: str) -> bool:
        """Cambia el estado de un pedido y persiste. Una transición inválida NO toca el archivo.

        Reglas de integración (cuando el gestor de órdenes está conectado):
        - Para pasar a "en_transito", el pedido debe tener al menos una orden de producción
          y todas sus órdenes no canceladas deben estar "terminada".
        - Para pasar a "cancelado", ninguna de sus órdenes puede estar "en_proceso" ni "terminada".

        Returns:
            bool: True si el pedido existía y cambió de estado; False si no se encontró.

        Raises:
            TransicionInvalidaError: Si la transición o las reglas de integración no se cumplen.
        """
        pedido = self.buscar(id_pedido)
        if pedido is None:
            return False
        if self.gestor_ordenes is not None and nuevo in ESTADOS_PEDIDO and pedido.puede_pasar_a(nuevo):
            ordenes = self.ordenes_del_pedido(id_pedido)
            if nuevo == "en_transito":
                activas = [o for o in ordenes if o.estado != "cancelada"]
                if len(activas) == 0:
                    raise TransicionInvalidaError("No se puede enviar el pedido: no tiene orden de producción")
                for orden in activas:
                    if orden.estado != "terminada":
                        raise TransicionInvalidaError(
                            f"No se puede enviar el pedido: la orden {orden.id_orden} está {orden.estado}")
                producido = 0
                for orden in activas:
                    producido += orden.cantidad
                if producido < pedido.cantidad:
                    raise TransicionInvalidaError(
                        f"No se puede enviar el pedido: las órdenes termnadas suman {producido} de {pedido.cantidad}")
            if nuevo == "cancelado":
                for orden in ordenes:
                    if orden.estado in ("en_proceso", "terminada"):
                        raise TransicionInvalidaError(
                            f"No se puede cancelar el pedido: la orden {orden.id_orden} ya está {orden.estado}")
        pedido.cambiar_estado(nuevo)
        self.guardar()
        return True

    def asignar_ruta(self, id_pedido: str, id_ruta: str) -> bool:
        """Asigna una ruta existente a un pedido pendiente y persiste.

        Returns:
            bool: True si se asignó; False si no se encontró el pedido.

        Raises:
            ValueError: Si la ruta no existe o el pedido ya no está pendiente.
        """
        pedido = self.buscar(id_pedido)
        if pedido is None:
            return False
        ruta = self.rutas.buscar(id_ruta)
        if ruta is None:
            raise ValueError(f"Ruta inexistente: {id_ruta}")
        pedido.asignar_ruta(ruta)
        self.guardar()
        return True

    def listar_por_estado(self, estado: str) -> list:
        """Pedidos cuyo estado coincide con el solicitado."""
        return [pedido for pedido in self.registros if pedido.situacion == estado]

    def consultar_seguimiento(self, id_pedido: str) -> Optional[dict]:
        """Estado del pedido, cliente, transportista (si hay ruta) y estado de sus órdenes.

        Returns:
            dict | None: los datos de seguimiento, o None si el pedido no existe.
        """
        pedido = self.buscar(id_pedido)
        if pedido is None:
            return None
        return {
            "id_pedido": pedido.id_pedido,
            "situacion": pedido.situacion,
            "cliente": pedido.cliente.nombre,
            "transportista": pedido.ruta.transportista if pedido.ruta is not None else None,
            "ordenes": [(o.id_orden, o.estado) for o in self.ordenes_del_pedido(id_pedido)],
        }

#Gestor de órdenes de producción: liberación (todo o nada), línea de ensamblaje y cancelación
class GestorOrdenes(GestorBase):
    """Administra las órdenes de producción y las conecta con pedidos e inventario.

    Attributes:
        pedidos (GestorPedidos): Pedidos a los que se pueden vincular las órdenes.
        productos (GestorProductos): Productos que se fabrican.
        estaciones (GestorEstaciones): Línea de ensamblaje.
        lista (GestorListaMateriales): Lista de materiales de cada producto.
        materiales (GestorMateriales): Inventario de materia prima.
    """
    ENTIDAD = "orden"
    ATRIBUTO_ID = "id_orden"
    CAMPOS_CSV = ["id_orden", "id_pedido", "id_producto", "cantidad", "fecha_orden",
                  "estado", "id_estacion_actual"]

    def __init__(self, ruta_archivo: str, pedidos: GestorPedidos, productos: GestorProductos,
                 estaciones: GestorEstaciones, lista: GestorListaMateriales,
                 materiales: GestorMateriales) -> None:
        """Recibe los gestores de los que depende, carga las órdenes y se conecta con los pedidos."""
        self.pedidos = pedidos
        self.productos = productos
        self.estaciones = estaciones
        self.lista = lista
        self.materiales = materiales
        super().__init__(ruta_archivo)
        pedidos.dependientes.append((self, "pedido"))
        productos.dependientes.append((self, "producto"))
        estaciones.dependientes.append((self, "estacion_actual"))
        pedidos.gestor_ordenes = self

    def construir_registro(self, fila: dict) -> OrdenProduccion:
        """Convierte una fila del CSV en una OrdenProduccion, resolviendo los ids a objetos.

        Raises:
            ValueError: Si el pedido, el producto o la estación de la fila no existen.
        """
        pedido = None
        id_pedido = (fila["id_pedido"] or "").strip()
        if id_pedido != "":
            pedido = self.pedidos.buscar(id_pedido)
            if pedido is None:
                raise ValueError(f"Pedido inexistente: {id_pedido}")
        producto = self.productos.buscar(fila["id_producto"])
        if producto is None:
            raise ValueError(f"Producto inexistente: {fila['id_producto']}")
        estacion = None
        id_estacion = (fila["id_estacion_actual"] or "").strip()
        if id_estacion != "":
            estacion = self.estaciones.buscar(id_estacion)
            if estacion is None:
                raise ValueError(f"Estación inexistente: {id_estacion}")
        return OrdenProduccion.from_dict(fila, pedido, producto, estacion)

    def crear(self, registro: OrdenProduccion) -> None:
        """Agrega una orden pendiente solo si su pedido (si lo tiene) y su producto están registrados.

        Raises:
            ValueError: Si alguna referencia no existe, el id ya existe o la orden no nace pendiente.
        """
        if registro.estado != "pendiente":
            raise ValueError("Una orden nueva debe crearse en estado pendiente")
        if registro.pedido is not None and self.pedidos.buscar(registro.pedido.id_pedido) is None:
            raise ValueError(f"Pedido inexistente: {registro.pedido.id_pedido}")
        if self.productos.buscar(registro.producto.id_producto) is None:
            raise ValueError(f"Producto inexistente: {registro.producto.id_producto}")
        super().crear(registro)

    def actualizar(self, id_registro: str, **cambios) -> bool:
        """Actualiza cantidad o fecha de una orden pendiente.

        Raises:
            ValueError: Si se intenta cambiar otro campo o la orden ya no está pendiente.
        """
        for campo in cambios:
            if campo not in ("cantidad", "fecha_orden"):
                raise ValueError("Solo se puede actualizar cantidad o fecha_orden")
        orden = self.buscar(id_registro)
        if orden is not None and orden.estado != "pendiente":
            raise ValueError(f"Solo se actualiza una orden pendiente, no una {orden.estado}")
        return super().actualizar(id_registro, **cambios)

    def eliminar(self, id_registro: str) -> bool:
        """Elimina una orden pendiente o cancelada.

        Raises:
            ValueError: Si la orden ya fue liberada (descontó materia prima) o está en producción.
        """
        orden = self.buscar(id_registro)
        if orden is not None and orden.estado not in ("pendiente", "cancelada"):
            raise ValueError(f"No se elimina una orden {orden.estado}; cancélela primero si aplica")
        return super().eliminar(id_registro)

    def ordenes_por_estado(self, estado: str) -> list:
        """Órdenes cuyo estado coincide con el solicitado."""
        return [orden for orden in self.registros if orden.estado == estado]

    def requerimientos_de(self, id_orden: str) -> list:
        """Materia prima total que requiere la orden, según la lista de materiales."""
        orden = self.buscar(id_orden)
        if orden is None:
            return []
        return self.lista.requerimientos(orden.producto.id_producto, orden.cantidad)

    def liberar_orden(self, id_orden: str) -> bool:
        """Libera la orden (pendiente -> validada) y descuenta la materia prima: TODO O NADA.

        Primero se verifica que alcance TODA la materia prima; solo si alcanza, se descuenta
        de todos los materiales. Si falta cualquiera, no se descuenta nada y la orden sigue pendiente.

        Returns:
            bool: True si se liberó; False si la orden no existe.

        Raises:
            TransicionInvalidaError: Si la orden no está pendiente.
            ValueError: Si el producto no tiene lista de materiales.
            InventarioInsuficienteError: Si falta materia prima (indica cuál).
        """
        orden = self.buscar(id_orden)
        if orden is None:
            return False
        if not orden.puede_pasar_a("validada"):
            raise TransicionInvalidaError(f"No se puede liberar una orden {orden.estado}")
        requerimientos = self.requerimientos_de(id_orden)
        if len(requerimientos) == 0:
            raise ValueError(f"El producto {orden.producto.id_producto} no tiene lista de materiales")
        faltantes = []
        for material, total in requerimientos:
            if not material.hay_existencia(total):
                faltantes.append(f"{material.id_material} (se requieren {sin_decimales(total)} y hay {sin_decimales(material.inventario_actual)} {material.unidad})")
        if len(faltantes) > 0:
            raise InventarioInsuficienteError("Falta materia prima: " + "; ".join(faltantes))
        for material, total in requerimientos:
            material.inventario_actual = round(material.inventario_actual - total, 6)
        orden.cambiar_estado("validada")
        self.materiales.guardar()
        self.guardar()
        return True

    def iniciar_produccion(self, id_orden: str) -> bool:
        """Inicia la producción (validada -> en_proceso) en la primera estación de la línea.

        Returns:
            bool: True si se inició; False si la orden no existe.

        Raises:
            TransicionInvalidaError: Si la orden no está validada.
            ValueError: Si no hay estaciones registradas.
        """
        orden = self.buscar(id_orden)
        if orden is None:
            return False
        primera = self.estaciones.primera()
        if primera is None:
            raise ValueError("No hay estaciones registradas en la línea de ensamblaje")
        orden.cambiar_estado("en_proceso", primera)
        self.guardar()
        return True

    def avanzar_estacion(self, id_orden: str) -> bool:
        """Mueve la orden a la siguiente estación; al salir de la última queda "terminada".

        Returns:
            bool: True si avanzó; False si la orden no existe.

        Raises:
            TransicionInvalidaError: Si la orden no está en_proceso.
        """
        orden = self.buscar(id_orden)
        if orden is None:
            return False
        if orden.estado != "en_proceso":
            raise TransicionInvalidaError(f"Solo avanza una orden en_proceso, no una {orden.estado}")
        siguiente = self.estaciones.siguiente(orden.estacion_actual)
        if siguiente is None:
            orden.cambiar_estado("terminada")
        else:
            orden.estacion_actual = siguiente
        self.guardar()
        return True

    def cancelar_orden(self, id_orden: str) -> bool:
        """Cancela la orden (solo antes de entrar a producción). Si estaba validada, reintegra la materia prima.

        Returns:
            bool: True si se canceló; False si la orden no existe.

        Raises:
            TransicionInvalidaError: Si la orden está en_proceso, terminada o ya cancelada.
        """
        orden = self.buscar(id_orden)
        if orden is None:
            return False
        if not orden.puede_pasar_a("cancelada"):
            raise TransicionInvalidaError(f"No se puede cancelar una orden {orden.estado}")
        reintegrar = orden.estado == "validada"
        if reintegrar:
            for material, total in self.requerimientos_de(id_orden):
                material.inventario_actual = round(material.inventario_actual + total, 6)
        orden.cambiar_estado("cancelada")
        if reintegrar:
            self.materiales.guardar()
        self.guardar()
        return True

#Limpieza de UNA fila del lote (función pura, sin archivos)
CAMPOS_LOTE = ["id_pedido", "id_cliente", "id_producto", "cantidad", "origen", "destino",
               "fecha_pedido", "situacion", "id_ruta"]


class FilaInvalidaError(Exception):
    """La fila no se puede aprovechar. El mensaje de la excepción es el MOTIVO del rechazo."""


def limpiar_ciudad(texto: str) -> str:
    """Capitaliza la ciudad, elimina espacios extra y comprueba que esté en la cobertura."""
    ciudad = " ".join(texto.split()).title()
    if ciudad == "Guanajuato":
        ciudad = "Guanajuato Capital"
    if ciudad not in CIUDADES_COBERTURA:
        raise FilaInvalidaError("Ciudad fuera de cobertura permitida")
    return ciudad


def limpiar_fila(fila: dict) -> dict:
    """Normaliza una fila del lote y la valida. Devuelve la fila limpia o lanza FilaInvalidaError.

    Limpieza: ids sin espacios y en mayúsculas; ciudades con su nombre oficial;
    estado en minúsculas (vacío = "pendiente").
    """
    if None in fila or None in fila.values():
        raise FilaInvalidaError("Fila incompleta o con columnas de más")

    id_pedido = fila["id_pedido"].strip().upper()
    id_cliente = fila["id_cliente"].strip().upper()
    id_producto = fila["id_producto"].strip().upper()
    cantidad_texto = fila["cantidad"].strip()
    fecha = fila["fecha_pedido"].strip()
    situacion = fila["situacion"].strip().lower() or "pendiente"
    id_ruta = fila["id_ruta"].strip().upper()

    if id_pedido == "":
        raise FilaInvalidaError("Id de pedido vacío")
    if id_cliente == "":
        raise FilaInvalidaError("Cliente no encontrado o clave vacía")
    try:
        cantidad = int(cantidad_texto)
    except ValueError:
        raise FilaInvalidaError("Cantidad inválida (debe ser > 0)")
    if cantidad <= 0:
        raise FilaInvalidaError("Cantidad inválida (debe ser > 0)")
    origen = limpiar_ciudad(fila["origen"])
    destino = limpiar_ciudad(fila["destino"])
    if id_producto == "":
        raise FilaInvalidaError("Producto no encontrado o clave vacía")
    try:
        validar_fecha(fecha, "fecha_pedido")
    except ValueError:
        raise FilaInvalidaError("Fecha inválida (use AAAA-MM-DD)")
    if situacion not in ESTADOS_PEDIDO:
        raise FilaInvalidaError(f"Estado inválido: {situacion!r}")
    if situacion != "pendiente":
        raise FilaInvalidaError("Un pedido nuevo solo puede cargarse como pendiente")

    return {"id_pedido": id_pedido, "id_cliente": id_cliente, "id_producto": id_producto,
            "cantidad": cantidad, "origen": origen, "destino": destino,
            "fecha_pedido": fecha, "situacion": situacion, "id_ruta": id_ruta}

#Carga por lote en el gestor de pedidos, con reporte de rechazos
class GestorPedidos(GestorPedidos):
    """Extiende GestorPedidos con la carga por lote."""

    def cargar_lote(self, ruta_lote: str, ruta_rechazos: Optional[str] = None) -> dict:
        """Procesa un CSV por lote: limpia cada fila, acepta las válidas y reporta las rechazadas.

        Una fila mala NO detiene el lote. Se rechaza una fila si no pasa la limpieza, si su
        id_pedido ya existe (en el gestor o antes, dentro del mismo lote) o si su cliente,
        producto o ruta no existen. Si ``ruta_rechazos`` se indica, los rechazos se escriben en ese CSV.

        Args:
            ruta_lote: Ruta del CSV con los pedidos a cargar.
            ruta_rechazos: Ruta del CSV donde se escribe el reporte de rechazos (opcional).

        Returns:
            dict: con las llaves leidas, aceptadas y rechazadas (lista de rechazos).

        Raises:
            FileNotFoundError: Si el archivo del lote no existe.
            ValueError: Si el archivo está vacío o le faltan columnas (detiene todo el lote).
        """
        #utf-8-sig acepta también los archivos guardados desde Excel
        with open(ruta_lote, "r", encoding="utf-8-sig", newline="") as archivo:
            lector = csv.DictReader(archivo)
            if lector.fieldnames is None:
                raise ValueError("Estructura de archivo incorrecta: archivo vacío")
            faltantes = [c for c in CAMPOS_LOTE if c not in lector.fieldnames]
            if faltantes:
                raise ValueError(f"Estructura de archivo incorrecta: faltan las columnas {faltantes}")
            filas = []
            for fila in lector:
                filas.append((lector.line_num, fila))
        if len(filas) == 0:
            raise ValueError("Archivo vacío: el lote no contiene filas de datos")

        reporte = {"leidas": 0, "aceptadas": 0, "rechazadas": []}
        ids_vistos = []
        nuevos = []
        for numero_fila, fila in filas:
            reporte["leidas"] += 1
            try:
                limpia = limpiar_fila(fila)
                id_pedido = limpia["id_pedido"]
                if id_pedido in ids_vistos or self.buscar(id_pedido) is not None:
                    raise FilaInvalidaError(f"Id de pedido duplicado: {id_pedido}")
                cliente = self.clientes.buscar(limpia["id_cliente"])
                if cliente is None:
                    raise FilaInvalidaError("Cliente no encontrado o clave vacía")
                producto = self.productos.buscar(limpia["id_producto"])
                if producto is None:
                    raise FilaInvalidaError("Producto no encontrado o clave vacía")
                ruta = None
                if limpia["id_ruta"] != "":
                    ruta = self.rutas.buscar(limpia["id_ruta"])
                    if ruta is None:
                        raise FilaInvalidaError(f"Ruta no encontrada: {limpia['id_ruta']}")
                pedido = Pedido(id_pedido, cliente, producto, limpia["cantidad"], limpia["origen"],
                                limpia["destino"], limpia["fecha_pedido"], limpia["situacion"], ruta)
            except (FilaInvalidaError, ValueError) as error:
                identificador = (fila.get("id_pedido") or "").strip()
                reporte["rechazadas"].append({"numero_fila": numero_fila,
                                              "identificador": identificador,
                                              "motivo": str(error)})
                continue
            ids_vistos.append(id_pedido)
            nuevos.append(pedido)

        self.registros.extend(nuevos)
        reporte["aceptadas"] = len(nuevos)
        if len(nuevos) > 0:
            self.guardar()
        if ruta_rechazos is not None:
            self.escribir_rechazos(ruta_rechazos, reporte["rechazadas"])
        return reporte

    def escribir_rechazos(self, ruta: str, rechazos: list) -> None:
        """Escribe el reporte de filas rechazadas en un CSV."""
        with open(ruta, "w", encoding="utf-8", newline="") as archivo:
            escritor = csv.DictWriter(archivo, fieldnames=["numero_fila", "identificador", "motivo"])
            escritor.writeheader()
            for rechazo in rechazos:
                escritor.writerow(rechazo)
