-- Cuentas exclusivamente para un entorno de pruebas local.
-- Contraseña común: PruebaSW505!2026
SET NAMES utf8mb4;
SET @hash_prueba = '$2b$12$nMIep5.0Pj1.Jec./eXc9OjJtIEiastF9SvOSyHoL.AaXcB/M79De';

INSERT INTO EMPRESA_TRANSPORTISTA (
    id_empresa, ruc, razon_social, domicilio_fiscal, telefono, correo_electronico,
    estado_registro, dni_representante_legal, nombres_representante_legal,
    apellidos_representante_legal, cargo_representante_legal, hash_contrasena, modalidad_servicio
) VALUES (
    'E001', '20987654321', 'Transportes de Prueba SAC', 'Av. de Prueba 100, Lima',
    '900000001', 'empresa@ejemplo.test', 'Activo', '00000001', 'María', 'Pérez',
    'Gerente general', @hash_prueba, 'Mixto'
);

INSERT INTO EMPLEADO (id_empleado, dni, nombres, apellidos, correo_institucional, contraseña, rol, estado_empleado)
VALUES
    ('M001', '00000002', 'Elena', 'Rojas', 'evaluador@ejemplo.test', @hash_prueba, 'Evaluador MTC', 'Activo'),
    ('M002', '00000003', 'Bruno', 'Luna', 'responsable@ejemplo.test', @hash_prueba, 'Responsable MTC', 'Activo'),
    ('M003', '00000004', 'Camila', 'Paz', 'sutran@ejemplo.test', @hash_prueba, 'SUTRAN', 'Activo');

INSERT INTO VEHICULO (
    id_vehiculo, id_empresa, placa, numero_chasis_vin, categoria_vehicular,
    configuracion_vehicular, tipo_carroceria, marca, modelo, anio_fabricacion,
    numero_ejes, peso_neto_kg, carga_util_kg, modalidad_tenencia, numero_soat,
    fecha_vencimiento_soat, numero_citv, fecha_vencimiento_citv, estado_registro
) VALUES (
    'V001', 'E001', 'TST001', 'PRUEBA00000000001', 'N2', 'C2', 'Furgon', 'Demostración',
    'Carga', 2024, 2, 2400, 3450, 'Propiedad', 'SOAT-PRUEBA',
    DATE_ADD(CURDATE(), INTERVAL 180 DAY), 'CITV-PRUEBA', DATE_ADD(CURDATE(), INTERVAL 25 DAY), 'Registrado'
);

INSERT INTO CONDUCTOR (
    id_conductor, id_empresa, dni_conductor, nombres, apellidos, categoria_licencia,
    fecha_vencimiento_licencia, fecha_vinculacion, estado_registro
) VALUES (
    'C001', 'E001', '00000005', 'José', 'Vargas', 'A-IIb',
    DATE_ADD(CURDATE(), INTERVAL 365 DAY), CURDATE(), 'Registrado'
);

INSERT INTO AUTORIZACION (
    id_autorizacion, id_empresa, numero_registro, tipo_titulo, tipo_carga,
    fecha_inicio_vigencia, fecha_fin_vigencia, estado_autorizacion, flota_habilitada
) VALUES (
    'A001', 'E001', 'REG-HISTORICO', 'Autorizacion_Mercancias_General', 'Carga_General',
    DATE_SUB(CURDATE(), INTERVAL 1 YEAR), DATE_SUB(CURDATE(), INTERVAL 3 DAY), 'Vigente', JSON_ARRAY()
);
