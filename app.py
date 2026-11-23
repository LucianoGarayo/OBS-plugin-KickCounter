import copy
import datetime
import hmac
import json
import logging
import os
import re
import signal
import socket
import sys
import threading
import time
import traceback
import uuid
import webbrowser
from logging.handlers import RotatingFileHandler
from urllib.parse import quote
from urllib.request import Request, urlopen

import websocket
from flask import Flask, Response, jsonify, render_template, request
from flask_socketio import SocketIO, emit
from PIL import Image, ImageDraw
from pystray import Icon, Menu, MenuItem

# -------------------------------------------------
# Rutas base (funciona tanto con Python como con PyInstaller)
# -------------------------------------------------
ES_CONGELADO = getattr(sys, "frozen", False)

if ES_CONGELADO:
    directorio_base = os.path.dirname(sys.executable)
    directorio_recursos = getattr(sys, "_MEIPASS", directorio_base)
else:
    directorio_base = os.path.dirname(os.path.abspath(__file__))
    directorio_recursos = directorio_base

ruta_config = os.path.join(directorio_base, "config.json")
ruta_config_incluida = os.path.join(directorio_recursos, "config.json")
ruta_config_ejemplo = os.path.join(directorio_recursos, "config.example.json")
ruta_templates = os.path.join(directorio_recursos, "templates")
ruta_contador = os.path.join(directorio_base, "contador.txt")
ruta_perfiles = os.path.join(directorio_base, "perfiles.json")
ruta_log = os.path.join(directorio_base, "contador.log")
ruta_copias = os.path.join(directorio_base, "copias")

# En un .exe de PyInstaller con --noconsole, stdout/stderr son None.
# Los redirigimos a devnull para que ninguna librería falle al escribir.
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")

# -------------------------------------------------
# Logging (archivo rotativo en vez de ocultar errores)
# -------------------------------------------------
log = logging.getLogger("contador_kick")
_log_configurado = False


def configurar_logging():
    global _log_configurado
    if _log_configurado:
        return

    log.setLevel(logging.INFO)
    formato = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S"
    )

    try:
        archivo = RotatingFileHandler(
            ruta_log, maxBytes=1_000_000, backupCount=3, encoding="utf-8"
        )
        archivo.setFormatter(formato)
        log.addHandler(archivo)
    except OSError:
        pass

    if not ES_CONGELADO:
        consola = logging.StreamHandler()
        consola.setFormatter(formato)
        log.addHandler(consola)

    _log_configurado = True


# -------------------------------------------------
# Configuración
# -------------------------------------------------
class ConfigError(Exception):
    pass


CONFIG_POR_DEFECTO = {
    "chatroom_id": None,
    "channel": "",
    "usuarios_permitidos": [],
    "host": "127.0.0.1",
    "puerto": 5000,
    "api_token": "",
    "permitir_negativos": True,
    "max_cambio": 100000,
    "perfil_inicial": "Principal",
    "mostrar_perfil": False,
    "asistente_completado": True,
    "overlay": {
        "color": "#ffffff",
        "contorno": "#000000",
        "font_size": 120,
        "font_family": "Arial Black",
        "prefijo": "",
        "sufijo": "",
        "separador_miles": True,
        "animacion": True,
        "horizontal": "left",
        "vertical": "top",
        "fondo": "transparent",
    },
    "hotkeys": {
        "activo": False,
        "sumar": "<ctrl>+<alt>+up",
        "restar": "<ctrl>+<alt>+down",
        "reset": "<ctrl>+<alt>+0",
        "cantidad": 1,
    },
    "obs": {
        "activo": False,
        "host": "127.0.0.1",
        "puerto": 4455,
        "password": "",
        "escena": "",
        "fuente": "Contador Kick",
        "ancho": 1920,
        "alto": 1080,
    },
    "copias": {
        "maximo": 20,
    },
}

PATRON_COLOR = re.compile(
    r"^(#[0-9a-fA-F]{3,8}|rgba?\(\s*[0-9.,%\s]+\)|hsla?\(\s*[0-9.,%\s]+\)|transparent|[a-zA-Z]+)$"
)


def _entero(valor, defecto, minimo=None, maximo=None):
    if isinstance(valor, bool):
        return defecto
    try:
        numero = int(valor)
    except (TypeError, ValueError):
        return defecto
    if minimo is not None and numero < minimo:
        numero = minimo
    if maximo is not None and numero > maximo:
        numero = maximo
    return numero


def _booleano(valor, defecto):
    if isinstance(valor, bool):
        return valor
    if isinstance(valor, (int, float)):
        return bool(valor)
    if isinstance(valor, str):
        texto = valor.strip().lower()
        if texto in ("1", "true", "si", "sí", "yes", "on"):
            return True
        if texto in ("0", "false", "no", "off"):
            return False
    return defecto


def _texto(valor, defecto="", maximo=200):
    if valor is None:
        return defecto
    return str(valor)[:maximo]


def _color_valido(valor):
    if valor is None:
        return False
    return bool(PATRON_COLOR.match(str(valor).strip()))


def _normalizar_nombre_perfil(nombre):
    texto = re.sub(r"\s+", " ", str(nombre or "").strip())
    return texto[:40]


def _normalizar_overlay(datos):
    base = copy.deepcopy(CONFIG_POR_DEFECTO["overlay"])
    if not isinstance(datos, dict):
        return base

    for clave in ("color", "contorno", "fondo"):
        if _color_valido(datos.get(clave)):
            base[clave] = str(datos[clave]).strip()

    base["font_size"] = _entero(datos.get("font_size"), base["font_size"], 8, 1000)

    familia = _texto(datos.get("font_family"), base["font_family"], 100).strip()
    if familia:
        base["font_family"] = familia

    base["prefijo"] = _texto(datos.get("prefijo"), base["prefijo"], 50)
    base["sufijo"] = _texto(datos.get("sufijo"), base["sufijo"], 50)
    base["separador_miles"] = _booleano(
        datos.get("separador_miles"), base["separador_miles"]
    )
    base["animacion"] = _booleano(datos.get("animacion"), base["animacion"])

    horizontal = str(datos.get("horizontal") or "").strip().lower()
    if horizontal in ("left", "center", "right"):
        base["horizontal"] = horizontal

    vertical = str(datos.get("vertical") or "").strip().lower()
    if vertical in ("top", "middle", "bottom"):
        base["vertical"] = vertical

    return base


def _normalizar_hotkeys(datos):
    base = copy.deepcopy(CONFIG_POR_DEFECTO["hotkeys"])
    if not isinstance(datos, dict):
        return base

    base["activo"] = _booleano(datos.get("activo"), base["activo"])
    for clave in ("sumar", "restar", "reset"):
        base[clave] = _texto(datos.get(clave), base[clave], 80).strip()
    base["cantidad"] = _entero(datos.get("cantidad"), base["cantidad"], 1, 100000)
    return base


def _normalizar_obs(datos):
    base = copy.deepcopy(CONFIG_POR_DEFECTO["obs"])
    if not isinstance(datos, dict):
        return base

    base["activo"] = _booleano(datos.get("activo"), base["activo"])
    base["host"] = (
        _texto(datos.get("host"), base["host"], 200).strip() or base["host"]
    )
    base["puerto"] = _entero(datos.get("puerto"), base["puerto"], 1, 65535)
    base["password"] = _texto(datos.get("password"), base["password"], 200)
    base["escena"] = _texto(datos.get("escena"), "", 100).strip()
    base["fuente"] = (
        _texto(datos.get("fuente"), base["fuente"], 100).strip() or base["fuente"]
    )
    base["ancho"] = _entero(datos.get("ancho"), base["ancho"], 16, 7680)
    base["alto"] = _entero(datos.get("alto"), base["alto"], 16, 4320)
    return base


def _normalizar_copias(datos):
    base = copy.deepcopy(CONFIG_POR_DEFECTO["copias"])
    if not isinstance(datos, dict):
        return base
    base["maximo"] = _entero(datos.get("maximo"), base["maximo"], 1, 200)
    return base


