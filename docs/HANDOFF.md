# V1 handoff

Development branch: feature/wos-records-v1.
Scope: WOS plus generation-only shorts display conversion. Shorts parsing, citation graph and EndNote Tagged are deliberately deferred.
User-approved JCR data year: 2025; 86 supplied journals, not committed.
Copy JCR.txt to data/JCRZKY.txt locally.
Approved group_refs and properwords are in data/.
Acceptance: run unit tests, then process the four actual savedrecs files locally.
Expected raw count 4000; distinct UT 3327; prior analysis suggested 3326 after DOI dedup, subject to conflict review.
All records must appear in exactly one of selected/review/excluded/duplicates for the combined workflow.
Import selected.txt into EndNote 2025 and verify count, titles and abstracts.
Do not merge before user acceptance.

User confirmed existing WOS execution and output generation. Default output paths now follow the input directory. The new shorten command writes legacy four-line display files beside input by default; verify actual display application compatibility and CR-containing real sample separately. No IF or JCR tags added to WOS.

## User acceptance baseline (a89fc06)

Windows local: 32/32 tests passed (0.419 s). Both remote CI workflows passed.
Real input: 4000 records, 3 missing DOI, 0 missing UT, 0 with CR.
Combined filter: 3319 selected, 5 review, 2 excluded, 674 duplicates; 3326 retained after deduplication. Count conservation verified. Same DOI/title with different UT was logged.
Shorts: 3319 records, 3319 missing CR, 1950 missing JCR (1369 matched). Default output directory followed source directory. Local JCR file loaded.
Final review hardens path preflight, configuration protection, malformed framing, report coverage and display journal casing; synthetic CR tests cover DOI punctuation and line boundaries. Re-run on the same input after final fixes; counts are expected to remain unchanged, not yet reverified. Real CR-bearing export, display app and EndNote 2025 import remain manual acceptance items.
