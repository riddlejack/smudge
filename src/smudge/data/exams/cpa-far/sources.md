# CPA FAR: where the facts come from

All pages read on 2026-12-22.

- **Outline, weights, skill levels, testlets, time, question counts:** AICPA, Uniform CPA Examination Blueprints effective January 1, 2027. https://assets.ctfassets.net/rb9cdnjh59cm/71s84dkfo3KEsoLlz4vv6G/c4c2a547b9c16f737b75e5e465031d3c/2609-168676_PA_Pipe_2027_CPAExam_Blueprints_Final.pdf
- **What changed for 2027:** https://assets.ctfassets.net/rb9cdnjh59cm/5CsrSRU2mFGsmWEo9FqwLy/83e5ec97beab5daff376dba518589e75/Summary_of_Changes_to_the_Exam_Blueprints_effective_01012027.pdf (landing page: https://www.aicpa-cima.com/resources/article/learn-what-is-tested-on-the-cpa-exam)
- **Area weights, as printed:** Financial reporting 30-40%; Select balance sheet accounts 30-40%; Select transactions 25-35%. `test_weight` is the middle of each range, scaled to 57 items. Weights are shares of the score, not of the question count.
- **Skill levels, as printed:** Remembering and understanding 5-15%, application 45-55%, analysis 35-45%.
- **Testlets:** 25 + 25 multiple-choice, then 2 + 3 + 2 simulations. Four hours. Score: multiple choice 50%, simulations 50%.
- **Break:** one 15-minute break after the first simulation testlet, clock stopped. NASBA Candidate Guide, July 16, 2026. https://nasba.org/wp-content/uploads/2026/07/CPA-Exam-Candidate-Guide-07162026.pdf
- **Scoring:** 75 to pass on a 0 to 99 scale that is not a percent correct. https://www.aicpa-cima.com/resources/article/learn-more-about-cpa-exam-scoring-and-pass-rates
- **Score release:** rolling. A file the AICPA has by January 23, 2027 has a target release of February 9; the later dates are on the same page. All dates are targets. https://www.aicpa-cima.com/resources/article/find-out-when-youll-get-your-cpa-exam-score
- **New software from July 12, 2027:** https://www.aicpa-cima.com/professional-insights/article/cpa-exam-UI-tech-changes-what-you-need-to-know
- **New rules:** a tax change can be tested from the quarter that begins six months after it takes effect or is enacted, whichever is later; an accounting or auditing change from the later of the first quarter after its earliest mandatory date or the first quarter that begins six months after it is issued. https://www.aicpa-cima.com/resources/article/learn-what-is-tested-on-the-cpa-exam

## Our own working, not an official figure

- `seconds_per_question` (144) and the minutes per testlet give multiple choice 50% of the four hours, the same as its share of the score. The AICPA sets one clock for the whole section and no time per testlet.
- `scored_questions` is every item shown (57). See "not confirmed".

## Not confirmed

- How many of the items are unscored trial questions. The AICPA says some are, and the pages above give no count.

## Timed sections and full tests (`shape`, `full_test`), read 2026-12-26

- **Testlets:** two of multiple choice, then three of simulations (2026 Blueprints). The exam gives one clock of 4 hours. The minutes on each testlet are our own split, not the AICPA's.
- **Break:** after testlet 3 "the clock will stop for 15 minutes". https://www.aicpa-cima.com/resources/article/find-answers-to-frequently-asked-questions-about-cpa-exam

- **No search of the literature since January 2024:** research simulations give excerpts as exhibits. AICPA, infrastructure changes to the CPA Exam in 2024 (April 2022 plan). https://assets.ctfassets.net/rb9cdnjh59cm/4qZw9ND4KRtVTrb8XcSOJB/5918af32470079a0ca3712ace8ceed62/infrastructure-changes-to-CPA-Exam-in-2024.pdf

## Cards

Each card was checked on this page, on 2026-12-26. Questions carry their own sources, shown after the answer.

