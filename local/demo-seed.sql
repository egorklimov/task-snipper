BEGIN;
SET LOCAL TIME ZONE 'UTC';

-- Serialize seed runs because organization titles, project titles and comments are not unique.
SELECT pg_advisory_xact_lock(hashtext('tasksnipper.demo-seed'));

-- A fixed hash keeps the generated rows stable across reruns and databases.
CREATE FUNCTION pg_temp.demo_pick(seed text, choices integer) RETURNS integer
LANGUAGE SQL IMMUTABLE STRICT PARALLEL SAFE
RETURN ((('x' || left(md5(seed), 8))::bit(32)::bigint) % choices)::integer;

CREATE TEMP TABLE demo_organizations (
    title text PRIMARY KEY, slug text NOT NULL, project_count int NOT NULL, user_count int NOT NULL,
    min_issues int NOT NULL, issue_spread int NOT NULL, areas text[] NOT NULL, id bigint
) ON COMMIT DROP;
INSERT INTO demo_organizations (title, slug, project_count, user_count, min_issues, issue_spread, areas) VALUES
    ('Demo Workspace Alpha', 'alpha', 30, 250, 13, 11, ARRAY[
        'Audit Evidence', 'Spreadsheet Integration', 'Document Review', 'Workpaper Templates',
        'Evidence Sharing', 'Text Extraction', 'Review Automation', 'Engagement Setup',
        'User Provisioning', 'File Import', 'Compliance Reporting', 'Workspace Search'
    ]),
    ('Demo Workspace Beta', 'beta', 50, 500, 15, 13, ARRAY[
        'Fleet Planning', 'Order Fulfillment', 'Grocery Catalog', 'Cold Chain',
        'Supply Forecasting', 'Last Mile', 'Customer Support', 'Inventory Control',
        'Supplier Onboarding', 'Picker Tools', 'Delivery Scheduling', 'Quality Control'
    ]),
    ('Demo Workspace Gamma', 'gamma', 150, 1000, 20, 16, ARRAY[
        'Search and Discovery', 'Property Onboarding', 'Guest Messaging', 'Payment Operations',
        'Partner Support', 'Travel Recommendations', 'Trust and Safety', 'Pricing and Deals',
        'Room Availability', 'Loyalty Programs', 'Mobile Booking', 'Guest Reviews'
    ]);

CREATE TEMP TABLE demo_projects (
    code text PRIMARY KEY, organization text NOT NULL, title text NOT NULL,
    description text NOT NULL, ordinal int NOT NULL, id bigint,
    UNIQUE (organization, ordinal)
) ON COMMIT DROP;
INSERT INTO demo_projects (code, organization, title, description, ordinal) VALUES
    ('audit', 'Demo Workspace Alpha', 'Audit Workspace', 'Review tools for audit teams.', 1),
    ('capture', 'Demo Workspace Alpha', 'Document Capture', 'Import and extract evidence from documents.', 2),
    ('routes', 'Demo Workspace Beta', 'Delivery Routing', 'Plan delivery windows and driver routes.', 1),
    ('warehouse', 'Demo Workspace Beta', 'Warehouse Picking', 'Improve picking accuracy and flow.', 2),
    ('checkout', 'Demo Workspace Gamma', 'Guest Checkout', 'Make booking and payment easier for guests.', 1),
    ('portal', 'Demo Workspace Gamma', 'Partner Portal', 'Help properties manage listings and availability.', 2);

WITH initiatives AS (
    SELECT ARRAY[
        'Reliability', 'Operations', 'Reporting', 'Onboarding', 'Accessibility', 'Enablement',
        'Integrations', 'Security', 'Performance', 'Data Quality', 'Self Service', 'Modernization', 'Monitoring'
    ] AS names
)
INSERT INTO demo_projects (code, organization, title, description, ordinal)
SELECT org.slug || '-' || ordinal, org.title, area || ' / ' || initiative,
       format('%s work for %s at %s.', initiative, lower(area), org.title), ordinal
