CREATE TABLE IF NOT EXISTS data (
    id SERIAL PRIMARY KEY,
    location TEXT NOT NULL,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    created TIMESTAMP NOT NULL,
    nickname TEXT
);

-- Pins are stored at about 10 km precision (see geo.PRECISION). This also
-- rounds pins added before that rule existed. It's idempotent, so it runs
-- on every release.
UPDATE data
SET latitude = round(latitude::numeric, 1),
    longitude = round(longitude::numeric, 1)
WHERE latitude::numeric <> round(latitude::numeric, 1)
   OR longitude::numeric <> round(longitude::numeric, 1);
