-- Usuaria SINTÉTICA para la demo de BlueGrow. No usar datos reales de colaboradores.
-- Después de crear su cuenta en la pantalla de acceso, cargar su semestre de ejemplo con:
--   python -m app.demo_semestre valeria.demo@ejemplo.com
INSERT INTO colaboradores_autorizados (matricula, email, nombre, nivel, rol) VALUES
    ('BT0004', 'valeria.demo@ejemplo.com', 'Valeria Demo', 'Consultor', 'colaborador')
ON CONFLICT (matricula) DO NOTHING;
