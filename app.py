import copy
import hmac
import json
import logging
import os
import re
import signal
import socket
import sys
import threading
import traceback
import webbrowser
from logging.handlers import RotatingFileHandler
from urllib.parse import quote
from urllib.request import Request, urlopen

import websocket
from flask import Flask, jsonify, render_template, request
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
ruta_templates = os.path.join(directorio_recursos, "templates")
ruta_contador = os.path.join(directorio_base, "contador.txt")
ruta_perfiles = os.path.join(directorio_base, "perfiles.json")
ruta_log = os.path.join(directorio_base, "contador.log")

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


def cargar_config():
    ruta = ruta_config if os.path.exists(ruta_config) else ruta_config_incluida
    if not os.path.exists(ruta):
        raise ConfigError(
            "No se encontró config.json junto al ejecutable.\n"
            "Copiá config.json al lado del programa."
        )

    try:
        with open(ruta, "r", encoding="utf-8") as archivo:
            datos = json.load(archivo)
    except json.JSONDecodeError as error:
        raise ConfigError("El archivo config.json tiene un error de formato: %s" % error)
    except OSError as error:
        raise ConfigError("No se pudo leer config.json: %s" % error)

    if not isinstance(datos, dict):
        raise ConfigError("config.json debe contener un objeto JSON.")

    config = copy.deepcopy(CONFIG_POR_DEFECTO)

    usuarios = datos.get("usuarios_permitidos", [])
    if not isinstance(usuarios, list):
        raise ConfigError("'usuarios_permitidos' debe ser una lista de nombres.")
    config["usuarios_permitidos"] = [
        str(usuario).strip().lower() for usuario in usuarios if str(usuario).strip()
    ]
    if not config["usuarios_permitidos"]:
        log.warning(
            "No hay usuarios permitidos; se ignorarán todos los comandos del chat."
        )

    chatroom_id = None
    if datos.get("chatroom_id") not in (None, ""):
        chatroom_id = _entero(datos.get("chatroom_id"), 0)
        if chatroom_id <= 0:
            chatroom_id = None

    canal = str(datos.get("channel") or "").strip().lstrip("@")
    if not chatroom_id:
        if canal:
            chatroom_id = resolver_chatroom_id(canal)
        else:
            raise ConfigError(
                "Configurá 'chatroom_id' o 'channel' en config.json.\n"
                "Podés obtener 'chatroom_id' desde "
                "https://kick.com/api/v2/channels/TU_CANAL"
            )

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
    config["overlay"] = _normalizar_overlay(datos.get("overlay"))

    return config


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
ws_actual = None
ws_lock = threading.Lock()
icono_global = None
ventana_escritorio = None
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

        if _resolver_perfil(nuevo_nombre) is not None:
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
# Chat de Kick
# -------------------------------------------------
KICK_PUSHER_URL = (
    "wss://ws-us2.pusher.com/app/32cbd69e4b950bf97679"
    "?protocol=7&client=js&version=7.6.0&flash=false"
)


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


def escuchar_chat_kick():
    global ws_actual

    espera = 1

    while not evento_detener.is_set():

        def on_open(ws):
            nonlocal espera
            espera = 1
            suscripcion = {
                "event": "pusher:subscribe",
                "data": {
                    "auth": "",
                    "channel": "chatrooms.%s.v2" % CONFIG["chatroom_id"],
                },
            }
            ws.send(json.dumps(suscripcion))
            log.info(
                "Conectado al chat de Kick (chatroom %s).", CONFIG["chatroom_id"]
            )

        def on_message(ws, mensaje):
            procesar_mensaje_chat(mensaje)

        def on_error(ws, error):
            log.warning("Error de conexión con Kick: %s", error)

        def on_close(ws, codigo, motivo):
            log.warning(
                "Conexión con Kick cerrada (código=%s, motivo=%s).", codigo, motivo
            )

        try:
            ws = websocket.WebSocketApp(
                KICK_PUSHER_URL,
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

        log.info("Reconectando al chat en %s segundo(s)...", espera)
        evento_detener.wait(espera)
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


def iniciar_interfaz(icono):
    """Inicia la ventana GTK compartiendo el bucle con la bandeja.

    Si GTK no está disponible (por ejemplo en Windows), se mantiene el
    comportamiento anterior: solo el icono de la bandeja.
    """
    global ventana_escritorio

    try:
        import ui_desktop
    except Exception as error:
        log.info(
            "GTK no está disponible (%s); se usará solo la bandeja del sistema",
            error,
        )
        icono.run()
        return

    try:
        ventana = ui_desktop.VentanaContador(_ControladorVentana())
    except Exception:
        log.exception(
            "No se pudo crear la ventana; se usará solo la bandeja del sistema"
        )
        icono.run()
        return

    ventana_escritorio = ventana

    try:
        icono.run_detached()
    except Exception:
        log.exception(
            "No se pudo integrar la bandeja con GTK; se usará solo la bandeja"
        )
        ventana_escritorio = None
        try:
            ventana.destruir()
        except Exception:
            pass
        icono.run()
        return

    try:
        ventana.mostrar()
        ui_desktop.ejecutar_bucle()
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

    threading.Thread(
        target=escuchar_chat_kick, name="kick-chat", daemon=True
    ).start()
    threading.Thread(
        target=iniciar_servidor_web, name="servidor-web", daemon=True
    ).start()

    menu = Menu(
        MenuItem("Abrir ventana", mostrar_ventana),
        Menu.SEPARATOR,
        MenuItem(_texto_perfil_activo, None, enabled=False),
        MenuItem("Cambiar perfil", _menu_cambiar_perfil()),
        MenuItem("Administrar perfiles", abrir_perfiles),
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
        with estado_lock:
            guardar_perfiles()
            guardar_contador(contador)
        log.info("Aplicación cerrada.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
