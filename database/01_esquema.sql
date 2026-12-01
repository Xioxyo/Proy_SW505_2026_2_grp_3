-- Crear y seleccionar la base de datos con una cuenta de administración antes de ejecutar.
-- MySQL 8.0.16+ aplica las restricciones CHECK.
SET NAMES utf8mb4;

CREATE TABLE EMPRESA_TRANSPORTISTA (
    id_empresa CHAR(4) NOT NULL PRIMARY KEY,
    ruc CHAR(11) NOT NULL UNIQUE,
    razon_social VARCHAR(150) NOT NULL,
    domicilio_fiscal VARCHAR(200) NOT NULL,
    telefono VARCHAR(9) NOT NULL,
    correo_electronico VARCHAR(100) NOT NULL UNIQUE,
    estado_registro VARCHAR(10) NOT NULL,
    dni_representante_legal CHAR(8) NOT NULL,
    nombres_representante_legal VARCHAR(50) NOT NULL,
    apellidos_representante_legal VARCHAR(80) NOT NULL,
    cargo_representante_legal VARCHAR(50) NOT NULL,
    hash_contrasena VARCHAR(255) NULL,
    modalidad_servicio VARCHAR(25) NOT NULL DEFAULT 'Mercancias_General',
    CHECK (estado_registro IN ('Activo', 'Inactivo')),
    CHECK (modalidad_servicio IN ('Mercancias_General', 'Mercancias_MatPel', 'Mixto'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE VEHICULO (
    id_vehiculo CHAR(4) NOT NULL PRIMARY KEY,
    id_empresa CHAR(4) NOT NULL,
    placa CHAR(6) NOT NULL UNIQUE,
    numero_chasis_vin VARCHAR(17) NOT NULL UNIQUE,
    categoria_vehicular VARCHAR(3) NOT NULL,
    configuracion_vehicular VARCHAR(10) NOT NULL,
    tipo_carroceria VARCHAR(20) NOT NULL,
    marca VARCHAR(50) NOT NULL,
    modelo VARCHAR(50) NOT NULL,
    anio_fabricacion INT NOT NULL,
    numero_ejes INT NOT NULL,
    peso_neto_kg DECIMAL(10,2) NOT NULL,
    carga_util_kg DECIMAL(10,2) NULL,
    modalidad_tenencia VARCHAR(25) NOT NULL,
    numero_soat VARCHAR(20) NOT NULL,
    fecha_vencimiento_soat DATE NOT NULL,
    numero_citv VARCHAR(30) NOT NULL,
    fecha_vencimiento_citv DATE NOT NULL,
    fecha_vencimiento_citv_comp DATE NULL,
    estado_registro VARCHAR(12) NOT NULL,
    documentos JSON NULL,
    FOREIGN KEY (id_empresa) REFERENCES EMPRESA_TRANSPORTISTA (id_empresa),
    CHECK (categoria_vehicular IN ('N1', 'N2', 'N3', 'O1', 'O2', 'O3', 'O4')),
    CHECK (tipo_carroceria IN ('Furgon', 'Plataforma', 'Cisterna', 'Tolva', 'Sider', 'Baranda', 'Bona')),
    CHECK (numero_ejes >0),
    CHECK (peso_neto_kg >0),
    CHECK (carga_util_kg >=0),
    CHECK (modalidad_tenencia IN ('Propiedad', 'Leasing Financiero', 'Arrendamiento')),
    CHECK (estado_registro IN ('Registrado', 'Retirado', 'Dado de baja'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE CONDUCTOR (
    id_conductor CHAR(4) NOT NULL PRIMARY KEY,
    id_empresa CHAR(4) NOT NULL,
    dni_conductor CHAR(8) NOT NULL UNIQUE,
    nombres VARCHAR(50) NOT NULL,
    apellidos VARCHAR(80) NOT NULL,
    categoria_licencia VARCHAR(20) NOT NULL,
    fecha_vencimiento_licencia DATE NOT NULL,
    fecha_vinculacion DATE NOT NULL,
    fecha_desvinculacion DATE NULL,
    estado_registro VARCHAR(15) NOT NULL,
    categoria_licencia_base VARCHAR(8) NULL,
    fecha_vencimiento_licencia_base DATE NULL,
    documentos JSON NULL,
    FOREIGN KEY (id_empresa) REFERENCES EMPRESA_TRANSPORTISTA (id_empresa),
    CHECK (categoria_licencia IN ('A-IIb', 'A-IIIa', 'A-IIIb', 'A-IIIc', 'A-IV_Especial_MatPel')),
    CHECK (estado_registro IN ('Registrado', 'Desvinculado', 'Inactivo'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE EMPLEADO (
    id_empleado CHAR(4) NOT NULL PRIMARY KEY,
    dni CHAR(8) NOT NULL UNIQUE,
    nombres VARCHAR(50) NOT NULL,
    apellidos VARCHAR(80) NOT NULL,
    correo_institucional VARCHAR(100) NOT NULL UNIQUE,
    contraseña VARCHAR(255) NOT NULL,
    rol VARCHAR(20) NOT NULL,
    estado_empleado VARCHAR(10) NOT NULL,
    CHECK (rol IN ('Evaluador MTC', 'Responsable MTC', 'SUTRAN')),
    CHECK (estado_empleado IN ('Activo', 'Inactivo'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE AUTORIZACION (
    id_autorizacion CHAR(4) NOT NULL PRIMARY KEY,
    id_empresa CHAR(4) NOT NULL,
    numero_registro VARCHAR(30) NULL UNIQUE,
    tipo_titulo VARCHAR(35) NOT NULL,
    tipo_carga VARCHAR(25) NOT NULL,
    fecha_inicio_vigencia DATE NOT NULL,
    fecha_fin_vigencia DATE NOT NULL,
    estado_autorizacion VARCHAR(15) NOT NULL,
    flota_habilitada JSON NULL,
    FOREIGN KEY (id_empresa) REFERENCES EMPRESA_TRANSPORTISTA (id_empresa),
    CHECK (tipo_titulo IN ('Autorizacion_Mercancias_General', 'Permiso_Especial_MatPel', 'Permiso_Especial_Courier', 'Permiso_Especial_Valores')),
    CHECK (tipo_carga IN ('Carga_General', 'MatPel_Peligrosos', 'Envios_Rapidos', 'Dinero_Valores')),
    CHECK (fecha_fin_vigencia >= fecha_inicio_vigencia),
    CHECK (estado_autorizacion IN ('Vigente', 'Suspendida', 'Vencida', 'Cancelada'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE SOLICITUD_ADMINISTRATIVA (
    id_solicitud CHAR(4) NOT NULL PRIMARY KEY,
    numero_expediente VARCHAR(20) NOT NULL UNIQUE,
    id_empresa CHAR(4) NOT NULL,
    dni_representante CHAR(8) NOT NULL,
    id_autorizacion CHAR(4) NULL,
    tipo_tramite VARCHAR(30) NOT NULL,
    tipo_carga VARCHAR(25) NOT NULL,
    fecha_presentacion DATE NULL,
    descripcion_peticion VARCHAR(500) NOT NULL,
    estado_solicitud VARCHAR(25) NOT NULL,
    fecha_conclusion_evaluacion DATETIME NULL,
    archivos_adjuntos JSON NULL,
    cambio_solicitado JSON NULL,
    FOREIGN KEY (id_empresa) REFERENCES EMPRESA_TRANSPORTISTA (id_empresa),
    FOREIGN KEY (id_autorizacion) REFERENCES AUTORIZACION (id_autorizacion),
    CHECK (tipo_tramite IN ('Autorizacion inicial', 'Renovacion', 'Modificacion', 'Incremento vehicular', 'Sustitucion vehicular')),
    CHECK (tipo_carga IN ('Carga_General', 'MatPel_Peligrosos', 'Envios_Rapidos', 'Dinero_Valores')),
    CHECK (estado_solicitud IN ('Borrador', 'Presentada', 'En evaluacion', 'Observada', 'Subsanacion presentada', 'Aprobada', 'Denegada'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE SOLICITUD_VEHICULAR (
    id_solicitud_vehicular CHAR(4) NOT NULL PRIMARY KEY,
    id_solicitud CHAR(4) NOT NULL,
    id_vehiculo CHAR(4) NOT NULL,
    accion_solicitada VARCHAR(25) NOT NULL,
    motivo VARCHAR(300) NULL,
    resultado_evaluacion VARCHAR(12) NOT NULL,
    comentario_evaluacion VARCHAR(500) NULL,
    id_conductor CHAR(4) NULL,
    FOREIGN KEY (id_solicitud) REFERENCES SOLICITUD_ADMINISTRATIVA (id_solicitud),
    FOREIGN KEY (id_vehiculo) REFERENCES VEHICULO (id_vehiculo),
    UNIQUE (id_solicitud, id_vehiculo),
    CHECK (accion_solicitada IN ('Incorporar_Flota', 'Sustitucion_Flota', 'Retiro_Flota', 'Renovacion_TUCE')),
    CHECK (resultado_evaluacion IN ('Pendiente', 'Conforme', 'Observado', 'Rechazado')),
    FOREIGN KEY (id_conductor) REFERENCES CONDUCTOR (id_conductor)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE OBSERVACION (
    id_observacion CHAR(4) NOT NULL PRIMARY KEY,
    id_solicitud CHAR(4) NOT NULL,
    id_empleado CHAR(4) NOT NULL,
    requisito_observado VARCHAR(150) NOT NULL,
    detalle_observacion VARCHAR(500) NOT NULL,
    fecha_observacion DATETIME NOT NULL,
    fecha_limite_subsanacion DATE NOT NULL,
    fecha_subsanacion DATETIME NULL,
    referencia_archivo_subsanacion VARCHAR(255) NULL,
    fecha_evaluacion_subsanacion DATETIME NULL,
    comentario_evaluacion VARCHAR(500) NULL,
    estado_observacion VARCHAR(15) NOT NULL,
    historial_subsanaciones JSON NULL,
    FOREIGN KEY (id_solicitud) REFERENCES SOLICITUD_ADMINISTRATIVA (id_solicitud),
    FOREIGN KEY (id_empleado) REFERENCES EMPLEADO (id_empleado),
    CHECK (estado_observacion IN ('Pendiente', 'Subsanada', 'Mantenida'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE RESOLUCION (
    id_resolucion CHAR(4) NOT NULL PRIMARY KEY,
    numero_resolucion VARCHAR(40) NOT NULL UNIQUE,
    id_solicitud CHAR(4) NULL,
    id_autorizacion CHAR(4) NULL,
    id_empleado CHAR(4) NOT NULL,
    fecha_emision DATE NOT NULL,
    tipo_decision VARCHAR(25) NOT NULL,
    fundamento_decision VARCHAR(1000) NOT NULL,
    referencia_archivo_pdf VARCHAR(255) NOT NULL,
    codigo_verificacion VARCHAR(30) NOT NULL UNIQUE,
    id_acta CHAR(4) NULL,
    detalle_cambios JSON NULL,
    FOREIGN KEY (id_solicitud) REFERENCES SOLICITUD_ADMINISTRATIVA (id_solicitud),
    UNIQUE (id_solicitud),
    FOREIGN KEY (id_autorizacion) REFERENCES AUTORIZACION (id_autorizacion),
    FOREIGN KEY (id_empleado) REFERENCES EMPLEADO (id_empleado),
    CHECK (tipo_decision IN ('Otorgar', 'Renovar', 'Modificar', 'Habilitar_Vehiculo', 'Retirar_Habilitacion', 'Denegar', 'Suspender', 'Cancelar')),
    UNIQUE (id_acta),
    CHECK ((id_solicitud IS NULL) <> (id_acta IS NULL))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE ACTA_FISCALIZACION (
    id_acta CHAR(4) NOT NULL PRIMARY KEY,
    numero_acta VARCHAR(30) NOT NULL UNIQUE,
    id_empleado CHAR(4) NOT NULL,
    id_autorizacion CHAR(4) NULL,
    id_vehiculo CHAR(4) NULL,
    id_conductor CHAR(4) NULL,
    fecha_intervencion DATETIME NOT NULL,
    lugar_intervencion VARCHAR(200) NULL,
    descripcion_hallazgos VARCHAR(1000) NOT NULL,
    decision_acta VARCHAR(15) NOT NULL,
    estado_atencion VARCHAR(15) NOT NULL,
    id_empleado_decision CHAR(4) NULL,
    fecha_decision DATETIME NULL,
    fundamento_decision VARCHAR(1000) NULL,
    FOREIGN KEY (id_empleado) REFERENCES EMPLEADO (id_empleado),
    FOREIGN KEY (id_autorizacion) REFERENCES AUTORIZACION (id_autorizacion),
    FOREIGN KEY (id_vehiculo) REFERENCES VEHICULO (id_vehiculo),
    FOREIGN KEY (id_conductor) REFERENCES CONDUCTOR (id_conductor),
    CHECK (decision_acta IN ('Sin_Sancion', 'Suspension', 'Cancelacion')),
    CHECK (estado_atencion IN ('Recibida', 'En evaluacion', 'Atendida', 'Archivada')),
    FOREIGN KEY (id_empleado_decision) REFERENCES EMPLEADO (id_empleado)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

ALTER TABLE RESOLUCION ADD FOREIGN KEY (id_acta) REFERENCES ACTA_FISCALIZACION (id_acta);
