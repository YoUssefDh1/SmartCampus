-- =====================================================================
-- 014 - Configuration de l'agent : outils métier et sources autorisés
--
-- * agent_setting : une ligne globale (institution_id NULL, gérée par l'administrateur) et,
--   au besoin, une ligne par école (gérée par son responsable). Une ligne absente = tout est
--   autorisé, comme avant cette migration.
--     - disabled_tools : outils prédéfinis que l'agent ne doit pas utiliser. Au niveau d'une
--       école, seuls les outils qui portent sur une formation (frais, conditions...) comptent ;
--     - knowledge_base_enabled : fiches officielles du dossier data/knowledge_base de l'école
--       (fichiers « <école>-... ») ;
--     - uploaded_documents_enabled : documents officiels téléversés pour l'école.
-- * document_source.agent_enabled : un document publié peut être retiré des réponses de
--   l'agent sans être archivé.
-- Pas de BEGIN/COMMIT : app.db.migrate exécute ce fichier dans une transaction.
-- =====================================================================

CREATE TABLE agent_setting (
  id                         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  institution_id             uuid UNIQUE REFERENCES institution(id) ON DELETE CASCADE,
  disabled_tools             text[] NOT NULL DEFAULT '{}',
  knowledge_base_enabled     boolean NOT NULL DEFAULT true,
  uploaded_documents_enabled boolean NOT NULL DEFAULT true,
  updated_by_id              uuid REFERENCES app_user(id) ON DELETE SET NULL,
  updated_at                 timestamptz NOT NULL DEFAULT now()
);
-- UNIQUE laisse passer plusieurs NULL : une seule ligne globale.
CREATE UNIQUE INDEX agent_setting_global_key ON agent_setting ((institution_id IS NULL))
  WHERE institution_id IS NULL;

ALTER TABLE document_source
  ADD COLUMN agent_enabled boolean NOT NULL DEFAULT true;
