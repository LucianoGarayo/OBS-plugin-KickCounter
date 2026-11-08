# -*- coding: utf-8 -*-
"""Atajos de teclado globales para Contador Kick.

Se usan dos backends sin dependencias pesadas:

* Windows/macOS: ``pynput`` (se instala solo en esas plataformas).
* Linux (X11): ``python-xlib``.

Si el backend no está disponible o la sesión es Wayland, el gestor queda
desactivado y la aplicación sigue funcionando normalmente.
"""

import logging
import select
import sys
import threading

log = logging.getLogger(__name__)

_BACKEND = None
_ERROR_IMPORT = ""

# -------------------------------------------------
# Selección de backend
# -------------------------------------------------
if sys.platform.startswith("linux"):
    try:
        from Xlib import X, XK
        from Xlib import display as xdisplay
        from Xlib import error as xerror

        _BACKEND = "xlib"
    except Exception as error:  # pragma: no cover - depende del sistema
        _ERROR_IMPORT = str(error)

if _BACKEND is None:
    try:
        from pynput import keyboard

        _BACKEND = "pynput"
    except Exception as error:  # pragma: no cover - depende del sistema
        _ERROR_IMPORT = str(error)


MODIFICADORES = {
    "ctrl": "ctrl",
    "control": "ctrl",
    "alt": "alt",
    "shift": "shift",
    "super": "super",
    "win": "super",
    "windows": "super",
    "cmd": "super",
    "meta": "super",
}

TECLAS_ESPECIALES = {
    "up": "up",
    "arriba": "up",
    "down": "down",
    "abajo": "down",
    "left": "left",
    "izquierda": "left",
    "right": "right",
    "derecha": "right",
    "space": "space",
    "espacio": "space",
    "enter": "enter",
    "intro": "enter",
    "return": "enter",
    "tab": "tab",
    "esc": "esc",
    "escape": "esc",
    "delete": "delete",
    "supr": "delete",
    "insert": "insert",
    "home": "home",
    "inicio": "home",
    "end": "end",
    "fin": "end",
    "page_up": "page_up",
    "pageup": "page_up",
    "page_down": "page_down",
    "pagedown": "page_down",
    "f1": "f1",
    "f2": "f2",
    "f3": "f3",
    "f4": "f4",
    "f5": "f5",
    "f6": "f6",
    "f7": "f7",
    "f8": "f8",
    "f9": "f9",
    "f10": "f10",
    "f11": "f11",
    "f12": "f12",
}

_NOMBRES_XLIB = {
    "up": "Up",
    "down": "Down",
    "left": "Left",
    "right": "Right",
    "space": "space",
    "enter": "Return",
    "tab": "Tab",
    "esc": "Escape",
    "delete": "Delete",
    "insert": "Insert",
    "home": "Home",
    "end": "End",
    "page_up": "Prior",
    "page_down": "Next",
}

for _numero in range(1, 13):
    _NOMBRES_XLIB["f%s" % _numero] = "F%s" % _numero
del _numero

_MASCARAS_XLIB = {}


def backend_disponible():
    return _BACKEND is not None


def mensaje_backend():
    if _BACKEND is None:
        return "Atajos no disponibles: %s" % (_ERROR_IMPORT or "sin backend")
    return ""


def _tokens(combo):
    return [parte.strip().lower() for parte in str(combo or "").split("+") if parte.strip()]


def _normalizar(combo):
    """Devuelve (modificadores, tecla) con nombres canónicos."""
    partes = _tokens(combo)
    if not partes:
        raise ValueError("La combinación está vacía.")

    modificadores = []
    tecla = None

    for parte in partes:
        limpia = parte.strip("<>")
        if limpia in MODIFICADORES:
            canonico = MODIFICADORES[limpia]
            if canonico not in modificadores:
                modificadores.append(canonico)
        elif tecla is None:
            tecla = limpia
        else:
            raise ValueError("La combinación tiene más de una tecla final.")

    if tecla is None:
        raise ValueError("Falta la tecla final de la combinación.")

    if tecla in TECLAS_ESPECIALES:
        tecla = TECLAS_ESPECIALES[tecla]

    if len(tecla) > 1 and tecla not in TECLAS_ESPECIALES.values():
        raise ValueError("Tecla desconocida: %s" % tecla)

    return modificadores, tecla