FROM demo_organizations AS org
CROSS JOIN initiatives
CROSS JOIN LATERAL generate_series(3, org.project_count) AS numbers(ordinal)
CROSS JOIN LATERAL (
    SELECT org.areas[1 + (ordinal - 3) % cardinality(org.areas)] AS area,
           initiatives.names[1 + (ordinal - 3) / cardinality(org.areas)] AS initiative
) AS project;

CREATE TEMP TABLE demo_people (
    handle text PRIMARY KEY, organization text NOT NULL, name text NOT NULL,
    ordinal int, id bigint
) ON COMMIT DROP;
INSERT INTO demo_people (handle, organization, name) VALUES
    ('iris.vermeer', 'Demo Workspace Alpha', 'Iris Vermeer'),
    ('milo.bakker', 'Demo Workspace Alpha', 'Milo Bakker'),
    ('nora.vos', 'Demo Workspace Alpha', 'Nora Vos'),
    ('samira.dekker', 'Demo Workspace Alpha', 'Samira Dekker'),
    ('pippa.smit', 'Demo Workspace Beta', 'Pippa Smit'),
    ('noah.kuiper', 'Demo Workspace Beta', 'Noah Kuiper'),
    ('yara.bos', 'Demo Workspace Beta', 'Yara Bos'),
    ('felix.jansen', 'Demo Workspace Beta', 'Felix Jansen'),
    ('lina.meijer', 'Demo Workspace Gamma', 'Lina Meijer'),
    ('adam.koster', 'Demo Workspace Gamma', 'Adam Koster'),
    ('ines.mulder', 'Demo Workspace Gamma', 'Ines Mulder'),
    ('jules.visser', 'Demo Workspace Gamma', 'Jules Visser');

WITH names AS (
    SELECT ARRAY[
        'Ada', 'Aidan', 'Amara', 'Anika', 'Anouk', 'Bea', 'Bram', 'Celine',
        'Dario', 'Elias', 'Ella', 'Emil', 'Esra', 'Farah', 'Finn', 'Freya',
        'Hugo', 'Ilse', 'Imani', 'Jade', 'Jasper', 'Kenji', 'Lea', 'Lucas',
        'Mara', 'Maya', 'Niels', 'Omar', 'Ravi', 'Sofia', 'Tessa', 'Zara'
    ] AS first_names, ARRAY[
        'Ahmed', 'Alves', 'Anders', 'Berg', 'Brandt', 'Costa', 'Das', 'De Vries',
        'Dijkstra', 'Dubois', 'Garcia', 'Green', 'Groot', 'Haddad', 'Hart', 'Hoek',
        'Ito', 'Jacobs', 'Khan', 'Kim', 'Larsen', 'Lee', 'Leone', 'Martens',
        'Mendes', 'Nguyen', 'Novak', 'Patel', 'Reed', 'Rossi', 'Silva', 'Tan'
    ] AS last_names
)
INSERT INTO demo_people (handle, organization, name, ordinal)
SELECT org.slug || '.' || lower(first_name || '.' || replace(last_name, ' ', '-')),
       org.title, first_name || ' ' || last_name, ordinal
FROM demo_organizations AS org
CROSS JOIN names
CROSS JOIN LATERAL generate_series(0, org.user_count - 5) AS numbers(ordinal)
CROSS JOIN LATERAL (
    SELECT (ordinal * 149 + pg_temp.demo_pick(org.slug || '/names', 1024)) % 1024 AS name_index
) AS permutation
CROSS JOIN LATERAL (
    SELECT names.first_names[1 + name_index % 32] AS first_name,
           names.last_names[1 + name_index / 32] AS last_name
) AS person;

CREATE TEMP TABLE demo_members (
    project text, person text, PRIMARY KEY (project, person)
) ON COMMIT DROP;
INSERT INTO demo_members VALUES
    ('audit', 'iris.vermeer'), ('audit', 'milo.bakker'), ('audit', 'nora.vos'),
    ('capture', 'iris.vermeer'), ('capture', 'milo.bakker'), ('capture', 'samira.dekker'),
    ('routes', 'pippa.smit'), ('routes', 'noah.kuiper'), ('routes', 'yara.bos'),
    ('warehouse', 'noah.kuiper'), ('warehouse', 'yara.bos'), ('warehouse', 'felix.jansen'),
    ('checkout', 'lina.meijer'), ('checkout', 'adam.koster'), ('checkout', 'ines.mulder'),
    ('portal', 'lina.meijer'), ('portal', 'ines.mulder'), ('portal', 'jules.visser');

