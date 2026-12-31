-- A result from another site that came with no difficulty was kept as Medium. Unknown is unknown. A site that did say has more than one level.
UPDATE questions SET difficulty_basis = 'none' WHERE origin = 'logged' AND difficulty = 2
  AND exam_id NOT IN (SELECT exam_id FROM questions WHERE origin = 'logged' AND difficulty <> 2);