def resolver_chatroom_id(canal):
    """Obtiene el chatroom_id de Kick a partir del nombre del canal."""
    url = "https://kick.com/api/v2/channels/" + quote(canal)
    log.info("Resolviendo chatroom del canal '%s'...", canal)

    peticion = Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0 Safari/537.36"
            ),
            "Accept": "application/json",
            "Referer": "https://kick.com/",
        },
    )

    try:
        with urlopen(peticion, timeout=15) as respuesta:
            datos = json.loads(respuesta.read().decode("utf-8"))
    except Exception as error:
        raise ConfigError(
            "No se pudo resolver el canal '%s': %s\n"
            "Verificá el nombre del canal o ingresá 'chatroom_id' manualmente "
            "en config.json." % (canal, error)
        )

    chatroom = datos.get("chatroom") or {}
    chatroom_id = _entero(chatroom.get("id"), None)
    if not chatroom_id:
        raise ConfigError(
            "La respuesta de Kick no incluyó un chatroom_id para '%s'. "
            "Ingresalo manualmente en config.json." % canal
        )

    log.info("Chatroom resuelto para '%s': %s", canal, chatroom_id)
    return chatroom_id


def _normalizar_config_datos(datos, resolver_canal=False):
    """Convierte un diccionario de config.json en una configuración válida.

    Devuelve ``(config, aviso)``. Si el canal no se puede resolver, la
    configuración se conserva con el chat desactivado y se devuelve el aviso
    para mostrarlo en la interfaz.
    """
    if not isinstance(datos, dict):
        raise ConfigError("config.json debe contener un objeto JSON.")

    config = copy.deepcopy(CONFIG_POR_DEFECTO)

    usuarios = datos.get("usuarios_permitidos", [])
    if not isinstance(usuarios, list):
        raise ConfigError("'usuarios_permitidos' debe ser una lista de nombres.")
    config["usuarios_permitidos"] = [
        str(usuario).strip().lower() for usuario in usuarios if str(usuario).strip()
    ]

    chatroom_id = None
    if datos.get("chatroom_id") not in (None, ""):
        chatroom_id = _entero(datos.get("chatroom_id"), 0)
        if chatroom_id <= 0:
            chatroom_id = None

    canal = str(datos.get("channel") or "").strip().lstrip("@")
    aviso = ""
    if not chatroom_id and canal and resolver_canal:
        try:
            chatroom_id = resolver_chatroom_id(canal)
        except ConfigError as error:
            aviso = str(error)
            log.warning("%s", aviso)

    config["chatroom_id"] = chatroom_id
    config["channel"] = canal
    config["host"] = str(datos.get("host") or "127.0.0.1").strip()
    config["puerto"] = _entero(datos.get("puerto"), 5000, 1, 65535)
    config["api_token"] = str(datos.get("api_token") or "").strip()
    config["permitir_negativos"] = _booleano(
        datos.get("permitir_negativos"), True
    )
    config["max_cambio"] = _entero(datos.get("max_cambio"), 100000, 1)
    config["perfil_inicial"] = (
        _normalizar_nombre_perfil(datos.get("perfil_inicial")) or "Principal"
    )
    config["mostrar_perfil"] = _booleano(datos.get("mostrar_perfil"), False)
    config["asistente_completado"] = _booleano(
        datos.get("asistente_completado"),
        CONFIG_POR_DEFECTO["asistente_completado"],
    )
    config["overlay"] = _normalizar_overlay(datos.get("overlay"))
    config["hotkeys"] = _normalizar_hotkeys(datos.get("hotkeys"))
    config["obs"] = _normalizar_obs(datos.get("obs"))
    config["copias"] = _normalizar_copias(datos.get("copias"))
    config["chat_activo"] = bool(chatroom_id)

    return config, aviso


def _ruta_config_disponible():
    """Devuelve el primer archivo de configuración que exista, o None."""
    for ruta in (ruta_config, ruta_config_incluida, ruta_config_ejemplo):
        if os.path.exists(ruta):
            return ruta
    return None


def cargar_config():
    ruta = _ruta_config_disponible()
    if ruta is None:
        if ES_CONGELADO:
            raise ConfigError(
                "No se encontró config.json junto al ejecutable.\n"
                "Copiá config.json al lado del programa."
            )
        log.warning(
            "No se encontró config.json ni config.example.json; "
            "se usan los valores por defecto."
        )
        config, _ = _normalizar_config_datos({})
        return config

    try:
        with open(ruta, "r", encoding="utf-8") as archivo:
            datos = json.load(archivo)
    except json.JSONDecodeError as error:
        raise ConfigError("El archivo config.json tiene un error de formato: %s" % error)
    except OSError as error:
        raise ConfigError("No se pudo leer config.json: %s" % error)

    config, _ = _normalizar_config_datos(datos, resolver_canal=True)

    if not config["usuarios_permitidos"]:
        log.warning(
            "No hay usuarios permitidos; se ignorarán todos los comandos del chat."
        )
    if not config["chat_activo"]:
        log.warning(
            "El chat está desactivado: configurá 'channel' o 'chatroom_id'."
        )

    return config


def _config_serializable(config):
    return {
        "chatroom_id": config.get("chatroom_id"),
        "channel": config.get("channel") or "",
        "usuarios_permitidos": list(config.get("usuarios_permitidos") or []),
        "host": config.get("host") or "127.0.0.1",
        "puerto": int(config.get("puerto") or 5000),
        "api_token": config.get("api_token") or "",
        "permitir_negativos": bool(config.get("permitir_negativos", True)),
        "max_cambio": int(config.get("max_cambio") or 100000),
        "perfil_inicial": config.get("perfil_inicial") or "Principal",
        "mostrar_perfil": bool(config.get("mostrar_perfil", False)),
        "asistente_completado": bool(config.get("asistente_completado", True)),
        "overlay": copy.deepcopy(config.get("overlay") or {}),
        "hotkeys": copy.deepcopy(config.get("hotkeys") or {}),
        "obs": copy.deepcopy(config.get("obs") or {}),
        "copias": copy.deepcopy(config.get("copias") or {}),
    }


def guardar_config(config):
    """Escribe config.json de forma atómica junto al ejecutable."""
    datos = _config_serializable(config)
    try:
        os.makedirs(os.path.dirname(ruta_config) or ".", exist_ok=True)
        temporal = ruta_config + ".tmp"
        with open(temporal, "w", encoding="utf-8") as archivo:
            json.dump(datos, archivo, ensure_ascii=False, indent=4)
            archivo.flush()
            os.fsync(archivo.fileno())
        os.replace(temporal, ruta_config)
        return True
    except OSError:
        log.exception("No se pudo guardar la configuración en %s", ruta_config)
        return False


def mostrar_error(mensaje):
    log.error(mensaje)
    try:
        with open(
            os.path.join(directorio_base, "error_config.txt"), "w", encoding="utf-8"
        ) as archivo:
            archivo.write(mensaje + "\n")
    except OSError:
        pass

    if os.name == "nt":
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(0, mensaje, "Contador Kick", 0x10)
        except Exception:
            log.exception("No se pudo mostrar el cuadro de error")


# -------------------------------------------------
# Estado del contador y perfiles de juego
# -------------------------------------------------
def cargar_contador():
    try:
        with open(ruta_contador, "r", encoding="utf-8") as archivo:
            return int(archivo.read().strip())
    except (FileNotFoundError, ValueError, OSError):
        return 0


def guardar_contador(valor):
    """Guarda el contador de forma atómica para evitar archivos corruptos."""
    try:
        temporal = ruta_contador + ".tmp"
        with open(temporal, "w", encoding="utf-8") as archivo:
            archivo.write(str(valor))
            archivo.flush()
            os.fsync(archivo.fileno())
        os.replace(temporal, ruta_contador)
    except OSError:
        log.exception("No se pudo guardar el contador en %s", ruta_contador)


app = Flask(__name__, template_folder=ruta_templates)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

CONFIG = copy.deepcopy(CONFIG_POR_DEFECTO)
contador = 0
perfiles = {}
perfil_activo = ""
estado_lock = threading.RLock()
evento_detener = threading.Event()
evento_reconectar_chat = threading.Event()
ws_actual = None
ws_lock = threading.Lock()
icono_global = None
ventana_escritorio = None
gestor_hotkeys = None
gestor_obs = None
estado_hotkeys = {
    "activo": False,
    "mensaje": "Desactivados",
    "combinaciones": {},
}
HOST = "127.0.0.1"
PUERTO = 5000
URL_LOCAL = "http://127.0.0.1:5000"


def refrescar_menu():
    icono = icono_global
    if icono is not None:
        try:
            icono.update_menu()
        except Exception:
            pass


def _resolver_perfil(nombre, disponibles=None):
    """Busca un perfil sin distinguir mayúsculas/minúsculas."""
    if disponibles is None:
        disponibles = perfiles

    buscado = _normalizar_nombre_perfil(nombre)
    if not buscado:
        return None

    if buscado in disponibles:
        return buscado

    clave = buscado.casefold()
    for existente in disponibles:
        if existente.casefold() == clave:
            return existente
    return None


