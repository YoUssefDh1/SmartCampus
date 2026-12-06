ALTER TABLE candidate_document
  DROP CONSTRAINT candidate_document_doc_type_check,
  ADD CONSTRAINT candidate_document_doc_type_check
    CHECK (doc_type IN ('transcript', 'subject_description', 'identity', 'other')),
  ADD COLUMN extracted_text text,
  ADD COLUMN extracted_data jsonb NOT NULL DEFAULT '{}'::jsonb,
  ADD COLUMN extraction_status text NOT NULL DEFAULT 'needs_review'
    CHECK (extraction_status IN ('extracted', 'needs_review', 'failed')),
  ADD COLUMN extraction_warning text;
