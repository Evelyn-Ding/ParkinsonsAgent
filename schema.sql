PRAGMA foreign_keys = ON;

CREATE TABLE participant (
    health_code TEXT PRIMARY KEY NOT NULL CHECK (length(health_code) > 0)
);

CREATE TABLE survey (
    health_code TEXT NOT NULL REFERENCES participant(health_code),
    created_ms INTEGER NOT NULL CHECK (created_ms > 0),
    part_ii_subtotal INTEGER NOT NULL CHECK (part_ii_subtotal BETWEEN 0 AND 40),
    PRIMARY KEY (health_code, created_ms)
);

CREATE TABLE voice_recording (
    record_id TEXT PRIMARY KEY NOT NULL,
    health_code TEXT NOT NULL REFERENCES participant(health_code),
    created_ms INTEGER NOT NULL CHECK (created_ms > 0),
    medication_state TEXT NOT NULL CHECK (medication_state IN ('before', 'after')),
    audio_path TEXT NOT NULL,
    UNIQUE (health_code, record_id, medication_state)
);

CREATE INDEX voice_participant_state_time
    ON voice_recording (health_code, medication_state, created_ms);

CREATE TABLE survey_voice_pair (
    health_code TEXT NOT NULL,
    survey_ms INTEGER NOT NULL,
    before_id TEXT NOT NULL UNIQUE,
    after_id TEXT NOT NULL UNIQUE,
    before_state TEXT NOT NULL DEFAULT 'before' CHECK (before_state = 'before'),
    after_state TEXT NOT NULL DEFAULT 'after' CHECK (after_state = 'after'),
    before_duration REAL NOT NULL,
    before_median_rms REAL NOT NULL,
    before_rms_iqr REAL NOT NULL,
    before_median_f0 REAL NOT NULL,
    before_f0_iqr REAL NOT NULL,
    before_median_periodicity REAL NOT NULL,
    before_voiced_fraction REAL NOT NULL,
    delta_duration REAL NOT NULL,
    delta_median_rms REAL NOT NULL,
    delta_rms_iqr REAL NOT NULL,
    delta_median_f0 REAL NOT NULL,
    delta_f0_iqr REAL NOT NULL,
    delta_median_periodicity REAL NOT NULL,
    delta_voiced_fraction REAL NOT NULL,
    PRIMARY KEY (health_code, survey_ms),
    FOREIGN KEY (health_code, survey_ms) REFERENCES survey(health_code, created_ms),
    FOREIGN KEY (health_code, before_id, before_state)
        REFERENCES voice_recording(health_code, record_id, medication_state),
    FOREIGN KEY (health_code, after_id, after_state)
        REFERENCES voice_recording(health_code, record_id, medication_state)
);

CREATE VIEW training_examples AS
SELECT pair.health_code, pair.survey_ms, survey.part_ii_subtotal,
       before_recording.created_ms AS before_ms, after_recording.created_ms AS after_ms,
       pair.before_duration, pair.before_median_rms, pair.before_rms_iqr,
       pair.before_median_f0, pair.before_f0_iqr, pair.before_median_periodicity,
       pair.before_voiced_fraction, pair.delta_duration, pair.delta_median_rms,
       pair.delta_rms_iqr, pair.delta_median_f0, pair.delta_f0_iqr,
       pair.delta_median_periodicity, pair.delta_voiced_fraction
FROM survey_voice_pair AS pair
JOIN survey ON survey.health_code = pair.health_code AND survey.created_ms = pair.survey_ms
JOIN voice_recording AS before_recording ON before_recording.record_id = pair.before_id
JOIN voice_recording AS after_recording ON after_recording.record_id = pair.after_id;
