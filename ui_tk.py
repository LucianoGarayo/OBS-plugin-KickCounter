# -*- coding: utf-8 -*-
"""Ventana de escritorio multiplataforma basada en Tkinter.

Se usa principalmente en Windows, donde GTK no está disponible. En Linux
la aplicación prefiere GTK, pero esta ventana también sirve como respaldo.
"""

import logging
import tkinter as tk
from tkinter import simpledialog, ttk

log = logging.getLogger(__name__)


class VentanaContador:
    """Ventana compacta con el contador, los perfiles y los botones −/+."""

    def __init__(self, controlador):
        self.controlador = controlador
        self._actualizando = False
        self._ultimos_perfiles = None
        self._ultimo_activo = None
        self._ultimo_valor = None
        self._mostrar_pendiente = False
        self._cerrar = False
        self._construir()

    # -------------------------------------------------
    # Construcción
    # -------------------------------------------------
    def _construir(self):
        self.ventana = tk.Tk()
        self.ventana.title("Contador Kick")
        self.ventana.resizable(False, False)
        self.ventana.configure(bg="#101418")
        self.ventana.protocol("WM_DELETE_WINDOW", self._al_cerrar_ventana)
        try:
            self.ventana.attributes("-topmost", True)
        except tk.TclError:
            pass

        estilo = ttk.Style(self.ventana)
        try:
            estilo.theme_use("clam")
        except tk.TclError:
            pass

        fondo = "#101418"
        panel = "#1a2129"
        texto = "#eef3f8"
        suave = "#9db0c3"
        verde = "#53fc18"

        estilo.configure("Fondo.TFrame", background=fondo)
        estilo.configure("Panel.TFrame", background=panel)
        estilo.configure(
            "TLabel", background=fondo, foreground=texto, font=("Segoe UI", 10)
        )
        estilo.configure(
            "Suave.TLabel", background=fondo, foreground=suave,
            font=("Segoe UI", 9)
        )
        estilo.configure(
            "Error.TLabel", background=fondo, foreground="#ff5c5c",
            font=("Segoe UI", 9)
        )
        estilo.configure(
            "Valor.TLabel", background=fondo, foreground=verde,
            font=("Segoe UI", 26, "bold")
        )
        estilo.configure("TButton", font=("Segoe UI", 10), padding=(8, 4))
        estilo.configure(
            "Control.TButton", font=("Segoe UI", 15, "bold"), padding=(10, 2)
        )
        estilo.configure("TCombobox", padding=4)
        estilo.configure("TEntry", padding=4)

        principal = ttk.Frame(self.ventana, style="Fondo.TFrame", padding=12)
        principal.pack(fill="both", expand=True)

        # Valor actual
        fila_valor = ttk.Frame(principal, style="Fondo.TFrame")
        fila_valor.pack(fill="x")
        ttk.Label(fila_valor, text="Contador", style="TLabel").pack(
            side="left", anchor="w"
        )
        self.valor = ttk.Label(fila_valor, text="0", style="Valor.TLabel")
        self.valor.pack(side="right", anchor="e")

        # Perfil
        fila_perfil = ttk.Frame(principal, style="Fondo.TFrame")
        fila_perfil.pack(fill="x", pady=(10, 0))
        ttk.Label(fila_perfil, text="Perfil", style="TLabel").pack(
            side="left", anchor="w"
        )
        self.combo = ttk.Combobox(
            fila_perfil, state="readonly", width=18, font=("Segoe UI", 10)
        )
        self.combo.pack(side="left", fill="x", expand=True, padx=(8, 6))
        self.combo.bind("<<ComboboxSelected>>", self._al_cambiar_combo)
        ttk.Button(
            fila_perfil, text="+", width=3, command=self._al_agregar_perfil
        ).pack(side="right")

        # Restar / cantidad / sumar
        fila_control = ttk.Frame(principal, style="Fondo.TFrame")
        fila_control.pack(fill="x", pady=(12, 0))
        self.boton_restar = ttk.Button(
            fila_control,
            text="−",
            width=3,
            style="Control.TButton",
            command=self._al_restar,
        )
        self.boton_restar.pack(side="left", expand=True, fill="x")

        self.entrada = ttk.Entry(
            fila_control, justify="center", width=8, font=("Segoe UI", 11)
        )
        self.entrada.insert(0, "1")
        self.entrada.pack(side="left", padx=8)
        self.entrada.bind("<Return>", self._al_sumar)

        self.boton_sumar = ttk.Button(
            fila_control,
            text="+",
            width=3,
            style="Control.TButton",
            command=self._al_sumar,
        )
        self.boton_sumar.pack(side="left", expand=True, fill="x")

        # Accesos rápidos
        fila_accesos = ttk.Frame(principal, style="Fondo.TFrame")
        fila_accesos.pack(fill="x", pady=(12, 0))
        ttk.Button(
            fila_accesos, text="Ajustes", command=self._abrir_configuracion
        ).pack(side="left")
        ttk.Button(
            fila_accesos, text="Overlay", command=self._abrir_overlay
        ).pack(side="left", padx=(6, 0))
        ttk.Button(
            fila_accesos, text="Asistente", command=self._abrir_asistente
        ).pack(side="left", padx=(6, 0))

        # Mensajes
        self.mensaje = ttk.Label(
            principal, text="", style="Error.TLabel", wraplength=270
        )
        self.mensaje.pack(fill="x", pady=(8, 0))

        self._colocar_en_esquina()
        self.ventana.after(300, self._sincronizar)

    def _colocar_en_esquina(self):
        try:
            self.ventana.update_idletasks()
            ancho = max(self.ventana.winfo_reqwidth(), 300)
            alto = self.ventana.winfo_reqheight()
            pantalla_ancho = self.ventana.winfo_screenwidth()
            pantalla_alto = self.ventana.winfo_screenheight()
            x = max(0, pantalla_ancho - ancho - 24)
            y = max(0, pantalla_alto - alto - 60)
            self.ventana.geometry("+%s+%s" % (x, y))
            self.ventana.minsize(ancho, alto)
        except tk.TclError:
            log.exception("No se pudo colocar la ventana en la esquina")

    # -------------------------------------------------
    # Mostrar / cerrar
    # -------------------------------------------------
    def mostrar(self):
        self._mostrar_pendiente = True

    def cerrar_bucle(self):
        self._cerrar = True

    def destruir(self):
        self._cerrar = True
        try:
            self.ventana.destroy()
        except tk.TclError:
            pass

    def ejecutar_bucle(self):
        self.ventana.mainloop()

    def _al_cerrar_ventana(self):
        respuesta = self._preguntar_cierre()
        if respuesta == "ventana":
            self.ventana.withdraw()
        elif respuesta == "aplicacion":
            self._cerrar = True
            try:
                self.controlador.cerrar()
            except Exception:
                log.exception("No se pudo cerrar la aplicación")
                self._cerrar = True

    def _preguntar_cierre(self):
        dialogo = tk.Toplevel(self.ventana)
        dialogo.title("Cerrar Contador Kick")
        dialogo.transient(self.ventana)
        dialogo.resizable(False, False)
        dialogo.configure(bg="#101418")

        contenedor = ttk.Frame(dialogo, style="Fondo.TFrame", padding=16)
        contenedor.pack(fill="both", expand=True)

        ttk.Label(
            contenedor,
            text="¿Cerrar la aplicación o solo esta ventana?",
            style="TLabel",
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor="w")
        ttk.Label(
            contenedor,
            text=(
                "Si cerrás solo la ventana, el contador sigue funcionando y "
                "podés volver a abrirla desde el icono de la bandeja."
            ),
            style="Suave.TLabel",
            wraplength=360,
        ).pack(anchor="w", pady=(6, 14))

        resultado = {"valor": "cancelar"}

        def elegir(valor):
            resultado["valor"] = valor
            dialogo.destroy()

        botones = ttk.Frame(contenedor, style="Fondo.TFrame")
        botones.pack(fill="x")
        ttk.Button(
            botones, text="Cancelar", command=lambda: elegir("cancelar")
        ).pack(side="left")
        ttk.Button(
            botones,
            text="Cerrar solo la ventana",
            command=lambda: elegir("ventana"),
        ).pack(side="left", padx=(6, 0))
        ttk.Button(
            botones,
            text="Cerrar la aplicación",
            command=lambda: elegir("aplicacion"),
        ).pack(side="right")

        dialogo.update_idletasks()
        ancho = dialogo.winfo_reqwidth()
        alto = dialogo.winfo_reqheight()
        x = self.ventana.winfo_rootx() + max(
            0, (self.ventana.winfo_width() - ancho) // 2
        )
        y = self.ventana.winfo_rooty() + max(
            0, (self.ventana.winfo_height() - alto) // 2
        )
        dialogo.geometry("+%s+%s" % (x, y))

        try:
            dialogo.grab_set()
            dialogo.focus_force()
            self.ventana.wait_window(dialogo)
        except tk.TclError:
            pass
        return resultado["valor"]

    def _abrir_configuracion(self):
        try:
            self.controlador.abrir_configuracion()
        except Exception:
            log.exception("No se pudo abrir la configuración")

    def _abrir_asistente(self):
        try:
            self.controlador.abrir_asistente()
        except Exception:
            log.exception("No se pudo abrir el asistente")

    def _abrir_overlay(self):
        try:
            self.controlador.abrir_overlay()
        except Exception:
            log.exception("No se pudo abrir el overlay")

    # -------------------------------------------------
    # Sincronización
    # -------------------------------------------------
    def _sincronizar(self):
        if self._cerrar:
            try:
                self.ventana.destroy()
            except tk.TclError:
                pass
            return

        if self._mostrar_pendiente:
            self._mostrar_pendiente = False
            try:
                self.ventana.deiconify()
                self.ventana.lift()
                self.ventana.attributes("-topmost", True)
                self.ventana.focus_force()
            except tk.TclError:
                pass

        try:
            perfiles = self.controlador.listar()
            activo = self.controlador.activo()
            valor = self.controlador.contador()
        except Exception:
            log.exception("No se pudo actualizar la ventana")
            self.ventana.after(300, self._sincronizar)
            return

        nombres = tuple(perfil["nombre"] for perfil in perfiles)

        if nombres != self._ultimos_perfiles:
            self._cargar_perfiles(perfiles, activo)
            self._ultimos_perfiles = nombres
            self._ultimo_activo = activo
        elif activo != self._ultimo_activo:
            self._seleccionar_perfil(nombres, activo)
            self._ultimo_activo = activo

        if valor != self._ultimo_valor:
            self._mostrar_valor(valor)
            self._ultimo_valor = valor

        self.ventana.after(300, self._sincronizar)

    def _cargar_perfiles(self, perfiles, activo):
        self._actualizando = True
        try:
            nombres = [perfil["nombre"] for perfil in perfiles]
            self.combo["values"] = nombres
            if activo in nombres:
                self.combo.set(activo)
            elif nombres:
                self.combo.set(nombres[0])
            else:
                self.combo.set("")
        finally:
            self._actualizando = False

    def _seleccionar_perfil(self, nombres, activo):
        self._actualizando = True
        try:
            self.combo.set(activo if activo in nombres else "")
        finally:
            self._actualizando = False

    def _mostrar_valor(self, valor):
        texto = f"{int(valor):,}".replace(",", ".")
        self.valor.configure(text=texto)

    # -------------------------------------------------
    # Acciones
    # -------------------------------------------------
    def _al_cambiar_combo(self, evento=None):
        if self._actualizando:
            return

        nombre = self.combo.get()
        if not nombre or nombre == self.controlador.activo():
            return

        if not self.controlador.cambiar(nombre):
            self._mensaje_error("No se pudo cambiar al perfil '%s'." % nombre)
            self._ultimos_perfiles = None
            self._sincronizar()
            return

        self._limpiar_mensaje()

    def _al_agregar_perfil(self):
        nombre = simpledialog.askstring(
            "Nuevo perfil",
            "Nombre del perfil:",
            parent=self.ventana,
        )
        nombre = (nombre or "").strip()
        if not nombre:
            return

        try:
            self.controlador.crear(nombre)
        except ValueError as error:
            self._mensaje_error(str(error))
            return
        except Exception:
            log.exception("No se pudo crear el perfil")
            self._mensaje_error("No se pudo crear el perfil.")
            return

        self._limpiar_mensaje()
        self._ultimos_perfiles = None

    def _al_sumar(self, evento=None):
        self._ajustar(1)

    def _al_restar(self):
        self._ajustar(-1)

    def _ajustar(self, signo):
        cantidad = self._leer_cantidad()
        if cantidad is None:
            return

        self._limpiar_mensaje()
        try:
            self.controlador.aplicar(signo * cantidad)
        except Exception:
            log.exception("No se pudo cambiar el contador")
            self._mensaje_error("No se pudo cambiar el contador.")

    def _leer_cantidad(self):
        texto = self.entrada.get().strip()
        if not texto.isdigit():
            self._mensaje_error("Ingresá un número entero mayor que 0.")
            return None

        cantidad = int(texto)
        if cantidad <= 0:
            self._mensaje_error("Ingresá un número entero mayor que 0.")
            return None

        maximo = self.controlador.maximo()
        if maximo and cantidad > maximo:
            self._mensaje_error("El máximo por operación es %s." % maximo)
            return None

        return cantidad

    def _mensaje_error(self, texto):
        self.mensaje.configure(text=texto)

    def _limpiar_mensaje(self):
        self.mensaje.configure(text="")
