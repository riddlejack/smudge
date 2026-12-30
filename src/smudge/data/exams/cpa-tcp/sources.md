# CPA TCP: where the facts come from

All pages read on 2026-12-22.

- **Outline, weights, skill levels, testlets, time, question counts:** AICPA, Uniform CPA Examination Blueprints effective January 1, 2027. https://assets.ctfassets.net/rb9cdnjh59cm/71s84dkfo3KEsoLlz4vv6G/c4c2a547b9c16f737b75e5e465031d3c/2609-168676_PA_Pipe_2027_CPAExam_Blueprints_Final.pdf
- **What changed for 2027:** https://assets.ctfassets.net/rb9cdnjh59cm/5CsrSRU2mFGsmWEo9FqwLy/83e5ec97beab5daff376dba518589e75/Summary_of_Changes_to_the_Exam_Blueprints_effective_01012027.pdf (landing page: https://www.aicpa-cima.com/resources/article/learn-what-is-tested-on-the-cpa-exam)
- **Area weights, as printed:** Individuals and personal financial planning 30-40%; Entity tax compliance 30-40%; Entity tax planning 10-20%; Property transactions 10-20%. `test_weight` is the middle of each range, scaled to 75 items. Weights are shares of the score, not of the question count.
- **Skill levels, as printed:** Remembering and understanding 5-15%, application 55-65%, analysis 25-35%.
- **Testlets:** 34 + 34 multiple-choice, then 2 + 3 + 2 simulations. Four hours. Score: multiple choice 50%, simulations 50%.
- **Break:** one 15-minute break after the first simulation testlet, clock stopped. NASBA Candidate Guide, July 16, 2026. https://nasba.org/wp-content/uploads/2026/07/CPA-Exam-Candidate-Guide-07162026.pdf
- **Scoring:** 75 to pass on a 0 to 99 scale that is not a percent correct. https://www.aicpa-cima.com/resources/article/learn-more-about-cpa-exam-scoring-and-pass-rates
- **Score release:** January 1-31, 2027 (target release March 16) and April 1-30, 2027 (target release June 9). All dates are targets. https://www.aicpa-cima.com/resources/article/find-out-when-youll-get-your-cpa-exam-score
- **New software from July 12, 2027:** https://www.aicpa-cima.com/professional-insights/article/cpa-exam-UI-tech-changes-what-you-need-to-know
- **New rules:** a tax change can be tested from the quarter that begins six months after it takes effect or is enacted, whichever is later; an accounting or auditing change from the later of the first quarter after its earliest mandatory date or the first quarter that begins six months after it is issued. https://www.aicpa-cima.com/resources/article/learn-what-is-tested-on-the-cpa-exam
- **The 2025 tax act (H.R. 1):** provisions effective in 2024 and 2025 can be tested from July 1, 2026. The AICPA lists "taxable years beginning after December 31, 2025" in that group. https://assets.ctfassets.net/rb9cdnjh59cm/7E8iJ3Bqw2n90Ckm3RJokr/be209fa92afc4b6abaed980c3186757f/Testing_of_H.R._1_on_the_CPA_Exam.pdf

## Our own working, not an official figure

- `seconds_per_question` (106) and the minutes per testlet give multiple choice 50% of the four hours, the same as its share of the score. The AICPA sets one clock for the whole section and no time per testlet.
- `scored_questions` is every item shown (75). See "not confirmed".

## Not confirmed

- How many of the items are unscored trial questions. The AICPA says some are, and the pages above give no count.

## Why TCP is the discipline with questions

NASBA national figures for the fourth quarter of 2024, reprinted by the Oregon Board of Accountancy: TCP 3,330 candidates (40.5%), BAR 2,663 (32.4%), ISC 2,235 (27.2%). https://nasba.org/wp-content/uploads/2026/03/2026_Q1_Oregon_CPA_Times.pdf This is the newest count we could open. NASBA sells its 2025 report and we did not buy it.

## Timed sections and full tests (`shape`, `full_test`), read 2026-12-26

- **Testlets:** two of multiple choice, then three of simulations (2026 Blueprints). The exam gives one clock of 4 hours. The minutes on each testlet are our own split, not the AICPA's.
- **Break:** after testlet 3 "the clock will stop for 15 minutes". https://www.aicpa-cima.com/resources/article/find-answers-to-frequently-asked-questions-about-cpa-exam
