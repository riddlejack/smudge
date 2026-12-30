# CPA ISC: where the facts come from

All pages read on 2026-12-22.

- **Outline, weights, skill levels, testlets, time, question counts:** AICPA, Uniform CPA Examination Blueprints effective January 1, 2027. https://assets.ctfassets.net/rb9cdnjh59cm/71s84dkfo3KEsoLlz4vv6G/c4c2a547b9c16f737b75e5e465031d3c/2609-168676_PA_Pipe_2027_CPAExam_Blueprints_Final.pdf
- **What changed for 2027:** https://assets.ctfassets.net/rb9cdnjh59cm/5CsrSRU2mFGsmWEo9FqwLy/83e5ec97beab5daff376dba518589e75/Summary_of_Changes_to_the_Exam_Blueprints_effective_01012027.pdf (landing page: https://www.aicpa-cima.com/resources/article/learn-what-is-tested-on-the-cpa-exam)
- **Area weights, as printed:** Information systems and data management 35-45%; Security, confidentiality and privacy 35-45%; System and Organization Controls (SOC) engagements 15-25%. `test_weight` is the middle of each range, scaled to 88 items. Weights are shares of the score, not of the question count.
- **Skill levels, as printed:** Remembering and understanding 55-65%, application 20-30%, analysis 10-20%.
- **Testlets:** 41 + 41 multiple-choice, then 1 + 3 + 2 simulations. Four hours. Score: multiple choice 60%, simulations 40%.
- **Break:** one 15-minute break after the first simulation testlet, clock stopped. NASBA Candidate Guide, July 16, 2026. https://nasba.org/wp-content/uploads/2026/07/CPA-Exam-Candidate-Guide-07162026.pdf
- **Scoring:** 75 to pass on a 0 to 99 scale that is not a percent correct. https://www.aicpa-cima.com/resources/article/learn-more-about-cpa-exam-scoring-and-pass-rates
- **Score release:** January 1-31, 2027 (target release March 16) and April 1-30, 2027 (target release June 9). All dates are targets. https://www.aicpa-cima.com/resources/article/find-out-when-youll-get-your-cpa-exam-score
- **New software from July 12, 2027:** https://www.aicpa-cima.com/professional-insights/article/cpa-exam-UI-tech-changes-what-you-need-to-know
- **New rules:** a tax change can be tested from the quarter that begins six months after it takes effect or is enacted, whichever is later; an accounting or auditing change from the later of the first quarter after its earliest mandatory date or the first quarter that begins six months after it is issued. https://www.aicpa-cima.com/resources/article/learn-what-is-tested-on-the-cpa-exam

## Our own working, not an official figure

- `seconds_per_question` (105) and the minutes per testlet give multiple choice 60% of the four hours, the same as its share of the score. The AICPA sets one clock for the whole section and no time per testlet.
- `scored_questions` is every item shown (88). See "not confirmed".

## Not confirmed

- How many of the items are unscored trial questions. The AICPA says some are, and the pages above give no count.
