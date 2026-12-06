PRAGMA foreign_keys = ON;

CREATE TABLE survey (
    health_code TEXT NOT NULL,
    created_ms INTEGER NOT NULL CHECK (created_ms > 0),
    part_ii_subtotal INTEGER NOT NULL CHECK (part_ii_subtotal BETWEEN 0 AND 40),
    PRIMARY KEY (health_code, created_ms)
);

CREATE TABLE recording (
    record_id TEXT PRIMARY KEY NOT NULL,
    health_code TEXT NOT NULL,
    created_ms INTEGER NOT NULL CHECK (created_ms > 0),
    audio_path TEXT NOT NULL UNIQUE,
    UNIQUE (health_code, record_id)
);
CREATE INDEX recording_by_participant ON recording(health_code, created_ms);

CREATE TABLE survey_recording (
    health_code TEXT NOT NULL,
    survey_ms INTEGER NOT NULL,
    record_id TEXT NOT NULL UNIQUE,
    duration REAL NOT NULL,
    median_rms REAL NOT NULL,
    rms_iqr REAL NOT NULL,
    median_f0 REAL NOT NULL,
    f0_iqr REAL NOT NULL,
    median_periodicity REAL NOT NULL,
    voiced_fraction REAL NOT NULL,
    PRIMARY KEY (health_code, survey_ms),
    FOREIGN KEY (health_code, survey_ms) REFERENCES survey (health_code, created_ms),
    FOREIGN KEY (health_code, record_id) REFERENCES recording (health_code, record_id)
);

CREATE VIEW training_examples AS
SELECT link.health_code, link.survey_ms, link.record_id, survey.part_ii_subtotal,
       link.duration, link.median_rms, link.rms_iqr, link.median_f0, link.f0_iqr,
       link.median_periodicity, link.voiced_fraction
FROM survey_recording AS link
JOIN survey ON survey.health_code = link.health_code AND survey.created_ms = link.survey_ms;