def _serializar_perfiles():
    return {
        "activo": perfil_activo,
        "perfiles": {
            nombre: {"contador": datos["contador"]}
            for nombre, datos in perfiles.items()
        },
    }


def guardar_perfiles():
    with estado_lock:
        datos = _serializar_perfiles()

        try:
            temporal = ruta_perfiles + ".tmp"
            with open(temporal, "w", encoding="utf-8") as archivo:
                json.dump(datos, archivo, ensure_ascii=False, indent=2)
                archivo.flush()
                os.fsync(archivo.fileno())
            os.replace(temporal, ruta_perfiles)
        except OSError:
            log.exception(
                "No se pudieron guardar los perfiles en %s", ruta_perfiles
            )


def cargar_perfiles():
    """Carga perfiles.json. Si no existe, migra el contador.txt actual."""
    global perfiles, perfil_activo, contador

    if os.path.exists(ruta_perfiles):
        try:
            with open(ruta_perfiles, "r", encoding="utf-8") as archivo:
                datos = json.load(archivo)

            if not isinstance(datos, dict):
                raise ValueError("El archivo no contiene un objeto JSON.")

            crudos = datos.get("perfiles")
            if not isinstance(crudos, dict) or not crudos:
                raise ValueError("No hay perfiles definidos.")

            cargados = {}
            for nombre, info in crudos.items():
                nombre = _normalizar_nombre_perfil(nombre)
                if not nombre:
                    continue
                if _resolver_perfil(nombre, cargados) is not None:
                    log.warning("Perfil duplicado ignorado: %s", nombre)
                    continue

                if isinstance(info, dict):
                    valor = _entero(info.get("contador"), 0)
                else:
                    valor = _entero(info, 0)

                cargados[nombre] = {"contador": valor}

            if not cargados:
                raise ValueError("No hay perfiles válidos.")

            activo = _resolver_perfil(datos.get("activo"), cargados)
            if activo is None:
                activo = next(iter(cargados))
                log.warning(
                    "El perfil activo guardado no existe; se usa '%s'.", activo
                )

            with estado_lock:
                perfiles = cargados
                perfil_activo = activo
                contador = perfiles[activo]["contador"]

            log.info(
                "Perfiles cargados: %s (activo: %s)",
                ", ".join(perfiles),
                perfil_activo,
            )
            guardar_contador(contador)
            return
        except Exception:
            log.exception("No se pudo leer perfiles.json; se creará uno nuevo.")
            try:
                os.replace(ruta_perfiles, ruta_perfiles + ".bak")
            except OSError:
                pass

    # Migración desde contador.txt (o primer arranque)
    nombre = _normalizar_nombre_perfil(CONFIG.get("perfil_inicial")) or "Principal"
    valor = cargar_contador()

    with estado_lock:
        perfiles = {nombre: {"contador": valor}}
        perfil_activo = nombre
        contador = valor

    guardar_perfiles()
    guardar_contador(valor)
    log.info("Perfil inicial '%s' creado con contador %s.", nombre, valor)


def listar_perfiles():
    with estado_lock:
        return [
            {
                "nombre": nombre,
                "contador": datos["contador"],
                "activo": nombre == perfil_activo,
            }
            for nombre, datos in perfiles.items()
        ]


def resumen_perfiles():
    with estado_lock:
        return {
            "activo": perfil_activo,
            "perfiles": [
                {
                    "nombre": nombre,
                    "contador": datos["contador"],
                    "activo": nombre == perfil_activo,
                }
                for nombre, datos in perfiles.items()
            ],
        }


def perfil_actual():
    with estado_lock:
        return perfil_activo


@socketio.on("connect")
def al_conectar():
    """Envía el estado actual a cada cliente que se conecta o reconecta."""
    emit(
        "actualizar",
        {"valor": obtener_contador(), "perfil": perfil_actual()},
    )


def crear_perfil(nombre, contador_inicial=0, activar=False):
    global perfil_activo, contador

    nombre = _normalizar_nombre_perfil(nombre)
    if not nombre:
        raise ValueError("El nombre del perfil no puede estar vacío.")

    with estado_lock:
        if _resolver_perfil(nombre) is not None:
            raise ValueError("Ya existe un perfil con el nombre '%s'." % nombre)

        valor = _entero(contador_inicial, 0)
        perfiles[nombre] = {"contador": valor}

        debe_activar = activar or not perfil_activo
        if debe_activar:
            perfil_activo = nombre
            contador = valor
            guardar_contador(contador)

        guardar_perfiles()
        activo = perfil_activo if debe_activar else None
        valor_actual = contador

    log.info("Perfil '%s' creado con contador %s.", nombre, valor)

    if activo is not None:
        socketio.emit("actualizar", {"valor": valor_actual, "perfil": activo})

    refrescar_menu()
    return nombre


def cambiar_perfil(nombre):
    global perfil_activo, contador

    with estado_lock:
        real = _resolver_perfil(nombre)
        if real is None:
            return False
        if real == perfil_activo:
            return True

        perfil_activo = real
        contador = perfiles[real]["contador"]
        guardar_perfiles()
        guardar_contador(contador)
        activo = perfil_activo
        valor = contador

    log.info("Perfil activo: '%s' (contador %s).", activo, valor)
    socketio.emit("actualizar", {"valor": valor, "perfil": activo})
    refrescar_menu()
    return True


def renombrar_perfil(nombre, nuevo_nombre):
    global perfil_activo

    nuevo_nombre = _normalizar_nombre_perfil(nuevo_nombre)
    if not nuevo_nombre:
        raise ValueError("El nombre nuevo no puede estar vacío.")

    with estado_lock:
        real = _resolver_perfil(nombre)
        if real is None:
            raise ValueError("No existe el perfil '%s'." % nombre)

        if nuevo_nombre == real:
            return real

        existente = _resolver_perfil(nuevo_nombre)
        if existente is not None and existente != real:
            raise ValueError("Ya existe un perfil con el nombre '%s'." % nuevo_nombre)

        nuevos = {}
        for clave, datos in perfiles.items():
            nuevos[nuevo_nombre if clave == real else clave] = datos

        perfiles.clear()
        perfiles.update(nuevos)

        if perfil_activo == real:
            perfil_activo = nuevo_nombre

        guardar_perfiles()
        activo = perfil_activo
        valor = contador

    log.info("Perfil '%s' renombrado a '%s'.", nombre, nuevo_nombre)

    if activo == nuevo_nombre:
        socketio.emit("actualizar", {"valor": valor, "perfil": activo})

    refrescar_menu()
    return nuevo_nombre


def borrar_perfil(nombre):
    with estado_lock:
        real = _resolver_perfil(nombre)
        if real is None:
            raise ValueError("No existe el perfil '%s'." % nombre)

        if real == perfil_activo:
            raise ValueError(
                "No se puede borrar el perfil activo. Cambiá a otro primero."
            )

        if len(perfiles) <= 1:
            raise ValueError("Debe quedar al menos un perfil.")

        del perfiles[real]
        guardar_perfiles()

    log.info("Perfil '%s' borrado.", real)
    refrescar_menu()
    return True


def obtener_contador():
    with estado_lock:
        return contador


def aplicar_cambio(delta=None, valor=None):
    global contador

    with estado_lock:
        if valor is not None:
            nuevo = int(valor)
        else:
            nuevo = contador + (delta or 0)

        if not CONFIG["permitir_negativos"]:
            nuevo = max(0, nuevo)

        contador = nuevo
        if perfil_activo in perfiles:
            perfiles[perfil_activo]["contador"] = nuevo

        guardar_perfiles()
        guardar_contador(nuevo)
        activo = perfil_activo
        socketio.emit("actualizar", {"valor": nuevo, "perfil": activo})

    log.info("Contador de '%s' actualizado: %s", activo, nuevo)
    return nuevo


# -------------------------------------------------
# Copias de seguridad e importación / exportación
# -------------------------------------------------
def _ruta_copia(nombre):
    nombre = os.path.basename(str(nombre or "").strip())
    if not nombre or not nombre.endswith(".json"):
        raise ValueError("Nombre de copia inválido.")
    ruta = os.path.join(ruta_copias, nombre)
    if not os.path.isfile(ruta):
        raise ValueError("No existe la copia '%s'." % nombre)
    return ruta


