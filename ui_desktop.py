# -*- coding: utf-8 -*-
"""Ventana de escritorio GTK para Contador Kick (Linux)."""

import logging

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk

log = logging.getLogger(__name__)


class VentanaContador:
    """Ventana compacta con los controles del contador y los perfiles."""

    def __init__(self, controlador):
        self.controlador = controlador
        self._actualizando = False
        self._ultimos_perfiles = None
        self._ultimo_activo = None
        self._ultimo_valor = None
        self._construir()

    # -------------------------------------------------
    # Construcción de la interfaz
    # -------------------------------------------------
    def _construir(self):
        self.ventana = Gtk.Window(title="Contador Kick")
        self.ventana.set_default_size(300, -1)
        self.ventana.set_resizable(False)
        self.ventana.set_border_width(10)
        self.ventana.set_keep_above(True)
        self.ventana.connect("delete-event", self._al_cerrar_ventana)

        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.ventana.add(caja)

        # Valor actual
        fila_valor = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        etiqueta_valor = Gtk.Label(label="Contador")
        etiqueta_valor.set_xalign(0)
        fila_valor.pack_start(etiqueta_valor, False, False, 0)

        self.valor = Gtk.Label()
        self.valor.set_xalign(1)
        self.valor.set_hexpand(True)
        fila_valor.pack_start(self.valor, True, True, 0)
        caja.pack_start(fila_valor, False, False, 0)

        # Perfil activo + agregar
        fila_perfil = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        etiqueta_perfil = Gtk.Label(label="Perfil")
        etiqueta_perfil.set_xalign(0)
        fila_perfil.pack_start(etiqueta_perfil, False, False, 0)

        self.combo = Gtk.ComboBoxText()
        self.combo.set_hexpand(True)
        self.combo.connect("changed", self._al_cambiar_combo)
        fila_perfil.pack_start(self.combo, True, True, 0)

        self.boton_agregar = Gtk.Button(label="+")
        self.boton_agregar.set_tooltip_text("Agregar un perfil nuevo")
        self.boton_agregar.connect("clicked", self._al_agregar_perfil)
        fila_perfil.pack_start(self.boton_agregar, False, False, 0)
        caja.pack_start(fila_perfil, False, False, 0)

        # Restar / cantidad / sumar
        fila_control = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.boton_restar = Gtk.Button(label="−")
        self.boton_restar.set_tooltip_text("Restar la cantidad indicada")
        self.boton_restar.connect("clicked", self._al_restar)
        fila_control.pack_start(self.boton_restar, True, True, 0)

        self.entrada = Gtk.Entry()
        self.entrada.set_text("1")
        self.entrada.set_alignment(0.5)
        self.entrada.set_width_chars(6)
        self.entrada.set_max_width_chars(8)
        self.entrada.set_tooltip_text("Cantidad a sumar o restar")
        self.entrada.connect("activate", self._al_sumar)
        fila_control.pack_start(self.entrada, False, False, 0)

        self.boton_sumar = Gtk.Button(label="+")
        self.boton_sumar.set_tooltip_text("Sumar la cantidad indicada")
        self.boton_sumar.connect("clicked", self._al_sumar)
        fila_control.pack_start(self.boton_sumar, True, True, 0)
        caja.pack_start(fila_control, False, False, 0)

        # Mensajes de error / validación
        self.mensaje = Gtk.Label()
        self.mensaje.set_xalign(0)
        self.mensaje.set_line_wrap(True)
        self.mensaje.set_no_show_all(True)
        caja.pack_start(self.mensaje, False, False, 0)

        self._sincronizar()
        GLib.timeout_add(300, self._sincronizar)

    # -------------------------------------------------
    # Mostrar / cerrar
    # -------------------------------------------------
    def mostrar(self):
        """Muestra la ventana y la lleva al frente."""
        self.ventana.show_all()
        self.mensaje.hide()
        self.ventana.present()
        GLib.idle_add(self._colocar_en_esquina)

    def cerrar_bucle(self):
        """Cierra el bucle principal de GTK."""
        Gtk.main_quit()

    def destruir(self):
        try:
            self.ventana.destroy()
        except Exception:
            pass

    def _colocar_en_esquina(self):
        """Coloca la ventana en la esquina inferior derecha de la pantalla."""
        try:
            display = Gdk.Display.get_default()
            monitor = None
            if display is not None:
                monitor = display.get_primary_monitor() or display.get_monitor(0)

            if monitor is not None:
                area = monitor.get_workarea()
                ancho, alto = self.ventana.get_size()
                if ancho <= 1 or alto <= 1:
                    _, natural = self.ventana.get_preferred_size()
                    ancho = natural.width
                    alto = natural.height

                x = area.x + area.width - ancho - 16
                y = area.y + area.height - alto - 16
                self.ventana.move(max(area.x, x), max(area.y, y))
        except Exception:
            log.exception("No se pudo colocar la ventana en la esquina")

        return False

    def _al_cerrar_ventana(self, ventana, evento):
        dialogo = Gtk.MessageDialog(
            transient_for=ventana,
            flags=0,
            message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.NONE,
            text="¿Cerrar la aplicación o solo esta ventana?",
        )
        dialogo.format_secondary_text(
            "Si cerrás solo la ventana, el contador sigue funcionando y "
            "podés volver a abrirla desde el icono de la bandeja."
        )
        dialogo.add_button("Cancelar", Gtk.ResponseType.CANCEL)
        dialogo.add_button(
            "Cerrar solo la ventana", Gtk.ResponseType.NO
        )
        dialogo.add_button(
            "Cerrar la aplicación", Gtk.ResponseType.YES
        )
        dialogo.set_default_response(Gtk.ResponseType.NO)

        respuesta = dialogo.run()
        dialogo.destroy()

        if respuesta == Gtk.ResponseType.YES:
            self.cerrar_aplicacion()
        elif respuesta == Gtk.ResponseType.NO:
            ventana.hide()

        return True

    def cerrar_aplicacion(self):
        try:
            self.controlador.cerrar()
        except Exception:
            log.exception("No se pudo cerrar la aplicación")
            Gtk.main_quit()

    # -------------------------------------------------
    # Sincronización con el estado de la aplicación
    # -------------------------------------------------
    def _sincronizar(self):
        try:
            perfiles = self.controlador.listar()
            activo = self.controlador.activo()
            valor = self.controlador.contador()
        except Exception:
            log.exception("No se pudo actualizar la ventana")
            return True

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

        return True

    def _cargar_perfiles(self, perfiles, activo):
        self._actualizando = True
        try:
            self.combo.remove_all()
            for perfil in perfiles:
                self.combo.append_text(perfil["nombre"])

            indice = next(
                (
                    posicion
                    for posicion, perfil in enumerate(perfiles)
                    if perfil["nombre"] == activo
                ),
                -1,
            )
            self.combo.set_active(indice)
        finally:
            self._actualizando = False

    def _seleccionar_perfil(self, nombres, activo):
        self._actualizando = True
        try:
            indice = nombres.index(activo) if activo in nombres else -1
            self.combo.set_active(indice)
        finally:
            self._actualizando = False

    def _mostrar_valor(self, valor):
        texto = f"{int(valor):,}".replace(",", ".")
        self.valor.set_markup(
            "<span size='x-large' weight='bold'>%s</span>" % texto
        )

    # -------------------------------------------------
    # Acciones
    # -------------------------------------------------
    def _al_cambiar_combo(self, combo):
        if self._actualizando:
            return

        nombre = combo.get_active_text()
        if not nombre or nombre == self.controlador.activo():
            return

        if not self.controlador.cambiar(nombre):
            self._mensaje_error(
                "No se pudo cambiar al perfil '%s'." % nombre
            )
            self._ultimos_perfiles = None
            self._sincronizar()
            return

        self._limpiar_mensaje()
        self._sincronizar()

    def _al_agregar_perfil(self, boton):
        dialogo = Gtk.Dialog(
            title="Nuevo perfil",
            transient_for=self.ventana,
            modal=True,
        )
        dialogo.add_button("Cancelar", Gtk.ResponseType.CANCEL)
        dialogo.add_button("Agregar", Gtk.ResponseType.OK)
        dialogo.set_default_response(Gtk.ResponseType.OK)

        contenido = dialogo.get_content_area()
        contenido.set_spacing(8)
        contenido.set_border_width(10)

        etiqueta = Gtk.Label(label="Nombre del perfil:")
        etiqueta.set_xalign(0)
        contenido.pack_start(etiqueta, False, False, 0)

        entrada = Gtk.Entry()
        entrada.set_activates_default(True)
        entrada.set_max_length(40)
        contenido.pack_start(entrada, False, False, 0)

        dialogo.show_all()
        respuesta = dialogo.run()
        nombre = entrada.get_text().strip()
        dialogo.destroy()

        if respuesta != Gtk.ResponseType.OK or not nombre:
            return

        try:
            self.controlador.crear(nombre)
        except ValueError as error:
            self._mensaje_error(str(error))
            return

        self._limpiar_mensaje()
        self._ultimos_perfiles = None
        self._sincronizar()

    def _al_sumar(self, widget=None):
        self._ajustar(1)

    def _al_restar(self, widget=None):
        self._ajustar(-1)

    def _ajustar(self, signo):
        cantidad = self._leer_cantidad()
        if cantidad is None:
            return

        self._limpiar_mensaje()
        self.controlador.aplicar(signo * cantidad)
        self._sincronizar()

    def _leer_cantidad(self):
        texto = self.entrada.get_text().strip()

        if not texto.isdigit():
            self._mensaje_error("Ingresá un número entero mayor que 0.")
            return None

        cantidad = int(texto)
        if cantidad <= 0:
            self._mensaje_error("Ingresá un número entero mayor que 0.")
            return None

        maximo = self.controlador.maximo()
        if maximo and cantidad > maximo:
            self._mensaje_error(
                "El máximo por operación es %s." % maximo
            )
            return None

        return cantidad

    def _mensaje_error(self, texto):
        self.mensaje.set_markup(
            "<span foreground='#c62828'>%s</span>"
            % GLib.markup_escape_text(texto)
        )
        self.mensaje.show()

    def _limpiar_mensaje(self):
        self.mensaje.set_text("")
        self.mensaje.hide()


def ejecutar_bucle():
    """Ejecuta el bucle principal de GTK."""
    Gtk.main()
