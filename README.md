# PUMA | Sistema de Gestión de Comercio Internacional

Sistema de información para la importación de mercancía de PUMA (calzado, ropa y accesorios):
registro y validación de embarques, costeo de importación, rastreo, recepción en el centro de
distribución, expediente documental y reportes.

Proyecto de la materia Sistemas de Información, Universidad de Guanajuato, Campus Irapuato-Salamanca.

## Arquitectura

| Capa | Tecnología | Archivos |
|---|---|---|
| Front-End | HTML, CSS y JavaScript | `templates/`, `static/` |
| Back-End | Python 3.11 con Flask | `app.py` (rutas y permisos), `logica.py` (reglas de negocio) |
| Acceso a datos | `mysql-connector-python` | `datos.py` |
| Base de datos | MySQL 8, 12 tablas | `base_datos/base_proyecto.sql` |

Flujo: Usuario -> Front-End -> Back-End -> MySQL -> Back-End -> Front-End -> Usuario.

## Requisitos

- Python 3.10 o superior
- MySQL Server 8 y MySQL Workbench
- Git

## Cómo ejecutarlo

1. Clonar el repositorio y entrar a la carpeta del proyecto.

2. Crear y activar el entorno virtual (Windows PowerShell):

        python -m venv venv
        .\venv\Scripts\Activate.ps1

3. Instalar las dependencias:

        pip install -r requirements.txt

4. Crear la base de datos: abrir `base_datos/base_completa.sql` en MySQL Workbench y ejecutarlo completo.
   El script **borra la base `puma_comercio` si ya existe**.

5. Crear el usuario de MySQL de la aplicación (con permisos limitados), cambiando la contraseña:

        CREATE USER 'puma_app'@'localhost' IDENTIFIED BY 'TU_CONTRASEÑA';
        GRANT SELECT, INSERT, UPDATE, DELETE ON puma_comercio.* TO 'puma_app'@'localhost';
        FLUSH PRIVILEGES;

6. Configurar la conexión: copiar `config_bd.ejemplo.py` como `config_bd.py` y escribir la
   contraseña del paso anterior. Este archivo está en `.gitignore` y no se sube a Git.

7. Iniciar el servidor:

        python app.py

8. Abrir http://127.0.0.1:5000 en el navegador.

## Usuarios de prueba

| Usuario | Contraseña | Rol |
|---|---|---|
| laura | trafico123 | Ejecutivo de tráfico |
| carlos | aduana123 | Agente aduanal |
| andrea | finanzas123 | Gerencia / Finanzas |
| marco | recepcion123 | Personal de CD |
| admin | admin123 | Administrador |

Son credenciales de prueba. El administrador puede crear usuarios nuevos, cambiar contraseñas y desactivar accesos.

## Permisos por rol

| Función | Ejecutivo | Agente | Gerencia | Personal de CD | Administrador |
|---|:---:|:---:|:---:|:---:|:---:|
| Dashboard y listado de embarques | ✔ | ✔ | ✔ | ✔ | ✔ |
| Registrar y validar embarques | ✔ | | | | ✔ |
| Editar embarques (hasta antes de Liberado) | ✔ | | | | ✔ |
| Eliminar embarques (solo En origen) | | | | | ✔ |
| Cambiar estatus | En transito, En puerto | Liberado | | | Todos |
| Costeo | | ✔ | ✔ | | ✔ |
| Rastreo | ✔ | ✔ | | | ✔ |
| Registrar recepción en el CD | | | | ✔ | ✔ |
| Ver expediente | ✔ | ✔ | ✔ | Parcial | ✔ |
| Registrar documentos del expediente | ✔ | ✔ | | | ✔ |
| Reportes y exportación a CSV | | ✔ | ✔ | | ✔ |
| Gestión de usuarios | | | | | ✔ |

Los permisos se validan en el servidor en cada solicitud. El menú solo oculta opciones por comodidad.

## Funciones

- **Acceso:** inicio de sesión con roles, contraseñas con hash y revisión de la sesión en cada solicitud.
- **Registro y validación:** captura de embarques con validación de datos; cotejo pedido contra factura (Coincide, Faltante, Excedente).
- **Costeo:** IGI, DTA, IVA y costo aterrizado por SKU y por pieza, en USD y MXN.
- **Estatus e historial:** En origen, En transito, En puerto, Liberado y Entregado en CD, con fecha, usuario y comentario.
- **Rastreo:** búsqueda por contenedor o por SKU, ficha con días en puerto y costo de demora, y línea de tiempo.
- **Edición y eliminación** de embarques con reglas por estatus y confirmación.
- **Recepción en el centro de distribución:** cantidad recibida y dañada por SKU contra lo facturado.
- **Expediente documental:** datos, cotejo, costeo, historial, recepción y registro de 5 documentos (factura, lista de empaque, certificado de origen, conocimiento de embarque y pedimento), con indicador de completitud e impresión.
- **Dashboard y alertas:** demora en puerto, retraso en tránsito, discrepancias en documentos y en recepción, y expediente incompleto.
- **Reportes:** costo aterrizado por pieza, demoras en puerto y discrepancias, con exportación a CSV.
- **Gestión de usuarios:** alta, edición, cambio de contraseña y desactivación (baja lógica).

## Base de datos

12 tablas: `roles`, `usuarios`, `puertos`, `fracciones_arancelarias`, `productos`, `parametros`,
`embarques`, `detalle_embarque`, `historial_estatus`, `recepciones`, `recepcion_detalle` y
`documentos_embarque`.

Para reconstruirla solo se necesita `base_datos/base_completa.sql`. Los demás archivos de `base_datos/`
(`crear_tablas.sql`, `cambios_fase1.sql` a `cambios_fase5.sql`, `cargar_datos.py`, `crear_usuario_cd.py`)
documentan cómo se construyó por fases y no hace falta ejecutarlos.

## Estructura del proyecto

        app.py                  Rutas, sesión y control de acceso
        logica.py               Reglas de negocio y cálculos
        datos.py                Acceso a MySQL
        config_bd.ejemplo.py    Plantilla de la conexión (config_bd.py no se sube a Git)
        templates/              Pantallas HTML
        static/css/             Estilos
        static/js/              JavaScript de cada pantalla
        base_datos/             Scripts SQL y de carga

## Seguridad

- Contraseñas de usuarios guardadas con hash; nunca se muestran ni se envían al navegador.
- Credenciales de MySQL fuera del código y del repositorio (`config_bd.py` ignorado por Git).
- Usuario de MySQL con permisos limitados a la base del sistema.
- Consultas con parámetros, para evitar inyección SQL.
- Control de acceso en el servidor y cierre de sesión inmediato al desactivar un usuario.
- Exportación a CSV con protección contra fórmulas de hoja de cálculo.

## Alcance y supuestos

- Los datos son ficticios. Las fracciones arancelarias y sus tasas son ilustrativas, no oficiales.
- El sistema usa la fecha real del día. Para fijar una fecha de simulación, insertar en `parametros`
  la clave `fecha_simulacion` con su `valor_fecha`.
- No se almacenan los documentos originales (PDF, XML o fotos); el expediente registra folio, fecha y observaciones.
- Servidor de desarrollo de Flask; no está preparado para producción.

## Control de versiones

Ramas: `main` (versiones estables), `develop` (integración) y una rama `feature/*` por funcionalidad,
fusionadas con `--no-ff`. Commits con prefijos `feat`, `fix`, `docs` y `chore`.
