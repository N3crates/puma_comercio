CREATE DATABASE IF NOT EXISTS puma_comercio;
USE puma_comercio;

# Tabla de roles
CREATE TABLE IF NOT EXISTS roles(
    id_rol INT AUTO_INCREMENT,
    nombre VARCHAR(40) NOT NULL,
    PRIMARY KEY (id_rol),
    UNIQUE uni_nom(nombre)
);

# Tabla de puertos
CREATE TABLE IF NOT EXISTS puertos(
    id_puerto INT AUTO_INCREMENT,
    nombre VARCHAR(60) NOT NULL,
    PRIMARY KEY (id_puerto),
    UNIQUE uni_nom(nombre)
);

# Tabla de fracciones_arancelarias
CREATE TABLE IF NOT EXISTS fracciones_arancelarias(
    id_fraccion INT AUTO_INCREMENT,
    clave VARCHAR(20) NOT NULL,
    codigo VARCHAR(20) NOT NULL,
    descripcion TEXT,
    tasa_igi DECIMAL(5, 4) NOT NULL,
    PRIMARY KEY (id_fraccion),
    CONSTRAINT chk_tasa_igi CHECK (tasa_igi >= 0 AND tasa_igi <= 1),
    UNIQUE uni_clave(clave)
);

# Tabla de parametros
CREATE TABLE IF NOT EXISTS parametros(
    clave VARCHAR(40),
    valor_num DECIMAL(12, 4) NULL,
    valor_fecha DATE NULL,
    descripcion VARCHAR(100) NOT NULL,
    PRIMARY KEY (clave),
    CONSTRAINT chk_parametro_valor CHECK (valor_num IS NOT NULL OR valor_fecha IS NOT NULL)
);

# Tabla de usuarios
CREATE TABLE IF NOT EXISTS usuarios(
    id_usuario INT AUTO_INCREMENT,
    nombre VARCHAR(80) NOT NULL,
    usuario VARCHAR(30) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    id_rol INT NOT NULL,
    PRIMARY KEY (id_usuario),
    UNIQUE uni_usuario (usuario),
    CONSTRAINT fk_usuarios_rol
        FOREIGN KEY (id_rol)
        REFERENCES roles (id_rol)
        ON UPDATE CASCADE
        ON DELETE RESTRICT
);

# Tabla de productos
CREATE TABLE IF NOT EXISTS productos(
    sku VARCHAR(30),
    descripcion TEXT NOT NULL,
    categoria VARCHAR(30) NOT NULL,
    material TEXT NOT NULL,
    precio_origen DECIMAL(10, 2) NOT NULL,
    id_fraccion INT NOT NULL,
    PRIMARY KEY (sku),
    CONSTRAINT chk_precio_origen CHECK (precio_origen > 0),
    CONSTRAINT fk_productos_fraccion
        FOREIGN KEY (id_fraccion)
        REFERENCES fracciones_arancelarias (id_fraccion)
        ON UPDATE CASCADE
        ON DELETE RESTRICT
);

# Tabla de embarques
CREATE TABLE IF NOT EXISTS embarques(
    id_embarque VARCHAR(10),
    contenedor VARCHAR(20) NOT NULL,
    origen VARCHAR(80) NOT NULL,
    id_puerto INT NOT NULL,
    naviera VARCHAR(60) NOT NULL,
    fecha_salida DATE NOT NULL,
    eta DATE NOT NULL,
    fecha_arribo DATE NULL,
    estatus ENUM('En origen', 'En transito', 'En puerto', 'Liberado', 'Entregado en CD') NOT NULL DEFAULT 'En origen',
    flete DECIMAL(12, 2) NOT NULL,
    honorarios DECIMAL(12, 2) NOT NULL,
    PRIMARY KEY (id_embarque),
    UNIQUE uni_contenedor (contenedor),
    CONSTRAINT chk_fechas CHECK (eta > fecha_salida),
    CONSTRAINT chk_flete CHECK (flete >= 0),
    CONSTRAINT chk_honorarios CHECK (honorarios >= 0),
    CONSTRAINT fk_embarques_puerto
        FOREIGN KEY (id_puerto)
        REFERENCES puertos (id_puerto)
        ON UPDATE CASCADE
        ON DELETE RESTRICT
);