- 17 CFR 210.5-02, Balance sheets: https://www.law.cornell.edu/cfr/text/17/210.5-02 (far-c-cash-compensating)
- 17 CFR 249.308a, Form 10-Q: https://www.law.cornell.edu/cfr/text/17/249.308a (far-c-pub-10q)
- 17 CFR 249.310, Form 10-K: https://www.law.cornell.edu/cfr/text/17/249.310 (far-c-pub-10k)
- APB Opinion 18, The Equity Method (now Topic 323): https://storage.fasb.org/APB%2018.pdf (far-c-invest-equity-entries)
- APB Opinion 21, Interest on Receivables and Payables (now Subtopic 835-30): https://storage.fasb.org/APB%2021.pdf (far-c-debt-interest, far-c-debt-carrying)
- APB Opinion 22, Disclosure of Accounting Policies (now Topic 235): https://storage.fasb.org/APB%2022.pdf (far-c-fs-policies-note)
- APB Opinion 26, Early Extinguishment of Debt (now Topic 470): https://storage.fasb.org/APB%2026.pdf (far-c-con-bonds)
- APB Opinion 29, Accounting for Nonmonetary Transactions (now Topic 845): https://storage.fasb.org/APB%2029.pdf (far-c-ppe-exchange, far-c-eq-property-dividend)
- ARB 43, chapter 3A, Current assets (now Topic 210): https://storage.fasb.org/ARB%2043.pdf (far-c-fs-restricted-cash, far-c-inv-market, far-c-eq-stock-dividend, far-c-eq-treasury)
- ARB 51, Consolidated Financial Statements (now Topic 810): https://storage.fasb.org/ARB%2051.pdf (far-c-con-equity-at-purchase, far-c-con-midyear, far-c-con-inventory-entry, far-c-con-equipment-entry, far-c-con-dividend-entry)
- ASU 2009-16, Accounting for Transfers of Financial Assets (Topic 860): https://storage.fasb.org/ASU2009-16.pdf (far-c-rec-sale-tests, far-c-rec-recourse)
- ASU 2010-09, Subsequent Events (Topic 855): https://storage.fasb.org/ASU2010-09.pdf (far-c-sub-date)
- ASU 2011-04, Fair Value Measurement (Topic 820): https://storage.fasb.org/ASU2011-04.pdf (far-c-fv-definition, far-c-fv-levels, far-c-fv-lowest-input, far-c-fv-approaches, far-c-fv-costs, far-c-fv-best-use, far-c-fv-lockup)
- ASU 2011-05, Presentation of Comprehensive Income (Topic 220): https://storage.fasb.org/ASU2011-05.pdf (far-c-fs-comprehensive-income, far-c-fs-oci-items, far-c-fs-oci-format, far-c-fs-reclassification)
- ASU 2014-08, Reporting Discontinued Operations (Topic 205-20): https://storage.fasb.org/ASU%202014-08.pdf (far-c-fs-discontinued-test, far-c-fs-discontinued-amount)
- ASU 2014-09, Section A, Revenue from Contracts with Customers (Topic 606): https://storage.fasb.org/ASU%202014-09_Section%20A.pdf (far-c-rec-returns, far-c-rev-five-steps, far-c-rev-over-time, far-c-rev-variable, far-c-rev-contract-asset, far-c-rev-contract-liability, far-c-rev-commission, far-c-rev-upfront-fee)
- ASU 2015-03, Presentation of Debt Issuance Costs (Subtopic 835-30): https://storage.fasb.org/ASU%202015-03.pdf (far-c-debt-carrying)
- ASU 2015-05, Fees Paid in a Cloud Computing Arrangement (Subtopic 350-40): https://storage.fasb.org/ASU%202015-05.pdf (far-c-intang-cloud)
- ASU 2015-11, Simplifying the Measurement of Inventory (Topic 330): https://storage.fasb.org/ASU%202015-11.pdf (far-c-inv-measurement, far-c-inv-market)
- ASU 2015-17, Balance Sheet Classification of Deferred Taxes (Topic 740): https://storage.fasb.org/ASU%202015-17.pdf (far-c-tax-classification)
- ASU 2016-01, Recognition and Measurement of Financial Assets (Topic 321): https://storage.fasb.org/ASU%202016-01.pdf (far-c-invest-equity-securities, far-c-invest-no-market)
- ASU 2016-02, Section A, Leases (Topic 842): https://storage.fasb.org/ASU%202016-02_Section%20A.pdf (far-c-lease-finance-tests, far-c-lease-payments, far-c-lease-residual, far-c-lease-rou, far-c-lease-expense, far-c-lease-short-term)
- ASU 2016-13, Measurement of Credit Losses (Topic 326): https://storage.fasb.org/ASU%202016-13.pdf (far-c-rec-allowance-account, far-c-rec-write-off, far-c-invest-afs-loss, far-c-invest-afs-sell)
- ASU 2016-14, Financial Statements of Not-for-Profit Entities (Topic 958): https://storage.fasb.org/ASU%202016-14.pdf (far-c-nfp-set, far-c-nfp-two-classes, far-c-nfp-activities-purpose, far-c-nfp-expenses-class, far-c-nfp-nature-function, far-c-nfp-investment-return, far-c-nfp-liquidity)
- ASU 2016-18, Restricted Cash (Topic 230): https://storage.fasb.org/ASU%202016-18.pdf (far-c-cf-restricted-cash)
- ASU 2018-08, Contributions Received and Contributions Made (Topic 958): https://storage.fasb.org/ASU%202018-08.pdf (far-c-gift-conditional, far-c-gift-conditional-cash, far-c-gift-condition-restriction, far-c-gift-matching)
- ASU 2019-03, Updating the Definition of Collections (Topic 958): https://storage.fasb.org/ASU%202019-03.pdf (far-c-gift-collections)
- ASU 2020-06, Convertible Instruments and Contracts in an Entity's Own Equity: https://storage.fasb.org/ASU%202020-06.pdf (far-c-pub-if-converted)
- ASU 2020-07, Contributed Nonfinancial Assets (Topic 958): https://storage.fasb.org/ASU%202020-07.pdf (far-c-gift-nonfinancial)
- ASU 2022-03, Equity Securities Subject to Contractual Sale Restrictions (Topic 820): https://storage.fasb.org/ASU%202022-03.pdf (far-c-fv-lockup)
- ASU 2023-08, Accounting for and Disclosure of Crypto Assets (Subtopic 350-60): https://storage.fasb.org/ASU%202023-08.pdf (far-c-intang-crypto)
- ASU 2023-09, Improvements to Income Tax Disclosures (Topic 740): https://storage.fasb.org/ASU%202023-09.pdf (far-c-cf-disclosures)
- ASU 2024-03, Disaggregation of Income Statement Expenses (Subtopic 220-40): https://storage.fasb.org/ASU%202024-03.pdf (far-c-pub-expense-breakdown)
- ASU 2025-01, Clarifying the Effective Date: https://storage.fasb.org/ASU%202025-01.pdf (far-c-pub-expense-breakdown)
- ASU 2025-05, Credit Losses for Accounts Receivable and Contract Assets: https://storage.fasb.org/ASU%202025-05.pdf (far-c-rec-expedient)
- ASU 2025-12, Codification Improvements (Topic 260, Issue 4): https://storage.fasb.org/ASU%202025-12.pdf (far-c-pub-eps-loss, far-c-eq-retire)
- FASB Concepts Statement 8 (September 2024), Accrual accounting: https://storage.fasb.org/Conceptual%20Framework%20for%20Financial%20Reporting%20(September%202024).pdf (far-c-spf-revenue, far-c-spf-expense, far-c-spf-cogs)
- FASB Interpretation 14, Reasonable Estimation of the Amount of a Loss (now Subtopic 450-20): https://storage.fasb.org/fin%2014.pdf (far-c-cont-range)
- FASB Interpretation 45, Guarantor's Accounting for Guarantees (now Topic 460): https://storage.fasb.org/fin%2045.pdf (far-c-cont-guarantee)
- FASB Interpretation 48, Accounting for Uncertainty in Income Taxes (now Topic 740): https://storage.fasb.org/fin%2048.pdf (far-c-tax-uncertain)
- FASB Statement 109, Accounting for Income Taxes (now Topic 740): https://storage.fasb.org/fas109.pdf (far-c-tax-total-expense, far-c-tax-asset-or-liability, far-c-tax-permanent, far-c-tax-rate-change, far-c-tax-valuation, far-c-tax-classification)
- FASB Statement 115, Investments in Debt and Equity Securities (now Topic 320): https://storage.fasb.org/fas115.pdf (far-c-invest-debt-categories)
- FASB Statement 116, Contributions Received and Made (now Subtopic 958-605): https://storage.fasb.org/fas116.pdf (far-c-gift-condition-restriction, far-c-gift-multiyear, far-c-gift-discount, far-c-gift-services, far-c-gift-nonfinancial, far-c-gift-donor-securities, far-c-gift-future-pledge, far-c-gift-free-rent, far-c-gift-collections)
- FASB Statement 117, Financial Statements of Not-for-Profit Organizations (now Topic 958): https://storage.fasb.org/fas117.pdf (far-c-nfp-set, far-c-nfp-activities-purpose, far-c-nfp-expenses-class, far-c-nfp-supporting, far-c-nfp-cash-longterm)
- FASB Statement 128, Earnings per Share (now Topic 260): https://storage.fasb.org/fas128.pdf (far-c-pub-basic-eps, far-c-pub-preferred, far-c-pub-treasury-method, far-c-pub-if-converted, far-c-sub-split)
- FASB Statement 136, Transfers of Assets to an Organization That Holds Contributions for Others (now Subtopic 958-605): https://storage.fasb.org/fas136.pdf (far-c-gift-agent, far-c-gift-variance-power)
- FASB Statement 141 (revised), Business Combinations (now Topic 805): https://storage.fasb.org/fas141r.pdf (far-c-con-goodwill, far-c-con-deal-costs, far-c-intang-recognize)
- FASB Statement 142, Goodwill and Other Intangible Assets (now Topic 350): https://storage.fasb.org/fas142.pdf (far-c-intang-lives)
- FASB Statement 143, Asset Retirement Obligations (now Subtopic 410-20): https://storage.fasb.org/fas143.pdf (far-c-pay-aro)
- FASB Statement 144, held for sale measurement (now Topic 360): https://storage.fasb.org/fas144.pdf (far-c-fs-discontinued-amount, far-c-ppe-impairment, far-c-ppe-held-for-sale, far-c-ppe-sale-criteria)
- FASB Statement 146, Exit or Disposal Activities (now Topic 420): https://storage.fasb.org/fas146.pdf (far-c-pay-layoff, far-c-pay-exit-other)
- FASB Statement 15, Troubled Debt Restructurings (debtor rules now in Subtopic 470-60): https://storage.fasb.org/fas15.pdf (far-c-debt-troubled, far-c-debt-troubled-gain)
- FASB Statement 151, Inventory Costs (now Topic 330): https://storage.fasb.org/fas151.pdf (far-c-inv-abnormal)
- FASB Statement 153, Exchanges of Nonmonetary Assets (now Topic 845): https://storage.fasb.org/fas153.pdf (far-c-ppe-exchange)
- FASB Statement 154, Accounting Changes and Error Corrections (now Topic 250): https://storage.fasb.org/fas154.pdf (far-c-chg-principle, far-c-chg-estimate, far-c-chg-depreciation, far-c-chg-error, far-c-chg-to-gaap)
- FASB Statement 160, Noncontrolling Interests (now Topic 810): https://storage.fasb.org/fas160.pdf (far-c-con-equity-at-purchase, far-c-con-nci-balance)
- FASB Statement 165, Subsequent Events (now Topic 855): https://storage.fasb.org/fas165.pdf (far-c-sub-two-types, far-c-sub-disclosure, far-c-sub-lawsuit)
- FASB Statement 2, Research and Development Costs (now Topic 730): https://storage.fasb.org/fas2.pdf (far-c-intang-internal)
- FASB Statement 34, Capitalization of Interest Cost (now Subtopic 835-20): https://storage.fasb.org/fas34.pdf (far-c-ppe-interest)
- FASB Statement 43, Compensated Absences (now Subtopic 710-10): https://storage.fasb.org/fas43.pdf (far-c-pay-absences)
- FASB Statement 5, Accounting for Contingencies (now Topic 450): https://storage.fasb.org/fas5.pdf (far-c-cont-accrue, far-c-cont-reasonably-possible, far-c-cont-gain, far-c-cont-warranty)
- FASB Statement 52, Foreign Currency Translation (now Topic 830): https://storage.fasb.org/fas52.pdf (far-c-fs-fx-transaction)
- FASB Statement 6, Classification of Short-Term Obligations Expected to Be Refinanced (now Topic 470): https://storage.fasb.org/fas6.pdf (far-c-sub-refinance)
- FASB Statement 78, Obligations That Are Callable by the Creditor (now Topic 470): https://storage.fasb.org/fas78.pdf (far-c-debt-violation)
- FASB Statement 95, Statement of Cash Flows (now Topic 230): https://storage.fasb.org/fas95.pdf (far-c-cf-sections, far-c-cf-indirect-signs, far-c-cf-gain-adjust, far-c-cf-equipment-account, far-c-cf-dividends-paid, far-c-cf-interest-paid, far-c-cf-disclosures, far-c-cf-noncash, far-c-cash-three-months)
- GASB Codification Sections 1100 to 3100 (2020 markup for a proposal; quotes Statements 34, 54 and 84): https://storage.gasb.org/Sections_1100-3100.pdf (far-c-gov-revenue-recognition, far-c-gov-permanent-trust, far-c-gov-fiduciary)
- GASB Statement 103, Financial Reporting Model Improvements: https://storage.gasb.org/GASBS%20103.pdf (far-c-gov-governmental-pair)
- GASB Statement 34, Basic Financial Statements for State and Local Governments: https://storage.gasb.org/GASBS%2034.pdf (far-c-gov-governmental-pair, far-c-gov-economic-pair, far-c-gov-fund-list, far-c-gov-enterprise-internal, far-c-gov-capital-debt, far-c-gov-internal-column)
- GASB Statement 54, Fund Balance Reporting and Governmental Fund Type Definitions: https://storage.gasb.org/GASBS%2054.pdf (far-c-gov-fund-list, far-c-gov-permanent-trust)
- IRS Publication 334, Tax Guide for Small Business: https://www.irs.gov/pub/irs-pdf/p334.pdf (far-c-spf-tax)
- IRS Topic 414, Rental income and expenses: https://www.irs.gov/taxtopics/tc414 (far-c-spf-tax)
- Investor.gov (SEC), Price-earnings ratio: https://www.investor.gov/introduction-investing/investing-basics/glossary/price-earnings-pe-ratio (far-c-ratio-pe)
- KPMG Handbook, Accounting changes and error corrections, 2026 (quotes Topic 250): https://kpmg.com/kpmg-us/content/dam/kpmg/frv/pdf/2026/accounting-changes-error-corrections.pdf (far-c-chg-principle, far-c-chg-estimate, far-c-chg-depreciation, far-c-chg-error, far-c-chg-to-gaap, far-c-chg-estimate-note)
- KPMG Handbook, Accounting for income taxes, October 2025 (Topic 740): https://kpmg.com/kpmg-us/content/dam/kpmg/frv/pdf/2025/accounting-for-income-taxes-frv.pdf (far-c-tax-total-expense, far-c-tax-asset-or-liability, far-c-tax-permanent, far-c-tax-rate-change, far-c-tax-valuation, far-c-tax-uncertain, far-c-tax-classification)
- KPMG Handbook, Consolidation (quotes Topic 810): https://kpmg.com/kpmg-us/content/dam/kpmg/frv/pdf/2026/handbook-consolidation.pdf (far-c-con-midyear, far-c-con-inventory-entry, far-c-con-equipment-entry, far-c-con-dividend-entry, far-c-con-bonds, far-c-con-nci-balance)
- KPMG Handbook, Contingencies, commitments and guarantees, 2026 (quotes Topics 450 and 460): https://kpmg.com/kpmg-us/content/dam/kpmg/frv/pdf/2026/contingencies-commitments-and-guarantees.pdf (far-c-cont-accrue, far-c-cont-reasonably-possible, far-c-cont-range, far-c-cont-gain, far-c-cont-warranty, far-c-cont-guarantee)
- KPMG Handbook, Debt and equity financing, 2025 (quotes Topics 470 and 505): https://kpmg.com/kpmg-us/content/dam/kpmg/frv/pdf/2025/debt-and-equity.pdf (far-c-pay-dividends, far-c-debt-ten-percent, far-c-debt-troubled, far-c-eq-stock-dividend, far-c-eq-treasury)
- KPMG Handbook, Earnings per share, 2026 (quotes Topic 260): https://kpmg.com/kpmg-us/content/dam/kpmg/frv/pdf/2026/earnings-per-share.pdf (far-c-sub-split)
- KPMG Handbook, Earnings per share, 2026 (quotes Topic 260): https://kpmg.com/kpmg-us/content/dam/kpmg/frv/pdf/2026/frv-us-dpp-book-eps.pdf (far-c-pub-basic-eps, far-c-pub-preferred, far-c-pub-treasury-method)
- KPMG Handbook, Financial statement presentation (quotes Topics 210, 220 and 235): https://kpmg.com/kpmg-us/content/dam/kpmg/frv/pdf/2026/us-dpp-handbook-fsp.pdf (far-c-fs-restricted-cash, far-c-fs-comprehensive-income, far-c-fs-oci-items, far-c-fs-oci-format, far-c-fs-reclassification, far-c-fs-policies-note, far-c-sub-two-types, far-c-sub-disclosure, far-c-sub-lawsuit, far-c-sub-date)
- KPMG Handbook, Impairment of nonfinancial assets, 2024 (quotes Topics 350 and 360): https://kpmg.com/kpmg-us/content/dam/kpmg/frv/pdf/2024/handbook-impairment-nonfinancial-assets.pdf (far-c-intang-lives, far-c-intang-goodwill)
- KPMG Handbook, Inventory, 2026 (quotes Topic 330): https://kpmg.com/kpmg-us/content/dam/kpmg/frv/pdf/2026/inventory-handbook.pdf (far-c-cont-commitment)
- KPMG Handbook, Revenue recognition, 2026 (quotes Topic 606 and Subtopic 605-35): https://kpmg.com/kpmg-us/content/dam/kpmg/frv/pdf/2026/handbook-revenue-recognition.pdf (far-c-rev-loss)
- KPMG Handbook, Statement of cash flows (quotes Topic 230): https://kpmg.com/kpmg-us/content/dam/kpmg/frv/pdf/2026/statement-cash-flows.pdf (far-c-cf-sections, far-c-cf-indirect-signs, far-c-cf-gain-adjust, far-c-cf-interest-paid, far-c-cf-disclosures, far-c-cf-noncash, far-c-cf-restricted-cash, far-c-cash-three-months, far-c-cash-overdraft, far-c-cash-compensating)
- LibreTexts, Introduction to Financial Analysis (Bigel), 7.2 Market ratios: https://biz.libretexts.org/Bookshelves/Finance/Introduction_to_Financial_Analysis_(Bigel)/02%3A_Part_II-_Ratio_Analysis_and_Forecasting_Modeling/07%3A_Market_Ratios/7.02%3A_Market_Ratios (far-c-ratio-payout)
- Lumen Learning, Financial Accounting, Determining total cost: https://content.one.lumenlearning.com/financialaccounting/chapter/determining-total-cost/ (far-c-ppe-cost)
- OpenStax Principles of Finance, 19.1 What is working capital?: https://openstax.org/books/principles-finance/pages/19-1-what-is-working-capital (far-c-ratio-dpo)
- OpenStax Principles of Finance, 6.2 Operating efficiency ratios: https://openstax.org/books/principles-finance/pages/6-2-operating-efficiency-ratios (far-c-ratio-asset-turnover)
- OpenStax Principles of Finance, 6.3 Liquidity ratios: https://openstax.org/books/principles-finance/pages/6-3-liquidity-ratios (far-c-ratio-current-quick)
- OpenStax Principles of Finance, 6.4 Solvency ratios: https://openstax.org/books/principles-finance/pages/6-4-solvency-ratios (far-c-ratio-solvency)
- OpenStax Principles of Finance, 6.5 Market value ratios: https://openstax.org/books/principles-finance/pages/6-5-market-value-ratios (far-c-ratio-pe)
- OpenStax Principles of Finance, 6.6 Profitability ratios: https://openstax.org/books/principles-finance/pages/6-6-profitability-ratios-and-the-dupont-method (far-c-ratio-returns)
- OpenStax Principles of Financial Accounting, 10.1 Inventory valuation methods: https://openstax.org/books/principles-financial-accounting/pages/10-1-describe-and-demonstrate-the-basic-inventory-valuation-methods-and-their-cost-flow-assumptions (far-c-inv-lifo-rising)
- OpenStax Principles of Financial Accounting, 10.4 Inventory valuation errors: https://openstax.org/books/principles-financial-accounting/pages/10-4-explain-and-demonstrate-the-impact-of-inventory-valuation-errors-on-the-income-statement-and-balance-sheet (far-c-inv-error)
- OpenStax Principles of Financial Accounting, 11.2 Capitalized costs versus expenses: https://openstax.org/books/principles-financial-accounting/pages/11-2-analyze-and-classify-capitalized-costs-versus-expenses (far-c-ppe-cost)
- OpenStax Principles of Financial Accounting, 11.4 Intangible assets: https://openstax.org/books/principles-financial-accounting/pages/11-4-describe-accounting-for-intangible-assets-and-record-related-transactions (far-c-intang-internal)
- OpenStax Principles of Financial Accounting, 13.2 Effective-interest method: https://openstax.org/books/principles-financial-accounting/pages/13-2-compute-amortization-of-long-term-liabilities-using-the-effective-interest-method (far-c-debt-interest)
- OpenStax Principles of Financial Accounting, 14.2 Issuance and repurchase of stock: https://openstax.org/books/principles-financial-accounting/pages/14-2-analyze-and-record-transactions-for-the-issuance-and-repurchase-of-stock (far-c-eq-issue)
- OpenStax Principles of Financial Accounting, 14.3 Dividends and stock splits: https://openstax.org/books/principles-financial-accounting/pages/14-3-record-transactions-and-the-effects-on-financial-statements-for-cash-dividends-property-dividends-stock-dividends-and-stock-splits (far-c-pay-dividends)
- OpenStax Principles of Financial Accounting, 15.4 Admission and withdrawal of a partner: https://openstax.org/books/principles-financial-accounting/pages/15-4-prepare-journal-entries-to-record-the-admission-and-withdrawal-of-a-partner (far-c-eq-partner-bonus)
- OpenStax Principles of Financial Accounting, 6.6 Multi-step and simple income statements: https://openstax.org/books/principles-financial-accounting/pages/6-6-describe-and-prepare-multi-step-and-simple-income-statements-for-merchandising-companies (far-c-ratio-margins)
- OpenStax Principles of Financial Accounting, 8.6 Bank reconciliation: https://openstax.org/books/principles-financial-accounting/pages/8-6-define-the-purpose-of-a-bank-reconciliation-and-prepare-a-bank-reconciliation-and-its-associated-journal-entries (far-c-cash-bank-side, far-c-cash-book-side)
- OpenStax Principles of Financial Accounting, 9.2 Uncollectible accounts: https://openstax.org/books/principles-financial-accounting/pages/9-2-account-for-uncollectible-accounts-using-the-balance-sheet-and-income-statement-approaches (far-c-rec-allowance-account, far-c-rec-write-off)
- OpenStax Principles of Financial Accounting, Appendix A, Financial statement analysis: https://openstax.org/books/principles-financial-accounting/pages/a-financial-statement-analysis (far-c-ratio-turnover, far-c-ratio-asset-turnover, far-c-ratio-margins)
- OpenStax Principles of Managerial Accounting, 7.5 How budgets are used to evaluate goals: https://openstax.org/books/principles-managerial-accounting/pages/7-5-explain-how-budgets-are-used-to-evaluate-goals (far-c-ratio-variance)
- PCAOB AS 3305, Special Reports: https://pcaobus.org/oversight/standards/auditing-standards/details/AS3305 (far-c-spf-what, far-c-spf-titles, far-c-spf-title-trap, far-c-spf-modified, far-c-spf-tax)
- SEC Form 10-K and instructions: https://www.sec.gov/files/form10-k.pdf (far-c-pub-10k-items)
- SEC Form 10-Q and instructions: https://www.sec.gov/files/form10-q.pdf (far-c-pub-10q-items)
- SEC Form 8-K and instructions: https://www.sec.gov/files/form8-k.pdf (far-c-pub-8k)
- SEC proposed rule 33-11414, Semiannual Reporting (May 2026): https://www.sec.gov/files/rules/proposed/2026/33-11414.pdf (far-c-pub-10q)
- SEC proposed rule 33-11419, Simplification of Filer Status (May 2026): https://www.sec.gov/files/rules/proposed/2026/33-11419.pdf (far-c-pub-10k)
- SEC staff interpretations on non-GAAP measures, Questions 103.01 and 103.02: https://www.sec.gov/rules-regulations/staff-guidance/corporation-finance-interpretations/non-gaap-financial-measures (far-c-ratio-ebitda)
- SEC, Beginners' Guide to Financial Statements: https://www.sec.gov/about/reports-publications/investorpubsbegfinstmtguide (far-c-ratio-turnover)
