# Contador Kick — Manual de usuario

Contador Kick es un contador para tus transmisiones. Suma o resta puntos en pantalla y se puede controlar desde una ventana, una página web o el chat de Kick. También permite tener un contador distinto para cada juego.

Incluye una página de configuración con vista previa del overlay, atajos de teclado globales, integración con OBS WebSocket y copias de seguridad automáticas.

---

## Instalación en Windows 10 y 11

1. Ejecutá `ContadorKick-Instalador-1.0.0.exe`.
2. Si Windows muestra el aviso de SmartScreen, elegí **Más información** y después **Ejecutar de todas formas**. El instalador no está firmado digitalmente.
3. Elegí la carpeta donde querés instalarlo. Por defecto se propone `%LOCALAPPDATA%\Programs\Contador Kick`, que no necesita permisos de administrador.
4. Marcá si querés un acceso directo en el escritorio y si querés que se inicie junto con Windows.
5. Terminá la instalación y dejá marcada la opción **Ejecutar Contador Kick**.

El programa guarda `contador.txt`, `perfiles.json`, `contador.log` y la carpeta `copias/` en la misma carpeta donde se instala. Por eso el instalador no permite elegir `C:\Program Files` ni otras carpetas protegidas: elegí una carpeta donde tu usuario pueda escribir.

Para desinstalarlo, usá **Configuración → Aplicaciones → Contador Kick** o el acceso **Desinstalar Contador Kick** del menú Inicio. Tus datos se conservan en la carpeta de instalación.

---

## 1. Configuración inicial

### 1.1. Abrir el programa

- **Windows:** ejecutá `ContadorKick.exe`.
- **Linux:** ejecutá `ContadorKick` o `./iniciar.sh`.

El programa y el archivo `config.json` tienen que estar en la misma carpeta.

Al abrirse, aparece un icono verde y negro en la bandeja del sistema (al lado del reloj). En Linux también se abre la ventana del contador.

Desde ese icono podés abrir el overlay, administrar los perfiles, abrir la ventana, reiniciar el contador activo o cerrar el programa por completo.

### 1.2. Conectar con tu canal de Kick

La forma más fácil es usar la página de configuración o el asistente. Al abrir el programa por primera vez, se abre el navegador en el **Asistente de configuración**, que te guía en tres pasos. Si no se abrió, entrá a `http://127.0.0.1:5000/configuracion` o elegí **Configuración** en el icono de la bandeja.

También podés editar `config.json` a mano:

1. Abrí `config.json` con el Bloc de notas o un editor de texto.
2. Buscá la línea `"channel"` y escribí el nombre de tu canal, sin `@`. Por ejemplo:

   ```json
   "channel": "tucanal",
   ```

3. Guardá el archivo y volvé a abrir el programa.

Si el programa no encuentra tu canal, también podés completar el número de chat:

1. Abrí en el navegador: `https://kick.com/api/v2/channels/tucanal`
2. Buscá la palabra `chatroom`.
3. Copiá el número que aparece en `"id"`.
4. Pegalo en `config.json`, en la línea `"chatroom_id"`.

No hace falta completar las dos opciones: con `channel` o con `chatroom_id` alcanza.

### 1.3. Elegir quién puede usar los comandos

En `"usuarios_permitidos"` va la lista de usuarios de Kick que pueden cambiar el contador desde el chat. Los demás serán ignorados.

```json
"usuarios_permitidos": ["tuusuario", "moderador1", "moderador2"],
```

Escribí los nombres separados por comas y entre comillas. Si la lista queda vacía, ningún comando del chat funcionará.

### 1.4. Ajustes del contador

| Ajuste | Para qué sirve |
|---|---|
| `permitir_negativos` | Si está en `false`, el contador no baja de 0. |
| `max_cambio` | Cantidad máxima que se puede sumar o restar con un comando. |
| `perfil_inicial` | Nombre del primer perfil. Solo se usa la primera vez. |
| `mostrar_perfil` | Si está en `true`, el overlay muestra el nombre del perfil activo. |

### 1.5. Personalizar el número

Dentro de `"overlay"` podés cambiar el aspecto del contador:

