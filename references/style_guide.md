# Expert Item-Writing Style Guide

This document distills the v1 → v2 transformation patterns from expert reviews of PISA-style math literacy items. **When `--few_shot` is enabled, every generated item MUST follow these rules.**

## Three structural hard rules (apply to ALL items, regardless of flags)

These three rules apply to every item you generate, with or without `--few_shot`. Violating any of them is a quality failure.

### Rule 1 — Scenario states facts only, never asks questions

The 【情境描述】block describes the situation, provides data, and states rules. It must NOT contain any question, prompt, or rhetorical question. All questioning happens inside Q1-Q4.

❌ Forbidden in scenario:
- "請問哪一種比較划算？"
- "你會怎麼做？"
- "老師問全班：『這兩種情境有什麼不同？』" — even framed as dialogue, this leaks questions early
- Any rhetorical "...?" sentence

✅ Allowed in scenario:
- "某 AI 在生成下一個字時，根據以下機率分布隨機抽選"
- "已知當體內毒素達 4 毫克時，黑鳶會出現中毒症狀"
- "店家規定：消費滿 1,000 元贈送一張兌換券"

If a question naturally arises, move it down into Q1-Q4.

### Rule 2 — One sub-question = one focus

Each of Q1-Q4 asks exactly ONE thing. No (a)(b)(c). No "and", "並且", "再", "並請". If you want to test multiple things, split them across Q1-Q4 by their cognitive process category.

❌ Forbidden:
> 第二題：（a） 計算 T(1.5);(b) 計算 T(3);(c) 比較變化倍數。

✅ Required:
> 第二題：當用藥量 $x = 3$ 時，$T(x)$ 是 $x = 1.5$ 時的多少倍？請呈現計算過程。

### Rule 3 — Five sub-questions deriving from three PISA processes

PISA 2022 officially defines **three** mathematical processes: Formulating / Employing / Interpreting-and-Evaluating. This skill turns them into **four** sub-questions for classroom assessment — Interpreting-and-Evaluating is split in two, and Employing stays as a single multi-step question:

| Sub-question | Maps to PISA process | Cognitive task |
|---|---|---|
| **Q1 形成 (Formulate)** | Process 1 — Formulating | Build a math model from the situation |
| **Q2 運用 (Employ — multi-step)** | Process 2 — Employing (multi-step) | Chain 2+ reasoning steps |
| **Q3 詮釋 (Interpret)** | Process 3 — Interpreting/Evaluating (interpret half) | Translate result to real-world meaning |
| **Q4 評估 (Evaluate)** | Process 3 — Interpreting/Evaluating (evaluate half) | Judge a claim, compare options, or critique limitations |

The Q3/Q4 split is **this skill's design choice**, not official PISA structure — the OECD framework treats Interpreting-and-Evaluating as one process. We split it to give teachers cleaner diagnostic data: Q3 asks 「what does this mean」（translation）, Q4 asks 「is this valid」（judgment）.

**歷史說明（為什麼是四題不是五題）**：v1 曾把 Employing 拆成單步 Q2 與多步 Q3，全卷五題。**那個單步題已經移除**——它太容易退化成課本式計算，診斷價值低。現在運用題只有一題，而且**必須是多步的**（見 `pisa_processes.md` 的「Q2 的多步門檻」）。

Never collapse Q3+Q4 into one 「詮釋與評估」 question — you'd lose the split's diagnostic value (RULE C).

---

## The core transformation: from "calculation" to "literacy"

The expert revisions consistently moved items from this:
> Calculate X. Find Y. Fill in the blank.

To this:
> Person Z claims "X is true". Is Z's claim correct? Provide mathematical justification.

This isn't cosmetic — it forces students to **interpret, reason, and argue** rather than just compute.

---

## Part 1: Scenario (題幹) design rules

### ✅ DO: Provide concrete, structured information

