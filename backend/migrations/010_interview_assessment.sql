-- Avis du chargé d'entretiens, lu par le responsable avant sa décision (jamais par le candidat).
ALTER TABLE interview
  ADD COLUMN assessment text CHECK (assessment IS NULL OR assessment IN ('favorable', 'reserved', 'unfavorable')),
  ADD COLUMN assessment_comment text CHECK (assessment_comment IS NULL OR length(assessment_comment) <= 2000),
  ADD COLUMN outcome_at timestamptz;
