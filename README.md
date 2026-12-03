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

## Integrantes y roles

| Integrante | Rol | Responsabilidades |
|---|---|---|
| Diana | Desarrollo Frontend y Seguridad | Interfaces web, autenticación JWT, gestión de empresas, vehículos y conductores, y conexión con la API. |
| Astrid | Desarrollo Backend y Pruebas Unitarias | Gestión de solicitudes, evaluación de expedientes, subsanaciones, almacenamiento documental, notificaciones y pruebas unitarias. |
| Iván | Integración Backend y Base de Datos | Configuración de FastAPI y MySQL, gestión de autorizaciones, resoluciones y fiscalización, auditoría y pruebas de integración. |

*Trabajo compartido:* Integración de módulos, entidades del dominio y documentación del proyecto bajo Clean Architecture.

## Pruebas

Ejecute la suite desde `backend`.

```powershell
& $python -m pytest -q
```

La integración se ejecuta con un servidor MySQL real y una cuenta de pruebas con permiso de crear y eliminar bases temporales. La prueba crea y elimina su propia base. Configure `SW505_TEST_MYSQL_HOST`, `SW505_TEST_MYSQL_PORT`, `SW505_TEST_MYSQL_USER` y `SW505_TEST_MYSQL_PASSWORD` según corresponda, y repita el comando. La prueba de integración se omite si no se indica `SW505_TEST_MYSQL_USER`.

## Ejecución de pruebas unitarias y generación de reportes

### 1. Instalación de dependencias

Instalar las bibliotecas necesarias para ejecutar las pruebas unitarias y generar los reportes de ejecución y cobertura.

```powershell
py -3.15 -m pip install pytest pytest-html pytest-cov
```

### 2. Ubicación en el directorio del backend

Desde la raíz del proyecto, ingresar a la carpeta `backend`:

```powershell
cd backend
```

### 3. Ejecución de las pruebas unitarias

Ejecutar todas las pruebas unitarias mediante el siguiente comando:

```powershell
py -3.15 -m pytest tests/unit/ -v
```

### 4. Generación de reportes de ejecución y cobertura

Para ejecutar las pruebas unitarias y generar ambos reportes en formato HTML, utilizar el siguiente comando:

```powershell
py -3.15 -m pytest tests/unit/ -v --html=reporte_completo.html --self-contained-html --cov=src --cov-report=html --cov-report=term-missing
```

Se generarán automáticamente los siguientes archivos:

- `reporte_completo.html`: reporte de ejecución de las pruebas unitarias.
- `htmlcov/index.html`: reporte de cobertura del código fuente.

### 5. Visualización de los reportes

**Reporte de ejecución**

Ejecutar el siguiente comando para abrir el reporte en el navegador predeterminado:

```powershell
start reporte_completo.html
```

El reporte permite visualizar las pruebas aprobadas, fallidas, los tiempos de ejecución y los detalles de los errores.

**Reporte de cobertura**

Ejecutar el siguiente comando:

```powershell
start htmlcov/index.html
```

El reporte permite visualizar el porcentaje de cobertura por archivo, identificar las líneas de código ejecutadas (verde) y las líneas que no fueron cubiertas (rojo).

### 6. Estructura de los reportes generados

```text
backend/
├── src/
├── tests/
│   └── unit/
│       └── test_reglas.py
├── htmlcov/
│   └── index.html
├── reporte_completo.html
└── .coverage
```

LINK TRELLO: https://trello.com/b/qu8KjgKS/proyecto-sw505

**Nota:** Los reportes se generan localmente y pueden visualizarse desde cualquier navegador web sin necesidad de iniciar el servidor del proyecto. Los comandos indicados corresponden a Windows PowerShell con Python 3.15.
