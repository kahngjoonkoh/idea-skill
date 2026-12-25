# Research idea rubric

The score, out of 24, measures whether an idea is good research: a question, an expectation that
could be wrong, and a design that can tell it from its rival. Whether the project is easy is
recorded next to the score and never added to it.

## Research screen (pass or fail)

| # | Item | Passes when | Typical failure |
|---|---|---|---|
| R1 | A question | It asks why or how something happens, or whether one thing causes another. | "No study has done X" with no question behind it; a league table |
| R2 | A hypothesis that could be wrong | It names a result that would contradict the hypothesis, and that result is plausible. | Any outcome would be reported as a success |
| R3 | The finding outlives the tools | Swap the model, simulator or benchmark version and the finding would still be cited. | A table that is stale at the next release |
| R4 | Checkable | Every measure has a stated rule, or a judge whose agreement with people is measured before the main run. | The key measure is an unvalidated judge score |

## Criteria (0 to 3 each, maximum 24)

A level is earned only if the text says what that level requires.

**1. Sharpness of the question**
0: a topic or a gap, no question. 1: a question, but any result answers it. 2: a stated hypothesis and a result that would contradict it. 3: two or more named explanations that predict different results on a stated measure, so the study decides between them.

**2. Depth of explanation**
0: describes what happens. 1: shows two measured things go together, changing neither. 2: changes one thing and holds the rest fixed, so the result supports a causal statement. 3: the change is made to the proposed mechanism itself, and a second, independent test of the same mechanism is planned.

**3. Grounding of the hypothesis**
0: no reason given. 1: an intuition. 2: follows from a cited finding or a stated property of the system. 3: follows from a cited finding and a stated mechanism, and names what in earlier work looks inconsistent with it.

**4. Generality**
0: true of one system at one setting. 1: one kind of system, no argument that it carries further. 2: two or more kinds of system, or one with a stated argument for why the cause is shared. 3: states a condition where the finding should hold and one where it should not, and tests both.

**5. Novelty, as checked**
0: a published paper already answers the question. 1: earlier work answers most of it; what is left is a variation. 2: the core question is unanswered after two separate searches, but a listed paper answers part of it or shows the same in a neighbouring case. 3: two separate searches found nothing that answers even part of it. "No one has applied method M to system X" scores 1 unless the answer is expected to differ for X.

**6. Significance**
0: nobody would change what they do. 1: a few specialists would. 2: people who build or study these systems would change a named choice. 3: it bears on an open disagreement in the field, or changes how a class of earlier results should be read, and the text names it.

**7. Rigour of the design**
0: no control; the main confound is not named. 1: the confound is named, with no plan to remove it. 2: a control for it, repeat runs, and the run-to-run spread measured before any effect is claimed. 3: as 2, and the deciding comparison and sample size are fixed before the main run, and every measuring tool has a positive and a negative control.

**8. Informative either way**
0: only one outcome is publishable. 1: the other outcome is a workshop note. 2: both are publishable, one clearly weaker. 3: each outcome rules out a named explanation, so each is a finding.

Reading the total: 19 to 24, strong. 14 to 18, good but smaller: a real question, with something that holds it back. 13 or less, not ready: reshape before spending time on it.

## Viability (recorded, not added)

Each line is pass, conditional (name the one cheap check that would settle it) or fail.

| # | Item | Passes when |
|---|---|---|
| V1 | Access | Every model, dataset and simulator named has a working route on the stated hardware. |
| V2 | Pilot | A test of two weeks or less could kill the idea, with the stopping result written down first. |
| V3 | Time | The smallest publishable version fits, with half as much again as margin. |
| V4 | Cost | It fits the stated budget; the estimate and its basis are given. |
| V5 | Cuttable | One part can be dropped and the central comparison still stands. |
| V6 | Scoop risk | Low, medium or high, naming the kind of group that could do it first. High is not a fail; it argues for the smallest version first. |