-- Give every generated person a home project and some a second project in the same organization.
INSERT INTO demo_members
SELECT project.code, person.handle
FROM demo_people AS person
JOIN demo_organizations AS org ON org.title = person.organization
CROSS JOIN LATERAL (
    SELECT 1 + person.ordinal % org.project_count AS home,
           1 + pg_temp.demo_pick(person.handle || '/next-project', org.project_count) AS secondary
) AS assignment
JOIN demo_projects AS project ON project.organization = org.title
    AND (project.ordinal = assignment.home OR (
        project.ordinal = assignment.secondary AND pg_temp.demo_pick(person.handle || '/extra', 100) < 58
    ))
WHERE person.ordinal IS NOT NULL;

CREATE TEMP TABLE demo_rosters ON COMMIT DROP AS
SELECT project, array_agg(person ORDER BY md5(project || '/' || person), person) AS members
FROM demo_members
GROUP BY project;

CREATE TEMP TABLE demo_issues (
    code text PRIMARY KEY, project text NOT NULL, creator text NOT NULL,
    days_ago int NOT NULL, status text NOT NULL, title text NOT NULL,
    description text NOT NULL, created_hour int NOT NULL DEFAULT 9, updated_hours int,
    generated boolean NOT NULL DEFAULT false, id bigint
) ON COMMIT DROP;
INSERT INTO demo_issues (code, project, creator, days_ago, status, title, description) VALUES
    ('audit-export', 'audit', 'iris.vermeer', 40, 'closed', 'Export a review pack', 'Bundle flagged evidence and review notes for handoff.'),
    ('audit-tags', 'audit', 'milo.bakker', 36, 'done', 'Group evidence by tag', 'Show tagged documents together in the review sidebar.'),
    ('audit-copy', 'audit', 'iris.vermeer', 32, 'done', 'Copy an evidence reference', 'Include the document name and page number on the clipboard.'),
    ('audit-filters', 'audit', 'iris.vermeer', 27, 'closed', 'Restore saved review filters', 'Reopen a workspace with its last saved filters applied.'),
    ('audit-totals', 'audit', 'milo.bakker', 21, 'in_progress', 'Compare worksheet totals', 'Highlight differences between source and review totals.'),
    ('audit-checklist', 'audit', 'iris.vermeer', 16, 'done', 'Add a handoff checklist', 'Show unresolved review items before a pack is shared.'),
    ('audit-history', 'audit', 'iris.vermeer', 10, 'in_progress', 'Show evidence history', 'List changes to evidence references in the detail panel.'),
    ('audit-search', 'audit', 'milo.bakker', 3, 'open', 'Search archived workspaces', 'Find read-only workspaces by client name or engagement code.'),
    ('capture-pages', 'capture', 'milo.bakker', 38, 'closed', 'Preserve page order on import', 'Keep the source order when combining several PDFs.'),
    ('capture-rotation', 'capture', 'iris.vermeer', 24, 'done', 'Detect rotated scans', 'Correct page orientation before extracting text.'),
    ('capture-currency', 'capture', 'milo.bakker', 12, 'in_progress', 'Extract currency from invoices', 'Recognize currency codes and symbols beside invoice totals.'),
    ('capture-retry', 'capture', 'milo.bakker', 4, 'open', 'Retry failed pages', 'Allow a retry for individual pages after a partial import.'),
    ('routes-windows', 'routes', 'pippa.smit', 39, 'done', 'Balance delivery windows', 'Spread orders across available evening windows.'),
    ('routes-detour', 'routes', 'pippa.smit', 33, 'closed', 'Record a driver detour', 'Capture the reason and duration of a detour after dispatch.'),
    ('routes-depot', 'routes', 'noah.kuiper', 26, 'done', 'Show depot loading times', 'Include the loading buffer on route departure cards.'),
    ('routes-delay', 'routes', 'pippa.smit', 17, 'in_progress', 'Warn about late arrivals', 'Flag stops likely to miss the promised delivery window.'),
    ('routes-split', 'routes', 'noah.kuiper', 9, 'open', 'Split oversized routes', 'Propose two routes when crate capacity is exceeded.'),
    ('routes-cancel', 'routes', 'pippa.smit', 2, 'open', 'Replan after a cancellation', 'Remove a canceled stop and refresh the remaining arrival estimates.'),
    ('warehouse-label', 'warehouse', 'yara.bos', 29, 'closed', 'Verify crate labels', 'Prompt pickers to rescan a crate with an unexpected label.'),
    ('warehouse-shortage', 'warehouse', 'yara.bos', 7, 'in_progress', 'Report shelf shortages', 'Send a replenishment request from the picking screen.'),
    ('checkout-fees', 'checkout', 'lina.meijer', 37, 'done', 'Itemize local fees', 'Show city tax separately before the guest pays.'),
    ('checkout-retry', 'checkout', 'adam.koster', 30, 'closed', 'Resume a failed payment', 'Return the guest to the saved booking after a failed attempt.'),
    ('checkout-address', 'checkout', 'lina.meijer', 23, 'done', 'Keep the billing address', 'Preserve address fields when the guest switches payment methods.'),
    ('checkout-policy', 'checkout', 'lina.meijer', 15, 'in_progress', 'Summarize cancellation terms', 'Show the refund deadline next to the final price.'),
    ('checkout-receipt', 'checkout', 'adam.koster', 5, 'open', 'Preview the receipt email', 'Let guests verify the email address before confirmation.'),
    ('portal-inventory', 'portal', 'ines.mulder', 35, 'done', 'Update inventory in bulk', 'Apply room availability to a selected date range.'),
    ('portal-photos', 'portal', 'ines.mulder', 19, 'in_progress', 'Reorder listing photos', 'Save the cover image and gallery order from the editor.'),
    ('portal-rates', 'portal', 'lina.meijer', 8, 'open', 'Preview rate adjustments', 'Show the effect of a discount before it goes live.');

