ALTER TABLE curriculum
  ADD CONSTRAINT curriculum_id_program_id_key UNIQUE (id, program_id);

CREATE TABLE equivalence_report (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  candidate_id    uuid NOT NULL REFERENCES candidate_profile(user_id) ON DELETE CASCADE,
  program_id      uuid NOT NULL REFERENCES program(id) ON DELETE RESTRICT,
  curriculum_id   uuid NOT NULL,
  comparison      jsonb NOT NULL,
  status          text NOT NULL DEFAULT 'to_review'
                    CHECK (status IN ('to_review', 'validated', 'refused')),
  decision_comment text,
  decided_by_id   uuid REFERENCES app_user(id) ON DELETE RESTRICT,
  decided_at      timestamptz,
  created_at      timestamptz NOT NULL DEFAULT now(),
  updated_at      timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (curriculum_id, program_id)
    REFERENCES curriculum(id, program_id) ON DELETE RESTRICT,
  CHECK (
    (status = 'to_review' AND decided_by_id IS NULL AND decided_at IS NULL)
    OR
    (status IN ('validated', 'refused') AND decided_by_id IS NOT NULL AND decided_at IS NOT NULL)
  )
);

CREATE INDEX equivalence_report_candidate_idx
  ON equivalence_report (candidate_id, created_at DESC);
CREATE INDEX equivalence_report_review_idx
  ON equivalence_report (status, created_at DESC);

CREATE TRIGGER trg_equivalence_report_updated_at
  BEFORE UPDATE ON equivalence_report
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TRIGGER trg_equivalence_report_decision
  BEFORE INSERT OR UPDATE ON equivalence_report
  FOR EACH ROW EXECUTE FUNCTION enforce_staff_decision(
    'decided_by_id', 'program_id', 'iit_manager,isb_manager,admin'
  );
