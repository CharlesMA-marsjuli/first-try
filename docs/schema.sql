-- WoW Raid Planner MVP schema

CREATE TABLE raids (
  id UUID PRIMARY KEY,
  title VARCHAR(120) NOT NULL,
  realm VARCHAR(120),
  faction VARCHAR(20) CHECK (faction IN ('Alliance', 'Horde', 'Cross-Faction')),
  starts_at TIMESTAMPTZ NOT NULL,
  registration_deadline TIMESTAMPTZ,
  description TEXT,
  required_tanks SMALLINT NOT NULL DEFAULT 0,
  required_healers SMALLINT NOT NULL DEFAULT 0,
  required_dps SMALLINT NOT NULL DEFAULT 0,
  share_token VARCHAR(40) UNIQUE NOT NULL,
  manage_token VARCHAR(40) UNIQUE NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  CHECK (required_tanks >= 0),
  CHECK (required_healers >= 0),
  CHECK (required_dps >= 0),
  CHECK (registration_deadline IS NULL OR registration_deadline <= starts_at)
);

CREATE TABLE registrations (
  id UUID PRIMARY KEY,
  raid_id UUID NOT NULL REFERENCES raids(id) ON DELETE CASCADE,
  character_name VARCHAR(64) NOT NULL,
  class_name VARCHAR(32) NOT NULL,
  spec_name VARCHAR(64),
  role VARCHAR(16) NOT NULL CHECK (role IN ('tank', 'healer', 'dps', 'flex')),
  item_level SMALLINT,
  notes TEXT,
  status VARCHAR(16) NOT NULL DEFAULT 'pending'
    CHECK (status IN ('pending', 'accepted', 'waitlisted', 'declined')),
  organizer_comment TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  CHECK (item_level IS NULL OR item_level >= 0),
  CHECK (notes IS NULL OR char_length(notes) <= 1000)
);

CREATE INDEX idx_registrations_raid_id ON registrations(raid_id);
CREATE INDEX idx_registrations_status ON registrations(status);

-- Optional: prevent duplicate character registration per raid
-- CREATE UNIQUE INDEX uniq_registration_character_per_raid
--   ON registrations (raid_id, lower(character_name));