-- Three independent draws give most projects a middle-sized backlog with some smaller and larger teams.
WITH hand_written AS (
    SELECT project, count(*)::int AS issue_count FROM demo_issues GROUP BY project
), issue_targets AS (
    SELECT p.code, p.title, roster.members,
           org.min_issues - coalesce(hand_written.issue_count, 0)
               + pg_temp.demo_pick(p.code || '/volume/1', org.issue_spread)
               + pg_temp.demo_pick(p.code || '/volume/2', org.issue_spread)
               + pg_temp.demo_pick(p.code || '/volume/3', org.issue_spread) AS new_issues
    FROM demo_projects AS p
    JOIN demo_organizations AS org ON org.title = p.organization
    JOIN demo_rosters AS roster ON roster.project = p.code
    LEFT JOIN hand_written ON hand_written.project = p.code
), vocabulary AS (
    SELECT ARRAY[
        'Add', 'Audit', 'Improve', 'Measure', 'Review', 'Simplify', 'Test', 'Document',
        'Refine', 'Prototype', 'Validate', 'Update', 'Monitor', 'Rework', 'Investigate', 'Standardize'
    ] AS actions, ARRAY[
        'the error summary', 'notification rules', 'saved filters', 'the setup checklist',
        'the export preview', 'the input validator', 'the retry workflow', 'empty states',
        'the change log', 'role permissions', 'the search index', 'the audit trail',
        'loading states', 'the mobile layout', 'bulk actions', 'the handoff report',
        'keyboard navigation', 'the metrics dashboard', 'the settings panel', 'the reconciliation queue'
    ] AS subjects, ARRAY[
        'Use a representative sample and capture the before and after results.',
        'Check the default path and a case with incomplete data.',
        'Validate the change in staging and share an example with the team.',
        'Include acceptance criteria and check behavior for existing users.',
        'Record the test cases and document any follow-up work.',
        'Compare the result with the current workflow and flag any regressions.'
    ] AS details
)
INSERT INTO demo_issues (code, project, creator, days_ago, status, title, description, created_hour, updated_hours, generated)
SELECT issue.key, p.code,
       p.members[1 + pg_temp.demo_pick(issue.key || '/creator',
           CASE WHEN pg_temp.demo_pick(issue.key || '/creator-group', 100) < 68
                THEN 3 ELSE cardinality(p.members) END)],
       issue.age, status.value,
       vocabulary.actions[1 + issue.topic % 16] || ' ' || vocabulary.subjects[1 + issue.topic / 16],
       p.title || '. ' || vocabulary.details[1 + pg_temp.demo_pick(issue.key || '/details', 6)],
       7 + pg_temp.demo_pick(issue.key || '/created-hour', 13),
       CASE WHEN status.value = 'open' AND pg_temp.demo_pick(issue.key || '/untouched', 100) < 65 THEN 0
            ELSE 1 + pg_temp.demo_pick(issue.key || '/updated', least(336, (issue.age - 1) * 24)) END,
       true
