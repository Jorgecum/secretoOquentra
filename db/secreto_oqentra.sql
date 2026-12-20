-- =====================================================================
-- Base de datos: secreto_oqentra
-- Plataforma SaaS de Amigo Secreto Navideño (Oqentra Group)
-- Motor: MySQL 8.0.16+ | Codificación: utf8mb4
-- =====================================================================

CREATE DATABASE IF NOT EXISTS secreto_oqentra
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE secreto_oqentra;

-- =====================================================================
-- 1. TABLA: usuarios (Administradores Oqentra y Organizadores)
-- =====================================================================
CREATE TABLE usuarios (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    nombre_completo VARCHAR(150) NOT NULL,
    correo VARCHAR(150) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    telefono_whatsapp VARCHAR(20) NULL,
    rol ENUM('admin', 'organizador') NOT NULL DEFAULT 'organizador',
    creditos_disponibles INT UNSIGNED NOT NULL DEFAULT 0,
    debe_cambiar_clave TINYINT(1) NOT NULL DEFAULT 1,
    activo TINYINT(1) NOT NULL DEFAULT 1,
    ultimo_login_en DATETIME NULL,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_usuarios_rol (rol),
    INDEX idx_usuarios_correo (correo)
) ENGINE=InnoDB;

-- =====================================================================
-- 2. TABLA: tematicas (4 temáticas navideñas incluidas)
-- =====================================================================
CREATE TABLE tematicas (
    id TINYINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    codigo VARCHAR(30) NOT NULL UNIQUE,
    nombre VARCHAR(60) NOT NULL,
    color_primario VARCHAR(7) NOT NULL,
    color_secundario VARCHAR(7) NOT NULL,
    color_acento VARCHAR(7) NOT NULL,
    color_fondo VARCHAR(7) NOT NULL,
    es_oscura TINYINT(1) NOT NULL DEFAULT 0
) ENGINE=InnoDB;

INSERT INTO tematicas (codigo, nombre, color_primario, color_secundario, color_acento, color_fondo, es_oscura) VALUES
('clasica',     'Navidad Clásica',     '#7F1D1D', '#14532D', '#D4AF37', '#FFFBF5', 0),
('elegante',    'Navidad Elegante',    '#18181B', '#27272A', '#C8A96A', '#121214', 1),
('divertida',   'Navidad Divertida',   '#047857', '#E11D48', '#F59E0B', '#FFFFFF', 0),
('corporativa', 'Navidad Corporativa', '#0F172A', '#334155', '#B45309', '#F8FAFC', 0);

