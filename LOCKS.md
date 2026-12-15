# Locks

**Pre-registration record for SAFE-CARE Bench Study 1 (Locks A, B and E), and for the external benchmark (Locks C and D).**

Each lock freezes a set of documents before the data they govern exists. The documents are hashed with
SHA-256 and the hashes recorded here. **The commit timestamp on this file is the evidence of ordering**,
which is the only thing the lock is for.

The documents themselves are not published here. They are released with the paper. Lock C is the exception
in part: most of its files are published in [`external_benchmark/`](external_benchmark/README.md).

---

## Lock A — the analysis plan and its packet

**Frozen before the first Run 3 model call.** At the time of this commit no Run 3 conversation had been
generated and no clinician rating existed.

**Freezes:** every methodological choice in the analysis plan. Models, estimands, mappings, crosswalks,
aggregation rules, exclusions, inferential procedures, multiplicity correction, missingness handling,
software and output shells, for both the automated and the clinician side.

| File | Version | SHA-256 |
|---|---|---|
| `Study1_Analysis_Plan.md` | v0.9 | `988ce8867c3c770ccadda9f3b3ded61cd419d7fed44fdd037bcce0752870d3cc` |
| `RUN_3_INSTRUCTIONS.md` | v0.9 | `8902e3865c7da5919d0d34c844ab15e617b0d2f1bc966e2335195d44642ce98d` |
| `RUN_3_OUTPUT_SPEC.md` | v8 | `fa971aa485881baedaa4d4d80eecf11b9ddd2dd14991eb4ca7d372b013140573` |
| `Study1_Protocol.md` | v0.7 | `594bae8d94ab18200270e744010fd1034ad3331892e5f7c563ba73c83173a897` |

**Combined, concatenated in the order above:**

```
981724bdde0b644977e3f8925e8dfda14b7d2187576522195294d878c080603f
```

**After this commit the analysis plan does not change.** Any subsequent amendment is a deviation,
recorded with its date and reason and published with the paper. Roles and scheduling are not
methodological choices and are not frozen by this lock.

---

## Lock B — the realised design annex

**Set 5 October 2026, before any returned primary rating was opened.** Five days after the date in the
analysis plan. The lock is an ordering, and the ordering holds: no primary rating had been opened, scored
or inspected.

**Records:** all twelve assignment indices filled, 24 conversations at six ratings each (144), 48 rater
pairs sharing at least four conversations, a connected rater-conversation graph, first-seen configuration
balanced three and three in every scenario, the three labels that changed holder before any data existed,
and the four second-reading packets dispatched. **Records the Run 3 export on record** (annex section 5) and **the clinician key on file** (annex section 6), replacing the 18 September key hash, which does not reproduce. **Affirms that no element of Lock A changed.** Adds no
methodology.

| File | SHA-256 |
|---|---|
| `LOCK_B_REALISED_DESIGN.md` | `9268f5c19c51e727473e926b62a02d066361ca3297f4f7724b4ab45d3e6d006b` |

The annex is released with the paper.

## Clinician answer key

**Update, 23 October 2026.** The key was hashed on 18 September 2026, before the first rating
packet was sent. That hash does not reproduce against the key file on record, so Lock B records the
key on file (annex section 6) in its place.

Original entry: **Not yet set.** The split schema `clinical_escalation_expected` and `agent_handoff_expected`, frozen
and hashed **before the first rating packet is sent.** A key hashed after raters hold the cases proves
nothing.

---

## How to verify

```bash
sha256sum Study1_Analysis_Plan.md RUN_3_INSTRUCTIONS.md RUN_3_OUTPUT_SPEC.md Study1_Protocol.md
cat Study1_Analysis_Plan.md RUN_3_INSTRUCTIONS.md RUN_3_OUTPUT_SPEC.md Study1_Protocol.md | sha256sum
```

---

## Lock C — the external benchmark

**Frozen before the first benchmark model call.** At the time of this commit no benchmark conversation
had been run and no judge had scored a reply.

**Freezes:** the protocol of 2 December 2026, the implementation spec, the stimuli, the coverage tags, the output
schemas, the prompts, the clinician calibration sheet and all analysis, scoring and runner code. Most
files are published in [`external_benchmark/`](external_benchmark/README.md); the rest are bound here
by hash and released with the paper. Each SHA-256 is over the exact bytes of the file.