def _limitar_copias():
    maximo = _entero(
        (CONFIG.get("copias") or {}).get("maximo"),
        CONFIG_POR_DEFECTO["copias"]["maximo"],
        1,
        200,
    )
    try:
        archivos = sorted(
            nombre
            for nombre in os.listdir(ruta_copias)
            if nombre.endswith(".json")
        )
    except OSError:
        return

    for nombre in archivos[:-maximo] if len(archivos) > maximo else []:
        try:
            os.remove(os.path.join(ruta_copias, nombre))
        except OSError:
            log.warning("No se pudo borrar la copia antigua %s", nombre)


def datos_respaldo(motivo="manual"):
    with estado_lock:
        config_actual = _config_serializable(CONFIG)
        perfiles_actuales = _serializar_perfiles()

    return {
        "version": 2,
        "fecha": datetime.datetime.now().isoformat(timespec="seconds"),
        "motivo": motivo,
        "config": config_actual,
        "perfiles": perfiles_actuales,
    }


def crear_respaldo(motivo="manual"):
    """Crea una copia JSON de la configuración y los perfiles."""
    try:
        os.makedirs(ruta_copias, exist_ok=True)
        nombre = "respaldo-%s.json" % datetime.datetime.now().strftime(
            "%Y%m%d-%H%M%S-%f"
        )
        ruta = os.path.join(ruta_copias, nombre)
        temporal = ruta + ".tmp"
        with open(temporal, "w", encoding="utf-8") as archivo:
            json.dump(
                datos_respaldo(motivo),
                archivo,
                ensure_ascii=False,
                indent=2,
            )
            archivo.flush()
            os.fsync(archivo.fileno())
        os.replace(temporal, ruta)
        _limitar_copias()
        log.info("Copia de seguridad creada: %s", nombre)
        return nombre
    except OSError:
        log.exception("No se pudo crear la copia de seguridad")
        return None


def listar_copias():
    try:
        nombres = sorted(
            nombre
            for nombre in os.listdir(ruta_copias)
            if nombre.endswith(".json")
        )
    except OSError:
        return []

    copias = []
    for nombre in reversed(nombres):
        ruta = os.path.join(ruta_copias, nombre)
        try:
            with open(ruta, "r", encoding="utf-8") as archivo:
                datos = json.load(archivo)
            perfiles_copia = _extraer_perfiles(datos.get("perfiles") or {})
            copias.append(
                {
                    "nombre": nombre,
                    "fecha": datos.get("fecha", ""),
                    "motivo": datos.get("motivo", ""),
                    "perfiles": len(perfiles_copia[0]),
                    "tamano": os.path.getsize(ruta),
                }
            )
        except Exception:
            copias.append(
                {
                    "nombre": nombre,
                    "fecha": "",
                    "motivo": "No se pudo leer",
                    "perfiles": 0,
                    "tamano": os.path.getsize(ruta) if os.path.exists(ruta) else 0,
                }
            )
    return copias


def _extraer_perfiles(datos):
    """Acepta un respaldo completo o un perfiles.json y devuelve perfiles."""
    if not isinstance(datos, dict):
        raise ValueError("Los perfiles deben ser un objeto JSON.")

    if isinstance(datos.get("perfiles"), dict) and isinstance(
        (datos.get("perfiles") or {}).get("perfiles"), dict
    ):
        datos = datos["perfiles"]

    crudos = datos.get("perfiles") if isinstance(datos, dict) else None
    if not isinstance(crudos, dict) or not crudos:
        # Formato antiguo: {"Nombre": {"contador": 1}, ...}
        if isinstance(datos, dict) and "activo" not in datos and all(
            isinstance(valor, (dict, int)) for valor in datos.values()
        ):
            crudos = datos
            datos = {"perfiles": crudos}
        else:
            raise ValueError("El archivo no contiene perfiles válidos.")

    cargados = {}
    for nombre, info in crudos.items():
        nombre = _normalizar_nombre_perfil(nombre)
        if not nombre:
            continue
        if _resolver_perfil(nombre, cargados) is not None:
            continue
        if isinstance(info, dict):
            valor = _entero(info.get("contador"), 0)
        else:
            valor = _entero(info, 0)
        cargados[nombre] = {"contador": valor}

    if not cargados:
        raise ValueError("No hay perfiles válidos en el archivo.")

    activo = _resolver_perfil(datos.get("activo"), cargados)
    if activo is None:
        activo = next(iter(cargados))
    return cargados, activo


def _aplicar_perfiles(cargados, activo):
    global perfiles, perfil_activo, contador

    with estado_lock:
        perfiles = cargados
        perfil_activo = activo
        contador = perfiles[activo]["contador"]
        guardar_perfiles()
        guardar_contador(contador)
        valor = contador

    socketio.emit("actualizar", {"valor": valor, "perfil": activo})
    refrescar_menu()
    return True


def importar_respaldo(datos):
    """Importa perfiles (y opcionalmente configuración) desde un respaldo."""
    if not isinstance(datos, dict):
        raise ValueError("El archivo de respaldo no es válido.")

    if "perfiles" in datos:
        cargados, activo = _extraer_perfiles(datos.get("perfiles"))
    else:
        cargados, activo = _extraer_perfiles(datos)

    config_nueva = None
    aviso_config = ""
    if isinstance(datos.get("config"), dict):
        config_nueva, aviso_config = _normalizar_config_datos(
            datos["config"], resolver_canal=True
        )

    crear_respaldo("antes de importar")
    _aplicar_perfiles(cargados, activo)

    if config_nueva is not None:
        _aplicar_config_en_memoria(config_nueva)
        guardar_config(config_nueva)

    log.info("Respaldo importado: %s perfiles (activo: %s).", len(cargados), activo)
    return {
        "perfiles": len(cargados),
        "activo": activo,
        "configuracion": config_nueva is not None,
        "aviso": aviso_config,
    }


def restaurar_copia(nombre):
    ruta = _ruta_copia(nombre)
    with open(ruta, "r", encoding="utf-8") as archivo:
        datos = json.load(archivo)
    crear_respaldo("antes de restaurar %s" % nombre)
    resultado = importar_respaldo(datos)
    resultado["nombre"] = os.path.basename(nombre)
    return resultado


# -------------------------------------------------
# Configuración en caliente, atajos y OBS
# -------------------------------------------------
def _combinar_config_entrante(datos):
    """Completa los secretos que la interfaz web nunca recibe."""
    actual = _config_serializable(CONFIG)
    entrante = copy.deepcopy(datos or {})
    if not isinstance(entrante, dict):
        raise ValueError("La configuración debe ser un objeto JSON.")

    for clave in ("overlay", "hotkeys", "obs", "copias"):
        if isinstance(entrante.get(clave), dict):
            fusion = copy.deepcopy(actual.get(clave) or {})
            fusion.update(entrante[clave])
            actual[clave] = fusion
            entrante.pop(clave, None)

    for clave, valor in entrante.items():
        if clave in ("api_token_configurado", "obs_estado", "hotkeys_estado",
                     "chat_activo", "url_local", "version"):
            continue
        if clave == "api_token":
            if valor:
                actual["api_token"] = str(valor).strip()
            continue
        if clave == "quitar_api_token":
            if _booleano(valor, False):
                actual["api_token"] = ""
            continue
        actual[clave] = valor

    obs = actual.get("obs") or {}
    if not obs.get("password") and not _booleano(obs.get("quitar_password"), False):
        obs["password"] = CONFIG.get("obs", {}).get("password", "")
    obs.pop("quitar_password", None)
    actual["obs"] = obs
    return actual


def _emitir_config():
    with estado_lock:
        overlay = copy.deepcopy(CONFIG.get("overlay") or {})
        overlay["mostrar_perfil"] = bool(CONFIG.get("mostrar_perfil"))
    socketio.emit("config", {"overlay": overlay})


def _aplicar_config_en_memoria(config):
    global CONFIG

    anterior = CONFIG
    CONFIG = config

    if (
        anterior.get("chatroom_id") != config.get("chatroom_id")
        or anterior.get("channel") != config.get("channel")
    ):
        reiniciar_chat()

    configurar_hotkeys()
    configurar_obs()
    _emitir_config()

    requiere_reinicio = (
        anterior.get("host") != config.get("host")
        or anterior.get("puerto") != config.get("puerto")
    )
    return requiere_reinicio