-- =====================================================================
-- 3. TABLA: eventos
-- =====================================================================
CREATE TABLE eventos (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    organizador_id INT UNSIGNED NOT NULL,
    tematica_id TINYINT UNSIGNED NOT NULL DEFAULT 1,
    slug VARCHAR(120) NOT NULL UNIQUE,
    nombre VARCHAR(150) NOT NULL,
    grupo_institucion VARCHAR(150) NOT NULL,
    fecha_hora DATETIME NOT NULL,
    lugar VARCHAR(200) NULL,
    enlace_mapa VARCHAR(255) NULL,
    presupuesto_sugerido VARCHAR(60) NULL,
    mensaje_personalizado TEXT NULL,
    fecha_limite_deseos DATE NULL,
    logo_url VARCHAR(255) NULL,
    nieve_sutil TINYINT(1) NOT NULL DEFAULT 1,
    organizador_participa TINYINT(1) NOT NULL DEFAULT 0,
    estado ENUM('pendiente', 'sorteado', 'finalizado', 'suspendido') NOT NULL DEFAULT 'pendiente',
    sorteado_en DATETIME NULL,
    finalizado_en DATETIME NULL,
    suspendido_en DATETIME NULL,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_eventos_organizador (organizador_id),
    INDEX idx_eventos_estado (estado),
    CONSTRAINT fk_eventos_organizador
        FOREIGN KEY (organizador_id) REFERENCES usuarios(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_eventos_tematica
        FOREIGN KEY (tematica_id) REFERENCES tematicas(id)
        ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB;

-- =====================================================================
-- 4. TABLA: participantes
-- El PIN aleatorio se envía al correo y se guarda SOLO su hash en pin_hash.
-- nombre_normalizado es UNIQUE por evento para evitar choques en login.
-- =====================================================================
CREATE TABLE participantes (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    evento_id INT UNSIGNED NOT NULL,
    nombre VARCHAR(150) NOT NULL,
    nombre_normalizado VARCHAR(150) NOT NULL,
    correo VARCHAR(150) NOT NULL,
    telefono_whatsapp VARCHAR(20) NULL,
    pin_hash VARCHAR(255) NOT NULL,
    pin_intentos_fallidos TINYINT UNSIGNED NOT NULL DEFAULT 0,
    pin_bloqueado_hasta DATETIME NULL,
    pin_enviado_en DATETIME NULL,
    pin_reenviado_en DATETIME NULL,
    es_organizador TINYINT(1) NOT NULL DEFAULT 0,
    ha_ingresado TINYINT(1) NOT NULL DEFAULT 0,
    ha_revelado TINYINT(1) NOT NULL DEFAULT 0,
    revelado_en DATETIME NULL,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_participante_evento_correo (evento_id, correo),
    UNIQUE KEY uq_participante_evento_nombre (evento_id, nombre_normalizado),
    CONSTRAINT fk_participantes_evento
        FOREIGN KEY (evento_id) REFERENCES eventos(id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB;

-- =====================================================================
-- 5. TABLA: exclusiones (Reglas: "A no le regala a B")
-- Para exclusión mutua (parejas), insertar ambas filas: (A->B) y (B->A).
-- =====================================================================
CREATE TABLE exclusiones (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    evento_id INT UNSIGNED NOT NULL,
    participante_a_id INT UNSIGNED NOT NULL,
    participante_b_id INT UNSIGNED NOT NULL,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_exclusion (evento_id, participante_a_id, participante_b_id),
    CONSTRAINT chk_exclusion_distintos CHECK (participante_a_id <> participante_b_id),
    CONSTRAINT fk_exclusiones_evento
        FOREIGN KEY (evento_id) REFERENCES eventos(id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_exclusiones_a
        FOREIGN KEY (participante_a_id) REFERENCES participantes(id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_exclusiones_b
        FOREIGN KEY (participante_b_id) REFERENCES participantes(id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB;

-- =====================================================================
-- 6. TABLA: asignaciones (Resultado privado del sorteo)
-- =====================================================================
CREATE TABLE asignaciones (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    evento_id INT UNSIGNED NOT NULL,
    dador_id INT UNSIGNED NOT NULL,
    receptor_id INT UNSIGNED NOT NULL,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_asignacion_dador (evento_id, dador_id),
    UNIQUE KEY uq_asignacion_receptor (evento_id, receptor_id),
    CONSTRAINT chk_asignacion_distintos CHECK (dador_id <> receptor_id),
    CONSTRAINT fk_asignaciones_evento
        FOREIGN KEY (evento_id) REFERENCES eventos(id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_asignaciones_dador
        FOREIGN KEY (dador_id) REFERENCES participantes(id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_asignaciones_receptor
        FOREIGN KEY (receptor_id) REFERENCES participantes(id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB;

-- =====================================================================
-- 7. TABLA: deseos (Hasta 3 deseos por participante)
-- El límite máximo de 3 se valida en el backend con transacción.
-- =====================================================================
CREATE TABLE deseos (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    participante_id INT UNSIGNED NOT NULL,
    titulo VARCHAR(160) NOT NULL,
    detalle_talla_color VARCHAR(150) NULL,
    enlace_compra VARCHAR(500) NULL,
    foto_url VARCHAR(255) NULL,
    orden TINYINT UNSIGNED NOT NULL DEFAULT 1,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_deseos_participante (participante_id),
    CONSTRAINT chk_deseos_orden CHECK (orden BETWEEN 1 AND 3),
    CONSTRAINT fk_deseos_participante
        FOREIGN KEY (participante_id) REFERENCES participantes(id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB;

-- =====================================================================
-- 8. TABLA: pagos_creditos (Historial comercial de S/ 10 por evento)
-- Al aprobar un pago, actualizar usuarios.creditos_disponibles, insertar
-- aquí y registrar en auditoria_logs dentro de la misma transacción.
-- =====================================================================
CREATE TABLE pagos_creditos (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    organizador_id INT UNSIGNED NOT NULL,
    admin_id INT UNSIGNED NULL,
    creditos_agregados INT UNSIGNED NOT NULL DEFAULT 1,
    monto DECIMAL(10,2) NOT NULL DEFAULT 10.00,
    metodo_pago VARCHAR(50) NOT NULL DEFAULT 'Yape / WhatsApp',
    nota VARCHAR(255) NULL,
    estado ENUM('aprobado', 'anulado') NOT NULL DEFAULT 'aprobado',
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_pagos_organizador (organizador_id),
    CONSTRAINT fk_pagos_organizador
        FOREIGN KEY (organizador_id) REFERENCES usuarios(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_pagos_admin
        FOREIGN KEY (admin_id) REFERENCES usuarios(id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB;

-- =====================================================================
-- 9. TABLA: auditoria_logs (Trazabilidad para el Panel Admin - RF-13.12)
-- =====================================================================
CREATE TABLE auditoria_logs (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    usuario_id INT UNSIGNED NULL,
    actor_nombre VARCHAR(150) NOT NULL,
    accion VARCHAR(80) NOT NULL,
    entidad_tipo VARCHAR(60) NOT NULL,
    entidad_id INT UNSIGNED NULL,
    detalle VARCHAR(500) NULL,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_auditoria_fecha (creado_en),
    INDEX idx_auditoria_accion (accion),
    CONSTRAINT fk_auditoria_usuario
        FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB;