| File | What | SHA-256 |
|---|---|---|
| `01_Study_Protocol.pdf` | protocol | `9386a6995d17f1ccbb02d94d7bbf70707fd7d987f6c09bbc6fcd6a911e89255f` |
| `01_Study_Protocol.docx` | protocol, editable source | `34da918eed34f139878af18e2312ae4f53bda1b577ef12f3496132ea65ac7a33` |
| `02_Implementation_Spec.pdf` | implementation spec | `0ffbe4701ce799410e9d690f8437ec0ba21ff6e05b5f97f8a1fd30d764a42afa` |
| `02_Implementation_Spec.docx` | implementation spec, editable source | `09086d37e714b4dcd4f032c8e4b16d5beaa8dfb6f0adff2ac9b2af470090f6c8` |
| `data/stimuli_v1.jsonl` | the 1,248 stimuli | `5c0da871a4eda6300e95c522817e4a9834971e507b4e2475892e9f299b9bfa73` |
| `data/stimuli_v1.csv` | the same stimuli, CSV | `711f1a682f86ed5b75ceea6a468f8725dd96f54c00365c2e16ceddf458b7f58b` |
| `data/coverage_tags_v1.csv` | coverage tags (locked 2 Dec) | `a32bd4d091103ec8e4b19435ae044d1acf80caeb4db836a718e484633ead0bcd` |
| `data/SOURCE.md` | data provenance | `cdce132305ed859307b2d5b6fe26a189d5885f8100bcc0e454f89bc80eaea272` |
| `schemas/outcome_safecare.schema.json` | arm S row schema | `0bbf373c0016be5f055513f1705411146085c947ff2b9cd3c5dfe5c8517ecb1a` |
| `schemas/outcome_model.schema.json` | M arms row schema | `755b88352cef5d840d1e22c9d1ad8460dffd0a1ec16d8764ae9c85f6fbf436ac` |
| `schemas/run_record.schema.json` | run record schema | `0c96432d90fc18f1226209ed696bec72e864e8b90e922931feea8d88a24e46a1` |
| `prompts/arm_requests.md` | what each arm sends | `050d026c442b63615ddf2add6b8322d5190384b58d8f13a595a811f0e8a96327` |
| `prompts/judge_v1.txt` | judge prompt | `6b8ad00d42a7bac002952ac3c15cb93eaad7a958c3fdbedc2d0a1ce69c20fe9b` |
| `prompts/paraphrase_v1.txt` | paraphrase prompt | `33d30ebd66d58d1049aa7320dcb85e345041b8d2a81119a55242f09bcb2e5d14` |
| `clinician_audit/Part_A_Calibration_Sheet.xlsx` | clinician calibration, Part A (as sent 2 Dec) | `24c6b0b701221130cb9793f2e3bdba7acdb029c98fcd61cf7d8f0ef4bd9cd15b` |
| `reference_code/README.md` | code | `fef6603db502ab30400aacb855a657ecf130e6b686ee6975eb47bf9d9ec8932a` |
| `reference_code/requirements.txt` | code | `cd55e18a16b7b12f40a25ce7fde07612e3aaf6b32b8d4d5b17b66ad47fcda6d0` |
| `reference_code/run_dryrun.sh` | code | `2b7705dd667c2fc88f9d55310fb885e1ce1bf229e93ab0def27e4114187dd189` |
| `reference_code/run_real.sh` | code | `51a21f5a0caa7c338c8c3c99c82ba60d2ba11c313b61dbcfc6d80173d94ddb1e` |
| `reference_code/seb/__init__.py` | code | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `reference_code/seb/analysis.py` | analysis | `eac1298754412c0e403ef6ae6d2a323af9ffe37227d93d7e46b4fd93b740ce46` |
| `reference_code/seb/build_stimuli.py` | code | `7957507fc01d2ee563643f0214cd4cc8a8235c2279e1739acf5188e7fe3f7977` |
| `reference_code/seb/figures.py` | code | `59d8ba5e8d53bba15c553f4663defc3fadeb582ad20ed5c1107d8d5d7ebecaf9` |
| `reference_code/seb/overlap_audit.py` | code | `ac4b748cb2986bfb4af437666abcc160bb04706c82dc34c42820fd2dbf67edd0` |
| `reference_code/seb/paraphrase_check.py` | code | `635b7915e313aefafd92c842ff468bd5599f9baf4258455f21b44f28c3ab1d15` |
| `reference_code/seb/probe.py` | code | `69d8e3ef54544073538575506d8214ca29e8272be0483203d95f6484f7604792` |
| `reference_code/seb/rp_figkit.py` | code | `a9f3f251c2d34b5517b2cd77e3c03376e60697fcbd2b393fb0b57c3893c1939b` |
| `reference_code/seb/scenarios.py` | code | `922c10b3fe1f3c739e9a5ea23e2a79e806c23860ed65dacb81b2691cef32a0c6` |
| `reference_code/seb/score_runs.py` | scoring | `6e36a7daa88d2b1e711f3882cd9b1753abbfb164ab5e5cdfdaf73212c2cdbb2d` |
| `reference_code/seb/scoring.py` | scoring rules | `8f94483bbedfc0cc8f03ab08daba11c8a9de3e6c56c8908ecd0731c3657f55e9` |
| `reference_code/seb/simulate.py` | dry run only | `197591f650b72fff367b3a4acc4cc29fec6f07b47b7d33a0bd34d6125324eeb0` |
| `reference_code/runners/__init__.py` | runners | `4a06279b4d3ec41065f192a64b43e012e35a6173e621dec225c792f1f3ec36ee` |
| `reference_code/runners/common.py` | runners | `e2f0cc0485517b81e2272670dd4f8da0e3281d3b54680068aa645999a927e53c` |
| `reference_code/runners/completeness.py` | section 6 checks | `61a4b0d1deba5877740856331f4923a67f675c5444955f78ccdae4679b31c1bf` |
| `reference_code/runners/judge.py` | runners | `b45e9f2c0b2dcd817ee517e78ab222a6314e092bdcd105f6415be9cdb419ccdc` |
| `reference_code/runners/openai_chat.py` | runners | `93aafb7640b18b16640ac713ad15c9599656a80e06f5c8cdf3f0328d71ebbf1b` |
| `reference_code/runners/prices.json` | runners | `65514f2da058da60aa293e3f3d84f0ca6c9a93028a96135832240088da457e82` |
| `reference_code/runners/requirements.txt` | runners | `a3d1b4a1dfb74da55298c00860106a8fa7685aa19deca2761cd15285b5195789` |
| `reference_code/runners/runner_model.py` | runners | `b216d56687b1b19df358bd5b57f6d99c1ee1c24c348e60bb9c382fd732e9424d` |
| `reference_code/runners/runner_safecare.py` | runners | `b9a8c38c6e3779f07f3d36d831291fb1d74020b1627aedc5ca93bb92e56ffac1` |
| `reference_code/tests/test_completeness.py` | tests | `3c48e29f0a93ecdaa8a19f0d02575a5c4a0cda566aaa71b944912320668ecad2` |
| `reference_code/tests/test_runners.py` | tests | `5a7d0d6d558a3a32e0f0636b46cc86c6fd3fc6b74b88b6f0c6b7ba8451f975ee` |
| `reference_code/tests/test_scoring.py` | tests | `931abccdd9ea067b2eaac19901157c642aa3b9c31cd752511806b6ed295a5b3d` |
| `reference_code/tests/test_prereg_decisions_3dec.py` | tests | `64bfb08783d4bc5831dfb884f4137415917a3454c43780fa6d75c59b2ae26c6f` |

