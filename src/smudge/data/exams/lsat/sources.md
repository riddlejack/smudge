# LSAT sources

All pages read on 26 December 2026.

## Format, score and dates (LSAC)

- **Now:** four 35-minute sections: two scored Logical Reasoning, one scored Reading Comprehension, one unscored of either kind, in any place. A 10-minute break after the second. https://www.lsac.org/lsat/prepare/types-lsat-questions and https://www.lsac.org/lsat/frequently-asked-questions-about-lsat
- **Scored questions:** 77, of which 50 are Logical Reasoning and 27 Reading Comprehension. A booklet can have one more: September 2025 has 78.
- **Score:** 120 to 180, from the number right. Wrong answers cost nothing. No score is released without an Argumentative Writing sample on file. https://www.lsac.org/lsat/lsat-scoring
- **From August 2027:** Reading Comprehension first (40 questions, 27 scored, 52 minutes), then Logical Reasoning twice (32 questions, 25 scored, 45 minutes each), a 10-minute break after each of the first two. Question types do not change. Chosen by test date (`formats` in `exam.json`). https://www.lsac.org/lsat-will-look-little-different-starting-august-2027
- **Reading passages:** four sets of five to eight questions, from the humanities, the social sciences, the biological and physical sciences, and areas related to the law. Since January 2026 a section has one comparative pair or none. https://www.lsac.org/lsat/prepare/types-lsat-questions/reading-comprehension
- **April 2022 and PrepTest 157:** LSAC does not say that they share questions. The topics listed for PrepTest 157, sections 1 and 2 (https://www.heyfuturelawyer.com/lsat-explanations/pt-157), match all 4 passages and all 25 Logical Reasoning questions of the April 2022 booklet, in the same order. We compared the booklet with that list, not with PrepTest 157 itself.

## Question types

LSAC publishes no list of question types and uses no names for flaws. It lists skills: https://www.lsac.org/lsat/taking-lsat/test-format/logical-reasoning and the reading page above. The names here are the ones that teachers share. Each was found in at least two of these:

- Khan Academy's official LSAT course, made with LSAC (archive copy): https://www.khanacademy.org/test-prep/lsat/lsat-lessons/logical-reasoning/a/logical-reasoning--article--question-type-catalog
- 7Sage: https://7sage.com/lr-question-types and https://7sage.com/rc-question-types
- LSATHacks (archive copy): https://lsathacks.com/logical-reasoning-question-types/
- PowerScore (archive copy): https://blog.powerscore.com/lsat/the-most-common-lsat-logical-reasoning-question-types/
- LSAT Lab: https://assets.lsatlab.com/uploads/2024/07/2024-Updated-LR-cram-sheet.pdf
- Kaplan (archive copy): https://wpapp.kaptest.com/study/wp-content/uploads/34127-KTP-LSAT-LSAT-Study-Guide-Update-08-2022-FINAL-220907.pdf
- The LSAT Trainer: https://www.trainertestprep.com/lsat/logical-reasoning-breakdown
- LSAT Unplugged: https://www.unpluggedprep.com/logical-reasoning/lsat-flaws-fallacies-list/
- Germaine Tutoring: https://germainetutoring.com/blog/lr-question-type-map and https://germainetutoring.com/blog/complete-lsat-flaw-list

Where teachers differ, we chose: must be true and most strongly supported apart (PowerScore, Kaplan and the LSAT Trainer join them), role and method apart (PowerScore joins them), and principle as a type of its own (PowerScore treats it as something laid over other types). Hasty generalization sits with samples, as at Khan Academy and LSAT Lab.

These sub-topics are ours, not standard names. They only say where to look: the three places a main conclusion can sit, and "evidence that fits" an explanation under Strengthen.

## How many of each type

LSAC gives no counts. The numbers in `types.json` are for one test of 50 and 27 scored questions, rounded to a half. They rest on 1,726 scored Logical Reasoning and 972 Reading Comprehension questions labelled by LSAT Unplugged, 3,301 Logical Reasoning questions labelled by the LSAT Trainer, 7Sage's averages, and our own count of the 312 questions in LSAC's five free booklets (2022 to 2025). Only two of those booklets were given since August 2024, which is too few to show a change. Real tests vary: the two had 7 and 5 principle questions, and 3 and 4 points at issue.

## Where old answers went (`moved.json`)

- "Method & Role" was split. An old answer that named neither part counts as Method. Nobody can tell which it was, and most sites that join the two call it Method.
- "Must Be True / Inference" was split. An old answer with no part stays with Must Be True. The part called "Put facts together" held only most strongly supported questions, so it goes there.
- "Parallel / Match the Flaw" was split. An old answer with no part stays with Parallel Reasoning.
- The flaw parts "Wrong kind of support" and "Meaning or degree shifts" each held four or more real flaws. Their old answers count for Flaw, with no part.

## Reasons for a miss

From what teachers ask students to write down: Blueprint (https://help.blueprintprep.com/en/articles/9843989-how-to-take-and-review-lsat-exams), LSAT Demon (https://lsatdemon.com/resources/demon-daily/translating-review-into-progress), PowerScore (https://blog.powerscore.com/lsat/bid-153451-10-steps-to-taking-lsat-practice-tests/) and Kaplan's kinds of wrong answer (above).
- **Reading Comprehension passages** (`shape` in `exam.json`): "four sets of reading questions, each set consisting of a selection of reading material followed by five to eight questions", with "either 3 or 4 single reading passages, and either one or no comparative reading passages". Read 2026-12-26.
  - Reference: https://www.lsac.org/lsat/taking-lsat/test-format/reading-comprehension
- **The unscored section** is Reading Comprehension or Logical Reasoning and "can occur at any point in the test". Read 2026-12-26.
  - Reference: https://www.lsac.org/lsat/taking-lsat/test-format
- **Reading from August 2027:** six passages, four of them scored (27 questions) and two unscored (13). LSAC does not say how many of the six may be comparative, so up to two are allowed here. Read 2026-12-26 on the August 2027 page above.

## Timed sections and full tests (`shape`, `full_test`), read 2026-12-26

- **Now, to June 2027:** two Logical Reasoning, one Reading Comprehension and one unscored section of either kind, at any point in the test, 35 minutes each. LSAC does not tell test takers which one was unscored. https://www.lsac.org/lsat/prepare/types-lsat-questions
- **Break:** "Between the second and third sections, test takers are provided a 10-minute intermission." https://www.lsac.org/lsat/taking-lsat/about-10-minute-intermission
- **Logical Reasoning:** 25 or 26 questions a section, counted in six sections of the tests LSAC disclosed from 2023 to 2026. We use 25. LSAC says nothing about difficulty order. That the easier ones tend to come first is what teachers report, not LSAC.
- **Reading Comprehension:** 27 questions in all four disclosed tests, with one comparative pair in each.
- **From August 2027:** Reading, then Logical Reasoning twice, with a 10-minute break after the first and the second. https://www.lsac.org/lsat-will-look-little-different-starting-august-2027
- **Time a question:** LSAC gives only section averages: 78 seconds in Reading and 84 in Logical Reasoning (the August 2027 page). It gives none for a kind of question.

## Can our questions be answered from the choices alone? Measured 2026-12-27

Three AI models saw only the question line and the five choices, twice each. Given away means at least 5 of the 6 guesses were right. No sheet held two questions from one passage. The pass mark was fixed first: ours at most 4 in 40 above the official ones.

| | Official LSAC questions | Ours, a fresh random 40 |
|---|---|---|
| Reading Comprehension | 97 of 135 (72%) | 24 of 40 (60%) |
| Logical Reasoning | 29 of 40 (72%) | 24 of 40 (60%) |

Reading was at 121 of 136 before 90 questions were replaced. Samples of 40 can be off by about 15 points either way. The test says nothing about how hard our questions are for people.