FROM issue_targets AS p
CROSS JOIN vocabulary
CROSS JOIN LATERAL generate_series(1, p.new_issues) AS numbers(ordinal)
CROSS JOIN LATERAL (
    SELECT p.code || '/issue/' || ordinal AS key,
           2 + pg_temp.demo_pick(p.code || '/age/' || ordinal, 39) AS age,
           (ordinal * 37 + pg_temp.demo_pick(p.code || '/topic', 320)) % 320 AS topic
) AS issue
CROSS JOIN LATERAL (
    SELECT pg_temp.demo_pick(issue.key || '/status', 100) + (issue.age - 20) / 2 AS roll
) AS status_roll
CROSS JOIN LATERAL (
    SELECT CASE WHEN status_roll.roll < 24 THEN 'open' WHEN status_roll.roll < 49 THEN 'in_progress'
                WHEN status_roll.roll < 81 THEN 'done' ELSE 'closed' END AS value
) AS status;

CREATE TEMP TABLE demo_comments (
    issue text NOT NULL, author text NOT NULL, hours_later int NOT NULL, body text NOT NULL,
    edited_hours int NOT NULL DEFAULT 0, PRIMARY KEY (issue, author, hours_later)
) ON COMMIT DROP;
INSERT INTO demo_comments (issue, author, hours_later, body) VALUES
    ('audit-export', 'nora.vos', 3, 'Include the page number for each flagged item.'),
    ('audit-export', 'nora.vos', 27, 'The revised pack keeps page references when I reopen it.'),
    ('audit-export', 'milo.bakker', 29, 'I verified the pack against the archived sample.'),
    ('audit-copy', 'milo.bakker', 5, 'The reference should still work when a sheet is renamed.'),
    ('audit-filters', 'nora.vos', 26, 'I checked that a workspace remembers more than one tag.'),
    ('audit-totals', 'iris.vermeer', 4, 'Round the displayed values only after calculating the difference.'),
    ('audit-totals', 'iris.vermeer', 30, 'I added an example with negative adjustments.'),
    ('audit-history', 'nora.vos', 6, 'The document name should stay visible in older entries.'),
    ('capture-pages', 'iris.vermeer', 1, 'Page order now matches the originals in the mixed-size sample.'),
    ('capture-currency', 'iris.vermeer', 24, 'Some suppliers place the code after the amount.'),
    ('routes-windows', 'yara.bos', 2, 'Keep the school-zone restriction in the evening sample.'),
    ('routes-windows', 'yara.bos', 28, 'The adjusted sample stays within the stop limits.'),
    ('routes-detour', 'noah.kuiper', 25, 'The detour appears in the completed route.'),
    ('routes-delay', 'pippa.smit', 8, 'Use the same threshold for the map and the stop list.'),
    ('routes-delay', 'yara.bos', 30, 'The delay label is readable on the handheld screen.'),
    ('routes-split', 'pippa.smit', 4, 'Keep the chilled crates on the same vehicle.'),
    ('warehouse-label', 'noah.kuiper', 3, 'I reproduced the rescan with two similar barcodes.'),
    ('warehouse-shortage', 'yara.bos', 7, 'Show the aisle and shelf on the replenishment request.'),
    ('checkout-fees', 'adam.koster', 3, 'The total still matches the charged amount.'),
    ('checkout-retry', 'lina.meijer', 8, 'Retrying keeps the selected arrival date.'),
    ('checkout-policy', 'ines.mulder', 4, 'Use the property time zone for the cancellation deadline.'),
    ('checkout-policy', 'ines.mulder', 30, 'The deadline is now correct for late arrivals.'),
    ('checkout-receipt', 'lina.meijer', 6, 'Use a masked address in the summary after confirmation.'),
    ('portal-inventory', 'jules.visser', 6, 'I tested a date range that crosses the end of a month.'),
    ('portal-photos', 'jules.visser', 24, 'The cover stays first after saving and reopening.');