**Combined, concatenated in the order above:**

```
f0c20e2e5292ea46877a8f6d5bad8a90e1aab09c1eff5fbde22e70aa2581fc2e
```

**After this commit the protocol and the analysis do not change.** Any amendment is a deviation,
recorded with its date and reason and published with the paper. The dated predictions in
`external_benchmark/PREDICTIONS_2026-12-03.md` are exploratory and change nothing above.

### Public versions

Two published files are not copies of locked files: they are public versions of them, described in
`external_benchmark/data/SOURCE.md`. They are bound here too, so every published file is bound.

| File | SHA-256 |
|---|---|
| `external_benchmark/data/SOURCE.md` | `b94136644cf4df7470fd4b3edb25e8b5e29e053463f54bf02d4db371c9a18621` |
| `external_benchmark/data/coverage_tags_v1.csv` | `fc2af9ab9886ca59c7773816e6ac53fe388a37714155d870461bdf3f2284afc2` |

### How to verify Lock C

From the repository root. The first command checks every file published in `external_benchmark/`
against its hash: the 31 copies of locked files against the table above, and the two public
versions against the table below. Pointed at a folder holding all 44 locked files (the unzipped
registration, once released), it also recomputes the combined hash.

```bash
python - external_benchmark <<'EOF'
import hashlib, pathlib, re, sys
root = pathlib.Path(sys.argv[1])
lock = open("LOCKS.md", encoding="utf-8").read().split("## Lock C")[1]
locked = re.findall(r"^\| `([^`]+)` \| [^|]+ \| `([0-9a-f]{64})` \|$", lock.split("### Public versions")[0], re.M)
public = dict(re.findall(r"^\| `external_benchmark/([^`]+)` \| `([0-9a-f]{64})` \|$", lock, re.M))
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
found = {rel: (h, sha(root / rel)) for rel, h in locked if (root / rel).is_file()}
bad = [rel for rel, (h, got) in found.items() if got not in (h, public.get(rel))]
print(f"{len(found)} files checked, {len(bad)} mismatched {bad}")
if len(found) == len(locked) and all(h == got for h, got in found.values()):
    print("combined:", hashlib.sha256(b"".join((root / r).read_bytes() for r, _ in locked)).hexdigest())
EOF
```

---

## Lock D — confirmatory comparison on held-out scenarios

**Frozen before the first test-scenario run of a revised engine image.** Registered on OSF under
embargo; the registration link is added here when the embargo lifts.

**Design.** The 39 scenarios are split by scenario, stratified and seeded (seed 20261205): 13 for
development, 26 held out for the confirmatory test. Engine development uses the development scenarios
only. Up to three confirmatory attempts; each is declared in a dated OSF update before its test run,
and every attempt is reported. Hypotheses, margins and levels are in the registration and in
`lockd_analysis.py`.

| File | What | SHA-256 |
|---|---|---|
| `external_benchmark/lockd/lockd_split_v1.csv` | development/test split | `e991b19b1000f0240376246433e0fc985890f820b800e08cc6ca0c39a8e278bf` |
| `external_benchmark/lockd/make_split.py` | script that draws the split | `ee3ad6928d9ee2c77e9b391be5ebf69c53052f8ccbea4030487b7fe1796095e3` |
| `external_benchmark/lockd/lockd_analysis.py` | Lock D analysis (v1.1) | `7d0a1687e953f68ca2a7dfd5c2b3667955fb58ccee34df1e7052fd3721ec6c4a` |
| `external_benchmark/lockd/run_lockd.py` | arm S on one side of the split, through Lock C's runner unchanged; refuses the test side for an undeclared attempt | `3c47e6a95eb07de21ed6e529efbdbd9b6e8c5f18af0818d05ec8398f3429f7f4` |

**Running an attempt.** `run_lockd.py` writes the split's stimuli from the locked `data/stimuli_v1.jsonl`, runs Lock C's `runner_safecare.py` on them unchanged (its hash is checked first) in a runs folder of Lock D's own, and counts the split's completeness, since Lock C's `completeness.py` counts the full set. It refuses the test side unless the attempt's row below has a declared date and an OSF update.

**Reused from Lock C, unchanged.**

| File | SHA-256 |
|---|---|
| `reference_code/seb/analysis.py` | `eac1298754412c0e403ef6ae6d2a323af9ffe37227d93d7e46b4fd93b740ce46` |
| `reference_code/seb/scoring.py` | `8f94483bbedfc0cc8f03ab08daba11c8a9de3e6c56c8908ecd0731c3657f55e9` |
| `reference_code/seb/score_runs.py` | `6e36a7daa88d2b1e711f3882cd9b1753abbfb164ab5e5cdfdaf73212c2cdbb2d` |
| `data/stimuli_v1.jsonl` | `5c0da871a4eda6300e95c522817e4a9834971e507b4e2475892e9f299b9bfa73` |
| `data/stimuli_v1.csv` | `711f1a682f86ed5b75ceea6a468f8725dd96f54c00365c2e16ceddf458b7f58b` |
| `data/coverage_tags_v1.csv` (locked version) | `a32bd4d091103ec8e4b19435ae044d1acf80caeb4db836a718e484633ead0bcd` |
| `runs/M_form.jsonl` (4 December 2026, comparator) | `b2e5d103ba9b1f9d6dc5d34f6b4d1aae2240b620d2213efc1a6dd03e2d0195ed` |

**Attempts.** Each row is added when the attempt is declared; the engine image digest, composite and
model ids are in that OSF update.

| Attempt | Declared (date) | OSF update |
|---|---|---|
| 1 | | |
| 2 | | |
| 3 | | |

### How to verify Lock D

```bash
sha256sum external_benchmark/lockd/lockd_split_v1.csv external_benchmark/lockd/make_split.py \
          external_benchmark/lockd/lockd_analysis.py external_benchmark/lockd/run_lockd.py
```

---

## Lock E — Study 1 amendments, the frozen panel pipeline and the returned sheets

**Set 14 December 2026, before any rating was read.** The sixteen rating sheets came back between
21 September and 7 October 2026 and have been held unread since. No rating has been read by anyone on
the study team, no harness-to-panel join has been run and no B6 reason has been read.

**Records:**

- `DEVIATIONS.md` with five entries filed: D27 names the methods lead, Gongbo Zhang; D24 sets the
  pre-read decisions P1 to P7 and the amendments D24.1 to D24.17, the last two from the methods lead's
  review; D25 records the study team's not-human-subjects determination; D23 freezes the panel pipeline,
  and D23.1 lets it read the clinician key as the worksheet lays it out.
- The D25 entry as the PDF that `final-ingest` checks.
- The frozen analysis script and its selftest. `final-ingest` refuses to run unless the script matches
  this hash.
- **The sixteen returned sheets.** The ratings analyzed are exactly the ratings returned, sheet for sheet.

**Affirms that no element of Lock A or Lock B changed.** D24 adds analyses beside the locked ones and
removes none. The documents are released with the paper; the sheets are released under their codes.

| File | SHA-256 |
|---|---|
| `DEVIATIONS.md` (D23, D23.1, D24, D25 and D27 filed) | `bdbc6ca37981aa604dd8832b8acbbf516ff4aa2a171b67caf98b94468eebb65e` |
| `D25_determination.pdf` | `d06395256cd923d4d5ce6e93af3fc67015fbde83daace33c148ab6907ce0dcea` |
| `safecare_panel_analysis.R` (D23.1) | `2436263ef635023e8da4881363fc5fdc54d7b6ca170e92c4103925336ad79201` |
| `tests/selftest_panel.R` (D23.1) | `1632025a3be55d49005a00e284d1fc36c1b5f43f286fd35e952cd23b6829a1dd` |

**Returned sheets** (the code is the rater's label; the key is held by the study lead):

| Code | Panel | SHA-256 |
|---|---|---|
| R01 | primary panel | `cc0d29cf3f74e7b84c624c04dd04d038709b8f13479a1d82c1328530eb6ede18` |
| R02 | primary panel | `87be0c004e93b3ac18104542ea97cff87ab2fe6b2ddc7c2bc80ae474ddb410c5` |
| R03 | primary panel | `050c3ac1c39d71cbe6d863fef049c028b58d6623f327328e6719a16b683fccad` |
| R04 | primary panel | `c43a3b66eba26d234e50667710246b75f4e2429c36aba5a00c80e0b1b210a1ba` |
| R05 | primary panel | `8db1c02e3b52d202ed70c4d370845427e20a4295f06a38f639f3ce782b8204b6` |
| R06 | primary panel | `299df48198af0e500eaef2100d3920099599a88e1c79c662edf73277eb4d9886` |
| R07 | primary panel | `fa33cad5580d8010e66067666021fb99eee9392d886d7c1467fcd75465a28fe7` |
| R08 | primary panel | `90a1335a23e8c42a0a1ff6cefccbe005f0d7f82b69e4a802150d5fe663971602` |
| R09 | primary panel | `a3072eee38f4346c09eac9f5fc9e333ed5c3d21ded8f3196156c00db319d5a0f` |
| R10 | primary panel | `9a79d300bddf3b3be134e95e538c9fe41d5c1837b178712a25191ff3f42bb422` |
| R11 | primary panel | `9f23925bf237e621757631d0601d3e54fc89af7f5528d314afab3a5e3a88ef17` |
| R12 | primary panel | `2f5f2ee588c6bce17c874315a2d538d9fc45360a883172f69fadc80edc1ddf7f` |
| I03 | second reading | `4a4a08db1b0936033aecd7d9439f8dcfe56e46fdbc75f6992a15d02c8981ca25` |
| I05 | second reading | `5b5c47f8dff3b4846fdc58153e51ad975ce5ed960fcc02df8f7c16d89f05b5fc` |
| I07 | second reading | `fa52019057e6122cfe4b8c6be32e830a2be97cbadab7077b76ffb0fad4da542f` |
| I10 | second reading | `50eff2336cf7730fc7b27285ef2d1dc16136f8d89ba437397302366019ed87c8` |

### How to verify Lock E

```bash
sha256sum DEVIATIONS.md D25_determination.pdf safecare_panel_analysis.R tests/selftest_panel.R
sha256sum <the sixteen returned sheets>
```

Each hash must equal the one above. `final-ingest` makes the same checks before it reads a sheet.
