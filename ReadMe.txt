-Para configurar el archivo .json abrirlo con el Block de Notas.

-Para encontrar la ChatroomId poner en como URL: https://kick.com/api/v2/channels/"Tu_Canal"
-Luego usando ctrl+F buscar "chatroom" y seleccionar los numeros que aparecen junto a id, lo copias sin dejar las comillas.

-Para ingresar los usuarios con permiso para usar los comandos ingresar los nicknames completamente en minuscula respetando signos y numeros siempre entre comillas.

-Los comandos son ("num" es el numero sin las comillas):
--!nset "num": Settear el contador a un numero especifico.
--!sumar o !sumar "num": Con esto se suma de a un 1 o con el numero que se especifique.
--!restar o !restar "num": Restar de a 1 o restar con el numero que se especifique.

-Para agregar a OBS:
--Agregá la fuente: Abrí OBS Studio. En tu panel de Fuentes (abajo al centro), hacé clic en el botón + y seleccioná Navegador (o Browser si lo tenés en inglés).
--Nombralo: Ponele un nombre fácil de identificar, y dale a Aceptar.
--Configurá la URL: Se te va a abrir una ventana de propiedades. En el campo que dice URL, borrá el link que viene por defecto y escribí exactamente esto:
http://127.0.0.1:5000

-Al ejecutar el .exe este se queda en segundo plano y se aloja en bandeja de iconos ocultos de la barra de tareas donde al darle click izquierdo da la opcion de cerrar. Es un icono verde y negro.


¡¡¡Hay posibilidades de que haya que darle whitelist en el firewall!!!