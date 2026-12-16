-- Datos SINTÉTICOS para desarrollo y demostraciones. No usar datos reales de colaboradores.
-- En producción, RR. HH. carga colaboradores_autorizados. No ejecutar este archivo en producción.
-- La base de conocimiento se carga con la sincronización (pantalla «Base de conocimiento»
-- o «python -m app.ingesta»), no con este archivo.

INSERT INTO colaboradores_autorizados (matricula, email, nombre, nivel, rol) VALUES
    ('BT0001', 'ana.demo@ejemplo.com',   'Ana Demo',   'Consultor',        'colaborador'),
    ('BT0002', 'luis.demo@ejemplo.com',  'Luis Demo',  'Consultor Senior', 'colaborador'),
    ('BT0003', 'maria.demo@ejemplo.com', 'María Demo', 'Analista',         'colaborador'),
    ('BT0900', 'admin.demo@ejemplo.com', 'Admin Demo', 'Manager',          'admin')
ON CONFLICT (matricula) DO NOTHING;
