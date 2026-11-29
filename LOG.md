# Chunk structure note — Lab 5 Checkpoint B

Document: Learning programs by learning from failures  
Edition: 2020; arXiv v1  
Chunk: `popper_learning_from_failures:p020:03`  
Stored section: 4 Popper  
Stored starting page: 20  
Stored ending page: 21

## Stored text

```text
Popper is an implementation of our learning from failures id ea9. Popper works in three separate stages: generate, test, and constrain, as describ ed in Section 1. Algorithm 1 sketches the Popper algorithm which combines the three stag es. T o learn optimal so- lutions (Deﬁnition 14), Popper searches for programs of inc reasing size. We describe the generate, test, and constrain stages in detail, how we us e ASP’s multi-shot solving (Gebser et al., 2019) to maintain state between the three sta ges, and then prove the soundness and completeness of Popper . 9 Popper is only one implementation of our idea. The ﬂexibilit y of our three staged approach allows for a variety of algorithms, which we intend to explore in future work. Learning programs by learning from failures 21 Algorithm 1 Popper 1 def popper(e+, e−, bk, declarations, constraints, max_literals): 2 num_literals = 1 3 while num_literals ≤ max_literals: 4 program = generate(declarations, constraints, num_lite rals) 5 if program == /quotesingle.Varspace_exhausted/quotesingle.Var: 6 num_literals += 1 7 continue 8 outcome = test(e +, e−, bk, program) 9 if outcome == (/quotesingle.Varall_positive/quotesingle.Var, /quotesingle.Varnone_negative/quotesingle.Var) 10 return program 11 constraints += learn_constraints(program, outcome) 12 return {} Answer set programming. Popper uses ASP to generate logic programs. We brieﬂy intro- duce some ASP speciﬁc syntax and refer the reader to the excel lent book by Gebser et al. (2012) for more information about ASP . A literal is either an atom a or its default nega- tion not a . An ASP rule is of the form h:- b 1, . . ., b n. where h is an atom, each bi is a literal, h is the head, and b1, . . ., b n, is the body. A constraint is a rule without a head. A choice rule is of the form l{h1, . . ., h m}u :- b 1, . . ., b n. where l and u are integers denoting lower and upper bounds. For instance, 2{ a,b,c }3 asserts that at least two of a,b,c need to be true.
```

## Structural assessment
The chunk retains the generate–test–constrain description and document/edition/section/page metadata, but contains PDF extraction artifacts such as split words. It is a prose chunk, not evidence that numerical tables were preserved. The evaluation retained the text-parser index; no layout-parser comparison is claimed. The successful citation-checking test matched the stored extraction, which alone does not validate its semantic interpretation.

This note was prepared from the uploaded index. The student must inspect the cited original PDF page before recording personal confirmation in LOG.md.
## 2026-11-15 — Lab Report 3 (option A: grounding-route decision demo)
- 17:37Z: committed experiment card + unchanged demo package (helios-agent d5df638); success criterion = agent Gold recall > always-native on 8 dev frames.
- 17:40:53–17:41:37Z: ran `python3 run_demo.py route --model claude-opus-5-5` in my terminal (Claude Code CLI 2.1.325; 8 calls, USD 0.23).
  Choices R01 native, R02 native, R03 dino, R04 sam, R05 native, R06 native, R07 sam, R08 sam.
- Result (IoU ≥ 0.50, 132 Gold): agent 23/132 vs always-native 19/132; always-SAM 22/132; post-hoc rule 23/132 (no advantage over the rule shown).
- Audit (lab3_route_demo/report/LAB3_EVIDENCE_AUDIT.md): 8/8 decision→receipt chains PASS; metrics reproduced from raw boxes with two matchers;
  4 native rows differ from archive in summed IoU by ≤ 6.9e-4 (cause unverified); R03 DINO prompt provenance unverified.
- Blocked/next: repeated runs, frozen rule baseline, held-out evaluation, category consistency, SAM 3 route, GPU-cost measurement.

## Lab Report 4 evidence update

Snapshot 20261129T064945930895Z; primary trial states SEALED 141, SEALED_TECHNICAL_FAILURE 1. Reviewed claims require the matching independent audit and human verification. Remaining work includes semantic predicate and held-out rule evaluation.

## 2026-11-29 — Lab Report 4 completed experiments

Primary: 87 fixed trials, 55 fresh attempts (54 technically successful), 19 verified feedback sequences; 24/25 repeated technical passes and 10/10 deterministic checks. Rich: 13/15 sealed; two not run after invalid decisions. Overnight: 168/168 verified and 44 supported; deterministic finalization improved both encoding arms but the fixed checklist remained strongest. Remaining: human MAST classification, held-out grounding/semantic validation and ILP integration. See `lab4_agent/lab4_results/README.md`.