def normalizar_combo(combo, para_pynput=True):
    """Valida una combinación y la devuelve en el formato del backend."""
    modificadores, tecla = _normalizar(combo)

    if para_pynput:
        partes = [
            "<%s>" % ("cmd" if modificador == "super" else modificador)
            for modificador in modificadores
        ]
        if len(tecla) == 1:
            partes.append(tecla)
        else:
            partes.append("<%s>" % tecla)
        return "+".join(partes)

    return modificadores, tecla


def validar_combinacion(combo):
    """Valida una combinación y la devuelve normalizada o lanza ValueError."""
    if not str(combo or "").strip():
        return ""
    if _BACKEND is None:
        raise ValueError(mensaje_backend())

    if _BACKEND == "pynput":
        normalizada = normalizar_combo(combo, para_pynput=True)
        try:
            keyboard.HotKey.parse(normalizada)
        except Exception as error:
            raise ValueError("Combinación inválida: %s" % error) from error
        return normalizada

    _, tecla = normalizar_combo(combo, para_pynput=False)
    if tecla not in _NOMBRES_XLIB and len(tecla) != 1 and not tecla.startswith("f"):
        raise ValueError("Tecla desconocida: %s" % tecla)
    return str(combo).strip()


class GestorHotkeys:
    """Registra y recarga los atajos globales."""

    def __init__(self, sumar, restar, reiniciar):
        self._sumar = sumar
        self._restar = restar
        self._reiniciar = reiniciar
        self._listener = None
        self._hilo = None
        self._detener = None
        self._lock = threading.Lock()
        self.estado = {
            "activo": False,
            "mensaje": "Desactivados",
            "combinaciones": {},
        }

    def configurar(self, config):
        """Aplica la configuración de atajos. Devuelve el estado resultante."""
        self.detener()

        config = config or {}
        if not config.get("activo"):
            self.estado = {
                "activo": False,
                "mensaje": "Desactivados",
                "combinaciones": {},
            }
            return self.estado

        if _BACKEND is None:
            self.estado = {
                "activo": False,
                "mensaje": mensaje_backend(),
                "combinaciones": {},
            }
            return self.estado

        cantidad = max(1, int(config.get("cantidad") or 1))
        acciones = {
            "sumar": (config.get("sumar") or "", lambda: self._sumar(cantidad)),
            "restar": (config.get("restar") or "", lambda: self._restar(cantidad)),
            "reset": (config.get("reset") or "", self._reiniciar),
        }

        combos = {}
        for nombre, (combo, callback) in acciones.items():
            if not str(combo).strip():
                continue
            try:
                normalizada = validar_combinacion(combo)
            except ValueError as error:
                self.estado = {
                    "activo": False,
                    "mensaje": str(error),
                    "combinaciones": {},
                }
                log.warning("Atajo '%s' inválido: %s", nombre, error)
                return self.estado
            combos[nombre] = normalizada

        if not combos:
            self.estado = {
                "activo": False,
                "mensaje": "No hay combinaciones configuradas",
                "combinaciones": {},
            }
            return self.estado

        try:
            if _BACKEND == "pynput":
                self._iniciar_pynput(combos, cantidad)
            else:
                self._iniciar_xlib(combos, cantidad)
        except Exception as error:
            log.exception("No se pudieron registrar los atajos")
            self.detener()
            self.estado = {
                "activo": False,
                "mensaje": "No se pudieron registrar: %s" % error,
                "combinaciones": combos,
            }
            return self.estado

        self.estado = {
            "activo": True,
            "mensaje": "Atajos activos (%s)" % _BACKEND,
            "combinaciones": combos,
        }
        log.info("Atajos activos con backend %s: %s", _BACKEND, combos)
        return self.estado

    def _iniciar_pynput(self, combos, cantidad):
        acciones = {
            "sumar": lambda: self._sumar(cantidad),
            "restar": lambda: self._restar(cantidad),
            "reset": self._reiniciar,
        }
        mapa = {combo: acciones[nombre] for nombre, combo in combos.items()}
        self._listener = keyboard.GlobalHotKeys(mapa)
        self._listener.start()

    def _iniciar_xlib(self, combos, cantidad):
        parar = threading.Event()
        listo = threading.Event()
        resultado = {"error": None}
        self._detener = parar
        self._hilo = threading.Thread(
            target=self._bucle_xlib,
            args=(combos, cantidad, parar, listo, resultado),
            name="atajos-xlib",
            daemon=True,
        )
        self._hilo.start()

        listo.wait(2.0)
        if resultado["error"] is not None:
            self.detener()
            raise resultado["error"]

    def _bucle_xlib(self, combos, cantidad, parar, listo, resultado):
        display = None
        try:
            display = xdisplay.Display()
            root = display.screen().root

            registros = []
            for nombre, combo in combos.items():
                modificadores, tecla = normalizar_combo(combo, para_pynput=False)
                nombre_xlib = _NOMBRES_XLIB.get(tecla, tecla)
                keysym = XK.string_to_keysym(nombre_xlib)
                if not keysym:
                    raise ValueError("No se pudo interpretar la tecla '%s'" % tecla)

                keycode = display.keysym_to_keycode(keysym)
                if not keycode:
                    raise ValueError("La tecla '%s' no existe en el teclado" % tecla)

                mascara = 0
                for modificador in modificadores:
                    mascara |= {
                        "ctrl": X.ControlMask,
                        "alt": X.Mod1Mask,
                        "shift": X.ShiftMask,
                        "super": X.Mod4Mask,
                    }[modificador]

                for extra in (0, X.LockMask, X.Mod2Mask, X.LockMask | X.Mod2Mask):
                    try:
                        root.grab_key(
                            keycode,
                            mascara | extra,
                            True,
                            X.GrabModeAsync,
                            X.GrabModeAsync,
                        )
                    except xerror.BadAccess:
                        log.warning(
                            "La combinación '%s' ya está en uso por otro programa",
                            combo,
                        )
                        raise
                    except Exception:
                        # Algunos teclados no tienen NumLock; seguimos igual.
                        pass

                registros.append((nombre, keycode, mascara))

            display.sync()
            listo.set()
            log.info("Atajos X11 registrados: %s", combos)

            while not parar.is_set():
                try:
                    listos, _, _ = select.select([display.fileno()], [], [], 0.3)
                except (OSError, ValueError):
                    break

                if not listos:
                    continue

                while display.pending_events():
                    evento = display.next_event()
                    if evento.type != X.KeyPress:
                        continue
                    for nombre, keycode, mascara in registros:
                        if evento.detail != keycode:
                            continue
                        estado = evento.state & (
                            X.ControlMask
                            | X.Mod1Mask
                            | X.ShiftMask
                            | X.Mod4Mask
                        )
                        if estado != mascara:
                            continue
                        if nombre == "sumar":
                            self._sumar(cantidad)
                        elif nombre == "restar":
                            self._restar(cantidad)
                        elif nombre == "reset":
                            self._reiniciar()
                        break
        except Exception as error:
            resultado["error"] = error
            log.exception("Fallo en el bucle de atajos X11")
        finally:
            listo.set()
            if display is not None:
                try:
                    display.close()
                except Exception:
                    pass

    def detener(self):
        parar = self._detener
        self._detener = None
        if parar is not None:
            parar.set()

        listener = self._listener
        self._listener = None
        if listener is not None:
            try:
                listener.stop()
            except Exception:
                log.exception("No se pudo detener el listener de atajos")

        hilo = self._hilo
        self._hilo = None
        if hilo is not None and hilo.is_alive():
            hilo.join(timeout=1.5)

    def cerrar(self):
        self.detener()
        self.estado = {
            "activo": False,
            "mensaje": "Cerrado",
            "combinaciones": {},
        }
