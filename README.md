# Espacios

Plataforma donde un usuario (dueño de un workspace) comparte un reporte con sus clientes y platica con ellos sobre ese reporte dentro de un **espacio**.

Ejemplo: Pepsi tiene como cliente a Sabritas. Pepsi abre un espacio, elige el reporte de la campaña e invita a Sabritas. Dentro del espacio los dos ven el reporte y conversan.

## Estado del proyecto

- **Dueño:** consulta la métrica de espacios abiertos y las listas de su workspace. Puede abrir un espacio, compartir un reporte, invitar o quitar clientes y cerrar el espacio.
- **Cliente:** ve únicamente los espacios a los que está invitado, incluso si pertenecen a distintos dueños.
- **Conversación:** el dueño y los invitados pueden leer y enviar mensajes junto al reporte. Al cerrar el espacio, el historial queda disponible en modo de lectura.

Las funcionalidades de la sección «Por construir» de las [reglas de negocio](docs/reglas_negocio.md) están implementadas según la [especificación de interfaz](docs/especificacion_ui.md).

## Stack

| Capa | Tecnología |
| --- | --- |
| Front | React 18, TypeScript, Vite, react-router |
| Back | Python 3.12, FastAPI, SQLite (módulo `sqlite3` de la librería estándar) |
| Pruebas | pytest + TestClient de FastAPI |

## Cómo correrlo

### Opción A: Docker

Requiere Docker Desktop.

```bash
docker compose up --build
```

- Front: http://localhost:5173
- Back: http://localhost:8000 (documentación interactiva en http://localhost:8000/docs)

Si alguno de esos puertos ya está ocupado en tu máquina, cámbialos con variables de entorno:

```bash
BACKEND_PORT=8001 FRONTEND_PORT=5174 docker compose up --build
```

En PowerShell: `$env:BACKEND_PORT=8001; $env:FRONTEND_PORT=5174; docker compose up --build`.

La base de datos se crea sola en el primer arranque con datos de ejemplo. Para reiniciarla desde cero:

```bash
docker compose down -v
```

### Opción B: local sin Docker

Requiere Python 3.12 o superior y Node 20 o superior.

Backend:

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # Windows
source .venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Frontend, en otra terminal:

```bash
cd frontend
npm install
npm run dev
```

El front corre en http://localhost:5173 y redirige las llamadas a `/api` hacia el back en el puerto 8000.

Para reiniciar la base de datos local, borra la carpeta `backend/data/`.

### Prueba manual rápida

1. Inicia sesión como **Laura Méndez** (Pepsi).
2. Abre un espacio nuevo con un reporte de su workspace e invita a **Rubén Ortega** (Walmart).
3. En una ventana de incógnito, inicia sesión como **Rubén Ortega** y abre el espacio compartido.
4. Intercambia mensajes entre ambas sesiones y verifica la actualización automática.
5. Quita la invitación de Rubén desde la sesión de Laura y comprueba la pérdida de acceso.
6. Vuelve a invitarlo, entra de nuevo como Rubén y cierra el espacio como Laura; el historial quedará en modo de lectura.

### Pruebas

**Backend local.** Desde la raíz del repositorio, con el entorno virtual activo:

```bash
cd backend
pytest
```

Para ver el resultado de cada caso, ejecuta `python -m pytest -v` desde `backend/`. Cada prueba usa una base SQLite temporal independiente.

**Frontend local.** Desde la raíz, verifica los tipos y la compilación de producción:

```bash
cd frontend
npm run typecheck
npm run build
```

**Docker.** Con los servicios en ejecución, abre otra terminal en la raíz del repositorio:

```bash
docker compose exec backend python -m pytest -v
docker compose exec frontend npm run typecheck
docker compose exec frontend npm run build
```

Las **150 pruebas de backend** pasaron tanto en local como en Docker. Cubren las 14 reglas de «Por construir», además de regresiones del proyecto base. La tabla indica las reglas verificadas por funcionalidad, no la cobertura de líneas de código.

