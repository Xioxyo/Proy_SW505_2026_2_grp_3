# Proy_SW505_2026_2_grp_3
Proyecto de un : Sistema de autorizaciones y concesiones de transporte terrestre de ámbito nacional
## Descripción del proyecto

Aplicación para gestionar los trámites de autorización de transporte terrestre de mercancías de ámbito nacional ante el Ministerio de Transportes y Comunicaciones (MTC).

El sistema contempla el registro de empresas transportistas, vehículos y conductores, así como la presentación y seguimiento de solicitudes de autorización inicial, renovación, modificación, incremento y sustitución vehicular.

El personal del MTC podrá evaluar solicitudes, registrar observaciones, revisar subsanaciones y formalizar decisiones mediante resoluciones. También se contempla la recepción de actas remitidas por SUTRAN para su evaluación y el seguimiento de la vigencia de las autorizaciones.

El proyecto se desarrolla como parte del curso **Construcción de Software I** de la **Universidad Nacional de Ingeniería**.

## Beneficios de la aplicación

- Organiza los datos de empresas, vehículos, conductores, solicitudes y autorizaciones.
- ermite consultar el estado de las solicitudes y conocer las observaciones pendientes.
- Conserva los antecedentes de evaluación, subsanaciones y decisiones administrativas.
- Facilita la identificación de autorizaciones y acreditaciones vencidas.
- Asigna permisos a los usuarios de acuerdo con sus funciones.
  
## Integrantes y roles
| Integrante | Rol | Responsabilidades |
|---|---|---|
| Diana | Análisis de sistemas y diseño arquitectónico | Casos de uso de sistema, definición de objetivos,modelo físico de datos y  organización de módulos, comunicación entre módulos. |
| Astrid | Análisis de negocio y diseño del dominio | Casos de uso de negocio, diccionario de datos lógico (entidades), relaciones de entidades y tipos de datos abstractos (ADTs). |
| Iván | Análisis de requerimientos y diseño de datos | Requerimientos,  diagrama entidad-relación, decisiones arquitectonicas y plan de implementacion y despliegue |


## Puesta en marcha local

Se verificó con Python 3.11 y MySQL 8.0.42. Abra esta carpeta en PowerShell.

1. Cree una base nueva desde MySQL Workbench con una cuenta de administración. En esa conexión, seleccione la base y ejecute en orden `database/01_esquema.sql` y, para el entorno de demostración, `database/02_datos_prueba.sql`.

   ```sql
   CREATE DATABASE bd_mtc CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
   USE bd_mtc;
   ```

   Cree una cuenta MySQL exclusiva para el servicio en el host que corresponda. Asígnele solo `SELECT`, `INSERT` y `UPDATE` sobre `bd_mtc.*`. El backend utiliza esa cuenta de servicio y verifica en cada petición el rol y la titularidad de los registros.

2. Prepare el entorno e instale las dependencias.

   ```powershell
   cd backend
   py -3.11 -m venv "$env:LOCALAPPDATA\sw505-venv"
   $python = "$env:LOCALAPPDATA\sw505-venv\Scripts\python.exe"
   & $python -m pip install -r requirements.txt
   Copy-Item .env.example .env
   & $python -c "import secrets; print(secrets.token_urlsafe(32))"
   ```

   En `.env`, complete `MYSQL_USER` y `MYSQL_PASSWORD` con las credenciales de la cuenta de servicio. Asigne la clave generada a `CLAVE_JWT`. Configure el puerto y la base si utilizó valores propios. Use `DIRECTORIO_DOCUMENTOS` para guardar los adjuntos en una ubicación privada fuera del código fuente.

