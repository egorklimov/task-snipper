ALTER TABLE ingestion_imports
    ADD COLUMN workflow_token UUID,
    ADD COLUMN source_organization_name TEXT;

-- Jobs already dispatched under the old IDs keep that identity for replay.
UPDATE ingestion_imports SET workflow_token = gen_random_uuid() WHERE dispatched_at IS NULL;
ALTER TABLE ingestion_imports ALTER COLUMN workflow_token SET DEFAULT gen_random_uuid();
