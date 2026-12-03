PRAGMA foreign_keys = ON;
BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS units (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS members (
    unit_id INTEGER NOT NULL REFERENCES units(id),
    user_id INTEGER NOT NULL, login TEXT NOT NULL,
    publish INTEGER NOT NULL CHECK(publish IN (0,1)),
    review INTEGER NOT NULL CHECK(review IN (0,1)),
    PRIMARY KEY(unit_id,user_id)
);
CREATE TABLE IF NOT EXISTS review_groups (
    id INTEGER PRIMARY KEY, unit_id INTEGER NOT NULL REFERENCES units(id),
    name TEXT NOT NULL, UNIQUE(unit_id,name)
);
CREATE TABLE IF NOT EXISTS group_members (
    group_id INTEGER NOT NULL REFERENCES review_groups(id),
    user_id INTEGER NOT NULL, PRIMARY KEY(group_id,user_id)
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY, unit_id INTEGER NOT NULL REFERENCES units(id),
    name TEXT NOT NULL, UNIQUE(unit_id,name)
);
CREATE TABLE IF NOT EXISTS editions (
    id INTEGER PRIMARY KEY, event_id INTEGER NOT NULL REFERENCES events(id),
    title TEXT NOT NULL, starts TEXT NOT NULL, publisher INTEGER NOT NULL,
    layout TEXT NOT NULL CHECK(layout IN ('rank','track')),
    audience TEXT NOT NULL CHECK(audience IN ('public','signed')),
    evidence TEXT NOT NULL CHECK(evidence IN ('either','link','file','both')),
    requirements TEXT NOT NULL DEFAULT '',
    review_group INTEGER REFERENCES review_groups(id),
    UNIQUE(event_id,title)
);
CREATE TABLE IF NOT EXISTS reviewers (
    edition_id INTEGER NOT NULL REFERENCES editions(id), user_id INTEGER NOT NULL,
    unit_id INTEGER NOT NULL REFERENCES units(id),
    PRIMARY KEY(edition_id,user_id)
);
CREATE TABLE IF NOT EXISTS awards (
    id INTEGER PRIMARY KEY, edition_id INTEGER NOT NULL REFERENCES editions(id),
    track TEXT NOT NULL, title TEXT NOT NULL, priority INTEGER NOT NULL CHECK(priority > 0),
    UNIQUE(edition_id,track,title)
);
CREATE TABLE IF NOT EXISTS suggestions (
    id INTEGER PRIMARY KEY, actor INTEGER NOT NULL, name TEXT NOT NULL,
    details TEXT NOT NULL, accepted_edition INTEGER REFERENCES editions(id),
    created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY, edition_id INTEGER NOT NULL REFERENCES editions(id),
    repository_id INTEGER NOT NULL, display_name TEXT NOT NULL,
    avatar TEXT NOT NULL DEFAULT '', preferred_track TEXT NOT NULL DEFAULT '',
    UNIQUE(edition_id,repository_id)
);
CREATE TABLE IF NOT EXISTS claims (
    id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id),
    award_id INTEGER NOT NULL REFERENCES awards(id),
    state TEXT NOT NULL DEFAULT 'self' CHECK(state IN ('self','pending','verified','supplement','removed','withdrawn')),
    listed INTEGER NOT NULL CHECK(listed IN (0,1)),
    public_consent INTEGER NOT NULL CHECK(public_consent IN (0,1)),
    created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE UNIQUE INDEX IF NOT EXISTS one_current_claim
ON claims(project_id,award_id) WHERE state NOT IN ('withdrawn','removed');
CREATE TABLE IF NOT EXISTS proofs (
    id INTEGER PRIMARY KEY, claim_id INTEGER NOT NULL REFERENCES claims(id),
    actor INTEGER NOT NULL, link TEXT NOT NULL DEFAULT '', filename TEXT NOT NULL DEFAULT '',
    payload BLOB, explanation TEXT NOT NULL, created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS cases (
    id INTEGER PRIMARY KEY, claim_id INTEGER NOT NULL REFERENCES claims(id),
    kind TEXT NOT NULL CHECK(kind IN ('verify','report')),
    proof_id INTEGER REFERENCES proofs(id),
    claimant INTEGER, outcome TEXT, opened TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    closed TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS one_open_case ON cases(claim_id,kind) WHERE closed IS NULL;
CREATE TABLE IF NOT EXISTS reports (
    case_id INTEGER NOT NULL REFERENCES cases(id), actor INTEGER NOT NULL,
    reason TEXT NOT NULL, link TEXT NOT NULL, PRIMARY KEY(case_id,actor)
);
CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY, claim_id INTEGER NOT NULL REFERENCES claims(id),
    actor INTEGER NOT NULL, action TEXT NOT NULL, reason TEXT NOT NULL DEFAULT '',
    created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS notices (
    id INTEGER PRIMARY KEY, recipient INTEGER NOT NULL, claim_id INTEGER NOT NULL REFERENCES claims(id),
    case_id INTEGER REFERENCES cases(id), kind TEXT NOT NULL,
    seen INTEGER NOT NULL DEFAULT 0, created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY, value INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS oauth_attempts (
    state TEXT PRIMARY KEY, expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY, access BLOB NOT NULL, expires INTEGER NOT NULL
);
PRAGMA user_version = 1;
COMMIT;
