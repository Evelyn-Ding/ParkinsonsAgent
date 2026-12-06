CREATE TABLE voice_metadata (
    record_id TEXT PRIMARY KEY NOT NULL,
    health_code TEXT NOT NULL REFERENCES participant(health_code),
    created_ms INTEGER NOT NULL CHECK (created_ms > 0),
    medication_state TEXT NOT NULL CHECK (medication_state IN ('before', 'after')),
    audio_handle TEXT NOT NULL UNIQUE
);

CREATE INDEX voice_metadata_lookup
    ON voice_metadata (health_code, medication_state, created_ms);