3. Inicie FastAPI desde `backend`.

   ```powershell
   & $python -m uvicorn src.main:app --host 127.0.0.1 --port 8000
   ```

   Abra el [portal de empresas](http://127.0.0.1:8000/empresa), el [portal del personal](http://127.0.0.1:8000/personal) o la [referencia de la API](http://127.0.0.1:8000/docs).

### Cuentas de demostración

| Perfil | Correo |
| --- | --- |
| Empresa transportista | `empresa@ejemplo.test` |
| Evaluador MTC | `evaluador@ejemplo.test` |
| Responsable MTC | `responsable@ejemplo.test` |
| SUTRAN | `sutran@ejemplo.test` |

La contraseña de las cuatro cuentas de demostración es `PruebaSW505!2026`.

Para dar de alta una empresa nueva, genere una invitación de 30 minutos desde `backend`. Entregue el código al representante para que lo use en **Registrar empresa con invitación** junto con el mismo RUC y DNI.

```powershell
& $python -m src.main invitar-empresa 20123456789 01234567
& $python -m src.main crear-empleado "Evaluador MTC" 01234568 Elena Rojas evaluadora@ejemplo.test
```

El segundo comando provisiona un empleado y solicita la contraseña de forma interactiva. Los roles admitidos son Evaluador MTC, Responsable MTC y SUTRAN.

### Recorrido de demostración

1. En el portal de empresas, abra **Solicitudes** y presente una autorización inicial de carga general. Seleccione la unidad `TST001` con la acción **Incorporar Flota** y adjunte un PDF, PNG o JPEG como sustento.
2. Entre como evaluador. Abra el expediente, evalúe el vehículo y registre una observación con un plazo vigente.
3. Entre como empresa y adjunte una subsanación desde el detalle del expediente. Entre como evaluador para revisarla y pulse **Concluir evaluación**.
4. Entre como responsable. Registre la resolución con decisión **Otorgar**, un número de registro, un periodo de vigencia y el PDF de la resolución. Consulte la autorización desde el portal de empresas.
5. Entre como SUTRAN y registre un acta vinculada a esa autorización. Entre como responsable y registre la decisión en **Actas de fiscalización**. La suspensión y la cancelación requieren una resolución PDF.

La API recibe JSON en las operaciones sin archivos. Las operaciones con archivos usan `multipart/form-data`, con un campo `datos` que contiene el objeto JSON y campos separados para los archivos. En una solicitud, el sustento se envía como `sustento`. Para MatPel se exigen además `planContingencia` y `registroHidrocarburos`. Una subsanación usa `archivoCorrectivo` y una resolución usa `archivoPdf`. La flota admite varias partes bajo `documentos`. Cada archivo tiene un límite de 10 MiB.

## Componentes integrados

| Parte | Archivos, relativos a la raíz |
| --- | --- |
| Diana | `frontend/src/views/empresa.html`, `frontend/src/js/app.js`, `frontend/public/css/estilos.css`, `backend/requirements.txt`, `backend/src/application/empresas.py`, `backend/src/application/flota.py`, `backend/src/infrastructure/api/seguridad.py`, `backend/src/infrastructure/api/rutas_empresa.py`, `backend/src/infrastructure/persistence/padrones_dao.py` |
| Astrid | `frontend/src/views/personal.html`, `backend/src/domain/repositorios.py`, `backend/src/application/expedientes.py`, `backend/src/infrastructure/api/rutas_personal.py`, `backend/src/infrastructure/persistence/expedientes_dao.py`, `backend/src/infrastructure/documentos/documentos.py`, `backend/src/infrastructure/integracion/notificaciones.py`, `backend/tests/unit/test_reglas.py` |
| Iván | `backend/.env.example`, `backend/src/main.py`, `backend/src/application/autorizaciones.py`, `backend/src/application/fiscalizacion.py`, `backend/src/infrastructure/database/conexion.py`, `backend/src/infrastructure/persistence/autorizaciones_dao.py`, `backend/src/infrastructure/observabilidad/auditoria.py`, `database/01_esquema.sql`, `database/02_datos_prueba.sql`, `backend/tests/integration/test_flujo.py` |
| Compartido | `backend/src/domain/entidades.py` y `README.md` |

Las firmas públicas viven en los servicios `Seguridad`, `Empresas`, `Flota`, `Expedientes`, `Autorizaciones` y `Fiscalizacion`. La función `esLicenciaCompatible` se puede importar directamente de `src.application.flota`. Los servicios reciben los repositorios y adaptadores por inyección. Las rutas obtienen `usuarioAutenticado` a partir del token y verifican actividad, rol y titularidad.

### Decisiones de integración

- Se mantienen las diez tablas y sus columnas originales. Se agregaron columnas en esas mismas tablas para credenciales y modalidad de empresa, metadatos de adjuntos, `fecha_conclusion_evaluacion`, cambios solicitados, historial de subsanaciones, flota habilitada, categoría y vigencia base MatPel, y trazabilidad de las decisiones sobre actas. La resolución se vincula con un expediente o con un acta. Para este segundo origen, `RESOLUCION.id_solicitud` admite nulos.
- El alcance implementado es transporte de mercancías, con las categorías N y O del modelo físico. La regla MatPel exige una licencia base compatible y vigente junto con la autorización especial vigente. [Clasificación de licencias del MTC](https://portal.mtc.gob.pe/transportes/terrestre/licencias/info_general_clasificacion_licencias.html) · [Autorización especial del MTC](https://portal.mtc.gob.pe/transportes/terrestre/licencias/info_requisitos_categoria4.html)
- La fecha final cuenta como día de vigencia. El proceso actualiza las autorizaciones al iniciar y cada hora, por defecto, con el reloj de Lima. Las alertas de SOAT/CAT, CITV y licencias se calculan al consultar la flota y conservan el estado administrativo del registro. Se puede ejecutar el proceso manualmente con `& $python -m src.main actualizar-vigencias AAAA-MM-DD`.
- Las resoluciones se registran con el PDF aportado por el responsable y un código de verificación interno. Los archivos se guardan fuera de MySQL, con descarga autorizada y comprobación de integridad SHA-256. La auditoría emite eventos al registro del servidor. Para cumplir la retención de cinco años, el despliegue debe respaldar MySQL, el directorio privado de documentos y los registros de auditoría.
- Para habilitar notificaciones por correo de observaciones, subsanaciones evaluadas y resoluciones, configure `SMTP_HOST`, `SMTP_FROM` y, si el servidor los exige, `SMTP_USER` y `SMTP_PASSWORD`. Con la configuración de demostración se registran los eventos localmente.

## Pruebas

Ejecute la suite desde `backend`.

```powershell
& $python -m pytest -q
```

La integración se ejecuta con un servidor MySQL real y una cuenta de pruebas con permiso de crear y eliminar bases temporales. La prueba crea y elimina su propia base. Configure `SW505_TEST_MYSQL_HOST`, `SW505_TEST_MYSQL_PORT`, `SW505_TEST_MYSQL_USER` y `SW505_TEST_MYSQL_PASSWORD` según corresponda, y repita el comando. La prueba de integración se omite si no se indica `SW505_TEST_MYSQL_USER`.

# SW505 – Instalación y ejecución

**Requisitos:** Python 3.11 y MySQL Server 8.0.

## 1. Configurar MySQL

Abrir MySQL:

```powershell
mysql -u root -p
```

Crear la base de datos y cargar los scripts:

```sql
CREATE DATABASE IF NOT EXISTS bd_mtc;
USE bd_mtc;

SOURCE C:/RUTA_DEL_PROYECTO/database/01_esquema.sql;
SOURCE C:/RUTA_DEL_PROYECTO/database/02_datos_prueba.sql;
```

Reemplazar `C:/RUTA_DEL_PROYECTO` por la ruta real.

## 2. Instalar dependencias

Desde la raíz del proyecto, ejecutar en PowerShell:

```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 3. Configurar `.env`

```powershell
Copy-Item .env.example .env
```

Editar `backend/.env`:

```dotenv
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=TU_CONTRASEÑA
MYSQL_DATABASE=bd_mtc
CLAVE_JWT=TU_CLAVE_SECRETA
```

Generar una clave JWT:

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

Copiar el resultado en `CLAVE_JWT`.

## 4. Ejecutar el sistema

Desde `backend`:

```powershell
.\.venv\Scripts\python.exe -m uvicorn src.main:app --reload
```

**Abrir en el navegador:**

- Empresas: http://127.0.0.1:8000/empresa
- Personal MTC: http://127.0.0.1:8000/personal
- API: http://127.0.0.1:8000/docs

## 5. Usuarios de prueba

**Contraseña:** `PruebaSW505!2026`

| Rol | Correo |
|---|---|
| Empresa | empresa@ejemplo.test |
| Evaluador | evaluador@ejemplo.test |
| Responsable | responsable@ejemplo.test |
| SUTRAN | sutran@ejemplo.test |

## 6. Ejecutar pruebas

Desde `backend`:

**Unitarias:**

```powershell
.\.venv\Scripts\python.exe -m pytest tests/unit -v
```

**Integración:** configurar primero las credenciales MySQL de pruebas:

```powershell
$env:SW505_TEST_MYSQL_HOST="127.0.0.1"
$env:SW505_TEST_MYSQL_PORT="3306"
$env:SW505_TEST_MYSQL_USER="root"
$env:SW505_TEST_MYSQL_PASSWORD="TU_CONTRASEÑA"

.\.venv\Scripts\python.exe -m pytest tests/integration -v
```

**Detener servidor:** `Ctrl + C`

> El archivo `.env` es privado y no debe subirse a GitHub. MySQL debe estar iniciado antes de ejecutar el sistema.