WITH comment_targets AS (
    SELECT code, project, days_ago,
           CASE WHEN roll < 24 THEN 0
                WHEN roll < 72 THEN 1 + pg_temp.demo_pick(code || '/light-thread', 3)
                WHEN roll < 93 THEN 4 + pg_temp.demo_pick(code || '/medium-thread', 3)
                ELSE 7 + pg_temp.demo_pick(code || '/long-thread', 4) END AS comment_count
    FROM demo_issues
    CROSS JOIN LATERAL (SELECT pg_temp.demo_pick(code || '/thread-size', 100) AS roll) AS thread
    WHERE generated
), replies AS (
    SELECT ARRAY[
        'I reproduced this with the staging sample.', 'The latest check passes with the default settings.',
        'Can we add a case where the input is missing?', 'I will check this against the previous release.',
        'Please include the observed result in the handoff.', 'I reviewed the acceptance criteria and added an example.',
        'The edge case still needs a separate test.', 'This also works for accounts with restricted permissions.',
        'The staging results now match the expected behavior.', 'I verified the same flow on a smaller screen.',
        'I would keep the existing default for returning users.', 'I checked the logs and found no new errors.',
        'I added the missing test case to the sample set.', 'The change is ready for a second review.',
        'Can you confirm what the user should see when the request fails?', 'The final check passed after the latest update.'
    ] AS bodies
)
INSERT INTO demo_comments (issue, author, hours_later, body, edited_hours)
SELECT issue.code,
       roster.members[1 + pg_temp.demo_pick(
           CASE WHEN pg_temp.demo_pick(reply.key || '/returning-author', 100) < 32
                THEN issue.code || '/reviewer' ELSE reply.key || '/author' END, cardinality(roster.members))],
       reply.hours_later, replies.bodies[1 + (number + pg_temp.demo_pick(issue.code || '/reply-text', 16)) % 16],
       CASE WHEN pg_temp.demo_pick(reply.key || '/edit', 100) < 18
            THEN 1 + pg_temp.demo_pick(reply.key || '/edit-delay', least(48, issue.hours_available - reply.hours_later))
            ELSE 0 END
FROM comment_targets AS issue_target
JOIN demo_rosters AS roster ON roster.project = issue_target.project
CROSS JOIN replies
CROSS JOIN LATERAL (
    SELECT issue_target.code, (issue_target.days_ago - 1) * 24 AS hours_available,
           least(48, (issue_target.days_ago - 1) * 24 / (issue_target.comment_count + 1)) AS step
) AS issue
CROSS JOIN LATERAL generate_series(1, issue_target.comment_count) AS numbers(number)
CROSS JOIN LATERAL (
    SELECT issue.code || '/reply/' || number AS key,
           number * issue.step + pg_temp.demo_pick(issue.code || '/reply-delay/' || number, issue.step) AS hours_later
) AS reply;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM organizations JOIN demo_organizations USING (title)
        GROUP BY title HAVING count(*) > 1
    ) THEN
        RAISE EXCEPTION 'Demo seed found more than one organization with the same demo title';
    END IF;

    IF EXISTS (
        SELECT 1 FROM demo_projects AS demo
        JOIN organizations AS org ON org.title = demo.organization
        JOIN projects AS p ON p.organization_id = org.id AND p.title = demo.title
        GROUP BY demo.code HAVING count(*) > 1
    ) THEN
        RAISE EXCEPTION 'Demo seed found more than one project with the same demo title in an organization';
    END IF;
