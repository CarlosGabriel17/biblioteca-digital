-- ==========================================
-- MIGRACIÓN: ALMACÉN Y BITÁCORA DE MOVIMIENTOS
-- ==========================================

-- 1. Permitir stock_total = 0 en caso de regalar o dar de baja todos los ejemplares
ALTER TABLE libros DROP CONSTRAINT IF EXISTS libros_stock_total_check;
ALTER TABLE libros ADD CONSTRAINT libros_stock_total_check CHECK (stock_total >= 0);

-- 2. Crear tabla de bitácora con snapshot de título y stock antes/después
-- ON DELETE SET NULL permite conservar el historial aunque el libro se elimine del catálogo
CREATE TABLE IF NOT EXISTS bitacora_movimientos (
    id SERIAL PRIMARY KEY,
    libro_id INT REFERENCES libros(id) ON DELETE SET NULL,
    libro_titulo VARCHAR(150) NOT NULL,
    tipo_movimiento VARCHAR(30) NOT NULL CHECK (
        tipo_movimiento IN (
            'Alta Inicial',
            'Compra',
            'Donación',
            'Préstamo',
            'Devolución',
            'Regalo/Baja',
            'Ajuste',
            'Eliminación'
        )
    ),
    cantidad INT NOT NULL,
    stock_total_antes INT NOT NULL,
    stock_total_despues INT NOT NULL,
    stock_disponible_antes INT NOT NULL,
    stock_disponible_despues INT NOT NULL,
    responsable VARCHAR(120) NOT NULL DEFAULT 'Bibliotecario',
    motivo TEXT,
    fecha_hora TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_bitacora_fecha ON bitacora_movimientos(fecha_hora DESC);
CREATE INDEX IF NOT EXISTS idx_bitacora_tipo ON bitacora_movimientos(tipo_movimiento);
CREATE INDEX IF NOT EXISTS idx_bitacora_libro ON bitacora_movimientos(libro_id);

-- 3. Movimientos iniciales de ejemplo en la bitácora (solo si está vacía)
INSERT INTO bitacora_movimientos (
    libro_id, libro_titulo, tipo_movimiento, cantidad,
    stock_total_antes, stock_total_despues,
    stock_disponible_antes, stock_disponible_despues,
    responsable, motivo, fecha_hora
)
SELECT
    l.id, l.titulo, 'Compra', l.stock_total,
    0, l.stock_total, 0, l.stock_total,
    'Adquisiciones Biblioteca', 'Dotación inicial de catálogo', CURRENT_TIMESTAMP - INTERVAL '15 days'
FROM libros l
WHERE NOT EXISTS (SELECT 1 FROM bitacora_movimientos)
ORDER BY l.id ASC
LIMIT 5;

-- Comprobación rápida
SELECT COUNT(*) AS registros_bitacora FROM bitacora_movimientos;