-- Motif d'annulation d'un entretien, visible par le candidat (le chargé d'entretiens l'explique).
ALTER TABLE interview
  ADD COLUMN cancellation_reason text CHECK (cancellation_reason IS NULL OR length(cancellation_reason) <= 500);
