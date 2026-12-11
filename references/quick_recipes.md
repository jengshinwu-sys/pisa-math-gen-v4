# Quick Recipes: Reference Examples (5-Question Structure)

These structural templates show how to assemble a complete `/pisa_math_gen` output. Use them as warm-start references when generating a new item.

## Structure recap

Every item has **exactly four sub-questions** derived from PISA 2022's three official mathematical processes:

| Sub-question | PISA Process | Cognitive focus |
|---|---|---|
| Q1 形成 (Formulate) | Process 1 — Formulating | Build a math model |
| Q2 運用 (Employ — multi-step) | Process 2 — Employing (multi-step variant) | Chain 2+ reasoning steps |
| Q3 詮釋 (Interpret) | Process 3 — Interpreting/Evaluating (interpret half) | Translate result to context |
| Q4 評估 (Evaluate) | Process 3 — Interpreting/Evaluating (evaluate half) | Judge a claim or strategy |

**Note**: PISA officially defines three processes; the Q3/Q4 split is this skill's classroom-assessment refinement (see `pisa_processes.md` Section B). The OECD framework treats Interpreting/Evaluating as one combined category. 運用只出一題，且必須是多步的——v1 的單步運用題已移除。

## Five hard rules to follow

- **RULE A**: Scenario states facts only — no questions, prompts, or rhetorical questions
- **RULE B**: Each sub-question asks exactly ONE thing — no (a)(b)(c) splits
- **RULE C**: Always four sub-questions, one per slot above, in order
- **RULE D**: Information locality — scenario only contains data used by ≥2 sub-questions; single-use data goes in the relevant question
- **RULE D-2**: Answer relevance — every concept named in a question prompt must be load-bearing in the model answer
- **RULE E**: Item independence — Q2/Q3/Q4 each solvable standalone without depending on prior answers

---

## Recipe 1 — Junior high (J3) quadratic function, 4-question scenario shape

**Command**: `/pisa-math-gen-v4 F-9-1 --topic:老鼠藥影響猛禽生態 --auto_pick`

Pattern:
- Scenario describes a real-world model with **two co-varying quantities** that multiply, naturally yielding a quadratic
- Q1 produces $T(x) = x^2$ (or similar quadratic), and student identifies WHY it's quadratic
- Q2 multi-step using **compute-then-compare**: evaluate three candidate $x$ values against a threshold, pick the largest that still satisfies
- Q3 interprets the gap between two outputs using $k$ vs $k^2$ comparison (no policy/ethics — stays mathematical)
- Q4 evaluates a person's claim that uses linear thinking to estimate a quadratic effect, refuted with calculation

This pattern works whenever the curriculum content involves a quadratic relationship from F or N domain.

---

## Recipe 2 — Junior high (J3) probability with empirical data

**Command**: `/pisa-math-gen-v4 D-9-3 --topic:AI文字接龍 --auto_pick`

Pattern:
- Scenario contrasts a symmetric situation (公平模式) vs an asymmetric one (真實 AI 模式) with a probability table
- Q1 is multiple-choice with misconception-based distractors (because the open form "$P = 1/n$" would be trivial for J3)
- Q2 multi-step using **complement reasoning**: $P(\text{at least one}) = 1 - P(\text{none})^n$
- Q3 interprets a probability value as an expected count in a hypothetical run (e.g., expected number in 20 trials)
- Q4 evaluates a claim about "experiment must equal theory" using empirical vs theoretical comparison (introduced in Q4's body)

This pattern works for D (data and probability) topics whenever empirical data can support claim evaluation.

---

## Recipe 3 — Junior high (J2) coordinate geometry with diagram

**Command**: `/pisa-math-gen-v4 G-8-1 --topic:定向越野 --auto_pick`

Pattern:
- Scenario describes a real activity (orienteering, navigation, mapping) on a coordinate plane
- **Includes a `geometry` fenced block** in the scenario showing the point configuration (auto-triggered by `--C:G-...`)
- Q1 produces the distance formula $\sqrt{(x_1-x_2)^2 + (y_1-y_2)^2}$
- Q2 multi-step using **decompose-then-combine**: sum three segment distances, convert units
- Q3 interprets a derived total (e.g., time at given pace) in the activity's context
- Q4 evaluates a "greedy heuristic" claim, **introduces a new point D**, and **includes its own `geometry` block** showing the updated 4-point configuration

This pattern works for G (coordinate geometry) topics. The Q4 secondary diagram is important whenever Q4 introduces new geometric elements.

---

## Difficulty progression

When `--L:` is set without per-question overrides:

| Sub-question | Level relative to base |
|---|---|
| Q1 形成 | base |
| Q2 運用（多步） | **base + 1** (always, by rule) |
| Q3 詮釋 | base + 1 |
| Q4 評估 | base + 1 or base + 2 (highest, capped by grade band) |

For example, `--L:3` typically yields Q1=3, Q2=4, Q3=4, Q4=5.

## Common mistakes to avoid

- ❌ Putting a question at the end of the scenario block ("這兩種情境有什麼不同?") — RULE A violation
- ❌ Combining Q3 + Q4 into one "詮釋與評估" question — RULE C violation
- ❌ Using (a)(b)(c) sub-parts in any single question — RULE B violation
- ❌ Making Q2 a single harder calculation (e.g., decimals instead of integers); Q2 must chain 2+ distinct operation types
- ❌ Writing 「步驟 1...步驟 2...步驟 3」 inside the Q2 prompt — that's scaffolding, only allowed in the answer/rubric
- ❌ Making Q3 a policy/ethics/psychology question — Q3 must stay mathematical (use `pisa_processes.md` activity list to verify)
- ❌ Making Q4 only ask for yes/no without justification — Q4 always requires reasoning with data
- ❌ Q3/Q4 written so they depend on Q2's specific number (e.g., "用第二題的答案計算...") — RULE E violation; use different parameters or restate values as givens

## Q4 evaluation templates (use one)

- **Template A** (claim evaluation): "〇〇 says X. Is this correct? Use the math to justify."
- **Template B** (strategy comparison): "Compare strategies A and B and justify which is better."
- **Template C** (counterexample): "〇〇 claims [universal statement]. Find a counterexample, OR prove it always holds."
- **Template D** (real-world limitation): "The math says [result]. Name one real-world factor that could make this prediction inaccurate, and explain how."
- **Template E** (policy/decision with math evidence): "Based on the calculation, what would you recommend? Justify with the data." (Note: the recommendation must follow from the math, not from external values — otherwise Q4 has crossed over.)