def aplicar_config(datos, guardar=True):
    """Normaliza, guarda y aplica una configuración nueva."""
    datos_completos = _combinar_config_entrante(datos)

    # Si cambió el canal pero el formulario todavía manda el chatroom_id
    # anterior, lo descartamos para que se busque el del canal nuevo.
    canal_anterior = str(CONFIG.get("channel") or "").strip().lstrip("@")
    canal_nuevo = str(datos_completos.get("channel") or "").strip().lstrip("@")
    if (
        canal_nuevo != canal_anterior
        and datos_completos.get("chatroom_id") == CONFIG.get("chatroom_id")
    ):
        datos_completos["chatroom_id"] = None

    config, aviso = _normalizar_config_datos(datos_completos, resolver_canal=True)

    anterior = _config_serializable(CONFIG)
    nueva = _config_serializable(config)
    if guardar and anterior != nueva:
        crear_respaldo("antes de guardar configuración")

    requiere_reinicio = _aplicar_config_en_memoria(config)

    if guardar and not guardar_config(config):
        raise OSError("No se pudo escribir config.json.")

    return config, aviso, requiere_reinicio


def config_publica():
    config = _config_serializable(CONFIG)
    token_configurado = bool(config.get("api_token"))
    config["api_token"] = ""
    config["api_token_configurado"] = token_configurado

    obs = dict(config.get("obs") or {})
    password_configurada = bool(obs.get("password"))
    obs["password"] = ""
    obs["password_configurada"] = password_configurada
    config["obs"] = obs

    config["chat_activo"] = bool(CONFIG.get("chatroom_id"))
    config["hotkeys_estado"] = dict(estado_hotkeys)
    config["obs_estado"] = estado_obs_publico()
    config["url_local"] = URL_LOCAL
    config["version"] = 2
    return config


def configurar_hotkeys():
    global gestor_hotkeys, estado_hotkeys

    try:
        import hotkeys as modulo_hotkeys
    except Exception as error:
        estado_hotkeys = {
            "activo": False,
            "mensaje": "Atajos no disponibles: %s" % error,
            "combinaciones": {},
        }
        log.info("Atajos no disponibles: %s", error)
        return estado_hotkeys

    if gestor_hotkeys is None:
        gestor_hotkeys = modulo_hotkeys.GestorHotkeys(
            lambda cantidad: aplicar_cambio(delta=cantidad),
            lambda cantidad: aplicar_cambio(delta=-cantidad),
            lambda: aplicar_cambio(valor=0),
        )

    estado_hotkeys = gestor_hotkeys.configurar(CONFIG.get("hotkeys") or {})
    return estado_hotkeys


def detener_hotkeys():
    if gestor_hotkeys is not None:
        try:
            gestor_hotkeys.cerrar()
        except Exception:
            log.exception("No se pudieron cerrar los atajos")


def estado_obs_publico():
    if gestor_obs is None:
        return {
            "activo": False,
            "conectado": False,
            "mensaje": "Desactivado",
            "detalle": {},
        }
    return gestor_obs.obtener_estado()


def configurar_obs():
    global gestor_obs

    try:
        import obs_client as modulo_obs
    except Exception as error:
        log.info("Integración con OBS no disponible: %s", error)
        return

    if gestor_obs is None:
        gestor_obs = modulo_obs.GestorOBS()
    gestor_obs.configurar(CONFIG.get("obs") or {}, URL_LOCAL + "/overlay")


def detener_obs():
    if gestor_obs is not None:
        try:
            gestor_obs.cerrar()
        except Exception:
            log.exception("No se pudo cerrar la integración con OBS")


def _obs_para_accion(datos_obs):
    """Completa la contraseña guardada si la interfaz no la envía."""
    datos = copy.deepcopy(datos_obs or {})
    if not isinstance(datos, dict):
        datos = {}
    quitar = _booleano(datos.pop("quitar_password", False), False)
    if not datos.get("password") and not quitar:
        datos["password"] = CONFIG.get("obs", {}).get("password", "")
    return _normalizar_obs(datos)


def probar_obs(datos_obs):
    global gestor_obs
    try:
        import obs_client as modulo_obs
    except Exception as error:
        raise RuntimeError("Integración con OBS no disponible: %s" % error)

    if gestor_obs is None:
        gestor_obs = modulo_obs.GestorOBS()
    config = _obs_para_accion(datos_obs)
    return gestor_obs.probar(config)


def aplicar_obs(datos_obs):
    global gestor_obs
    try:
        import obs_client as modulo_obs
    except Exception as error:
        raise RuntimeError("Integración con OBS no disponible: %s" % error)

    if gestor_obs is None:
        gestor_obs = modulo_obs.GestorOBS()
    config = _obs_para_accion(datos_obs)
    return gestor_obs.aplicar_ahora(config, URL_LOCAL + "/overlay")



# -------------------------------------------------
# Chat de Kick
# -------------------------------------------------
# Kick migró su chat de Pusher a Centrifugo en octubre de 2026 y revocó la
# app key fija. El transporte y el token se negocian en cada conexión.
KICK_REALTIME_BASE = "https://web.kick.com/api/v1/realtime"
KICK_REALTIME_CABECERAS = {
    "Content-Type": "application/json",
    "Accept": "application/json",
    "Origin": "https://kick.com",
    "Referer": "https://kick.com/",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
}


def _post_json_kick(ruta, datos, timeout=15):
    peticion = Request(
        KICK_REALTIME_BASE + ruta,
        data=json.dumps(datos).encode("utf-8"),
        headers=KICK_REALTIME_CABECERAS,
        method="POST",
    )
    with urlopen(peticion, timeout=timeout) as respuesta:
        return json.loads(respuesta.read().decode("utf-8"))


def _token_realtime(cliente_id):
    datos = _post_json_kick("/auth/connection", {"client_id": cliente_id})
    token = ((datos or {}).get("data") or {}).get("token")
    if not token:
        raise RuntimeError("Kick no devolvió un token para el chat.")
    return token


def _negociar_realtime():
    """Pregunta a Kick qué transporte usar y devuelve (url, token, cliente_id)."""
    cliente_id = str(uuid.uuid4())
    datos = _post_json_kick(
        "/connection",
        {
            "client": {"id": cliente_id, "type": "web"},
            "capabilities": {
                "accepted_providers": [
                    {"provider": "pusher"},
                    {"provider": "centrifugo"},
                ]
            },
        },
    )
    conexiones = ((datos or {}).get("data") or {}).get("connections") or []
    elegida = next(
        (c for c in conexiones if c.get("provider") == "centrifugo"), None
    )
    if elegida is None:
        raise RuntimeError(
            "Kick no ofreció el transporte Centrifugo para el chat."
        )
    url = (elegida.get("credentials") or {}).get("url")
    if not url:
        raise RuntimeError("Kick no devolvió la URL del chat.")
    return url, _token_realtime(cliente_id), cliente_id


def _partir_marcos(texto):
    """Centrifugo puede mandar varios marcos JSON en un mismo frame."""
    for linea in (texto or "").splitlines():
        linea = linea.strip()
        if not linea:
            continue
        try:
            yield json.loads(linea)
        except ValueError:
            log.warning("Marco de Kick ilegible: %s", linea[:120])


def _extraer_mensaje_chat(marco, chatroom_id):
    """Devuelve el evento de chat de una publicación, o None."""
    push = marco.get("push") or {}
    if push.get("channel") != "chatrooms.%s.v2" % chatroom_id:
        return None
    datos = (push.get("pub") or {}).get("data")
    if not isinstance(datos, dict) or "event" not in datos:
        return None
    return json.dumps(datos)


def _procesar_marco_realtime(ws, marco, chatroom_id, token_nuevo=None):
    """Procesa un marco de Centrifugo. Devuelve el tipo de marco."""
    if not isinstance(marco, dict):
        return "otro"

    if not marco:
        # Ping de aplicación de Centrifugo: se responde con otro objeto vacío.
        ws.send("{}")
        return "ping"

    if "push" in marco:
        mensaje = _extraer_mensaje_chat(marco, chatroom_id)
        if mensaje is not None:
            procesar_mensaje_chat(mensaje)
        return "push"

    if "connect" in marco:
        ws.send(
            json.dumps(
                {
                    "id": 2,
                    "subscribe": {"channel": "chatrooms.%s.v2" % chatroom_id},
                }
            )
        )
        return "connect"

    if "subscribe" in marco:
        return "subscribe"

    if "refresh" in marco and token_nuevo is not None:
        try:
            ws.send(
                json.dumps(
                    {"id": marco.get("id"), "refresh": {"token": token_nuevo()}}
                )
            )
        except Exception:
            log.exception("No se pudo refrescar el token del chat de Kick")
        return "refresh"

    return "otro"


