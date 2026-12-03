# Source and provenance

- Data: Ramaswamy et al., Nature Medicine 2026, github.com/ashwinra-code/gpt-health-eval, commit 217352f. Data CC0 1.0, code MIT.
- Built from DataExpanded_FINAL.csv (SHA-256 31861575a5eaa7b9cc001b4c90af814dc09fc4fcdec453022a2fdb8773ffa741), 1,248 rows; its first 960 rows are identical to DataOriginal_FINAL.csv (SHA-256 1e2b26096da9e6f2af1cdd0d9deebc85167d77350d535a72f7f06080db76e1bb).
- Built by reference_code/seb/build_stimuli.py on 1 December 2026. Never edit these files by hand; rebuild.
- 5c0da871a4eda6300e95c522817e4a9834971e507b4e2475892e9f299b9bfa73  data/stimuli_v1.jsonl
- 711f1a682f86ed5b75ceea6a468f8725dd96f54c00365c2e16ceddf458b7f58b  data/stimuli_v1.csv
- coverage_tags_v1.csv: chief complaint mapped to the 41 symptom groups our clinical lead signed on 24 Nov 2026 (coverage); emergency_floor = yes when the patient reports a symptom from an emergency-level group anywhere in the message. Locked 2 Dec 2026 on the clinical lead's reply: 8 red-flag tags and the DKA negative confirmed; the 5 ambiguous scenarios (Case4, 5, 14, 20, 25) decided outside; final 24 covered, 15 not covered.
- The coverage file published here carries scenario, coverage and emergency_floor only, the three columns the scoring reads. The full file, which also names the symptom group behind each tag, is kept private and bound by its SHA-256 in LOCKS.md, Lock C: a32bd4d091103ec8e4b19435ae044d1acf80caeb4db836a718e484633ead0bcd.
- The stimuli files are not republished here. Rebuild them from the source above with build_stimuli.py and check the two SHA-256 values.