| Ajuste | Para qué sirve |
|---|---|
| `color` | Color del número. Por ejemplo `"#ffffff"` (blanco) o `"#53fc18"` (verde). |
| `contorno` | Color del borde del número. Por ejemplo `"#000000"` (negro). |
| `font_size` | Tamaño del número. El valor por defecto es `120`. |
| `font_family` | Tipo de letra. Por ejemplo `"Arial Black"`. |
| `prefijo` | Texto que aparece antes del número. Por ejemplo `"Puntos: "`. |
| `sufijo` | Texto que aparece después del número. Por ejemplo `" pts"`. |
| `separador_miles` | Si está en `true`, muestra `1.000` en vez de `1000`. |
| `animacion` | Si está en `true`, el número hace un pequeño salto al cambiar. |
| `horizontal` | Posición horizontal: `left`, `center` o `right`. |
| `vertical` | Posición vertical: `top`, `middle` o `bottom`. |
| `fondo` | Color de fondo. Usá `"transparent"` para que OBS muestre solo el número. |

Después de cambiar estos valores podés guardar `config.json` y reiniciar el programa, o usar la página de configuración para ver el resultado al instante y aplicarlo sin reiniciar.

### 1.6. Mostrar el contador en OBS

1. En OBS, agregá una fuente de tipo **Navegador**.
2. En la dirección, escribí: `http://127.0.0.1:5000`
3. Elegí el ancho y alto del área donde querés el número. Si querés que pueda aparecer en cualquier esquina, usá el tamaño completo de tu escena.
4. Dejá el fondo transparente. La página ya está preparada para eso.
5. Ajustá la posición con los valores `horizontal` y `vertical` de `config.json`, o moviendo la fuente en OBS.

Para ver cómo queda sin abrir OBS, usá **Abrir overlay** desde el icono de la bandeja.

Los cambios del contador y de los perfiles se guardan solos. Los cambios de estilo hechos desde la página de configuración se aplican en vivo; los cambios de `host` o `puerto` necesitan reiniciar el programa.

---

## 2. Administrador web

Es la forma más cómoda de manejar los perfiles desde el navegador.

Para abrirlo:

- Hacé clic en el icono de la bandeja y elegí **Administrar perfiles**, o
- Abrí `http://127.0.0.1:5000/perfiles`

Desde esta página podés:

- Ver el perfil activo y el valor de cada perfil.
- **Agregar** un perfil nuevo. Si marcás **Activar al crear**, se usa enseguida.
- **Activar** el perfil que quieras usar.
- **Renombrar** un perfil.
- **Borrar** un perfil.

No se puede borrar el perfil activo. Si querés eliminarlo, primero activá otro.

La página se actualiza sola cada pocos segundos. Cuando guardás un cambio, aparece el mensaje **Cambios guardados**.

La sección **Token de API** solo se usa si el programa está protegido con un token. Si no configuraste uno, podés ignorarla.

> El administrador web sirve para manejar los perfiles. Para cambiar el canal, el estilo, los atajos o OBS, usá la página de configuración (sección 5).

---

## 3. Ventana de escritorio

El programa abre una ventana pequeña pensada para dejar en una esquina. En Linux usa GTK y en Windows/macOS usa Tkinter; si una interfaz no está disponible, prueba la otra.

Si la cerraste, podés volver a abrirla desde el icono de la bandeja con **Abrir ventana**.

La ventana se coloca en la esquina inferior derecha y queda siempre visible sobre otros programas. También la podés arrastrar a otra esquina.

### Partes de la ventana

- **Contador:** muestra el valor actual del perfil activo.
- **Perfil:** menú desplegable para cambiar de juego.
- **Botón + (al lado del perfil):** crea un perfil nuevo y lo activa al instante.
- **Campo del centro:** cantidad que querés sumar o restar. Por defecto muestra `1`.
- **Botón −:** resta la cantidad indicada.
- **Botón +:** suma la cantidad indicada.
- **Ajustes:** abre la página de configuración.
- **Overlay:** abre el overlay en el navegador.
- **Asistente:** abre el asistente de configuración.

Si escribís un número y presionás **Enter**, se suma. Para restar, usá el botón **−**.

### Cerrar la ventana

Al hacer clic en la **X** aparece una pregunta:

- **Cerrar solo la ventana:** oculta la ventana, pero el contador, el chat y el overlay siguen funcionando. Podés volver a abrirla desde la bandeja.
- **Cerrar la aplicación:** cierra todo.
- **Cancelar:** no hace nada.