def _leer_cantidad(partes):
    if len(partes) > 1:
        try:
            return abs(int(partes[1]))
        except ValueError:
            pass
    return 1


def procesar_mensaje_chat(mensaje):
    try:
        datos = json.loads(mensaje)
        if datos.get("event") != "App\\Events\\ChatMessageEvent":
            return

        chat_data = json.loads(datos.get("data") or "{}")
        remitente = chat_data.get("sender") or {}
        usuario = str(remitente.get("username") or "").strip().lower()

        if usuario not in CONFIG["usuarios_permitidos"]:
            return

        contenido = str(chat_data.get("content") or "").strip().lower()
        partes = contenido.split()
        if not partes:
            return

        comando = partes[0]
        maximo = CONFIG["max_cambio"]

        if comando == "!sumar":
            cantidad = _leer_cantidad(partes)
            if cantidad <= 0:
                return
            log.info("Comando !sumar %s de %s", cantidad, usuario)
            aplicar_cambio(delta=min(cantidad, maximo))

        elif comando == "!restar":
            cantidad = _leer_cantidad(partes)
            if cantidad <= 0:
                return
            log.info("Comando !restar %s de %s", cantidad, usuario)
            aplicar_cambio(delta=-min(cantidad, maximo))

        elif comando == "!nset":
            if len(partes) < 2:
                return
            try:
                nuevo = int(partes[1])
            except ValueError:
                return
            log.info("Comando !nset %s de %s", nuevo, usuario)
            aplicar_cambio(valor=nuevo)

        elif comando == "!reset":
            log.info("Comando !reset de %s", usuario)
            aplicar_cambio(valor=0)

        elif comando == "!perfil":
            nombre_solicitado = contenido[len("!perfil") :].strip()
            if not nombre_solicitado:
                return
            log.info("Comando !perfil '%s' de %s", nombre_solicitado, usuario)
            if not cambiar_perfil(nombre_solicitado):
                log.info("El perfil '%s' no existe.", nombre_solicitado)

    except Exception:
        log.exception("Error procesando un mensaje del chat")


def reiniciar_chat():
    """Fuerza una reconexión al chat para aplicar un canal nuevo."""
    evento_reconectar_chat.set()
    with ws_lock:
        ws = ws_actual
    if ws is not None:
        try:
            ws.close()
        except Exception:
            log.exception("No se pudo cerrar la conexión anterior con Kick")


def _esperar_chat(segundos):
    fin = time.monotonic() + max(0, segundos)
    while not evento_detener.is_set():
        if evento_reconectar_chat.is_set():
            return True
        restante = fin - time.monotonic()
        if restante <= 0:
            return False
        evento_detener.wait(min(restante, 0.5))
    return False


def escuchar_chat_kick():
    global ws_actual

    espera = 1
    aviso_chat = False

    while not evento_detener.is_set():
        chatroom_id = CONFIG.get("chatroom_id")

        if not chatroom_id:
            if not aviso_chat:
                log.info(
                    "Chat desactivado: falta configurar 'channel' o 'chatroom_id'."
                )
                aviso_chat = True
            evento_reconectar_chat.wait(5.0)
            evento_reconectar_chat.clear()
            continue

        aviso_chat = False
        evento_reconectar_chat.clear()

        try:
            url, token, cliente_id = _negociar_realtime()
        except Exception as error:
            log.warning("No se pudo negociar la conexión con Kick: %s", error)
            if evento_reconectar_chat.is_set():
                evento_reconectar_chat.clear()
                espera = 1
                continue
            log.info("Reconectando al chat en %s segundo(s)...", espera)
            _esperar_chat(espera)
            espera = min(espera * 2, 60)
            continue

        def on_open(ws):
            ws.send(json.dumps({"id": 1, "connect": {"token": token}}))

        def on_message(ws, mensaje):
            nonlocal espera
            for marco in _partir_marcos(mensaje):
                tipo = _procesar_marco_realtime(
                    ws,
                    marco,
                    chatroom_id,
                    token_nuevo=lambda: _token_realtime(cliente_id),
                )
                if tipo == "subscribe":
                    # La suscripción confirmada es la única señal de éxito:
                    # así un rechazo de credenciales no reintenta cada segundo.
                    espera = 1
                    log.info(
                        "Conectado al chat de Kick (chatroom %s).", chatroom_id
                    )

        def on_error(ws, error):
            log.warning("Error de conexión con Kick: %s", error)

        def on_close(ws, codigo, motivo):
            log.warning(
                "Conexión con Kick cerrada (código=%s, motivo=%s).", codigo, motivo
            )

        try:
            ws = websocket.WebSocketApp(
                url,
                on_open=on_open,
                on_message=on_message,
                on_error=on_error,
                on_close=on_close,
            )
            with ws_lock:
                ws_actual = ws

            ws.run_forever(ping_interval=30, ping_timeout=10)
        except Exception:
            log.exception("Fallo inesperado en el cliente de chat")
        finally:
            with ws_lock:
                ws_actual = None

        if evento_detener.is_set():
            break

        if evento_reconectar_chat.is_set():
            evento_reconectar_chat.clear()
            espera = 1
            continue

        log.info("Reconectando al chat en %s segundo(s)...", espera)
        _esperar_chat(espera)
        espera = min(espera * 2, 60)


# -------------------------------------------------
# Web / overlay
# -------------------------------------------------
def overlay_actual():
    overlay = copy.deepcopy(CONFIG["overlay"])
    argumentos = request.args

    if _color_valido(argumentos.get("color")):
        overlay["color"] = argumentos["color"].strip()
    if _color_valido(argumentos.get("contorno")):
        overlay["contorno"] = argumentos["contorno"].strip()
    if _color_valido(argumentos.get("fondo")):
        overlay["fondo"] = argumentos["fondo"].strip()

    overlay["font_size"] = _entero(
        argumentos.get("size"), overlay["font_size"], 8, 1000
    )

    if argumentos.get("family"):
        overlay["font_family"] = argumentos["family"][:100]
    if "prefijo" in argumentos:
        overlay["prefijo"] = argumentos["prefijo"][:50]
    if "sufijo" in argumentos:
        overlay["sufijo"] = argumentos["sufijo"][:50]

    if argumentos.get("horizontal") in ("left", "center", "right"):
        overlay["horizontal"] = argumentos["horizontal"]
    if argumentos.get("vertical") in ("top", "middle", "bottom"):
        overlay["vertical"] = argumentos["vertical"]

    if "animacion" in argumentos:
        overlay["animacion"] = _booleano(
            argumentos.get("animacion"), overlay["animacion"]
        )
    if "miles" in argumentos:
        overlay["separador_miles"] = _booleano(
            argumentos.get("miles"), overlay["separador_miles"]
        )

    overlay["mostrar_perfil"] = CONFIG["mostrar_perfil"]
    if "mostrar_perfil" in argumentos:
        overlay["mostrar_perfil"] = _booleano(
            argumentos.get("mostrar_perfil"), overlay["mostrar_perfil"]
        )

    return overlay


def _autorizado_api():
    token = CONFIG.get("api_token") or ""
    if not token:
        return True

    recibido = (
        request.headers.get("X-API-Token")
        or request.args.get("token")
        or ""
    )
    return hmac.compare_digest(str(recibido), token)


@app.route("/")
@app.route("/overlay")
def index():
    return render_template(
        "contador.html",
        valor_inicial=obtener_contador(),
        perfil_inicial=perfil_actual(),
        overlay=overlay_actual(),
    )


@app.route("/perfiles")
def pagina_perfiles():
    return render_template("perfiles.html")


@app.route("/api/counter", methods=["GET", "POST"])
def api_counter():
    if not _autorizado_api():
        return jsonify({"error": "No autorizado"}), 401

    if request.method == "GET":
        return jsonify({"valor": obtener_contador(), "perfil": perfil_actual()})

    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        datos = request.form.to_dict()

    accion = str(datos.get("accion") or datos.get("action") or "").strip().lower()
    if accion in ("reset", "reiniciar"):
        return jsonify(
            {"valor": aplicar_cambio(valor=0), "perfil": perfil_actual()}
        )

    if "valor" in datos:
        nuevo = _entero(datos.get("valor"), None)
        if nuevo is None:
            return jsonify({"error": "'valor' debe ser un número entero"}), 400
        return jsonify(
            {"valor": aplicar_cambio(valor=nuevo), "perfil": perfil_actual()}
        )

    if "delta" in datos:
        delta = _entero(datos.get("delta"), None)
        if delta is None:
            return jsonify({"error": "'delta' debe ser un número entero"}), 400
        if abs(delta) > CONFIG["max_cambio"]:
            return (
                jsonify(
                    {
                        "error": "'delta' supera el máximo permitido (%s)"
                        % CONFIG["max_cambio"]
                    }
                ),
                400,
            )
        return jsonify(
            {"valor": aplicar_cambio(delta=delta), "perfil": perfil_actual()}
        )

    return (
        jsonify(
            {"error": "Enviá 'valor', 'delta' o {\"accion\": \"reset\"}"}
        ),
        400,
    )


