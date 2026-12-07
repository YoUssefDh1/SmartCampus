-- Self-service password reset (single-use, hashed, short-lived tokens).
CREATE TABLE password_reset_token (
  id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id    uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
  token_hash text NOT NULL UNIQUE,
  expires_at timestamptz NOT NULL,
  used_at    timestamptz,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX password_reset_token_user_idx ON password_reset_token (user_id, created_at DESC);

-- Staff review queue: filter preregistrations by status, oldest first.
CREATE INDEX IF NOT EXISTS preregistration_status_created_idx ON preregistration (status, created_at);
