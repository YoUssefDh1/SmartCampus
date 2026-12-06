-- Synchronisation documents -> base vectorielle (RAG).
-- Chaque changement d'un document qui modifie ce que l'assistant peut utiliser est
-- enregistré automatiquement dans ingestion_job, DANS LA MÊME TRANSACTION que le
-- changement : aucun chemin (API, SQL manuel, script) ne peut l'oublier.
--   add    : le document devient publié (actif)
--   update : un document publié change de version courante ou de titre
--   delete : un document publié est retiré, archivé ou repasse en brouillon
-- Le worker de l'API (app/services/indexing_service.py) traite ensuite la file.
-- L'auteur du changement est lu dans le paramètre de transaction smartcampus.actor_id
-- (posé par document_service), NULL pour un changement fait hors de l'API.
-- La suppression physique d'une ligne document_source n'est pas suivie : l'API ne
-- fait que des retraits logiques, et la recherche ignore de toute façon les passages
-- dont le document n'est plus publié.

CREATE FUNCTION enqueue_document_ingestion() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
  is_visible  boolean := NEW.status = 'active' AND NEW.deleted_at IS NULL;
  was_visible boolean := false;
  job_action  text;
  actor       uuid := nullif(current_setting('smartcampus.actor_id', true), '')::uuid;
BEGIN
  IF TG_OP = 'UPDATE' THEN
    was_visible := OLD.status = 'active' AND OLD.deleted_at IS NULL;
  END IF;

  IF is_visible AND NOT was_visible THEN
    job_action := 'add';
  ELSIF was_visible AND NOT is_visible THEN
    job_action := 'delete';
  ELSIF is_visible AND (NEW.current_version_id IS DISTINCT FROM OLD.current_version_id
                        OR NEW.title IS DISTINCT FROM OLD.title) THEN
    job_action := 'update';
  ELSE
    RETURN NULL;
  END IF;

  -- ON CONFLICT : un traitement identique déjà en attente suffit (index ingestion_job_live_key).
  INSERT INTO ingestion_job (document_id, version_id, action, requested_by_id)
  VALUES (NEW.id, CASE WHEN job_action = 'delete' THEN NULL ELSE NEW.current_version_id END,
          job_action, actor)
  ON CONFLICT DO NOTHING;
  RETURN NULL;
END $$;

CREATE TRIGGER trg_document_source_ingestion
  AFTER INSERT OR UPDATE ON document_source
  FOR EACH ROW EXECUTE FUNCTION enqueue_document_ingestion();

-- Le worker prend le plus ancien traitement prêt : index sur l'ordre de la file.
CREATE INDEX ingestion_job_ready_idx ON ingestion_job (created_at) WHERE status = 'queued';