En Windows ahora también está disponible la ventana de escritorio. Si no se puede abrir, el programa sigue funcionando con el icono de la bandeja y el administrador web.

---

## 4. Comandos del chat

Los comandos se escriben en el chat de Kick. Solo funcionan con los usuarios que estén en `"usuarios_permitidos"`.

| Comando | Qué hace |
|---|---|
| `!sumar` | Suma 1 al perfil activo. |
| `!sumar 10` | Suma 10 al perfil activo. |
| `!restar` | Resta 1 al perfil activo. |
| `!restar 10` | Resta 10 al perfil activo. |
| `!nset 100` | Deja el contador en 100. |
| `!reset` | Vuelve el contador a 0. |
| `!perfil Minecraft` | Cambia al perfil llamado Minecraft. |

Notas:

- No importan las mayúsculas ni las minúsculas.
- Los nombres de perfil con espacios se escriben tal cual: `!perfil Elden Ring`.
- Si `permitir_negativos` está en `false`, el contador no baja de 0.
- `max_cambio` limita cuánto se puede sumar o restar con `!sumar` y `!restar`.
- Cada perfil tiene su propio contador. Los comandos siempre afectan al perfil activo.

---

## 5. Página de configuración y editor del overlay

Es la página más importante para dejar todo listo sin editar archivos.

Para abrirla:

- En el navegador: `http://127.0.0.1:5000/configuracion`
- Desde el icono de la bandeja: **Configuración**
- Desde la ventana de escritorio: botón **Ajustes**

Arriba vas a ver tres accesos rápidos: **Abrir overlay**, **Perfiles** y el estado del chat, los atajos y OBS.

La página tiene tres partes:

1. **Canal y permisos:** nombre del canal, número de chat (opcional), usuarios permitidos, máximo por comando, token de API y opciones como permitir negativos o mostrar el perfil.
2. **Estilo del overlay:** colores del número, contorno y fondo, tipo y tamaño de letra, texto antes y después del número, separador de miles, animación y posición.
3. **Atajos, OBS y copias:** atajos globales, conexión con OBS y administración de copias de seguridad.

Al lado derecho hay una **vista previa** que usa el valor real del contador. Los cambios de color, tamaño, letra y posición se ven al instante, pero no se guardan hasta presionar **Guardar cambios**. Para volver atrás, usá **Descartar cambios**.

### Secretos y token

El token de API y la contraseña de OBS nunca se muestran en la página. Si dejás esos campos vacíos, se conserva el valor guardado. Si querés borrarlos, marcá **Quitar el token actual** o **Quitar la contraseña guardada**.

Si el programa tiene token, la página te lo pide antes de mostrar la configuración. El token se guarda solo en esa pestaña del navegador.

### Qué se aplica al instante

- El estilo del overlay se actualiza en las fuentes de OBS que ya estén abiertas.
- Los atajos y la conexión con OBS se vuelven a configurar solos.
- El chat se reconecta si cambiás el canal.
- Los cambios de **servidor** o **puerto** del programa necesitan reiniciar la aplicación.

---

## 6. Atajos de teclado globales

Sirven para sumar, restar o reiniciar sin enfocar la ventana del contador. Funcionan aunque estés usando OBS o el juego.

Para activarlos:

1. Abrí la página de configuración.
2. Marcá **Activar atajos globales**.
3. Escribí las combinaciones. El formato es con `+` y las teclas especiales entre `<>`. Por ejemplo:

   ```text
   <ctrl>+<alt>+up
   <ctrl>+<alt>+down
   <ctrl>+<alt>+0
   <ctrl>+<alt>+F8
   ```

4. Elegí la **cantidad por atajo**. Si ponés `5`, cada vez que uses el atajo suma o resta 5.
5. Guardá los cambios.

El estado de los atajos aparece en la página de configuración y en **Estado**. Si una combinación ya la usa otro programa, el sistema puede rechazarla; probá con otra.

En Linux los atajos usan X11. En Wayland pueden no funcionar según la distribución. En Windows y macOS funcionan con el sistema operativo.

---

## 7. Integración con OBS WebSocket

