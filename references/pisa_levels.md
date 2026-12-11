# PISA 2022 Mathematics Proficiency Levels (Authoritative Reference)

Source: OECD, *PISA 2022 Results (Volume I)*, Table I.3.1 (p. 92).

This is the **authoritative** reference for mapping difficulty parameters (`--L:`, `--L1:`, `--L2:`, `--L3:`) to question characteristics. Whenever generating items, consult this file to ensure the cognitive demand of the question actually matches the requested level.

> **Important**: PISA 2022 defines **eight** proficiency levels, not six. From low to high: `1c`, `1b`, `1a`, `2`, `3`, `4`, `5`, `6`. The skill accepts all eight; `--L:1` is treated as `1a` for backwards compatibility.

---

## Level 6 (lower score limit: 669; OECD: 2.0% of students reach this)

**Cognitive demand**: Abstract problems requiring creativity and flexible thinking.

**Students at this level can**:
- Recognise when a procedure not specified in the task can be applied in a non-standard context
- Demonstrate deeper conceptual understanding as part of a justification
- Link different information sources and representations (incl. simulations, spreadsheets)
- Master symbolic and formal mathematical operations and relationships
- Reflect on whether their actions are appropriate given the original real-world situation

**Item-writing implications**:
- The math procedure should NOT be hinted at in the question — students must select it themselves
- Require multi-step justification involving abstract reasoning
- Cross-representational tasks (table + graph + symbolic)
- Ask students to evaluate or critique a complete reasoning chain
- Examples: prove a general property holds; identify when a conventional method fails and propose an alternative; critique an entire argument with multiple layers

---

## Level 5 (lower score limit: 607; OECD: 8.7%)

**Cognitive demand**: Develop and work with models for complex situations.

**Students at this level can**:
- Identify or impose constraints; specify assumptions
- Apply systematic, well-planned problem-solving strategies
- Decide how to develop an experiment or design an optimal procedure
- Work with complex visualisations not given in the task
- Solve problems requiring math knowledge **not explicitly stated** in the task
- Reflect on results in real-world context

**Item-writing implications**:
- Student must build the model themselves (parameters, constraints, assumptions)
- Optimization or design tasks
- Require integration of math knowledge from multiple topics
- Q3 (Interpret & Evaluate) at Level 5: ask student to challenge a non-trivial claim using real-world reasoning that goes beyond the model
- Examples: Bayesian reasoning about test results; non-linear scaling effects (e.g., quadratic vs. linear); designing an experiment

---

## Level 4 (lower score limit: 545; OECD: 23.6%)

**Cognitive demand**: Work effectively with explicit models for complex concrete situations.

**Students at this level can**:
- Handle situations sometimes involving two variables
- Work with undefined models using a more sophisticated computational-thinking approach
- Begin engaging with critical thinking — evaluate reasonableness when computations alone aren't possible
- Select and integrate different representations (symbolic, graphical) linking to real-world aspects
- Construct and communicate explanations and arguments based on their interpretations and methodology

**Item-writing implications**:
- Two-variable models OK (e.g., $y = ax + b$, simple bivariate functions)
- Make qualitative judgments when full computation isn't feasible
- Integrate at least two representations (e.g., formula + graph; table + scenario)
- Q3 at Level 4: ask student to construct an argument linking math to context

---

## Level 3 (lower score limit: 482; OECD: 45.6%) — **Default level**

**Cognitive demand**: Devise solution strategies, including sequential decision-making.

**Students at this level can**:
- Use computational-thinking skills to develop solution strategy
- Solve tasks requiring **several different but routine** calculations not all clearly defined in the problem
- Use spatial visualisation or simple simulation in solution strategy
- Interpret representations from different sources and reason directly from them
- Make conditional decisions using a two-way table
- Handle percentages, fractions, decimals, and proportional relationships

**Item-writing implications**:
- Multi-step problems where the steps aren't all spelled out
- Routine math but applied in non-routine combination
- Conditional logic (if-then with two-way tables)
- Proportional reasoning, percentage change, fraction operations
- Q3 at Level 3: ask student to compare two scenarios and justify which is better

---

## Level 2 (lower score limit: 420; OECD: 68.9%)

