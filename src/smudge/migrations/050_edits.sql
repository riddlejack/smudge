-- What is read from answers is kept between requests. This counts every change made to a row already there, so nothing that edits one can leave a page on old numbers.
CREATE TABLE edits (n INTEGER NOT NULL);
INSERT INTO edits VALUES (0);
CREATE TRIGGER answers_edited AFTER UPDATE ON answers BEGIN UPDATE edits SET n = n + 1; END;
CREATE TRIGGER answers_gone AFTER DELETE ON answers BEGIN UPDATE edits SET n = n + 1; END;
CREATE TRIGGER questions_edited AFTER UPDATE OF section, type, subtype, difficulty, p_takers, source_json, playable ON questions
WHEN OLD.section IS NOT NEW.section OR OLD.type IS NOT NEW.type OR OLD.subtype IS NOT NEW.subtype OR OLD.difficulty IS NOT NEW.difficulty OR OLD.p_takers IS NOT NEW.p_takers
  OR OLD.source_json IS NOT NEW.source_json OR OLD.playable IS NOT NEW.playable
BEGIN UPDATE edits SET n = n + 1; END;
