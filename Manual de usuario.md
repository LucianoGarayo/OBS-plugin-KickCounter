# Contador Kick — Manual de usuario

Contador Kick es un contador para tus transmisiones. Suma o resta puntos en pantalla y se puede controlar desde una ventana, una página web o el chat de Kick. También permite tener un contador distinto para cada juego.

---

## 1. Configuración inicial

### 1.1. Abrir el programa

- **Windows:** ejecutá `ContadorKick.exe`.
- **Linux:** ejecutá `ContadorKick` o `./iniciar.sh`.

El programa y el archivo `config.json` tienen que estar en la misma carpeta.

Al abrirse, aparece un icono verde y negro en la bandeja del sistema (al lado del reloj). En Linux también se abre la ventana del contador.

Desde ese icono podés abrir el overlay, administrar los perfiles, abrir la ventana, reiniciar el contador activo o cerrar el programa por completo.

### 1.2. Conectar con tu canal de Kick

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

Después de cambiar estos valores, guardá `config.json` y reiniciá el programa.

### 1.6. Mostrar el contador en OBS

1. En OBS, agregá una fuente de tipo **Navegador**.
2. En la dirección, escribí: `http://127.0.0.1:5000`
3. Elegí el ancho y alto del área donde querés el número. Si querés que pueda aparecer en cualquier esquina, usá el tamaño completo de tu escena.
4. Dejá el fondo transparente. La página ya está preparada para eso.
5. Ajustá la posición con los valores `horizontal` y `vertical` de `config.json`, o moviendo la fuente en OBS.

Para ver cómo queda sin abrir OBS, usá **Abrir overlay** desde el icono de la bandeja.

Los cambios del contador y de los perfiles se guardan solos. Los cambios de `config.json` necesitan que reinicies el programa.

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

> El administrador web sirve para manejar los perfiles. El valor del contador se cambia desde la ventana de escritorio o desde el chat.

---

## 3. Ventana de escritorio

En Linux, el programa abre una ventana pequeña pensada para dejar en una esquina.

Si la cerraste, podés volver a abrirla desde el icono de la bandeja con **Abrir ventana**.

La ventana se coloca en la esquina inferior derecha y queda siempre visible sobre otros programas. También la podés arrastrar a otra esquina.

### Partes de la ventana

- **Contador:** muestra el valor actual del perfil activo.
- **Perfil:** menú desplegable para cambiar de juego.
- **Botón + (al lado del perfil):** crea un perfil nuevo y lo activa al instante.
- **Campo del centro:** cantidad que querés sumar o restar. Por defecto muestra `1`.
- **Botón −:** resta la cantidad indicada.
- **Botón +:** suma la cantidad indicada.

Si escribís un número y presionás **Enter**, se suma. Para restar, usá el botón **−**.

### Cerrar la ventana

Al hacer clic en la **X** aparece una pregunta:

- **Cerrar solo la ventana:** oculta la ventana, pero el contador, el chat y el overlay siguen funcionando. Podés volver a abrirla desde la bandeja.
- **Cerrar la aplicación:** cierra todo.
- **Cancelar:** no hace nada.

En Windows la ventana de escritorio no está disponible. En ese caso se usa el icono de la bandeja y el administrador web.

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

## 5. Problemas frecuentes

**No pasan los comandos del chat**
Revisá que tu usuario esté en `"usuarios_permitidos"`, que el canal esté bien escrito y que el programa esté conectado.

**OBS no muestra el contador**
Verificá que en la fuente Navegador esté la dirección `http://127.0.0.1:5000` y que el programa esté abierto. Probá actualizar la fuente.

**No aparece el icono en la bandeja**
En Linux puede faltar el complemento de indicadores del panel. Mientras tanto, podés abrir el administrador web desde el navegador.

**Cambié `config.json` y no veo el cambio**
Cerrá y volvé a abrir el programa.

**No puedo borrar un perfil**
Es el perfil activo. Activá otro perfil y después borralo.