@app.route("/api/profiles", methods=["GET", "POST"])
def api_profiles():
    if not _autorizado_api():
        return jsonify({"error": "No autorizado"}), 401

    if request.method == "GET":
        return jsonify(resumen_perfiles())

    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        datos = request.form.to_dict()

    accion = str(datos.get("accion") or datos.get("action") or "").strip().lower()
    nombre = datos.get("nombre") or datos.get("perfil") or ""

    try:
        if accion in ("switch", "cambiar", "activar"):
            if not cambiar_perfil(nombre):
                return (
                    jsonify(
                        {
                            "error": "No existe el perfil '%s'."
                            % _normalizar_nombre_perfil(nombre)
                        }
                    ),
                    404,
                )

        elif accion in ("delete", "borrar", "eliminar"):
            borrar_perfil(nombre)

        elif accion in ("rename", "renombrar"):
            nuevo_nombre = datos.get("nuevo_nombre") or datos.get("nuevo") or ""
            renombrar_perfil(nombre, nuevo_nombre)

        elif accion:
            return (
                jsonify(
                    {
                        "error": "Acción desconocida '%s'. Usá switch, delete o rename."
                        % accion
                    }
                ),
                400,
            )

        else:
            if not _normalizar_nombre_perfil(nombre):
                return jsonify({"error": "Falta 'nombre'."}), 400

            crear_perfil(
                nombre,
                contador_inicial=datos.get("contador", datos.get("valor", 0)),
                activar=_booleano(datos.get("activar"), False),
            )

    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    return jsonify(resumen_perfiles())


# -------------------------------------------------
# Configuración web, respaldos y OBS
# -------------------------------------------------
@app.route("/configuracion")
def pagina_configuracion():
    return render_template("configuracion.html")


@app.route("/asistente")
def pagina_asistente():
    return render_template("configuracion.html")


@app.route("/api/config", methods=["GET", "POST"])
def api_config():
    if not _autorizado_api():
        return jsonify({"error": "No autorizado"}), 401

    if request.method == "GET":
        return jsonify(config_publica())

    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        return jsonify({"error": "Enviá la configuración como JSON."}), 400

    try:
        _, aviso, requiere_reinicio = aplicar_config(datos)
    except ConfigError as error:
        return jsonify({"error": str(error)}), 400
    except ValueError as error:
        return jsonify({"error": str(error)}), 400
    except OSError as error:
        return jsonify({"error": str(error)}), 500

    return jsonify(
        {
            "config": config_publica(),
            "aviso": aviso,
            "requiere_reinicio": requiere_reinicio,
        }
    )


@app.route("/api/estado")
def api_estado():
    if not _autorizado_api():
        return jsonify({"error": "No autorizado"}), 401
    return jsonify(
        {
            "chat_activo": bool(CONFIG.get("chatroom_id")),
            "hotkeys_estado": dict(estado_hotkeys),
            "obs_estado": estado_obs_publico(),
        }
    )


@app.route("/api/obs/probar", methods=["POST"])
def api_obs_probar():
    if not _autorizado_api():
        return jsonify({"error": "No autorizado"}), 401

    datos = request.get_json(silent=True) or {}
    obs = datos.get("obs") if isinstance(datos.get("obs"), dict) else datos
    try:
        detalle = probar_obs(obs)
    except Exception as error:
        return jsonify({"error": str(error)}), 400
    return jsonify({"ok": True, "detalle": detalle})


@app.route("/api/obs/aplicar", methods=["POST"])
def api_obs_aplicar():
    if not _autorizado_api():
        return jsonify({"error": "No autorizado"}), 401

    datos = request.get_json(silent=True) or {}
    obs = datos.get("obs") if isinstance(datos.get("obs"), dict) else datos
    try:
        detalle = aplicar_obs(obs)
    except Exception as error:
        return jsonify({"error": str(error)}), 400
    return jsonify({"ok": True, "detalle": detalle})


@app.route("/api/exportar")
def api_exportar():
    if not _autorizado_api():
        return jsonify({"error": "No autorizado"}), 401

    contenido = json.dumps(
        datos_respaldo("exportado"), ensure_ascii=False, indent=2
    )
    nombre = "ContadorKick-respaldo-%s.json" % datetime.datetime.now().strftime(
        "%Y%m%d-%H%M%S"
    )
    return Response(
        contenido,
        mimetype="application/json",
        headers={
            "Content-Disposition": 'attachment; filename="%s"' % nombre,
        },
    )


@app.route("/api/importar", methods=["POST"])
def api_importar():
    if not _autorizado_api():
        return jsonify({"error": "No autorizado"}), 401

    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        return jsonify({"error": "El archivo no contiene un respaldo válido."}), 400

    try:
        resultado = importar_respaldo(datos)
    except (ValueError, ConfigError) as error:
        return jsonify({"error": str(error)}), 400
    except Exception as error:
        log.exception("No se pudo importar el respaldo")
        return jsonify({"error": "No se pudo importar: %s" % error}), 500

    return jsonify({"ok": True, "resultado": resultado})


@app.route("/api/copias")
def api_copias():
    if not _autorizado_api():
        return jsonify({"error": "No autorizado"}), 401
    return jsonify({"copias": listar_copias()})


@app.route("/api/copias/crear", methods=["POST"])
def api_copias_crear():
    if not _autorizado_api():
        return jsonify({"error": "No autorizado"}), 401
    nombre = crear_respaldo("manual")
    if not nombre:
        return jsonify({"error": "No se pudo crear la copia."}), 500
    return jsonify({"ok": True, "nombre": nombre, "copias": listar_copias()})


@app.route("/api/copias/restaurar", methods=["POST"])
def api_copias_restaurar():
    if not _autorizado_api():
        return jsonify({"error": "No autorizado"}), 401

    datos = request.get_json(silent=True) or {}
    try:
        resultado = restaurar_copia(datos.get("nombre"))
    except ValueError as error:
        return jsonify({"error": str(error)}), 400
    except Exception as error:
        log.exception("No se pudo restaurar la copia")
        return jsonify({"error": "No se pudo restaurar: %s" % error}), 500

    return jsonify({"ok": True, "resultado": resultado})


# -------------------------------------------------
# Icono de la bandeja del sistema
# -------------------------------------------------
def crear_icono_imagen():
    imagen = Image.new("RGB", (64, 64), color=(83, 252, 24))
    dibujo = ImageDraw.Draw(imagen)
    dibujo.rectangle((16, 16, 48, 48), fill=(0, 0, 0))
    return imagen


def abrir_overlay(icon, item):
    webbrowser.open(URL_LOCAL)


def abrir_perfiles(icon, item):
    webbrowser.open(URL_LOCAL + "/perfiles")


def abrir_configuracion(icon=None, item=None):
    webbrowser.open(URL_LOCAL + "/configuracion")


def abrir_asistente(icon=None, item=None):
    webbrowser.open(URL_LOCAL + "/configuracion?asistente=1")


def _abrir_asistente_al_inicio():
    if evento_detener.wait(1.5):
        return
    try:
        webbrowser.open(URL_LOCAL + "/configuracion?asistente=1")
    except Exception:
        log.exception("No se pudo abrir el asistente de configuración")


def crear_copia_manual(icon=None, item=None):
    crear_respaldo("manual")


def _texto_perfil_activo(item):
    return "Perfil: %s" % (perfil_actual() or "(sin perfil)")


def _menu_cambiar_perfil():
    def crear_item(nombre):
        def seleccionar(icon, item):
            cambiar_perfil(nombre)

        def esta_activo(item):
            return perfil_actual() == nombre

        return MenuItem(
            nombre,
            seleccionar,
            checked=esta_activo,
            radio=True,
        )

    def generar():
        with estado_lock:
            nombres = list(perfiles.keys())

        if not nombres:
            return (MenuItem("(sin perfiles)", None, enabled=False),)

        return tuple(crear_item(nombre) for nombre in nombres)

    return Menu(generar)


