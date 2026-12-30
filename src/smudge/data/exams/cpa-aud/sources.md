# CPA AUD: where the facts come from

All pages read on 2026-12-22.

- **Outline, weights, skill levels, testlets, time, question counts:** AICPA, Uniform CPA Examination Blueprints effective January 1, 2027. https://assets.ctfassets.net/rb9cdnjh59cm/71s84dkfo3KEsoLlz4vv6G/c4c2a547b9c16f737b75e5e465031d3c/2609-168676_PA_Pipe_2027_CPAExam_Blueprints_Final.pdf
- **What changed for 2027:** https://assets.ctfassets.net/rb9cdnjh59cm/5CsrSRU2mFGsmWEo9FqwLy/83e5ec97beab5daff376dba518589e75/Summary_of_Changes_to_the_Exam_Blueprints_effective_01012027.pdf (landing page: https://www.aicpa-cima.com/resources/article/learn-what-is-tested-on-the-cpa-exam)
- **Area weights, as printed:** Ethics, responsibilities and general principles 15-25%; Assessing risk and planning a response 25-35%; Further procedures and evidence 30-40%; Forming conclusions and reporting 10-20%. `test_weight` is the middle of each range, scaled to 85 items. Weights are shares of the score, not of the question count.
- **Skill levels, as printed:** Remembering and understanding 30-40%, application 30-40%, analysis 15-25%, evaluation 5-15%.
- **Testlets:** 39 + 39 multiple-choice, then 2 + 3 + 2 simulations. Four hours. Score: multiple choice 50%, simulations 50%.
- **Break:** one 15-minute break after the first simulation testlet, clock stopped. NASBA Candidate Guide, July 16, 2026. https://nasba.org/wp-content/uploads/2026/07/CPA-Exam-Candidate-Guide-07162026.pdf
- **Scoring:** 75 to pass on a 0 to 99 scale that is not a percent correct. https://www.aicpa-cima.com/resources/article/learn-more-about-cpa-exam-scoring-and-pass-rates
- **Score release:** rolling. A file the AICPA has by January 23, 2027 has a target release of February 9; the later dates are on the same page. All dates are targets. https://www.aicpa-cima.com/resources/article/find-out-when-youll-get-your-cpa-exam-score
- **New software from July 12, 2027:** https://www.aicpa-cima.com/professional-insights/article/cpa-exam-UI-tech-changes-what-you-need-to-know
- **New rules:** a tax change can be tested from the quarter that begins six months after it takes effect or is enacted, whichever is later; an accounting or auditing change from the later of the first quarter after its earliest mandatory date or the first quarter that begins six months after it is issued. https://www.aicpa-cima.com/resources/article/learn-what-is-tested-on-the-cpa-exam
- **QC 1000:** the parts not amended in September 2026 can be tested from the first quarter of 2027, the amended parts from the third quarter. https://assets.ctfassets.net/rb9cdnjh59cm/7s5ilInuEhcPRdwEpCyvod/775210da6db3671e655a9359aa67b3e6/QC_1000_Updated_Communicationv__November_11_update_.pdf

## Our own working, not an official figure

- `seconds_per_question` (92) and the minutes per testlet give multiple choice 50% of the four hours, the same as its share of the score. The AICPA sets one clock for the whole section and no time per testlet.
- `scored_questions` is every item shown (85). See "not confirmed".

## Not confirmed

- How many of the items are unscored trial questions. The AICPA says some are, and the pages above give no count.
- The current Yellow Book (GAO). gao.gov refused our request, so no question rests on it.

## Timed sections and full tests (`shape`, `full_test`), read 2026-12-26

- **Testlets:** two of multiple choice, then three of simulations (2026 Blueprints). The exam gives one clock of 4 hours. The minutes on each testlet are our own split, not the AICPA's.
- **Break:** after testlet 3 "the clock will stop for 15 minutes". https://www.aicpa-cima.com/resources/article/find-answers-to-frequently-asked-questions-about-cpa-exam
