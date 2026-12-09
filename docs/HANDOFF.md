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
