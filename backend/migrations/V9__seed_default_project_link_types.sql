-- Give existing and newly created projects a usable default relationship type.
INSERT INTO project_issue_link_types (project_id, name)
SELECT id, 'relates_to' FROM projects
ON CONFLICT (project_id, name) DO NOTHING;

CREATE FUNCTION seed_project_issue_link_type() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    INSERT INTO project_issue_link_types (project_id, name)
    VALUES (NEW.id, 'relates_to');
    RETURN NEW;
END;
$$;

CREATE TRIGGER project_default_issue_link_type
AFTER INSERT ON projects
FOR EACH ROW EXECUTE FUNCTION seed_project_issue_link_type();