| Weak (v1) | Strong (v2) |
|---|---|
| "Locations near a base station" | "Map with labeled points A-F; base station at center; signal radius 2 km" |
| "Breakfast promotion" | "Define '主打商品' = items whose cumulative sales (sorted descending) exceed 7/10 of total revenue" |
| "Pick a drink by lottery" | "Number drawn determines pick order; specify the rule" |

**Rule**: If a question requires students to apply a rule, the rule MUST be stated explicitly in the scenario.

### ✅ DO: Strip irrelevant data + put single-use data in the question (RULE D)

| Weak (v1) | Strong (v2) |
|---|---|
| "Nutrition + exercise calorie tables" (when only nutrition matters) | "Just the nutrition table + meal-pairing rules" |
| "Sailing trip + HSR + bus timetables" | "Just the sailing pricing + departure rules" |
| Scenario contains the agronomy claim "農會代表主張: ..." used only for Q4 | Scenario describes only the model; the claim moves into Q4's question body |
| Scenario contains BOTH the nominal probability table AND the empirical 1,000-trial table | Scenario contains only the nominal table (used by Q1-Q3); the empirical table belongs in Q4 |

**Two layers of the same rule**:

1. **Old rule** — If a data point doesn't feed into ANY sub-question, remove it.
2. **New rule (RULE D, mandatory)** — If a data point feeds into only ONE sub-question, MOVE it inside that question. The scenario should contain only data shared across multiple Q1-Q4 sub-questions, plus essential orientation context.

**Why**: PISA assesses math literacy, not reading endurance. A bloated scenario forces all students to read paragraphs of context — including data they won't need until Q4 — before they can even start Q1. This penalizes weaker readers without measuring math ability.

**Locality test for every line in the scenario**: ask "Does Q1 OR Q2 OR Q3 OR Q4 use this?" If the answer is "only Q3" or "only Q4", that line goes into Q3's or Q4's body, not the scenario.

### ✅ DO: Design scenarios that *invite* mathematical operations

If the scenario describes farmland with explicit dimensions and shapes, students are naturally led to compute area in multiple ways. If it shows two visually different bar charts of the same data, students are naturally led to compare and critique.

**Rule**: Choose scenarios where the math operation is *visible* in the setup, not bolted on by the question.

### ❌ DON'T: Vague or open-ended setups

- "Imagine going shopping..." (no specific numbers)
- "Consider any rectangle..." (no concrete dimensions)
- "Some students participated..." (no count)

---

## Part 2: Question (問題) design rules

### Question 1 — Formulate (形成)

**Goal**: Student translates the situation into a mathematical model.

✅ **Good prompts**:
- "請寫出函數 I(d) 表示 ..."
- "請列出一個不等式表示 ..."
- "請寫出 H、S、h₁、s₁ 之間的比例式"