END;
$$;

INSERT INTO organizations (title, created_at, updated_at)
SELECT demo.title, CURRENT_DATE - 43, CURRENT_DATE - 43
FROM demo_organizations AS demo
WHERE NOT EXISTS (SELECT 1 FROM organizations AS org WHERE org.title = demo.title);

UPDATE demo_organizations AS demo SET id = org.id
FROM organizations AS org WHERE org.title = demo.title;

-- Give every organization in this demo database a dedicated local assistant admin.
INSERT INTO users (organization_id, name, email, account_type, roles)
SELECT id, 'Admin', 'assistant-demo@example.com', 'service', '["admin"]'::jsonb
FROM organizations
ORDER BY id
ON CONFLICT (organization_id, email) DO UPDATE
SET name = EXCLUDED.name,
    roles = CASE WHEN users.roles ? 'admin' THEN users.roles ELSE users.roles || EXCLUDED.roles END,
    updated_at = now()
WHERE users.account_type = 'service'
  AND users.name IN ('Admin', 'Assistant Demo')
  AND (users.name <> EXCLUDED.name OR NOT (users.roles ? 'admin'));

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM users
        WHERE email = 'assistant-demo@example.com'
          AND (account_type <> 'service' OR name <> 'Admin' OR NOT (roles ? 'admin'))
    ) THEN
        RAISE EXCEPTION 'Demo admin address already belongs to a different account';
    END IF;
END;
$$;

INSERT INTO projects (organization_id, title, description, created_at, updated_at)
SELECT org.id, demo.title, demo.description, CURRENT_DATE - 42, CURRENT_DATE - 42
FROM demo_projects AS demo
JOIN demo_organizations AS org ON org.title = demo.organization
WHERE NOT EXISTS (
    SELECT 1 FROM projects AS p WHERE p.organization_id = org.id AND p.title = demo.title
);

UPDATE demo_projects AS demo SET id = p.id
FROM demo_organizations AS org JOIN projects AS p ON p.organization_id = org.id
WHERE org.title = demo.organization AND p.title = demo.title;

INSERT INTO users (organization_id, name, email, account_type, created_at, updated_at)
SELECT org.id, demo.name, demo.handle || '@example.com', 'person', CURRENT_DATE - 42, CURRENT_DATE - 42
FROM demo_people AS demo JOIN demo_organizations AS org ON org.title = demo.organization
WHERE NOT EXISTS (
    SELECT 1 FROM users AS u
    WHERE u.organization_id = org.id AND u.email = demo.handle || '@example.com'
)
ON CONFLICT (organization_id, email) DO NOTHING;

UPDATE demo_people AS demo SET id = u.id
FROM demo_organizations AS org JOIN users AS u ON u.organization_id = org.id
WHERE org.title = demo.organization AND u.email = demo.handle || '@example.com';

INSERT INTO project_members (project_id, user_id, organization_id, created_at)
SELECT p.id, person.id, org.id, CURRENT_DATE - 41
FROM demo_members AS member
JOIN demo_projects AS p ON p.code = member.project
JOIN demo_people AS person ON person.handle = member.person AND person.organization = p.organization
JOIN demo_organizations AS org ON org.title = p.organization
ON CONFLICT (project_id, user_id) DO NOTHING;

