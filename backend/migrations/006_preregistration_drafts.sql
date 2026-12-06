CREATE TABLE preregistration_draft (
  id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  candidate_id       uuid NOT NULL REFERENCES candidate_profile(user_id) ON DELETE CASCADE,
  program_id         uuid REFERENCES program(id) ON DELETE RESTRICT,
  specialty_id       uuid,
  academic_year      academic_year,
  phone              varchar(30),
  school_level       varchar(150),
  declared_average   grade_20,
  status             text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'submitted')),
  preregistration_id uuid UNIQUE REFERENCES preregistration(id) ON DELETE CASCADE,
  submitted_at       timestamptz,
  created_at         timestamptz NOT NULL DEFAULT now(),
  updated_at         timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (specialty_id, program_id)
    REFERENCES specialty(id, program_id) ON DELETE RESTRICT,
  CHECK (
    (status = 'draft' AND preregistration_id IS NULL AND submitted_at IS NULL)
    OR
    (status = 'submitted' AND preregistration_id IS NOT NULL AND submitted_at IS NOT NULL)
  )
);

CREATE INDEX preregistration_draft_candidate_idx
  ON preregistration_draft(candidate_id, updated_at DESC);

CREATE TRIGGER trg_preregistration_draft_updated_at
  BEFORE UPDATE ON preregistration_draft
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();
