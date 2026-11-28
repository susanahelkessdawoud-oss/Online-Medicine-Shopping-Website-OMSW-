# Rubric completion matrix — OMSW Phase 2

Official Phase 2 grading items. "Complete (verified)" = deliverable exists and its evidence was checked; "Team action" = needs people or accounts outside the development tooling.

| Rubric item (marks) | Deliverable | File path | Status | Evidence |
|---|---|---|---|---|
| SRS — Jira management (required) | User-story table with Jira column in SRS v2.1 | `docs/phase2/stage1-srs/OMSW_SRS_v2.1_Phase2.docx` | Team action | Jira keys are TBD-08; no Jira project is linked |
| SRS — functional requirements | FR-001 … FR-082 | `docs/phase2/stage1-srs/OMSW_SRS_v2.1_Phase2.docx` | Complete (verified) | 102 of 115 requirements verified by passing tests; REQUIREMENTS_CHECKLIST.md |
| SRS — non-functional requirements | NFR-001 … NFR-033 | `docs/phase2/stage1-srs/OMSW_SRS_v2.1_Phase2.docx` | Complete (verified) | Same checklist; partial/deployment items listed in Section 9 |
| SRS — use-case diagram with descriptions | UCD-01 + UC-01 … UC-20 descriptions | `docs/phase2/stage1-srs/UCD-01-UseCaseDiagram.drawio` | Complete (verified) | Rendered, 0 layout issues; descriptions in SRS Section 4 |
| SRS — activity diagrams | AD-01, AD-02, AD-03 (+ SM-01) | `docs/phase2/stage1-srs/AD-0*.drawio` | Complete (verified) | Rendered, 0 layout issues |
| SRS — database specification | ERD-01 + table specifications; schema.sql | `docs/phase2/stage1-srs/ERD-01-EntityRelationshipDiagram.drawio; omsw/schema.sql` | Complete (verified) | ERD matches schema.sql (v2.1 columns); tests/test_schema.py passed |
| SRS — updated class diagram | ClassDiagram-V1 (domain), V2 (design) | `docs/phase2/stage1-srs/ClassDiagram-V1.drawio; docs/phase2/stage4-class-diagrams/ClassDiagram-V2.drawio` | Complete (verified) | Rendered, 0 layout issues |
| Sequence diagrams incl. SSDs (1) | SD-01 … SD-12, SSD-01 … SSD-12 | `docs/phase2/stage2-sequence/` | Complete (verified) | 24 files rendered and inspected; remaining flags are UML notation (inventory) |
| System architecture with applied architectural pattern(s) (1) | ARCH-01 (layers + deployment), PKG-01; report Section 2 | `docs/phase2/stage5-architecture/` | Complete (verified) | Generated from the code; 0 layout issues; patterns enforced by test_architecture.py |
| Implementation class diagram with MVC (2) | IMPL-01 (3 pages) + MVC role table | `docs/phase2/stage5-architecture/IMPL-01-ImplementationClassDiagram-MVC.drawio` | Complete (verified) | Generated from source with ast (code_model.json); 0 layout issues |
| Front end, HTML/Bootstrap (−1 if missing) | 44 Jinja2/Bootstrap 5.3 template files for all functions | `omsw/templates/; omsw/static/` | Complete (verified) | 16 browser tests passed; 20 pages captured |
| Implementation: module names, ≥ 5 modules working and tested (3) | MOD-01 … MOD-09 (report Section 3; SRS 2.8) | `omsw/; tests/` | Complete (verified) | 201 test cases passed; coverage 93.0 % |
| Test cases table with template | Template + TC-01 … TC-62 with automated results + Appendix A | `docs/phase2/OMSW_Phase2_Architecture_Implementation_Testing.docx` | Complete (verified) | Actual results from the recorded run |
| Manual execution of test cases with video (part of 2 marks) | Manual procedure and result column | `docs/phase2/OMSW_Phase2_Architecture_Implementation_Testing.docx Section 8.4` | Team action | Must be executed and recorded by the team |
| Discussion (3) | Oral discussion | `—` | Team action | Delivered by the team in the discussion session |
| Bonus: design patterns (2) | Observer, Adapter, Repository implemented; PAT-01 … PAT-03; V3 pages 2–4; report Section 6 | `docs/phase2/stage6-design-patterns/; docs/phase2/stage4-class-diagrams/ClassDiagram-V3.drawio` | Complete (verified) | Pattern code and tests named per pattern; 0 layout issues |
| Bonus: documentation + Object and Communication diagrams (1) | OBJ-01 (from a real run), COM-01 … COM-05, stage documents | `docs/phase2/stage5-architecture/OBJ-01-ObjectDiagram.drawio; docs/phase2/stage3-communication/` | Complete (verified) | Rendered, 0 layout issues; snapshot script reproducible |
| Bonus: GitHub usage (1) | Repository, feature branch, reviewed pull request #1, task commits | `github.com/susanahelkessdawoud-oss/online-medicine-shopping-website-omsw-` | Complete (verified) | git log in Section 10; push recorded in the PR |
| Bonus: responsive design (1) | Bootstrap grid + responsive CSS; measured at 360/768/1280 px | `docs/phase2/stage7-testing/responsive_results.json; screenshots/` | Complete (verified) — Chrome only | 60 page views, 0 overflow; Edge/Firefox/Safari not checked |
| Bonus: professional poster, printed (1) | A2 poster with real screenshots and architecture | `docs/phase2/poster/OMSW_Poster_A2.pdf` | Produced; printing is a team action | PDF rendered and inspected; printing not possible here |

## Team actions

| Action | Why not done here | Where |
|---|---|---|
| Enter Jira keys (TBD-08) | Needs the team's Jira site and accounts | SRS v2.1 user-story table |
| Manual execution of TC-01 … TC-62 and the video | Needs human testers and screen recording | Report Section 8.4 |
| Print the poster | Needs a printer / print shop | docs/phase2/poster/OMSW_Poster_A2.pdf |
| Discussion | Oral session with the examiners | — |
| Check Edge, Firefox and Safari | Only Chrome is available in the build environment | NFR-032 |
| Install the Claude Code plugins on each team machine | Must run on the user's machine (decision recorded earlier) | scripts/setup-claude-plugins.sh |
| Merge pull request #1 into main | Requires the repository owner's approval | GitHub pull request #1 |

## Submission checklist

- [ ] SRS v2.1 (.docx) with Jira keys filled in
- [ ] All .drawio diagrams (stage1 … stage6) and DIAGRAM_INVENTORY.md
- [ ] Stage documents 2, 3, 4 and this report (.docx)
- [ ] Source code (omsw/), tests (tests/), README with setup instructions
- [ ] REQUIREMENTS_CHECKLIST.md regenerated on the submitted commit
- [ ] Manual test results filled in and video link added
- [ ] Poster printed (A2) and PDF submitted
- [ ] Pull request merged or branch link submitted
