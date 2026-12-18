-- La base de conocimiento pasa de SharePoint a Google Drive (la empresa usa Google Workspace).
-- Se puede ejecutar varias veces. Si hubiera documentos de SharePoint, pasan a la fuente
-- 'drive' y la siguiente sincronización los retira, porque su id no existe en Drive.

ALTER TABLE documentos_conocimiento DROP CONSTRAINT IF EXISTS documentos_conocimiento_fuente_check;
UPDATE documentos_conocimiento SET fuente = 'drive' WHERE fuente = 'sharepoint';
ALTER TABLE documentos_conocimiento
    ADD CONSTRAINT documentos_conocimiento_fuente_check CHECK (fuente IN ('drive', 'local'));
