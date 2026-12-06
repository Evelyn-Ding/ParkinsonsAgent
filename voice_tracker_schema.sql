CREATE TABLE IF NOT EXISTS voice_session (
    id INTEGER PRIMARY KEY,
    session_date TEXT NOT NULL,
    duration REAL NOT NULL CHECK (duration > 0),
    median_rms REAL NOT NULL CHECK (median_rms >= 0),
    rms_iqr REAL NOT NULL CHECK (rms_iqr >= 0),
    median_f0 REAL NOT NULL CHECK (median_f0 > 0),
    f0_iqr REAL NOT NULL CHECK (f0_iqr >= 0),
    median_periodicity REAL NOT NULL CHECK (median_periodicity BETWEEN 0 AND 1),
    voiced_fraction REAL NOT NULL CHECK (voiced_fraction BETWEEN 0 AND 1),
    estimated_subtotal REAL CHECK (estimated_subtotal BETWEEN 0 AND 40)
);

CREATE INDEX IF NOT EXISTS voice_session_by_date ON voice_session (session_date, id);