| Funcionalidad | Reglas | Pruebas principales |
| --- | ---: | --- |
| Mensajes | 5/5 | [Permisos, envío e historial](backend/tests/test_mensajes.py) |
| Cierre | 4/4 | [Estado, métrica y operaciones simultáneas](backend/tests/test_cierre.py) |
| Invitaciones y bajas | 5/5 | [Acceso, duplicados y revocación](backend/tests/test_invitados.py) |

## Estructura

```
backend/
  app/
    main.py          # arranque de FastAPI y registro de routers
    db.py            # conexión SQLite e inicialización
    schema.sql       # esquema de tablas
    seed.py          # datos de ejemplo
    auth.py          # autenticación simulada (header X-User-Id)
    routers/
      usuarios.py    # GET /api/usuarios, GET /api/me
      workspace.py   # GET /api/workspace
      espacios.py    # listado, alta, detalle, mensajes, cierre e invitados
      reportes.py    # GET /api/reportes, GET /api/reportes/{id}/html
  reportes/          # archivos HTML de los reportes
  tests/
frontend/
  src/
    api.ts           # cliente HTTP
    types.ts         # tipos compartidos con el back
    App.tsx          # sesión y rutas
    pages/           # Login, Workspace, MisEspacios, Espacio
    components/      # Layout, ListaEspacios, NuevoEspacio
                     # Participantes, Mensajes, NuevoMensaje, AccionesDueno
docs/
  reglas_negocio.md
  diccionario_datos.md
  especificacion_ui.md
```

## Autenticación

El acceso es simulado. El frontend guarda el usuario elegido y envía su ID en el encabezado `X-User-Id` de las solicitudes autenticadas. El backend confía en esa identidad y comprueba los permisos sobre cada recurso. Los usuarios de ejemplo están en [seed.py](backend/app/seed.py).

El visor carga el HTML en un `iframe`. Como esa navegación no permite añadir el encabezado personalizado, la ruta del reporte acepta `usuario_id` en la URL. Si recibe ambos valores, prevalece el encabezado.

## Correcciones principales del proyecto base

- **Permisos:** las listas de clientes se filtran por invitación y el acceso al HTML se valida en el servidor. Un dueño solo puede compartir reportes de su workspace.
- **Creación de espacios:** se rechazan nombres en blanco y se valida a todos los invitados antes de guardar. Si alguno no existe o no es cliente, no se crea el espacio.
- **Workspace:** la métrica cuenta solo los espacios abiertos y los cerrados se ordenan por fecha de cierre. Si falla la consulta después de un alta, se puede reintentar la lectura sin repetir la creación.

## Decisiones técnicas

- **Mensajes:** se eligió un límite de 1,000 caracteres para permitir comentarios detallados sobre el reporte y acotar el tamaño de cada envío. Tanto la interfaz como la API cuentan puntos de código Unicode y rechazan mensajes vacíos o compuestos solo por espacios en blanco.
- **Fechas:** se guardan en UTC con formato ISO 8601, según el [diccionario de datos](docs/diccionario_datos.md). La conversación muestra la hora local del navegador en formato `HH:mm`.
- **Sincronización:** mientras se muestra el espacio, el detalle y el historial se consultan por separado. Cada consulta se repite 10 segundos después de terminar la anterior para evitar solicitudes superpuestas. Cada lectura tiene un límite de 15 segundos y se cancela al salir.
- **Concurrencia:** el envío, el cierre y los cambios de invitados usan `BEGIN IMMEDIATE` en SQLite. Así, otra escritura no puede cambiar los permisos o el estado entre la comprobación y la operación.
- **Invitaciones:** el dueño puede gestionar invitados incluso en espacios cerrados. Los invitados acceden al historial completo. Al retirar una invitación, el servidor revoca el acceso de inmediato y conserva la autoría de los mensajes. Si la pantalla está abierta, retira el contenido y detiene las consultas al recibir un `403` de acceso al espacio.
- **Reportes compartidos:** si el mismo reporte se usa en varios espacios, el cliente conserva acceso al HTML mientras tenga una invitación vigente en al menos uno de ellos.