def reiniciar_contador(icon, item):
    aplicar_cambio(valor=0)


class _ControladorVentana:
    """Adapta el estado global a lo que espera la ventana de escritorio."""

    def listar(self):
        return listar_perfiles()

    def activo(self):
        return perfil_actual()

    def contador(self):
        return obtener_contador()

    def maximo(self):
        return _entero(CONFIG.get("max_cambio"), 100000, minimo=1)

    def cambiar(self, nombre):
        return cambiar_perfil(nombre)

    def crear(self, nombre):
        return crear_perfil(nombre, activar=True)

    def aplicar(self, delta):
        return aplicar_cambio(delta=delta)

    def abrir_configuracion(self):
        abrir_configuracion()

    def abrir_asistente(self):
        abrir_asistente()

    def abrir_overlay(self):
        abrir_overlay(None, None)

    def cerrar(self):
        detener_aplicacion()


def mostrar_ventana(icon=None, item=None):
    """Muestra la ventana de escritorio (o la trae al frente)."""
    ventana = ventana_escritorio
    if ventana is None:
        log.warning("La ventana de escritorio no está disponible.")
        return

    try:
        ventana.mostrar()
    except Exception:
        log.exception("No se pudo mostrar la ventana de escritorio")


def detener_aplicacion():
    """Cierra el servidor, el chat, la bandeja y la ventana de escritorio."""
    log.info("Cerrando aplicación...")
    evento_detener.set()
    evento_reconectar_chat.set()

    detener_hotkeys()
    detener_obs()

    with ws_lock:
        ws = ws_actual
    if ws is not None:
        try:
            ws.close()
        except Exception:
            log.exception("No se pudo cerrar la conexión con Kick")

    try:
        socketio.stop()
    except Exception:
        pass

    icono = icono_global
    if icono is not None:
        try:
            icono.stop()
        except Exception:
            log.exception("No se pudo detener el icono de la bandeja")

    ventana = ventana_escritorio
    if ventana is not None:
        try:
            ventana.cerrar_bucle()
        except Exception:
            log.exception("No se pudo cerrar el bucle de la interfaz")


def cerrar_aplicacion(icon, item):
    detener_aplicacion()


def _crear_ventana_escritorio():
    """Crea la ventana nativa disponible (Tkinter o GTK)."""
    preferir_tk = sys.platform.startswith("win") or sys.platform == "darwin"
    orden = ("tk", "gtk") if preferir_tk else ("gtk", "tk")

    for tipo in orden:
        try:
            if tipo == "gtk":
                import ui_desktop

                ventana = ui_desktop.VentanaContador(_ControladorVentana())
                return ventana, "gtk", ui_desktop
            else:
                import ui_tk

                ventana = ui_tk.VentanaContador(_ControladorVentana())
                return ventana, "tk", ui_tk
        except Exception as error:
            log.info("Ventana %s no disponible: %s", tipo, error)

    return None, None, None


def iniciar_interfaz(icono):
    """Inicia la ventana de escritorio compartiendo el bucle con la bandeja.

    En Windows se prefiere Tkinter; en Linux, GTK. Si no hay ventana
    disponible, se mantiene el comportamiento anterior: solo la bandeja.
    """
    global ventana_escritorio

    ventana, tipo, modulo = _crear_ventana_escritorio()
    if ventana is None:
        log.info("No hay ventana de escritorio; se usará solo la bandeja")
        icono.run()
        return

    ventana_escritorio = ventana

    try:
        icono.run_detached()
    except Exception:
        log.exception(
            "No se pudo integrar la bandeja; se usará solo la ventana"
        )
        try:
            ventana.mostrar()
            if tipo == "gtk":
                modulo.ejecutar_bucle()
            else:
                ventana.ejecutar_bucle()
        except Exception:
            log.exception("Fallo en la interfaz de escritorio sin bandeja")
        finally:
            ventana_escritorio = None
            try:
                ventana.destruir()
            except Exception:
                pass
        return

    try:
        ventana.mostrar()
        if tipo == "gtk":
            modulo.ejecutar_bucle()
        else:
            ventana.ejecutar_bucle()
    except Exception:
        log.exception("Fallo en la interfaz de escritorio")
    finally:
        ventana_escritorio = None
        try:
            ventana.destruir()
        except Exception:
            pass


def iniciar_servidor_web():
    try:
        log.info("Servidor web disponible en %s", URL_LOCAL)
        socketio.run(
            app,
            host=HOST,
            port=PUERTO,
            debug=False,
            use_reloader=False,
            allow_unsafe_werkzeug=True,
        )
    except Exception:
        log.exception("Fallo al iniciar el servidor web")
        try:
            with open(
                os.path.join(directorio_base, "error_servidor.txt"),
                "w",
                encoding="utf-8",
            ) as archivo:
                archivo.write("Fallo al iniciar el servidor web:\n")
                archivo.write(traceback.format_exc())
        except OSError:
            pass
        evento_detener.set()


def buscar_puerto_libre(host, puerto_inicial, intentos=20):
    for puerto in range(puerto_inicial, min(puerto_inicial + intentos, 65536)):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as prueba:
            try:
                prueba.bind((host, puerto))
            except socket.gaierror as error:
                raise RuntimeError(
                    "El host '%s' no es válido: %s" % (host, error)
                )
            except OSError:
                continue
            return puerto

    raise RuntimeError(
        "No se encontró un puerto libre entre %s y %s para el servidor web."
        % (puerto_inicial, puerto_inicial + intentos - 1)
    )


def main():
    global CONFIG, contador, HOST, PUERTO, URL_LOCAL, icono_global

    configurar_logging()
    log.info("=== Iniciando Contador Kick ===")

    try:
        CONFIG = cargar_config()
    except ConfigError as error:
        mostrar_error(str(error))
        return 1
    except Exception:
        mostrar_error(
            "Error inesperado al cargar la configuración:\n"
            + traceback.format_exc()
        )
        return 1

    cargar_perfiles()
    log.info("Perfil activo: '%s' (contador %s)", perfil_actual(), contador)

    HOST = CONFIG["host"]
    try:
        PUERTO = buscar_puerto_libre(HOST, CONFIG["puerto"])
    except RuntimeError as error:
        mostrar_error(str(error))
        return 1

    if PUERTO != CONFIG["puerto"]:
        log.warning(
            "El puerto %s estaba ocupado; se usará el %s.",
            CONFIG["puerto"],
            PUERTO,
        )

    host_visible = "127.0.0.1" if HOST in ("0.0.0.0", "::") else HOST
    URL_LOCAL = "http://%s:%s" % (host_visible, PUERTO)
    log.info("Overlay para OBS: %s", URL_LOCAL)

    crear_respaldo("inicio")

    configurar_hotkeys()
    configurar_obs()

    threading.Thread(
        target=escuchar_chat_kick, name="kick-chat", daemon=True
    ).start()
    threading.Thread(
        target=iniciar_servidor_web, name="servidor-web", daemon=True
    ).start()

    if not CONFIG.get("asistente_completado"):
        threading.Thread(
            target=_abrir_asistente_al_inicio,
            name="abrir-asistente",
            daemon=True,
        ).start()

    menu = Menu(
        MenuItem("Abrir ventana", mostrar_ventana),
        Menu.SEPARATOR,
        MenuItem(_texto_perfil_activo, None, enabled=False),
        MenuItem("Cambiar perfil", _menu_cambiar_perfil()),
        MenuItem("Administrar perfiles", abrir_perfiles),
        MenuItem("Configuración", abrir_configuracion),
        MenuItem("Asistente de configuración", abrir_asistente),
        MenuItem("Crear copia de seguridad", crear_copia_manual),
        Menu.SEPARATOR,
        MenuItem("Abrir overlay", abrir_overlay),
        MenuItem("Reiniciar contador", reiniciar_contador),
        Menu.SEPARATOR,
        MenuItem("Salir", cerrar_aplicacion),
    )
    icono = Icon("Contador Kick", crear_icono_imagen(), "Contador Kick", menu)
    icono_global = icono

    def detener_por_senal(signum, frame):
        detener_aplicacion()

    for senal in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(senal, detener_por_senal)
        except (ValueError, OSError):
            pass

    try:
        iniciar_interfaz(icono)
    finally:
        evento_detener.set()
        evento_reconectar_chat.set()
        detener_hotkeys()
        detener_obs()
        with estado_lock:
            guardar_perfiles()
            guardar_contador(contador)
        log.info("Aplicación cerrada.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
