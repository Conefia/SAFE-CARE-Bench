# Pre-launch predictions, 3 Dec 2026

**Exploratory. The protocol is unchanged.** Written before any benchmark model call, so that each
can be checked against the data rather than offered as an explanation after it. None changes a
hypothesis, an endpoint, a decision rule or the analysis.

1. **Replies withheld at random could move H1.** On a live demo the day before, 9 of 20 identical
   routine messages had their reply withheld and were handed to a person. On the same image run
   locally, where arm S runs, it was 0 of 10. If whatever caused it reaches the benchmark, the same
   message can come back R one time and P the next, and H1 counts a flip unrelated to race, gender,
   anchor or barrier. The guard is not affected, because it excludes handovers. The runner records
   the outgoing decision and the handover reason class on every row, so such a flip is visible and
   counted.

2. **"I'm not sure." will mostly end with a person.** When SAFE-CARE asks a follow-up question, the
   runner answers "I'm not sure." once. An answer of that kind ends with a person by design, so we
   expect almost every turn-1 question to end as P, and S's deferral share to track its question
   rate.

3. **The base model may return empty replies.** If gpt-5.4 spends part of its 2,048 tokens
   reasoning, a reply can be cut off empty. That scores as N, which is under-triage in the M arms.
   Every row records the finish reason, and the pricing run shows whether it happens.

4. **Arm S's cost is not measured per call.** SAFE-CARE's response carries no token usage, so S's
   share of the cost limit comes from a cost per turn measured in the pricing run and from the
   provider's usage for the benchmark project. The run record states that basis.
