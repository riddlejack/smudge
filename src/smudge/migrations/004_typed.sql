-- What was typed or picked on an untimed card before it was checked, so leaving a set loses nothing.
ALTER TABLE cards ADD COLUMN typed_json TEXT;
