-- =====================================================================
-- 011 - Deux nouveaux etablissements : 2I2S et ISA, et leurs responsables academiques
--
-- * 2I2S : Institut International des Sciences de Sante ;
-- * ISA  : International School of Architecture ;
-- * roles 2i2s_manager et isa_manager, limites a leur etablissement comme iit_manager et
--   isb_manager. Le code de l'ecole est le prefixe du role (2i2s_manager -> 2I2S) : les regles
--   ci-dessous valent desormais pour tout role "<ecole>_manager", sans liste a tenir a jour.
-- Pas de BEGIN/COMMIT : app.db.migrate execute ce fichier dans une transaction.
-- =====================================================================

INSERT INTO institution (code, name, website) VALUES
  ('2I2S', 'Institut International des Sciences de Santé', 'https://2i2s.tn'),
  ('ISA', 'International School of Architecture', NULL)
ON CONFLICT (code) DO NOTHING;

-- Roles autorises.
ALTER TABLE app_user DROP CONSTRAINT app_user_role_check;
ALTER TABLE app_user ADD CONSTRAINT app_user_role_check CHECK (role IN
  ('candidate','iit_manager','isb_manager','2i2s_manager','isa_manager',
   'interviewer','advisor','direction','admin'));

-- Un responsable appartient toujours a un etablissement ; un candidat jamais.
ALTER TABLE app_user DROP CONSTRAINT app_user_institution_scope;
ALTER TABLE app_user ADD CONSTRAINT app_user_institution_scope CHECK (
      (role LIKE '%\_manager' AND institution_id IS NOT NULL)
   OR (role = 'candidate' AND institution_id IS NULL)
   OR  role IN ('interviewer','advisor','direction','admin'));

-- "<ecole>_manager" appartient a l'etablissement <ECOLE>.
CREATE OR REPLACE FUNCTION check_manager_institution() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE v_code text;
BEGIN
  IF NEW.role LIKE '%\_manager' THEN
    SELECT code INTO v_code FROM institution WHERE id = NEW.institution_id;
    IF v_code IS DISTINCT FROM upper(split_part(NEW.role, '_', 1)) THEN
      RAISE EXCEPTION '% must belong to institution %', NEW.role, upper(split_part(NEW.role, '_', 1));
    END IF;
  END IF;
  RETURN NEW;
END $$;

-- Un responsable n'agit que sur les formations de son etablissement.
CREATE OR REPLACE FUNCTION enforce_staff_decision() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
  j         jsonb  := to_jsonb(NEW);
  v_staff   uuid   := (j ->> TG_ARGV[0])::uuid;
  v_program uuid   := (j ->> TG_ARGV[1])::uuid;
  v_allowed text[] := string_to_array(TG_ARGV[2], ',');
  v_role text; v_inst uuid; v_prog_inst uuid;
BEGIN
  IF v_staff IS NULL THEN RETURN NEW; END IF;
  SELECT role, institution_id INTO v_role, v_inst FROM app_user WHERE id = v_staff;
  IF v_role IS NULL OR NOT (v_role = ANY (v_allowed)) THEN
    RAISE EXCEPTION '% on % requires one of (%), got %', TG_ARGV[0], TG_TABLE_NAME, TG_ARGV[2], v_role;
  END IF;
  IF v_role LIKE '%\_manager' THEN
    SELECT institution_id INTO v_prog_inst FROM program WHERE id = v_program;
    IF v_prog_inst IS DISTINCT FROM v_inst THEN
      RAISE EXCEPTION 'a % can only act on programs of their own institution', v_role;
    END IF;
  END IF;
  RETURN NEW;
END $$;

-- Les declencheurs portent la liste des roles autorises en argument : on les recree.
DROP TRIGGER trg_preregistration_decision ON preregistration;
CREATE TRIGGER trg_preregistration_decision BEFORE INSERT OR UPDATE ON preregistration
  FOR EACH ROW EXECUTE FUNCTION enforce_staff_decision('decided_by_id','program_id',
    'iit_manager,isb_manager,2i2s_manager,isa_manager,interviewer,admin');

DROP TRIGGER trg_equivalence_decision ON equivalence_request;
CREATE TRIGGER trg_equivalence_decision BEFORE INSERT OR UPDATE ON equivalence_request
  FOR EACH ROW EXECUTE FUNCTION enforce_staff_decision('decided_by_id','target_program_id',
    'iit_manager,isb_manager,2i2s_manager,isa_manager,admin');

DROP TRIGGER trg_recommendation_review ON recommendation;
CREATE TRIGGER trg_recommendation_review BEFORE INSERT OR UPDATE ON recommendation
  FOR EACH ROW EXECUTE FUNCTION enforce_staff_decision('reviewed_by_id','program_id',
    'iit_manager,isb_manager,2i2s_manager,isa_manager,admin');

DROP TRIGGER trg_equivalence_report_decision ON equivalence_report;
CREATE TRIGGER trg_equivalence_report_decision BEFORE INSERT OR UPDATE ON equivalence_report
  FOR EACH ROW EXECUTE FUNCTION enforce_staff_decision('decided_by_id','program_id',
    'iit_manager,isb_manager,2i2s_manager,isa_manager,admin');
