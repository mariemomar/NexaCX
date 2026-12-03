# Dataset Analysis: Nexora Policy RAG Evaluation

## 1. Document inventory

| Document ID | File | Version | Effective date | Status | Owner | Format |
|---|---|---|---|---|---|---|
| NX-HR-001 | NX-HR-001_employee-handbook-working-time-and-leave.pdf | 2.1 | 1 Jan 2026 | Current | HR Director | PDF (2 pages) |
| NX-HR-002 | NX-HR-002_remote-work-policy.docx | 2.0 | 1 Jan 2025 | Current | HR Director | DOCX |
| NX-HR-003 | NX-HR-003_training-and-development-policy.docx | 1.3 | 1 Sep 2025 | Current | Head of Learning and Development | DOCX |
| NX-OPS-004 | NX-OPS-004_site-safety-rules-hse-handbook.pdf | 2.0 | 1 Sep 2024 | Current | Group HSE Manager | PDF (1 page) |
| NX-PUR-005 | NX-PUR-005_price-changes-and-discrepancies.pdf | 3.0 | 1 Feb 2026 | Current | Head of Procurement Operations | PDF (2 pages) |

All five documents are marked as fictional/synthetic. All are `Status: Current`, and there is only one version of each.

## 2. Policy topics and key rules (with source)

**NX-HR-001 (working time and leave)**: 37h week with RTT; 214-day managers; shift notice (4 weeks / 7 days); rest minimums (11h / 35h); 25 days paid leave; leave year 1 June to 31 May; 10 consecutive days between 1 May and 31 Oct; leave request lead time; plant closures; 12 RTT (non-managers) / 10 rest days (managers); up to 3 common bridge days; public holidays and Whit Monday solidarity day; sickness (48h certificate, 90% top-up after 1 year, return-to-work visit after 30+ days); special leave events; overtime; time recording; precedence of more favourable law or collective agreement.

**NX-HR-002 (remote work)**: eligibility (3 months, eligible roles); 2 days/week; request process; equipment and €2.50 allowance; right to disconnect; location rules (France only, 10 days abroad with HR Director approval); health and safety.

**NX-HR-003 (training)**: annual plan; request thresholds (€2,000 HR Director, 6 weeks lead time); mandatory trainings; training agreement above €5,000 with 100% / 50% reimbursement; language courses (40 h); internal trainers.

**NX-OPS-004 (HSE)**: stop-work right; PPE and visitor exemptions; forklift rules (CACES, 8 km/h); accident reporting (immediate / 24 h); emergencies and drills; alcohol, drugs and smoking.

**NX-PUR-005 (price changes)**: supplier price increase requests (30 days, no retroactive increases); raw material indexation (5% threshold); ERP update (5 business days, four-eyes above €10,000); invoice tolerance (2% and €100); resolution (10 business days); escalation levels; weekly review and KPI (90% within 15 business days).

## 3. Overlaps, contradictions and outdated content

- **No true contradictions found.** Three *apparent* tensions are included as `conflicting` questions: accident reporting on site (supervisor, HSE system) vs. remote (HR, 24 h); "no work on public holidays" vs. Whit Monday being a working day; handbook figures vs. "more favourable law or collective agreement prevails".
- **Overlaps**: MyNexora HR is the request channel in three documents; the 24-hour reporting window appears in both HSE and Remote Work; NX-HR-001 section 10 delegates remote work to NX-HR-002.
- **Outdated policies: none.** Every document is `Current` and there are no superseded versions, so the `outdated` category cannot be generated without inventing information. Zero questions were created for it.
- **Referenced but missing documents**: NX-PUR-002 (approval matrix) and NX-IT-003 (Remote Access and VPN Guidelines). Used as `unanswerable` questions.
- **Not provided**: the law and the metallurgy collective agreement, which NX-HR-001 says may prevail.

## 4. Question distribution

Total questions: **50** (answerable: 43, unanswerable: 7, requiring clarification: 4)

| Category | Count |
|---|---|
| direct | 10 |
| unanswerable | 7 |
| paraphrased | 6 |
| conditions_exceptions | 6 |
| multi_condition | 5 |
| multi_document | 5 |
| ambiguous | 4 |
| incorrect_assumption | 4 |
| conflicting | 3 |
| outdated | 0 (no version history in the corpus) |

| Difficulty | Count |
|---|---|
| medium | 23 |
| easy | 14 |
| hard | 13 |

| Retrieval complexity | Count |
|---|---|
| single_chunk | 28 |
| multiple_chunks | 9 |
| no_relevant_evidence | 7 |
| multiple_documents | 6 |

| Questions per source document (a question can cite several) | Count |
|---|---|
| NX-HR-001_employee-handbook-working-time-and-leave.pdf | 18 |
| NX-HR-002_remote-work-policy.docx | 13 |
| NX-OPS-004_site-safety-rules-hse-handbook.pdf | 7 |
| NX-PUR-005_price-changes-and-discrepancies.pdf | 6 |
| NX-HR-003_training-and-development-policy.docx | 6 |

| Policy topic | Count |
|---|---|
| remote_work | 5 |
| paid_leave | 4 |
| rtt_rest_days | 3 |
| invoice_price_tolerance | 3 |
| traffic_forklifts | 2 |
| sickness_absence | 2 |
| special_leave | 2 |
| accident_reporting | 2 |
| supplier_price_increase | 2 |
| public_holidays | 2 |
| training_agreement | 2 |
| remote_work_allowance | 1 |
| erp_price_records | 1 |
| emergencies | 1 |
| right_to_disconnect | 1 |
| personal_protective_equipment | 1 |
| raw_material_indexation | 1 |
| remote_work_location | 1 |
| mandatory_training | 1 |
| hr_requests_process | 1 |
| shift_work_and_remote_eligibility | 1 |
| overtime_and_disconnect | 1 |
| safety_onboarding | 1 |
| managers_rest_days_and_remote | 1 |
| remote_work_security | 1 |
| remote_work_equipment | 1 |
| smoking_alcohol_drugs | 1 |
| benefits | 1 |
| leave_overview | 1 |
| discrepancy_escalation | 1 |
| training_requests | 1 |
| policy_precedence | 1 |

## 5. Potential coverage gaps

- **Uncovered rules** (no dedicated question): minimum daily/weekly rest (11h/35h), plant closures, return-to-work visit after 30+ days, time-recording correction (7 days), "Death of ..." special leave variants beyond the wedding case, language courses (40 h), internal trainers, annual training plan / works council, stop-work right, alcohol/drugs, weekly discrepancy report and 90%/15-day KPI, retroactive price increases, quarterly index review. Add these if you want exhaustive recall coverage.
- **Small corpus**: ~12 pages total, so retrieval difficulty is lower than in production. Distractor-heavy tests will need more or longer documents.
- **No real conflicts or version history**: conflict and outdated handling cannot be properly stress-tested with this corpus.
- **Language**: questions are in English; the source documents are English but contain French terms (RTT, cadres, arrêt de travail, CACES, PACS). Consider adding French-language paraphrases.
