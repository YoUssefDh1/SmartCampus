-- SA-63 : sécuriser l'exécution des actions de l'agent.
--
-- 1. agent_run trace aussi les actions refusées (permission), limitées (appels répétitifs),
--    en attente de confirmation et annulées par l'étudiant.
-- 2. agent_pending_action garde l'action proposée par l'agent tant que l'étudiant ne l'a pas
--    confirmée explicitement. À la confirmation, le Backend exécute EXACTEMENT l'outil et les
--    arguments enregistrés ici, jamais une nouvelle interprétation du message.

ALTER TABLE agent_run DROP CONSTRAINT agent_run_status_check;
ALTER TABLE agent_run ADD CONSTRAINT agent_run_status_check CHECK (status IN
  ('success', 'error', 'handover', 'timeout', 'denied', 'limited', 'pending_confirmation', 'cancelled'));

CREATE TABLE agent_pending_action (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  conversation_id  uuid NOT NULL REFERENCES conversation(id) ON DELETE CASCADE,
  tool             text NOT NULL,
  arguments        jsonb NOT NULL DEFAULT '{}'::jsonb,
  summary          text NOT NULL,                 -- ce que l'étudiant confirme, en clair
  status           text NOT NULL DEFAULT 'pending'
                     CHECK (status IN ('pending', 'confirmed', 'cancelled', 'expired')),
  created_at       timestamptz NOT NULL DEFAULT now(),
  expires_at       timestamptz NOT NULL,
  decided_at       timestamptz,
  CHECK (expires_at > created_at),
  CHECK (status = 'pending' OR decided_at IS NOT NULL)
);

-- Une seule action en attente par conversation.
CREATE UNIQUE INDEX agent_pending_action_one_pending
  ON agent_pending_action (conversation_id) WHERE status = 'pending';
CREATE INDEX agent_pending_action_conversation_idx ON agent_pending_action (conversation_id, created_at);