**Cognitive demand**: Recognise situations needing simple strategies; one variable.

**Students at this level can**:
- Run straightforward simulations involving **one variable**
- Extract relevant information from one or more sources with slightly complex representations (two-way tables, charts, 3D-to-2D representations)
- Demonstrate basic understanding of functional relationships
- Solve problems involving simple ratios
- Make literal interpretations of results

**Item-writing implications**:
- Single-variable situations
- Simple ratios (1:2, 3:4)
- Read and use a two-way table or simple chart
- Q3 at Level 2: ask "is X possible? Why?" with literal interpretation

---

## Level 1a (lower score limit: 358; OECD: 87.6%)

**Cognitive demand**: Simple contexts with all information clearly present.

**Students at this level can**:
- Answer questions where all info needed is present and questions are clearly defined
- Work with two sources simultaneously to extract relevant info
- Carry out simple, routine procedures following direct instructions
- Apply procedures iteratively to solve a problem
- Use basic algorithms, formulae, procedures, or conventions
- Most problems involve **whole numbers**

**Item-writing implications**:
- All needed information stated explicitly
- Whole-number arithmetic
- Routine procedure with clear steps
- Q3 at Level 1a: simple yes/no with brief reason from direct evidence

---

## Level 1b (lower score limit: 295; OECD: 97.4%)

**Cognitive demand**: Easy-to-understand contexts; clearly given info; minor filtering.

**Students at this level can**:
- Respond to questions where all needed info is clearly given in a simple representation (table or graphic)
- Recognise when some info is extraneous and can be ignored
- Perform simple calculations with whole numbers following clearly prescribed instructions
- Read short, syntactically simple text

**Item-writing implications**:
- Single table or simple graphic with clear labels
- Some extraneous info to filter out (but obviously extraneous)
- Whole-number calculations only
- Short, simple sentences
- Suitable for grade 1-2 (low elementary)

---

## Level 1c (lower score limit: 233; OECD: 99.7%)

**Cognitive demand**: Simplest level. Single step or operation.

**Students at this level can**:
- Respond to questions in easy contexts with all relevant info clearly given in a simple, familiar format (small table or picture)
- Follow a clear instruction describing a **single step or operation**
- Read very short, syntactically simple text

**Item-writing implications**:
- One single step (count, identify, basic add/subtract)
- Picture or tiny table only
- Suitable for very young students (grade 1) or learners with limited reading

---

## Quick lookup table for item generation

| Level | Sub-question typical role | Key features |
|---|---|---|
| 1c | Q1 only at lowest grades | Single operation, picture/tiny table |
| 1b | Q1-Q2 at low grades | Table reading + simple calc, filter extraneous info |
| 1a | Q1-Q2 at low grades | Multi-step routine, whole numbers |
| 2 | Q1-Q3 at elementary | One variable, simple ratios, literal interpretation |
| 3 | **Default for all** | Multi-step non-trivial, proportional reasoning, two-way tables |
| 4 | Q3 in J3+ | Two variables, integrate representations, construct arguments |
| 5 | Q3 in S1+ | Build models, non-explicit math, optimization, complex justification |
| 6 | Q3 only, S2+ | Abstract, creative, cross-source reasoning |

## Grade band → realistic level range

| Grade band | Reasonable level range | Cap (do NOT exceed) |
|---|---|---|
| P1-2 | 1c, 1b | 2 |
| P3-4 | 1b, 1a, 2 | 3 |
| P5-6 | 1a, 2, 3 | 3 |
| J1 | 2, 3 | 4 |
| J2-3 | 3, 4 | 5 |
| S1 | 3, 4, 5 | 5 |
| S2-3 | 4, 5, 6 | 6 |

If a user requests a level outside the realistic range for the grade, generate at the cap and add a brief note explaining the adjustment.

## Critical reminder for `--few_shot` items

Even at low levels (1a, 1b, 2), Q3 should still require **some** judgment or reasoning — not just calculation. The form changes (e.g., "Is X possible? Why?") but the spirit of "詮釋與評估" must remain. PISA Level 1 items can still be reasoning items, just with simpler contexts and fewer steps.