# Tabla de detalle de embarque
CREATE TABLE IF NOT EXISTS detalle_embarque(
    id_detalle INT AUTO_INCREMENT,
    id_embarque VARCHAR(10) NOT NULL,
    sku VARCHAR(30) NOT NULL,
    cantidad_pedida INT NOT NULL,
    cantidad_facturada INT NOT NULL,
    PRIMARY KEY (id_detalle),
    CONSTRAINT chk_cantidad_pedida CHECK (cantidad_pedida >= 0),
    CONSTRAINT chk_cantidad_facturada CHECK (cantidad_facturada >= 0),
    CONSTRAINT uq_embarque_sku UNIQUE (id_embarque, sku),
    CONSTRAINT fk_detalle_embarque
        FOREIGN KEY (id_embarque)
        REFERENCES embarques (id_embarque)
        ON UPDATE CASCADE
        ON DELETE CASCADE,
    CONSTRAINT fk_detalle_producto
        FOREIGN KEY (sku)
        REFERENCES productos (sku)
        ON UPDATE CASCADE
        ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS historial_estatus(
	id_historial INT AUTO_INCREMENT,
    id_embarque VARCHAR(10) NOT NULL,
    estatus ENUM('En origen', 'En transito', 'En puerto', 'Liberado', 'Entregado en CD') NOT NULL,
    fecha_cambio DATE NOT NULL,
    id_usuario INT NULL,
    comentario VARCHAR(200) NULL,
    fecha_registro TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id_historial),
    INDEX idx_historial_embarque (id_embarque),
    CONSTRAINT fk_historial_embarque
		FOREIGN KEY (id_embarque)
        REFERENCES embarques (id_embarque)
        ON UPDATE CASCADE
        ON DELETE CASCADE,
	CONSTRAINT fk_historial_usuario
		FOREIGN KEY (id_usuario)
        REFERENCES usuarios (id_usuario)
        ON UPDATE CASCADE
        ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS recepciones(
	id_recepcion INT AUTO_INCREMENT,
    id_embarque VARCHAR(10) NOT NULL,
    fecha_recepcion DATE NOT NULL,
    id_usuario INT NULL,
    observaciones VARCHAR(200) NULL,
    fecha_registro TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE uni_recepcion_embarque (id_embarque),
    PRIMARY KEY (id_recepcion),
    CONSTRAINT fk_recepcion_embarque
		FOREIGN KEY (id_embarque)
        REFERENCES embarques (id_embarque)
        ON UPDATE CASCADE
        ON DELETE CASCADE,
	CONSTRAINT fk_recepcion_usuario
		FOREIGN KEY (id_usuario)
        REFERENCES usuarios (id_usuario)
        ON UPDATE CASCADE
        ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS recepcion_detalle(
	id_detalle_rec INT AUTO_INCREMENT,
    id_recepcion INT NOT NULL,
    sku VARCHAR(30) NOT NULL,
    cantidad_recibida INT NOT NULL,
    cantidad_danada INT NOT NULL DEFAULT 0,
    PRIMARY KEY (id_detalle_rec),
    CONSTRAINT chk_recibida CHECK (cantidad_recibida >= 0),
    CONSTRAINT chk_danada CHECK (cantidad_danada >= 0 AND cantidad_danada <= cantidad_recibida),
    CONSTRAINT uq_recepcion_sku UNIQUE (id_recepcion, sku),
    CONSTRAINT fk_recder_recepcion
		FOREIGN KEY (id_recepcion)
        REFERENCES recepciones (id_recepcion)
        ON UPDATE CASCADE
        ON DELETE CASCADE,
	CONSTRAINT fk_recdet_producto
		FOREIGN KEY (sku)
        REFERENCES productos (sku)
        ON UPDATE CASCADE
        ON DELETE RESTRICT
);

CREATE TABLE documentos_embarque(
    id_documento INT AUTO_INCREMENT,
    id_embarque VARCHAR(10) NOT NULL,
    tipo_documento VARCHAR(40) NOT NULL,
    folio VARCHAR(50) NOT NULL,
    fecha_documento DATE NOT NULL,
    observaciones VARCHAR(200) NULL,
    id_usuario INT NULL,
    fecha_registro TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id_documento),
    CONSTRAINT uq_documento_tipo UNIQUE (id_embarque, tipo_documento),
    CONSTRAINT chk_tipo_documento CHECK (tipo_documento IN ('Factura comercial', 'Lista de empaque', 'Certificado de origen', 'Conocimiento de embarque', 'Pedimento')),
    CONSTRAINT fk_documento_embarque
        FOREIGN KEY (id_embarque)
        REFERENCES embarques (id_embarque)
        ON UPDATE CASCADE
        ON DELETE CASCADE,
    CONSTRAINT fk_documento_usuario
        FOREIGN KEY (id_usuario)
        REFERENCES usuarios (id_usuario)
        ON UPDATE CASCADE
        ON DELETE SET NULL
);