❌ **Bad prompts**:
- "請計算總額" (this is Q2's job)
- "請填入下表" (no modeling required)

### Question 2 — Employ (運用)

**Goal**: Student executes the math and produces a numeric/symbolic answer.

✅ **Good prompts**:
- "若 d = 4.5，請計算 ..."
- "請分別計算方案 A 與方案 B 的金額"
- "套用上述公式，當 t=40 時 ..."

❌ **Bad prompts**:
- "請判斷哪個比較好" (without a calculation step — that's Q3)
- "請選出正確選項" (multiple choice without computation)

### Question 3 — Interpret (詮釋)

**Goal**: Student maps the mathematical result back to real-world meaning. Translation, not yet judgment.

✅ **Good prompts**:
- "計算結果為 $T(3) = 9$ 毫克，請以情境的語言說明這個數字代表什麼？"
- "圖表顯示 1000 次實驗中『舒服』出現 462 次，這個觀察結果反映了什麼？"
- "若 $P(D|T) = 8.8\%$，從這個機率來看，病人收到陽性報告應該如何理解？"
- "$x_c = 2$ 是這個情境的什麼意義？"

❌ **Bad prompts**:
- "請計算 ..." (that's Q2's job)
- "你同意 X 的說法嗎?" (that's Q4's job — evaluation/judgment)
- "請選出哪一個比較好" (also Q4)

**Spirit**: Q3 is a *translation* task. The student takes the math output (a number, a function value, a probability) and renders it as a meaningful real-world statement. No claim is being challenged yet, no decision being made — just interpretation.

### Question 4 — Evaluate (評估)

**This is the highest-stakes question.** Q4 MUST require judgment, comparison, or critique with mathematical justification.

✅ **Approved templates** (one MUST be used when `--few_shot` is on):

#### Template A: Claim evaluation (most common)
> 〇〇 says: "[mathematical claim about the situation]." Is 〇〇's claim correct? Please use mathematical evidence to explain.

Examples from expert samples:
- "小雄說：『母親節不可能是 5 月 20 日。』請問小雄的說法是否正確？請說明你的理由。"
- "營養師說：『1~3 年級學生一定不能選擇什錦炒麵』。請問營養師的說法是否正確？請說明你的理由。"
- "小明認為：『超過 1,120 元時加購湊免運一定划算。』請利用數學論證評估小明的說法。"

#### Template B: Strategy comparison
> Which option (A or B) is better for [purpose]? Why? In what scenario would the other option be preferred?

Example:
- "若你是業務員，想向老闆提加薪建議，你會用哪一種圖形比較有說服力？為什麼？"

#### Template C: Counterexample request
> 〇〇 claims [universal statement]. Find a counterexample to disprove the claim, OR prove it always holds.

Example:
- "小雄發現：『投入超過 35 元時，找回硬幣數一定比投入硬幣數多』。請舉出一個反例反駁他。"

#### Template D: Range/condition derivation
> Under what conditions does [property] hold? Please derive the condition and explain.

Example:
- "母親節一定會落在 5 月的哪些日期之中？請說明你的推論方法。"

#### Template E: Real-world limitation evaluation
> The math says [result]. List one real-world factor that could make this prediction inaccurate.

Example:
- "公式算出無人機可達 17.5 公里，但實際上呢？請列出一個影響因素。"

❌ **Forbidden Q4 patterns**:
- Pure calculation （"再算一次，但用不同數字"）
- Multiple choice without justification
- "Fill in the blank to complete the conclusion"
- Asking student to color/shade/draw without reasoning

---

## Part 3: Negative sample patterns to AVOID

These were flagged as low-quality in expert reviews:

### ❌ Pattern 1: Pure data extraction
> "請填入這個月的月曆"
> "把今天畫上一朵小花"
> "夏至是幾月幾日？"

**Why bad**: Direct lookup, no math reasoning.

### ❌ Pattern 2: Procedural fill-in-the-blank
> "請紀錄班上每位同學的出生月份（填表）"
> "請畫出長條圖，完成縱軸與橫軸"

**Why bad**: Tests procedural compliance, not mathematical thinking.

### ❌ Pattern 3: Open scenario without math hooks
> "請畫出基地台訊號範圍" (without coordinates or scale, no actual calculation)

**Why bad**: No measurable mathematical output.

### ❌ Pattern 4: Recall-based items
> "夏至是一年中白天最（ ），夜晚最（ ）的一天"

**Why bad**: Tests memorization of facts, not math literacy.

---

## Part 4: Rubric writing rules

Generic rubrics like "answer is correct = 2 points" provide zero diagnostic value to teachers. Every rubric MUST describe **specific student behaviors**.

### ✅ Good rubric (specific)
> 滿分（2分）：能列出兩方案的比較式 （40+10d vs 43+10d），正確結論，且能識別「斜率相同、截距增加 3 元」這個結構。
> 部分給分（1分）：能算出具體數字差異，但無法抽象化為「每單固定多 3 元」。
> 不給分（0分）：結論錯誤，或誤以為新方案在某些距離反而更糟。

### ❌ Bad rubric (generic)
> 滿分（2分）：答對。
> 部分給分（1分）：部分對。
> 不給分（0分）：答錯。

### 單選選擇題：兩級 0/1（強制規則）+ [誘答分析]
單選題答案只有對或錯，**不設部分給分**（validator `rubric_mc_binary` 會擋）；規準寫「滿分（1分）：選 (X)。/不給分（0分）：其他選項。」即可。**診斷價值放在獨立的 [誘答分析] 區塊**（置於 [參考答案] 之後、教師版專用；缺漏時 `distractor_analysis_Q1` WARN）：

⚠️ **舊寫法已不合格。** 以下這種一行一句的寫法，是**教師視角的事後歸檔**，不是學生的推理：

> ❌ [誘答分析]
> ❌ (A) 誤把單程速率當全程平均（單點代表整體迷思）
> ❌ (C) 把兩速率直接相加除以二（算術平均迷思，忽略時間加權）
> ❌ (D) 單位換算錯誤（公里/小時 ↔ 公尺/秒）

現在每個誘答要寫成一張**四欄卡**，把學生的內在推理重演出來：

> [誘答分析]
> (C) 50 ← D-8-1-E2
>   想法：一段開 40、一段開 60，平均當然就是 $(40+60)\div 2 = 50$ 啊。
>   觸發：題幹只給了兩個速率，沒有直接給時間，「平均」兩個字讓我想到把數字加起來除以二。
>   算式：(40+60)/2 = 50
>   提示：先問「兩段各花了多少時間？一樣長嗎？」讓時間權重浮出來。

四欄的完整規格、語態規範（第一人稱重演 vs 診斷標籤）、25 型推理型錯誤目錄 `RE-*`、反例集，
全部在 **`references/error_paths.md`**。**「算式」欄會被機器實際算一遍，結果必須等於選項上的
數字**(`error_path_calc_Qn`,FAIL)。

開放題（Q2/Q3/Q4）用同一套四欄卡，寫在 `[評分規準]` 之後的 `[錯誤路徑]` 區塊；
Q3/Q4 的第三欄改用 `結論:`（學生因此下的錯誤判斷，不是錯誤數值）。

多重是非題（可複選）不在此限，可依答對子題數設三級。填充/建構反應題依有無有意義中間狀態選二級或三級。

### Rubric checklist
For each level, the descriptor should answer:
1. What specific element shows up in the response?
2. What conceptual understanding does it reflect?
3. What is the most common error/confusion at this level?

---

## Part 5: The Few-shot quality gate

Before delivering an item generated with `--few_shot`, verify:

**Structure**
- [ ] Exactly 4 sub-questions: Q1=Formulate, Q2=Employ, Q3=Interpret, Q4=Evaluate
- [ ] Each sub-question asks ONE thing (no a/b/c parts)
- [ ] Scenario contains ZERO questions, prompts, or rhetorical questions

**Per-question quality**
- [ ] Q1 asks for a model, not a number
- [ ] Q2 asks for computation with a clear numeric answer
- [ ] Q3 asks for *interpretation* (translate math result into real-world meaning) — NOT judgment
- [ ] Q4 uses one of Templates A-E (claim eval / strategy comp / counterexample / condition derivation / limitation)
- [ ] Q4 contains the phrase "是否正確" / "請說明理由" / "請舉出反例" / "請評估" or equivalent

**Scenario quality**
- [ ] Scenario provides EXPLICIT rules (not just narrative)
- [ ] No data tables in scenario that go unused
- [ ] No "fill in the blank" or "shade the cell" tasks
- [ ] Rubrics describe specific behaviors at each level

If any box is unchecked, revise before delivery.

---

## Part 6: Distractor design for Q1 multiple choice / multiple true-false

> **先讀 `references/error_paths.md`。** 這一節提供的是誘答的**分類框架**（五種原型），
> 但誘答最終要寫成什麼樣子——四欄卡、第一人稱語態、可執行的算式、數值可還原——
> 規格在 `error_paths.md`，而且驗證器會擋。
> 依據的優先序：**官方錯誤類型（`N-7-9-E1`）> `RE-*` 推理型錯誤 > 以下五類**。

When the scenario is too simple to support a non-trivial open-ended Q1, switch Q1 to multiple choice (`--F:choice`) or multiple true-false (`--F:mtf`). The distractors are doing real teaching work — they MUST encode genuine misconceptions, not random plausible-sounding wrong answers.

### The five distractor archetypes

Every wrong option in a Q1 should match ONE of these patterns:

#### Type 1: Conceptual misconception
A wrong model that reflects how students actually misunderstand the relationship.

> Topic: 速率 vs 變化率
> Correct: $\frac{\Delta y}{\Delta x} = 3$
> Distractor: $\frac{\Delta x}{\Delta y} = 3$ ← 學生混淆變化率的分子分母

#### Type 2: Common calculation error
The result of a routine arithmetic mistake at this grade band.

> Topic: 百分比變化
> Correct: 增加 $25\%$，即 $1.25$ 倍
> Distractor: 增加 $25\%$，即 $0.25$ 倍 ← 把「增加 25%」誤理解為「變成 25%」

#### Type 3: Missed condition
An option that ignores one of the constraints stated in the scenario.

> Topic: 不等式建模
> Scenario: 票價 $50$ 元，但 6 歲以下免費
> Correct: 總費用 $T = 50n$，其中 $n$ 為 $6$ 歲以上人數
> Distractor: $T = 50n$,$n$ 為總人數 ← 漏掉「6 歲以下免費」條件

#### Type 4: Wrong direction / sign / inequality
$\geq$ vs $\leq$、$y = -2x$ vs $y = 2x$、遞增 vs 遞減 — 對應學生常翻錯方向的點。

> Topic: 反比關係
> Correct: 速度越快，時間越短（反比）
> Distractor: 速度越快，時間越長 ← 把反比誤判為正比

#### Type 5: Surface-similar wrong form
結構相似但關鍵處不同的式子，給粗心學生誤入。

> Topic: 二次函數
> Correct: $T(x) = x^2$
> Distractor: $T(x) = 2x$ ← 字面看到題目有 $2$，套錯成線性

### Quality rules for distractor sets

1. **Every distractor must be diagnosable** — 而且要寫下來。判準已經從「你能不能說出他哪裡不懂」升級為「**你能不能用他自己的話，把他的推理重演一遍**」：寫得出「想法」欄，這個誘答才算數；寫不出來，就代表你其實是把正解改了個數字。見 `references/error_paths.md` §〇。

2. **No "obviously wrong" filler**: Don't use options like $-1{,}000$ or "全部都對" as filler. Every option should be a *plausible* answer to a student who doesn't fully understand.

3. **Coverage across types**: A 4-option choice question should ideally cover at least 2-3 different distractor types, not all be the same kind of error.

4. **Multiple true-false (mtf) statements**: Mix correct and incorrect statements roughly evenly. Each incorrect statement should map to a distractor archetype above.

5. **Don't telegraph the answer**: The correct option should not be the longest, the most "official-sounding", or the only one with technical vocabulary. Make wrong options look just as polished.

### Anti-patterns to avoid

❌ **Random number distractors**: $T = x^2$, $T = x^3$, $T = x^7$ — the wrong options should each represent *something a student might think*, not random powers.

❌ **Tautological distractors**: All four options being slight rephrasings of the same answer.

❌ **Negation-only distractors**: A correct B incorrect, where B is just A with a single sign flipped — too easy to spot by elimination.

❌ **Joke distractors**: "(D) 我不知道". These insult the student and produce no diagnostic data.
