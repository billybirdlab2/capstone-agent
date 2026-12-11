# Agent limits

**Task and intended user.** The system helps a researcher investigate archived visual evidence. In grounding it selects one complete saved box set for an image. In tracking it chooses saved records and reports whether observations support a fixed tracking answer. Industrial worker–vehicle safety research motivates these tasks.

**Information available.** Grounding decisions use source availability, eligibility and candidate counts. Human-reviewed locations are reserved for independent scoring. Tracking decisions use numerical registration/mask summaries and qualification records. A registered identifier alone supplies no observed location when its frame has no visible mask.

**What success means.** Grounding counts one-to-one matches to reviewed objects at IoU ≥ 0.50, with category agreement measured separately. Tracking support requires the frozen reference answer and every record specified for that question. A valid action, safe stop and scientifically supported answer are distinct outcomes.

**Evaluation scope.** Results use 14 development frames with 205 reviewed object instances, five historical tracking questions, repeated architecture trials, designed controls, and a separate 20-trace human audit. Some records share the same scene. Four additional designed mechanisms test a conditional Python rule written after seeing them. These populations characterize the tested research configurations.

**Observed limits.** Most reviewed objects lacked a matched location. Claude sometimes requested useful alternatives, while explicit rules performed better on these known tasks. Many architecture attempts stopped on malformed responses or unavailable actions. Missing raw response text limits attribution of individual parsing failures. Held-out industrial performance and confidence calibration remain open.

**Permissions and stops.** Python permits only listed fixture reads, enforces two-inspection tracking budgets, and stops invalid actions. The optional provider adapter disables built-in tools and MCP and requires explicit fresh-run authorization. There is no actuator or operational safety control interface.

**Reproduction boundary.** The release recomputes numeric summaries, reruns saved decisions through the numerical tools, and tests scoring logic. Complete historical coordinates, source footage, and provider envelopes remain private. Fresh execution requires an authorized account, the exact historical model identity, and successful local guarded transport qualification.

**Next use.** A held-out comparison should test complete evidence gathering under matched budgets before using resulting trajectories to evaluate human-labeled worker–vehicle crossing intervals. Physical distances or speeds require time alignment and calibrated geometry. Any candidate safety rule requires expert review of its conditions, supporting examples and counterexamples.