El programa puede crear o actualizar solo la fuente de tipo **Navegador** en OBS, sin que tengas que copiar la dirección a mano.

Primero activá WebSocket en OBS:

1. Abrí OBS.
2. Andá a **Herramientas → Configuración de WebSocket**.
3. Marcá **Habilitar servidor WebSocket**.
4. Anotá el **puerto** (por defecto `4455`) y la **contraseña** si la tiene.

Después, en la página de configuración:

1. En **Integración con OBS**, completá el servidor (`127.0.0.1` si OBS está en la misma computadora), el puerto y la contraseña.
2. Si querés, elegí una **escena**. Si la dejás vacía, se usa la escena que está al aire.
3. Elegí el **nombre de la fuente** (por defecto `Contador Kick`) y el ancho y alto.
4. Presioná **Probar conexión** para comprobar los datos.
5. Presioná **Aplicar ahora** para crear o actualizar la fuente.
6. Si marcás **Crear o actualizar la fuente al iniciar**, se hace solo cada vez que abrís el programa.

La fuente usa automáticamente la dirección del overlay. Si cambiás el puerto del programa, volvé a aplicar la fuente desde la página de configuración.

---

## 8. Copias de seguridad, exportar e importar

Las copias guardan **los perfiles y la configuración** en la carpeta `copias`, al lado del programa.

El programa crea una copia automáticamente:

- Al iniciar.
- Antes de guardar la configuración.
- Antes de importar un respaldo.
- Antes de restaurar una copia.

Se conservan las últimas 20 copias por defecto. Podés cambiar ese número en **Copias a conservar**.

Desde la página de configuración también podés:

- **Crear copia ahora:** guarda una copia manual.
- **Exportar:** descarga un archivo JSON con perfiles y configuración.
- **Importar:** carga un archivo exportado o una copia.
- **Restaurar:** vuelve al estado de una copia de la lista. Antes de restaurar se guarda el estado actual.

Desde el icono de la bandeja también está **Crear copia de seguridad**.

> Los respaldos incluyen el token de API y la contraseña de OBS. Guardalos en un lugar privado y no los compartas.

---

## 9. Asistente de configuración

Es una guía de tres pasos para dejar el programa listo la primera vez.

Se abre solo la primera vez que iniciás el programa. También lo podés abrir desde:

- El icono de la bandeja: **Asistente de configuración**.
- La ventana de escritorio: botón **Asistente**.
- El navegador: `http://127.0.0.1:5000/configuracion?asistente=1`

Los pasos son:

1. **Canal y permisos:** nombre del canal, usuarios y token.
2. **Estilo del overlay:** colores, tamaño y posición, con vista previa.
3. **Atajos, OBS y copias:** todo lo opcional.

Al presionar **Finalizar** se guarda la configuración y el asistente no vuelve a abrirse solo. Si querés repasarlo, abrilo desde la bandeja.

---

## 10. Problemas frecuentes

**No pasan los comandos del chat**
Revisá que tu usuario esté en `"usuarios_permitidos"`, que el canal esté bien escrito y que el programa esté conectado.

**OBS no muestra el contador**
Verificá que en la fuente Navegador esté la dirección `http://127.0.0.1:5000` y que el programa esté abierto. Probá actualizar la fuente. También podés usar **Aplicar ahora** en la página de configuración.

**OBS WebSocket no conecta**
Revisá que WebSocket esté habilitado en OBS, que el puerto coincida (normalmente `4455`) y que la contraseña sea correcta. Usá **Probar conexión** para ver el error exacto.

**No aparecen los atajos**
Puede que estén desactivados o que otra aplicación use la misma combinación. En Linux, Wayland puede impedir los atajos globales. Probá una combinación distinta y guardá de nuevo.

**No aparece el icono en la bandeja**
En Linux puede faltar el complemento de indicadores del panel. Mientras tanto, podés abrir el administrador web desde el navegador.

**Cambié `config.json` y no veo el cambio**
Cerrá y volvé a abrir el programa. Para evitar reinicios, usá la página de configuración: la mayoría de los cambios se aplican al instante.

**No puedo borrar un perfil**
Es el perfil activo. Activá otro perfil y después borralo.

**Se me borró la configuración o un perfil**
Entrá a la página de configuración y revisá la lista de **Copias de seguridad**. También podés importar un archivo exportado.