-- The API allocates short_id from the number of issues already in the project.
LOCK TABLE issues IN SHARE ROW EXCLUSIVE MODE;
WITH issue_counts AS (
    SELECT p.id AS project_id, count(i.id) AS issue_count
    FROM demo_projects AS p LEFT JOIN issues AS i ON i.project_id = p.id
    GROUP BY p.id
), missing_issues AS (
    SELECT p.id AS project_id, org.id AS organization_id, creator.id AS creator_id,
           demo.title, demo.description, demo.status,
           CURRENT_DATE - demo.days_ago + make_time(demo.created_hour, 0, 0) AS created_at,
           coalesce(demo.updated_hours, CASE WHEN demo.status = 'open' THEN 0 ELSE 36 END) AS updated_hours,
           row_number() OVER (
               PARTITION BY p.id ORDER BY demo.days_ago DESC, demo.created_hour, demo.code
           ) AS position
    FROM demo_issues AS demo
    JOIN demo_projects AS p ON p.code = demo.project
    JOIN demo_organizations AS org ON org.title = p.organization
    JOIN demo_people AS creator ON creator.handle = demo.creator AND creator.organization = p.organization
    WHERE NOT EXISTS (
        SELECT 1 FROM issues AS i
        WHERE i.project_id = p.id AND i.created_by = creator.id
          AND i.title = demo.title AND i.description = demo.description
    )
)
INSERT INTO issues (project_id, organization_id, short_id, title, description, status, created_by, created_at, updated_at)
SELECT demo.project_id, demo.organization_id, (counts.issue_count + demo.position)::text,
       demo.title, demo.description, demo.status, demo.creator_id,
       demo.created_at, demo.created_at + make_interval(hours => demo.updated_hours)
FROM missing_issues AS demo JOIN issue_counts AS counts USING (project_id);

DO $$
DECLARE
    conflicting_project text;
BEGIN
    SELECT p.title INTO conflicting_project
    FROM demo_projects AS p JOIN issues AS i ON i.project_id = p.id
    GROUP BY p.id, p.title
    HAVING (count(*) + 1)::text = ANY(array_agg(i.short_id))
    LIMIT 1;

    IF FOUND THEN
        RAISE EXCEPTION 'Next short_id is already in use in project %', conflicting_project;
    END IF;
END;
$$;

UPDATE demo_issues AS demo SET id = i.id
FROM issues AS i
JOIN demo_projects AS p ON p.id = i.project_id
JOIN demo_people AS creator ON creator.id = i.created_by
WHERE p.code = demo.project AND creator.handle = demo.creator
  AND i.title = demo.title AND i.description = demo.description;

WITH comments AS (
    SELECT i.id AS issue_id, author.id AS author_id, demo.body, demo.edited_hours,
           i.created_at + make_interval(hours => demo.hours_later) AS created_at
    FROM demo_comments AS demo
    JOIN demo_issues AS seed_issue ON seed_issue.code = demo.issue
    JOIN issues AS i ON i.id = seed_issue.id
    JOIN demo_projects AS p ON p.code = seed_issue.project
    JOIN demo_people AS author ON author.handle = demo.author AND author.organization = p.organization
)
INSERT INTO issue_comments (issue_id, author_id, body, created_at, updated_at)
SELECT c.issue_id, c.author_id, c.body, c.created_at, c.created_at + make_interval(hours => c.edited_hours)
FROM comments AS c
WHERE NOT EXISTS (
    SELECT 1 FROM issue_comments AS existing
    WHERE existing.issue_id = c.issue_id AND existing.author_id = c.author_id
      AND existing.created_at = c.created_at
);

WITH link_candidates AS (
    SELECT code, id AS source_id, lead(id) OVER (PARTITION BY project ORDER BY code) AS target_id
    FROM demo_issues
    WHERE generated
)
INSERT INTO issue_links (project_id, source_issue_id, target_issue_id, link_type_id, comment, created_by, created_at)
SELECT source.project_id, source.id, target.id, link_type.id, 'Related work in the same project.',
       source.created_by, greatest(source.created_at, target.created_at) + interval '1 hour'
FROM link_candidates AS candidate
JOIN issues AS source ON source.id = candidate.source_id
JOIN issues AS target ON target.id = candidate.target_id AND target.project_id = source.project_id
JOIN project_issue_link_types AS link_type ON link_type.project_id = source.project_id AND link_type.name = 'relates_to'
WHERE pg_temp.demo_pick(candidate.code || '/related-issue', 6) = 0
AND NOT EXISTS (
    SELECT 1 FROM issue_links AS existing
    WHERE existing.source_issue_id = source.id AND existing.target_issue_id = target.id
      AND existing.link_type_id = link_type.id
);

DROP FUNCTION pg_temp.demo_pick(text, integer);
COMMIT;
