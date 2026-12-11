---
name: pisa-math-gen-v4
description: Generate PISA-style math literacy item sets (4 questions: 形成/運用/詮釋/評估) for Taiwan students, aligned with the 108 課綱. **STRICT TRIGGER** — only activates when the message begins with the exact slash command `/pisa-math-gen-v4` (e.g. `/pisa-math-gen-v4 N-7-9`); never for natural-language requests. At least one of {a 108 課綱 code, `--topic:`} is required, except in batch mode. Run modes: (1) code only → four cards, one per PISA context (個人/職業/社會/科學); (2) topic only → four PISA-context framings of it; (3) code+topic → four framings carrying the code's math; (4) `--context:` or `--auto_pick` → auto-generate one, no menu; (5) `--batch=N` → N sets across mixed grades and content. Output is validated, then written to .docx and .md. It carries an ontology+KLI layer: a knowledge-component graph gives out-of-grade detection and traceable distractors, and KLI types flag 詮釋/評估 questions resting on procedural knowledge. v4 runs the four Phase-1 cards and each `--batch` set on parallel subagents; `--serial` disables it.
---

# PISA 數學素養題生成器 v4 — `/pisa-math-gen-v4`

This skill produces a **four-question** PISA-style math literacy item set for Taiwan's K-12 students, aligned with the 108 課綱. It is built on the sibling skill `/pisa_math_gen` (its hard rules and file output) and fuses in the **interactive context-selection front end** and the **命題品質要求** (RULE A–E, cross-domain audit, mechanical validator) of `/pisa-math-news-gen_v2`.

**The defining difference from the news skill is the inversion of Phase 1:**

| | `/pisa-math-news-gen_v2` | `/pisa-math-gen-v4` (this skill) |
|---|---|---|
| What is fixed first | 領域抽選 fixes 4 **distinct math strands**, one per context | The **user's single code** fixes ONE math strand AND the grade |
| What varies across the 4 cards | the math (and the news) | the **everyday-life setting** (the math is the same in all four) |
| Source of each scenario | real web-search news | a constructed **everyday-life situation** (no web search) |
| Questions per set | 4 （形成/運用/詮釋/評估） | **4** （形成/運用/詮釋/評估；運用為多步） |

So in this skill the user says "I want to assess **N-7-9 (比例)**", and the skill answers "here are four different slices of everyday life that all genuinely require 比例 — 個人:螢幕縮放;職業:影印放大稿件;社會:地圖比例尺;科學:溶液稀釋 — pick the one you like, each ends in a different real-world judgement." Variety comes from the **setting**, never from bending the math the user chose.

---

## v4 新增：兩處改用並行子代理

v4 相對 v3 **沒有改動任何品質規則**——RULE A–E、深度層級、核心設計宣告、驗證器、KC 圖、KLI 分型、錯誤路徑全部原封不動。改的只有**誰來執行**：原本由一個流程從頭寫到尾的兩個地方，改成由多個子代理各自負責一份，主流程只做規劃與彙整。

**改的是哪兩處，以及為什麼只有這兩處：**

| 改成並行的階段 | 原本的問題 | 為什麼這裡可以拆 |
|---|---|---|
| **Phase 1 的四張情境卡**（Step 1.1） | 同一個流程連寫四張時，第二張之後會沿用第一張的骨架——同一個生活題材換個外殼，四張卡看起來像四份，其實是一份 | 四個 PISA 情境本來就互不相干。分開產生之後，差異是**結構保證**的，不是靠自律 |
| **批次模式的 N 組**（`--batch=N`） | 後段組別品質下降、彼此相似——這是前面幾組的內容把工作記憶佔滿的必然結果，不是能力問題。v3 因此只敢建議一次 ≤6 組 | N 組本來就彼此獨立。一組一個子代理、各自從乾淨的起點開始，這個衰退直接消失 |

**沒有改成並行的地方，以及為什麼不改（這幾條比上面那張表更重要）：**

- **情境與題目不拆成兩個代理。** 核心設計的規則是「兩行宣告寫不出來就換情境」——情境與「題目撐不撐得住」之間是**回頭修改**的關係，不是單向交棒。把情境交給下游代理，下游發現撐不住時只剩硬做（產出情境豐富但數學不是關鍵的題，正是 KLI 接點要抓的東西）或退回重來。所以**一個代理必須從情境一路做到第四題**。
- **四題不拆成四個代理。** Q1–Q4 共用同一組數字、同一個核心，還有 Q2→Q3 的洩漏答案限制。分開生成必然數字漂移。
- **驗證不交給代理。** `validate_item.py` 與各組的數值驗算腳本是確定性的，代理在這些事情上嚴格較差（慢、不可重現）。已經寫成規則或 assert 的，一律仍由腳本執行。
- **主流程不信任代理的自檢。** 代理自己跑過驗證，主流程收回來後**再跑一次**。這一條不可省略——並行的代價就是每個代理只看得到自己那一份。

**執行環境沒有子代理工具時**（或使用者給了 `--serial`）：一律退回 v3 的依序生成，行為完全相同，只是慢，而且批次後段會有原本的品質衰退。**退回時要在對話裡說一句**，不要默默改變執行方式。

**子代理工具怎麼叫。** 不同介面的名稱不同（Cowork 與 Claude Code 是 `Agent` 或 `Task`），`subagent_type` 用 `general-purpose`。要並行就**把數個呼叫寫在同一則訊息裡一次送出**——分成數則訊息會變成依序執行，等於沒拆。

---

## 知識結構（Ontology）與 KLI 對齊（v3 起，v4 沿用）

這一層相對 v2 的唯一改變，是把原本散在手冊全文、只能靠自述遵守的知識面約束，變成**可推理、可檢查的結構**。出題流程、RULE A–E、深度層級、避免重複機制全部沿用 v2，不變。

**三個新概念，各修一種品質問題：**

| | 修的是什麼 | 落地成什麼 |
|---|---|---|
| **Ontology（知識結構）** | 標註與範圍的真實性——這題真的用到這個碼嗎？會不會超綱？誘答有沒有來源？ | `references/kc_graph.json`:288 個節點，帶先備/連結/後續邊與官方錯誤類型 |
| **KLI（知識—學習—教學框架）** | 歷程與知識的錯配——素養題最常見的病：情境豐富但數學不是關鍵 | 每個節點多一個 `kc_type`(fact / procedure / concept / principle) |
| **錯誤路徑（v3.2）** | 誘答與規準的「不給分」層只是貼標籤，沒有重演學生的思路 | `references/error_paths.md`：四欄卡 + 25 型推理型錯誤目錄 `RE-*`,「算式」欄由驗證器實際算一遍 |

**KLI 的核心判準（Koedinger, Corbett & Perfetti, 2012）：不同型別的知識由不同的學習歷程支撐，因此能承載的評量層次也不同。**

| kc_type | 意思 | 主要學習歷程 | 能不能當詮釋/評估的核心 |
|---|---|---|---|
| `fact` | 名詞、符號、須記憶的對應 | 記憶與流暢 | ✗ 太淺 |
| `procedure` | 有固定步驟的計算、解法、作圖 | 記憶與流暢 | ✗ 硬出會退化成情境常識題 |
| `concept` | 在變動情境中做分類、辨認、選表徵 | 歸納與精緻化 | ✓ |
| `principle` | 律、定理、不變量、結構性關係 | 理解與意義建構 | ✓ 最適合 |

換句話說：**Q3/Q4 的主 KC 若只是程序型，那道題的數學一定不是關鍵**——學生答得出來靠的是生活常識，不是數學。驗證器 `kli_alignment_Q3/Q4` 會就此發 WARN。

這條檢查與既有的「深度層級」互補：深度層級看**提問的認知層次**（有沒有反推/推廣的訊號），KLI 對齊看**底下的知識夠不夠格**承載那個層次。兩者都過，Q3/Q4 才是真的。

**Ontology 幫不上的地方（誠實說明）：** 情境→數學模型的轉譯（PISA 的 Formulate）不是知識成分，知識圖表徵不了。Q1 的情境真實性、值不值得問，仍然只能靠 `references/exemplars.md` 與人的判斷。

**新增的六個接入點（A–F）與其驗證規則：**

| 接點 | 做什麼 | 驗證器規則 | 級別 |
|---|---|---|---|
| A | 每題標 `[知識成分]` KC 路徑 | `kc_path_Qn`、`kc_type_declared_*`、`kc_primary_in_codes_Qn` | FAIL |
| B | 超綱自動判定（路徑年級 > 適用年級） | `grade_overrun_Qn` | FAIL |
| C | 誘答可追溯到官方錯誤類型 | `distractor_basis_Qn`、`distractor_basis_valid_Qn` | FAIL |
| D | KLI 歷程—知識對齊 | `kli_alignment_Q1/Q3/Q4` | WARN |
| E | 宣告 Level 與知識深度交叉驗證 | `level_kc_consistency_Qn` | WARN |
| F | KC × 歷程 覆蓋矩陣（批次規劃用） | `update_coverage.py`（非驗證器） | — |

外加次碼合法性 `secondary_code_linked_Qn`（WARN）：次碼應落在主碼的先備/連結/後續欄內。

### v3.2 補強：錯誤路徑（接點 K）—— 第三個概念

Ontology 修的是**標註的真實性**,KLI 修的是**歷程與知識的錯配**。實測發現還有第三種病：
**誘答與規準的「不給分」層只是在貼標籤，沒有真的重演學生的思路。**

舊寫法長這樣——「(B) ← 分子分母錯置」。這是**教師視角的事後歸檔**：把錯誤分類存檔，
不是把錯誤重演。它擋不住三類劣質誘答：湊數字型（根本沒有想法，只是把正解改個數字）、
荒謬型（沒有學生會這樣想，白佔一個選項）、重複型（兩個選項其實是同一個迷思）。

| 代號 | 擋什麼 | 規則 | 級別 |
|---|---|---|---|
| **K1** | **數值無法還原**：誘答不是從那條錯誤長出來的 | `error_path_calc_Qn`、`distractor_calc_missing_Qn` | **FAIL** |
| K2 | 卡片缺漏 / 四欄不齊 / 編號沒被用到 | `distractor_card_Qn`、`distractor_card_fields_Qn`、`distractor_basis_used_Qn` | WARN |
| K3 | 想法寫成診斷標籤、觸發是萬用誤答、同題想法重疊 | `error_path_voice_*`、`error_path_trigger_*`、`error_path_distinct_*` | WARN |
| K4 | 開放題（Q2/Q3/Q4）沒有錯誤路徑 | `error_path_present_Qn`、`error_path_conclusion_Qn` | WARN |

**K1 是整組規則的支點。**「照那條錯誤實際算一遍」以前只是一句叮嚀，現在是一道會擋下來的門：
卡片上的「算式」欄必須是**可執行的純算術**，算出來要正好等於卡上宣稱的值、等於選項上的數字。
對不上，就是把正解隨手改了個數字。**這是唯一能用機器戳破修辭的一條**——其他三組是啟發式，
擋得住粗心，擋不住刻意的漂亮空話；K1 擋得住。

**覆蓋範圍從選擇題擴到四題。** 官方錯誤類型是**條目層級**的，講的是「這個知識點會怎麼算錯」;
但 Q3/Q4 考的往往不是算錯，是**用同一組正確數字得出錯誤判斷**——以平均代表個體、相關當因果、
線性直覺套非線性、比較基準選錯。這些不在官方清單的射程內，所以 `references/error_paths.md`
另立了 **25 型推理型錯誤目錄 `RE-*`**（六族 + 無故事型）專門補這個缺口。

它與接點 D 是同一件事的兩面：**寫不出錯誤路徑的題，通常就是數學不是關鍵的裝飾題**——
KLI 從知識端偵測這件事，錯誤路徑從學生端偵測同一件事。

### v3.1 補強：四道「題目設計面」的把關

A–F 全部是**知識面**的檢查（碼對不對、超不超綱、KC 型別配不配歷程）。實測發現它們**擋不住**三類問題：題與題之間在分析同一件事、關鍵知識掉到國小、情境本身不可信。v3.1 補上這四道：

| 代號 | 擋什麼 | 規則 | 級別 |
|---|---|---|---|
| G | **題間分析重複** | `analysis_line_Qn`（每題須有 `[分析]` 行）、`analysis_distinct_Qi_Qj`（四題兩兩比對）、`formulate_interpret_collision_Qn` | FAIL / WARN / WARN |
| H | **欠綱**：關鍵知識低於本學段 | `grade_underrun_Qn` | FAIL |
| I | **碼標錯**：條目內容沒出現在題目裡 | `code_content_match_<碼>` | WARN |
| J | **情境不可信**：資料來源與蒐集行為 | `scenario_plausibility` | WARN |

**為什麼 G 要用 `[分析]` 這一行，而不是直接比對題目文字？** 因為「兩題是不是在分析同一件事」是語意問題，實測顯示題幹相似度、參考答案相似度、KC 路徑重疊度全都無法可靠分辨（合格題組的相似度常高於有問題的題組）。改用同一招：**逼出題者用一句話寫下每題的分析，再機械比對那四句話。** 這與 `[題型]`、`[知識成分]` 是同一個設計哲學——把判斷變成可檢查的產物。

**H 的規則是「往下可以，但要標明」**：國中題允許動用國小的先備知識，但那些 KC 必須在 `[知識成分]` 標成「先備」;**未標先備的關鍵 KC 一律要 ≥ 7 年級**（高中題則 ≥ 10）。這擋掉「八年級的題目其實靠國小梯形面積公式在撐」這種欠綱——欠綱比超綱難察覺得多，因為它不會讓學生答不出來，只會讓題目變淺。

**建圖與查詢（出題前不必手動跑，除非改過參考檔）：**

```bash
python3 scripts/build_kc_graph.py                          # 重建 kc_graph.json(改過 kc_types.csv 後必跑)
python3 scripts/kc_tools.py --code N-7-9 --sub             # 出題時取用的一階子圖(約 2–4 KB)
python3 scripts/update_coverage.py --gaps --grades 7,8,9   # 查覆蓋缺口
```

---

## When this skill triggers

**STRICT TRIGGER — slash command only.** This skill activates **only** when the user's message **begins with** `/pisa-math-gen-v4`, followed by a learning-content code and/or a `--topic:` topic, plus optional flags.

**指令名稱與相容寫法：** 本 skill 註冊名為 `pisa-math-gen-v4`，因此**實際可用的 slash command 是 `/pisa-math-gen-v4`（全連字號）**。舊文件曾寫成 `/pisa_math_gen_v3`（底線），那是 v1 沿用下來的寫法、並非註冊名——使用者若打成底線版而系統回報 unknown skill，請提示改用連字號版。本 skill 被以任一寫法喚起時都照常執行。

✅ Trigger:
- `/pisa-math-gen-v4 N-7-9`  (code only → four-context menu)
- `/pisa-math-gen-v4 --topic:食譜份量`  (topic only → four framings menu)
- `/pisa-math-gen-v4 N-7-9 --topic:班級成績`  (code + topic → menu)
- `/pisa-math-gen-v4 S-8-6 --context:科學 --L:4`  (single context → auto)
- `/pisa-math-gen-v4 --batch=6`  (batch of 6, fully auto, mixed grades & content)
- `/pisa-math-gen-v4 --batch=6 --grade:7`  （batch of 6, **整批都七年級**）
- `/pisa-math-gen-v4 --batch=6 --grade:7,8`  （batch of 6, **只用七、八年級**，平均鋪開）

❌ Do NOT trigger (ordinary conversation, even if it describes this exact task):
- 「出一題 PISA 素養題」/「用 N-7-9 出比例的素養題」
- 「幫我用生活情境出五題」/「我想要一個生活情境的素養題」
- Any natural-language paraphrase without the slash command.

**Routing when the slash command is absent**:

| If user says… | What to do |
|---|---|
| 「用生活情境出 PISA 題 / 用 X 代碼出題」(no slash) | Reply conversationally; mention they can run `/pisa-math-gen-v4 [code]` 或 `/pisa-math-gen-v4 --topic:…`, but do NOT auto-trigger. |
| 「用新聞出題」 | Point to the sibling `/pisa-math-news-gen_v2` (do not auto-trigger). |
| Any other PISA discussion | Answer conversationally; invoke nothing. |

**At least one of {code, `--topic:`} is required — EXCEPT in batch mode** (`--batch=N` runs fully auto with neither). If the user types `/pisa-math-gen-v4` with no code, no 主題, and no `--batch`, do not guess — reply with the one-line syntax and ask them to supply a 108 課綱 code (e.g. `N-7-9`), a topic (e.g. `--topic:每月電費`), or a batch (e.g. `--batch=6`).

---

## Command syntax

```
/pisa-math-gen-v4 [code] [--topic:TOPIC] [其他參數...]
```

**At least one of {`[code]` (positional), `--topic:`} is required.** You may give either, or both:
- **`[code]`** (positional, optional) — a 108 課綱 code such as `N-7-9`, `S-8-6`, `D-9-1`, `F-9-1`, `G-8-1`, `D-12甲-1`. When present, it **fixes the math strand and the grade**.
- **`--topic:`** (optional) — pins the everyday **topic theme** (e.g. `用水量`). When present, the four context cards become four **PISA-context framings of that one topic**.

If **neither** is given, do not guess — reply with the syntax and ask for a code and/or a topic.

### Parameters

| 參數 | 格式 | 說明 | 預設 |
|---|---|---|---|
| `[code]` | 課綱代碼（positional） | 給了就鎖定數學領域與年級，為關鍵主碼；不給則由各情境框架自行推定合適的數學 | 選用（代碼/主題至少一個） |
| `--topic:` | text | Pin the everyday **topic theme** (e.g. `停車費`). With a topic, the four cards become four **PISA-context framings of that one topic**. **It does NOT skip the menu** | none |
| `--context:` | `個人`/`職業`/`社會`/`科學`/`all` | **`all`（預設）→ 出四張情境卡（四個 PISA 情境）讓使用者選**。**指定單一情境 → 已選定該情境，直接自動生成、不出選單**（= 完整參數的自動模式） | `all` |
| `--L:` | `1c`/`1b`/`1a`/`2`/`3`/`4`/`5`/`6` | 整體難度基準，套用 Q1;Q2（運用，多步）自動 +1；詮釋/評估題 通常 +1~+2（受年級上限約束） | `3` |
| `--L1:`…`--L4:` | （同 `--L:`） | 個別覆寫 Q1–Q4 難度 | inherits `--L:` |
| `--full_packet` | flag | 輸出含參考答案 + 三級評分規準 | **on（預設）** |
| `--no_rubric` | flag | 只輸出題目，不附答案與規準（學生用卷） | off |
| `--auto_pick` | flag | `--context:all` 時叫系統自挑一個情境直接出題（等同進入自動模式） | off |
| `--download:` | `docx`/`md`/`both`/`none` | 輸出檔案格式 | `both` |
| `--filename:` | text | 自訂下載檔名（不含副檔名） | auto |
| `--lang:` | `zh-TW`/`en` | 輸出語言 | `zh-TW` |
| `--batch=` | 整數 N(1–12) | **批次模式**：一次自動生成 N 個題組（全自動、不出選單），預設跨**不同年級、不同學習內容**鋪開。亦可寫 `--batch:N` | off |
| `--grade:`（亦可 `--grades:`） | `7`（單一）或 `7,8`、`7,8,9`（清單） | 批次模式用：限定年級池。**單一年級 → 整批 N 組都用該年級**（只輪轉領域與情境）；**多個年級 → 把 N 組盡量平均分配到所列年級**。只接受 CSV 中存在的年級；未給則預設 `7,8,9` | `7,8,9`（批次時） |
| `--codes:` | `N-7-9,D-9-1,…` | 批次模式用：指定要涵蓋的課綱碼清單，其餘自動 | none |
| `--serial` | flag | **完全不派子代理**，四張卡與批次各組都由主流程自己從頭寫到尾（= v3 的行為，批次後段會有原本的品質衰退）。只用於除錯、與 v4 做對照、或執行環境沒有子代理工具時。**要「慢但不衰退」請用 `--agents:1`，不是這個** | off |
| `--agents:` | 整數 1–6 | **同時**在跑的子代理數上限（不是總數——總數由任務決定：四張卡就是 4 個，`--batch=N` 就是 N 個）。超過上限的排隊，回來一個補送一個。設 `1` = 一次只派一個代理、依序跑完，**品質與並行相同**，只是最慢——這與 `--serial` 不同，別混用 | `4`（四張卡）／`5`（批次） |

When any flag is set, open with a one-line summary of the run settings （e.g. 「本次設定：主碼 N-7-9（比例），主題=每月電費，情境=all，難度=Level 3。先解析……」）.

### Five run modes

The menu (four context cards) appears **whenever there is still a context to choose** — i.e. `--context:all` (default), no `--auto_pick`, and not batch. Batch and pinned-context are the no-menu cases.

| 模式 | 你給了什麼 | 選單？ | 四張卡的內容 / 行為 |
|---|---|---|---|
| **1. 只給代碼** | `N-7-9` | ✅ 四情境卡 | 四種 PISA 情境框架（個人/職業/社會/科學），**各放一個不同的生活設定**，數學都 = 代碼。選一張 → 出題 |
| **2. 只給主題** | `--topic:排隊時間` | ✅ 四情境卡 | **同一主題的四種 PISA 情境框架**（個人/職業/社會/科學），數學由各框架推定。選一張 → 出題 |
| **3. 代碼 + 主題** | `N-7-9 --topic:飲料調配` | ✅ 四情境卡 | 同一主題的四種 PISA 情境框架（個人/職業/社會/科學），**皆承載代碼的數學**。選一張 → 出題 |
| **4. 完整參數** | 上述任一 + `--context:個人`（或 `--auto_pick`） | ❌ 自動 | 情境已指定 → 直接生成該情境那一格、不出選單 |
| **5. 批次** | `--batch=6`（可加 `--grade:`/`--grades:`/`--codes:`/代碼） | ❌ 自動 | 一次生成 N 個題組，情境與內容全自動；預設跨七~九年級，可用 `--grade:` 限定（單一年級整批同年級、多年級平均分配）；輸出合併檔 |

模式 1–4 每張卡都附一個 詮釋/評估 核心問題；模式 1–3 由使用者點選，模式 4/5 自動選定。代碼/主題/難度等其餘參數在各模式下都照常套用。**`--batch` 存在時即進入模式 5，優先於模式 1–4**，且**不需要**代碼或主題（全自動）。

---

## End-to-end flow

```
Step 0     --batch=N present?  ──YES──►  BATCH MODE (mode 5): B1 規劃 N 組並定案
   │                                      → B2 ► N 個子代理並行,一組一個 ◄
   │                                      → B3 主流程複驗 + 跨組檢查 → 合併輸出
   │NO
Step 1.0   Resolve inputs:
           ├ code given?  → CSV → grade + strand fixed
           └ 主題 given?  → that topic themes the four cards
   │
Step 1.0.5 Menu or auto?
   ├─ 自動模式 (--context:單一情境 或 --auto_pick) ───────────┐
   │      情境已定 → 生成該情境一張卡的核心 → 直接 PHASE 2      │
   │                                                        ▼
PHASE 1 (選單模式,--context:all 預設)                    PHASE 2
   Step 1.1a 主流程前置分派:四個不同迷思、B# 建議、        Steps 2.1–2.8
             兩份情境清單全文                                Build 形成/運用/詮釋/
   Step 1.1b ► 四個子代理並行,一個代理一張卡 ◄               評估 around the core,
             code-only → 四個不同生活設定;                   answers + rubrics, cross-domain
             有主題 → 同一主題的四種情境框架。                  audit, validate, docx + md
   Step 1.1c 主流程收卡:情境/迷思碰撞、B 分布、黑名單複驗    │
   Step 1.2  Present four cards (ask_user_input_v0)          │
   ↓ [User picks ONE card]                                  │
   └─────────────────────────────────────────────────────────▲
```

**v4 的並行只發生在兩處**：上圖 Step 1.1b（四張卡）與批次模式的 B2（N 組）。Phase 2 一律由**單一個**執行者從情境一路做到第四題與驗證——中途換手會踩到「兩行宣告寫不出來就換情境」這條回頭修改的規則。`--serial` 時兩處都退回依序生成。

選單模式（模式 1–3）有**一個**選擇點：選四個 PISA 情境中的一個。自動模式（模式 4）沒有選擇點——情境已由 `--context:` 指定（或 `--auto_pick` 自選）。代碼在時鎖定年級與領域；只給主題時年級/領域於 Phase 2 依各卡推定的課綱碼決定。

---

## BATCH MODE (mode 5) — `--batch=N`

**Detected first, before everything else.** If `--batch=N` is present, run this section instead of the menu flow. It produces **N complete 4-question item sets** fully automatically (no `ask_user_input_v0`), spread across **different grades and different learning content** for coverage, then delivers them as **one combined .md + .docx**.

`N` is 1–12 (if larger, cap at 12 and tell the user).

**v4：N 大不再是品質問題。** v3 建議一次 ≤6 組，原因是同一個流程連寫多組時後段會彼此相似、深度下降。v4 一組一個子代理，第十組與第一組的起點完全相同，所以 **1–12 組品質一致**，不必再分兩批。剩下的唯一限制是**內容多樣性**——課綱碼池與情境池會被用完，那由 B1 的規劃負責，不是由批量大小負責。
**但 `--serial` 時 v3 的限制原封不動**：走依序生成又要 N>6，就在計畫表下方提醒使用者「分兩批各 6 組通常品質更穩」，並從第 7 組起刻意重讀深度層級與標竿對照再動筆。

Each set still goes through the full Phase 2 quality bar and the validator.

### Step B1 — Build the diversity plan (N triples)

Decide N × (code, grade, PISA-context) triples that maximise spread.

> **v4：這份規劃在派工前必須完全定案。** 並行的代理彼此看不見，跑起來之後**沒有任何協商機會**——所有跨組要分開的東西（年級、課綱碼、PISA 情境、生活主題、鎖定的迷思、〔評估依據〕B# 的分布、E1／E4 保底組），都要在這一步一次分配完，而且要具體到可以逐字寫進派工單。B1 規劃得含糊，並行只會把含糊放大 N 倍。

1. **Grade pool**: from `--grade:` / `--grades:` (single like `8`, or list like `7,8` / `7,8,9`); else default **`7,8,9`**. Accept only grades that actually appear in `references/curriculum_content.csv`; silently drop any that don't. If the parameter ends up empty (all invalid), fall back to the default `7,8,9`.
2. **Code pool**: from the positional code (single) or `--codes:` (list) if given; else **all codes in `references/curriculum_content.csv` whose 年級 ∈ grade pool**. (Always read the CSV; never invent codes.)
2b. **v3 接點 F — 先查覆蓋缺口再挑碼**：跑一次
   ```bash
   python3 scripts/update_coverage.py --gaps --grades <grade pool>
   ```
   輸出是「從未被詮釋/評估考過」的 KC 清單，已依 KLI 分型把 concept/principle 型（標 ★）排在前面。**挑碼時優先取清單上帶 ★ 的碼**——那是既有缺口、又足以支撐核心問題的交集。清單為空（或 `coverage.md` 尚未累積資料）時，退回第 4 步的輪替規則。這一步讓批次不只是「不重複」，而是真的把題庫的空白補起來。
3. **Assign a grade to each of the N sets first**, honouring the pool:
   - **Single grade** (e.g. `--grade:7`): **every** set takes that grade. There is no grade to rotate — only rotate the **strand** and the **PISA context**.
   - **Multiple grades** (e.g. `--grade:7,8`): distribute the N sets **as evenly as possible** across the listed grades (e.g. N=6, grades 7,8 → three 7s + three 8s; N=6, grades 7,8,9 → two each), then order them so consecutive sets differ in grade where possible.
4. **Pick N codes for maximum coverage**: for each set, pick a code **whose 年級 matches that set's assigned grade**, rotating the **strand** (N → A → F → G → S → D → R → …) so consecutive sets differ in strand where possible; do not repeat a code until every distinct code in the (grade-filtered) pool has been used once. If `N` exceeds the distinct codes available for an assigned grade, only then reuse a code — and when reused, force a *different* PISA context and topic.
5. **Rotate the PISA context** across the N sets (個人 → 職業 → 社會 → 科學 → …) so the batch isn't all one context.
6. For each triple, choose the everyday **topic** and the 詮釋/評估 **核心問題 type** via `references/interpret_evaluate_types.md` (依 領域 × 情境)。**v3:先看該碼的 `kc_type`——落在 `procedure`/`fact` 的碼不要拿來當整組題的核心,依 Step 2.2.5 改挑鄰居的 concept/principle 型碼當 Q3/Q4 主 KC,否則整批會出現一片 `kli_alignment` WARN**, **anchoring each set's core on a specific misconception or operational definition** (Step 1.1 不可省略的條件 #3;**迷思優先查 `references/error_types.md` 該組代碼的官方錯誤類型**) and making the **評估 cores span both families** (主張 / 抉擇) across the batch. **Also vary the Q1 形成 type (F1–F7) across the batch** — don't let every set's Q1 be F1 列式 — **and spread the 詮釋/評估 types (I/E codes) across the N sets, additionally avoiding codes in `references/recent_types.md`**(情境合理性優先;僅在同樣合理時才為了多樣性換型). **Each set's chosen setting must clear the 情境避免重複 rule** (Step 1.1 不可省略的條件 #5): its central load-bearing noun/vehicle must not appear in `references/reserved_settings.md`, and should avoid `references/recent_settings.md` (both the setting column and the **迷思 column**); no two sets in the batch may share the same setting noun, **and no two sets in the batch may lock onto the same misconception / operational definition**(同批迷思不重複——迷思重複比情境重複更容易被使用者察覺).
6b. **每組寫出 Step 1.1 的兩行宣告〔詮釋切入點〕/〔評估依據〕**（規格見 `references/core_design.md`）——批次沒有選單、沒有人工過濾，這兩行是唯一擋得住「情境無法支撐 Q3/Q4」的關卡。**把 N 組的宣告一起印在計畫表下方**，讓使用者在生成前就看得出哪幾組比較虛；宣告寫不出來的組當場換情境，不要留到 B3 才發現。**批次的集合層級規則：同一種依據 B 不宜超過半數**（選單模式對應的是「四張卡的 B 不得全部相同」）——一批十組全是「符不符合規格」，情境再新老師也會覺得公式化。分散顧在**批次這一層**，不綁死任何一組的選擇：某一組真的最適合 B1 就用 B1，但規劃時要主動把其他組往 B2/B3/B4/B5 帶。
7. **評估型覆蓋率（E1/E4 保底規則）**:**批次超過 6 組（N>6）時，批內至少一組的 Q4 必須用 E1（誤導性圖表識讀）或 E4（抽樣與代表性）；超過 12 組（單批上限 12，此檔位適用於跨批彙整成題庫時）則 E1、E4 皆須至少各一組。** 規劃 triples 時就要預留能承載的組：E1 需 D 領域、情境帶一張可質疑的統計圖（用 `make_chart.py` 的 `y_start` 製造縱軸截斷誤導圖）；E4 需 D 領域、情境明確描述抽樣/調查做法（在哪抽、抽多少、怎麼抽）。這兩型是媒體識讀/統計素養的核心，長期缺席會讓題庫的評估題偏向 E5 反思型（歷史教訓：一批 10 組 Q4 有 7 組 E5、E1/E4 掛零）。

Show the user the plan as a short table first （set # | 年級 | 代碼（條目） | 情境 | 核心型 | **切入點 A#** | **依據 B#**）， then proceed — no confirmation needed。**A/B 兩欄直接進表**，不要另外附在下方——整批的 B 一字排開時，「十組有八組都是 B1」一眼就看得出來，那正是這張表最該擋下的東西。

### Step B2 — 派 N 個子代理，一組一個（v4）

**N 組彼此獨立，一組一個子代理。** 這是 v4 最主要的改動：v3 由同一個流程連寫 N 組，第五、六組開始的品質下降不是能力問題，是前面幾組的內容把工作記憶佔滿的必然結果。改成一組一個代理、各自從乾淨的起點開始之後，第六組與第一組的條件完全相同。

**併發與分批。** `--agents:` 管的是**同時**幾個在跑，不是總共派幾個——不管併發設多少，**永遠是一組一個代理**，這是品質不衰退的來源。同時最多 `--agents:`（批次預設 5）個；N 大於上限時**先送出上限數量，回來一個補送一個**，不要一次送出十幾個。

- `--agents:1`（含）以上都**照樣一組一個代理**，只是同時在線的數量不同 → **品質相同，只有時間差**。`--agents:1` 就是一個跑完再派下一個。
- `--serial` 才是**完全不派代理**：主流程自己連寫 N 組，前面幾組的內容會累積下來，後段就會回到 v3 的品質衰退。退回這條路時要在對話裡說一句。

兩者不可互相取代。環境吃緊、或想一組一組看著跑時，用 `--agents:1`，不要用 `--serial`。

**檔案隔離（不隔離會互相覆蓋）：** 每組的暫存目錄固定為 `/tmp/set_{k}/`，數值驗算腳本為 `/tmp/set_{k}/check.py`，產生的圖檔一律加 `set{k}_` 前綴。這一條要寫進派工單——並行的代理若都寫 `/tmp/chart.png`，後跑完的會蓋掉先跑完的。

每份派工單（自給自足，代理沒有這段對話的記憶）：

```
你是 PISA 數學素養題的命題者。你只負責一組四題，這是第 {k} 組（共 {N} 組）。

【必讀，動筆前讀完】
{SKILL_DIR}/SKILL.md 的 PHASE 2 全部（Step 2.1 – 2.6.6）與 §Step 1.1 卡片內容規格，
以及 references/ 下的 core_design.md、quality_guidelines.md、interpret_evaluate_types.md、
error_types.md（查你這組主碼那一段）、error_paths.md、content_links.md、pisa_processes.md、
pisa_levels.md、style_guide.md、taiwan_terms.md。

【B1 已經決定，不得更動】
- 年級：{grade}／課綱代碼：{code}（條目全文：{...}）
- PISA 情境類別：{個人|職業|社會|科學}
- 生活主題方向：{topic}
- 鎖定的迷思或操作型定義：{error_types.md 官方錯誤類型原文}
- 〔詮釋切入點〕{A#}：{A_desc}
- 〔評估依據〕{B#}：{B_desc}（{現有|待補}）
- 詮釋/評估 核心型：{I# / E#}
- 難度基準：{--L 及各題覆寫}／規準：{附|不附}

【必須避開】
- 永久黑名單情境名詞（命中即作廢）：{reserved_settings.md 全文}
- 近期已用的情境與迷思：{recent_settings.md 全文}
- 本批其他組已佔用的情境名詞與迷思：{清單}

【你自己要跑完的關卡，缺一不可】
1. 動筆前先想 ≥2 個候選情境再擇優（比較哪個更能承載指定的迷思），不要拿第一個想到的
2. Step 2.6.2 數值驗算：寫 /tmp/set_{k}/check.py，所有 assert 通過。
   評估題「主張成立與否」的判定也要寫成 assert，不是只驗數字
3. Step 2.6.5 跨域檢查、Step 2.6.6 詮釋題句式潤飾（潤飾要在驗證之前做）
4. 把這一組寫成單組 Markdown 存到 /tmp/set_{k}/item.md，跑
   python3 {SKILL_DIR}/scripts/normalize_punct.py --input /tmp/set_{k}/item.md
   python3 {SKILL_DIR}/scripts/validate_item.py --input /tmp/set_{k}/item.md
   有 FAIL 就修到全過為止；WARN 逐條看過，判斷要修還是留

【交付】
最後一則訊息只回傳這一組的完整 Markdown（含四題、參考答案、規準、以及題組開頭的
〔詮釋切入點〕/〔評估依據〕兩行宣告），前後不要加任何說明文字。
另在第一行加一句註解行 `<!-- set:{k} setting:{情境名} 迷思:{...} B:{B#} 圖檔:{清單或無} -->`，
主流程要靠它做跨組檢查。
```

All Phase-2 rules（A–E、D-2、不得提示工具、詮釋/評估題不得純計算）仍然逐組適用——並行只換了執行者，沒有放寬任何一條。

### Step B3 — 收組、複驗、跨組檢查，然後合併交付

**主流程不採信代理的自檢結果。** 每個代理只看得到自己那一組，而且它有為自己的產出辯護的傾向。下面第 1、2 條是並行之後**唯一**還看得到全局的關卡，不能省。

1. **逐組複驗（重跑，不是重讀）**：把每組回傳的 Markdown 存成單組檔，主流程自己再跑一次
   `python3 scripts/normalize_punct.py --input <檔>` 與 `python3 scripts/validate_item.py --input <檔>`。
   有 FAIL → 把該組**整組重派一次**（派工單附上 FAIL 清單），只重派一輪；第二輪還 FAIL 就由主流程自己修那一組。
   代理沒回傳、回傳不是完整題組、或缺註解行 → 同樣由主流程自己生成該組，不重試第三次。
1b. **情境真實性逐組複核**：批次跳過了選單，也就跳過了「使用者一眼看出情境很怪」這個唯一的人工過濾點——**批次模式的情境失真風險結構性地高於選單模式**，而並行不會改善這一點。主流程逐組寫下 Step 1.1 不可省略的條件 #6 的三個答案（內部作業，不輸出給使用者）：這個角色為什麼要蒐集這筆資料？他本來就會累積嗎？這個數量合理嗎？任何一組答不出來就重派該組，不要因為「其他五組都好」就放行。
1c. **逐組看 Q3 的句式**：`ambition_Q3_interpret` 這類關鍵詞檢查最容易被「在句尾補一個含關鍵詞的子句」繞過。主流程照 Step 2.4 的問句公式把每組的 Q3 重讀一次，判定屬於 OP1/OP2/OP3 哪一種並處理完（Step 2.6.6）。**代理也被要求做過這件事，但這正是最該複查的一項**——關鍵詞湊字數過得了機械檢查，過不了人讀。
2. **跨組檢查（只有主流程做得到）**：讀每組第一行的註解行，逐項比對——
   - 兩組的 `setting` 相同或明顯同義 → 後一組重派，指定不得使用該名詞；
   - 兩組鎖定同一個迷思 → 同上（**迷思重複比情境重複更容易被使用者察覺**）；
   - 同一種〔評估依據〕B# 超過半數 → 挑最容易改的一組重派，指定不同 B#；
   - N>6 時 E1／E4 保底規則未達成（見 B1 第 7 點）→ 重派一組去補；
   - 圖檔檔名有碰撞 → 更名並修正該組 Markdown 的引用。
   B1 的規劃已經把這些事前分配掉了，這一步是**檢查分配有沒有被遵守**，通常不會有事；有事就是規劃被代理擅自偏離了，重派那一組。
3. Assemble one **master Markdown** at `/mnt/user-data/outputs/[filename].md`:
   - a title `=== PISA 批次題組(共 N 組)===`,
   - a **summary table** （set # | 年級 | 代碼 | 情境 | 主題 | 核心設計 A#/B#），
   - then each validated set in full, separated by a clear divider and a per-set header `── 第 k 組 / N ── [年級] [code] [情境]:[主題] ──`.
   （合併後**整份再跑一次** `normalize_punct.py`，`fullwidth_punct` 才會過。）
4. Render **one combined .docx** with `scripts/generate_docx.py` (`--title "批次題組(共N組)"`).
5. **寫回近期情境（兩欄格式，維持跨批次多樣性）**：把這 N 組各自的「核心情境名|鎖定迷思」一次寫回滾動清單 —— `python scripts/update_recent.py --add "情境1|迷思1" … "情境N|迷思N" --types "F2,I3,E2,…"`（情境以名避免重複留最近 250；題型留最近 6），讓下一次批次自動避開這批用過的情境、迷思**與題型**。
6. `present_files` both, then a one-line summary （e.g. 「已生成 6 組，涵蓋 N-7-9、A-8-3、F-9-1…，跨七~九年級」）。**若有任何一組是重派過的或由主流程接手生成的，在這句摘要裡一併說明是哪幾組**——使用者有權知道哪幾組沒有一次過關。

**Filename**: auto = `PISA_批次{N}題組.docx`; `--filename:` overrides. `--download:none` → skip files, just stream the sets.

**What stays auto in batch**: scenario, topic, context, and (unless constrained) code & grade. **What the user can still pin**: `--grade:`, `--codes:` / positional code, `--L:`, `--no_rubric`, `--lang:`, `--filename:`, `--download:`, `--serial`, `--agents:`.

---

## PHASE 1 — context-card proposal

### Step 1.0 — Resolve inputs (DO NOT rely on memory)

**If a code is given**: open `references/curriculum_content.csv`, find the **exact row** matching it, and extract 年級 (fixes grade), 知識領域 (fixes strand), 學習內容條目及說明， 備註 (constraints), and 對應學習表現 → look that up in `references/curriculum_performance.csv`. If the code isn't found, say so and ask the user to correct it — never fabricate content for an unknown code. **同時查兩個手冊對照檔**:(a) `references/error_types.md` 該碼的「錯誤類型」段落 → 帶進 Step 1.1 當迷思鎖定的第一優先來源；（b） `references/content_links.md` 該碼的先備/連結/後續 → 帶進 Step 2.2（次碼合法性）與核心問題設計（「後續」概念不得成為作答必需，否則超綱）。

**If only a 主題 is given (no code)**: there is no pinned strand/grade. The 主題 themes the four cards; each card will be matched to its own appropriate 課綱 code(s) during Phase 2 (Step 2.2), and 適用年級 is then set from the highest assigned code (existing rule). Keep all four cards at a coherent, sensible grade band for the topic.

State a one-line resolution, e.g.:
> 「N-7-9 = 七年級・比與比例式（比、正比、反比）；主題=班級成績。為這個主題生四種情境框架……」 (code+topic)
> 「主題=班級成績，未指定代碼；為四種情境各自配適合的數學……」 (topic only)

### Step 1.0.5 — Menu or auto?

The four-card menu appears **whenever a context still has to be chosen**:

- **If `--context:` names a single PISA context (個人/職業/社會/科學), OR `--auto_pick` is set → AUTO MODE (mode 4).** Do NOT call `ask_user_input_v0`. 
  - With a single `--context:` → build just **that one** card （its scenario + 詮釋/評估 核心問題 + 鎖定的迷思/操作型定義 + **〔詮釋切入點〕/〔評估依據〕**, per Step 1.1's rules, including 不可省略的條件 #3） and go straight to PHASE 2.
  - With `--auto_pick` (and `--context:all`) → build the four cards (Step 1.1) but instead of presenting them, pick the one with the strongest evaluate/interpret tension, say which in one line, and go to PHASE 2.

  **自動模式的補償規則（重要）。** 選單模式裡，使用者點選那一下就是唯一的人工過濾點；自動模式把它拿掉了，所以**那兩行宣告改由對話輸出來補**：進入 PHASE 2 之前，先把選定那張卡的〔詮釋切入點〕與〔評估依據〕**原樣印到對話裡**，再開始生成。使用者沒得選，至少事後看得到當時是怎麼想的，也能回頭追責。宣告寫不出來就換情境——這一條在自動模式一樣是強制要求，不因為沒人在看而放寬。
- **Else (`--context:all`, default, no `--auto_pick`) → MENU MODE (modes 1–3).** Continue to Step 1.1, present the four cards, and wait for the user's pick.

### Step 1.1 — 產生四張情境卡（v4：四個子代理各寫一張）

四張卡由**四個並行的子代理**產生，一個代理負責一個 PISA 情境。主流程負責前置分派與收卡檢查，本身不寫卡。

> **不派代理的情況只有兩種**：給了 `--serial`，或 `--context:` 指定單一情境（只要一張卡，沒有東西可以並行，派代理只是多一層來回）。這兩種由主流程依 §Step 1.1 卡片內容規格自己寫。
>
> `--agents:` 不影響「派不派」，只影響「同時派幾個」：設 `2` 就是兩張兩張來，設 `1` 就是一張一張來——**四張卡仍然是四個各自獨立的代理**，卡與卡之間不會互相沿用骨架。設超過 4 沒有意義（總共只有四張卡）。

#### Step 1.1a — 主流程的前置分派（派工前必須做完）

並行的代理彼此看不見，**碰撞只能事前避免，不能事後協調**。所以派工前要把四張卡之間會互相干擾的東西全部先分配掉：

1. **課綱資料**：Step 1.0 已從 `curriculum_content.csv` 讀出的年級／領域／條目全文／備註／對應學習表現，原文備妥。
2. **分派四個不同的迷思**：讀 `references/error_types.md` 該碼的錯誤類型段落，挑**四個彼此不同**的官方錯誤類型，一張卡一個（照官方描述原文帶過去，不要自己改寫成泛稱）。該碼的官方錯誤類型不足四個時，不足的標「自選」，並在派工單附上「已被其他卡佔用的迷思」清單讓代理避開。**這是四張卡不會撞在一起的主要槓桿**——迷思一分開，情境幾乎不可能再重疊。
3. **抄出兩份清單的內容**：`references/reserved_settings.md` 全文與 `references/recent_settings.md` 全文要**逐字放進派工單**，不能只給檔案路徑（代理未必讀得到那份檔，而且讀檔比貼文字慢）。
4. **分派〔評估依據〕建議型別**：四張卡的 B# 不得全同。起手式為 個人→B2、職業→B1、社會→B3、科學→B5；代理可以偏離，但要在卡片上寫一句理由。

#### Step 1.1b — 一次送出四個子代理呼叫

四個呼叫寫在**同一則訊息**裡。每份派工單必須自給自足——代理沒有這段對話的記憶：

```
你是 PISA 數學素養題「情境卡」的產生者。你只負責一張卡，PISA 情境類別 = {個人|職業|社會|科學}。

【必讀，動筆前讀完】
1. {SKILL_DIR}/SKILL.md 的 §Step 1.1 卡片內容規格（不可省略的條件 #1–#6 與五個欄位）
2. {SKILL_DIR}/references/core_design.md（A1–A5 與 B1–B5 的完整定義與判準）
3. {SKILL_DIR}/references/interpret_evaluate_types.md（I1–I6 / E1–E5）
4. {SKILL_DIR}/references/pisa_processes.md 的 §詮釋 與 §評估

【已定死，不得更動】
- 課綱代碼：{code}（{年級}／{領域}／條目全文：{...}／備註：{...}）
- 對應學習表現：{...}
- 主題：{主題，或「未指定」}
- 你這張卡要鎖定的迷思或操作型定義：{error_types.md 的官方錯誤類型原文}
- 你這張卡的〔評估依據〕建議型別：{B#}（要偏離就在 B_reason 寫一句理由）

【必須避開】
- 永久黑名單情境名詞（命中即作廢）：{reserved_settings.md 全文}
- 近期已用的情境與迷思（盡量避開）：{recent_settings.md 全文}
- 其他三張卡已被指派的迷思：{三筆清單}

【只回傳一個 JSON 物件，前後不要有任何其他文字】
{"context":"職業","setting_noun":"單一名詞，這張卡的關鍵載具或場景",
 "情境":"2–3 句、含具體數字","A":"A3","A_desc":"拿掉數字仍說得出東西的一句話",
 "B":"B1","B_desc":"可以直接貼進 Q4 題幹的那一句話","B_status":"現有|待補",
 "B_reason":"偏離建議型別時才填","迷思":"具體陳述，不是泛稱",
 "核心問題":"詮釋或評估的終點問題，不是計算",
 "核心來源":"A3 或 B1","核心型":"I2 或 E4"}

【回傳前逐條自檢，不通過就改到通過】
- setting_noun 不在黑名單裡，也不是近期清單上的同義詞
- A_desc 拿掉數字之後還說得出東西（✅「比值不隨批量改變」／❌「每公升含 3/203 公升」）
- B_desc 是一句能直接貼進 Q4 題幹的話（❌「之後補一個濃度標準」）
- 核心問題不能靠單次計算或生活常識回答，且真的從 A 或 B 長出來
- 不可省略的條件 #6 的三個問題你都答得出來（不必寫進 JSON；答不出來就換情境重寫）
```

#### Step 1.1c — 主流程收卡與碰撞檢查（不可省略）

四張卡回來後，主流程做**只有它做得到**的事——代理各自只看得到自己那一張：

1. **情境碰撞**：兩張卡的 `setting_noun` 相同或明顯同義（「影印放大」與「掃描放大」算同義）→ 保留先回來的那張，另一張**重派一次**，派工單加一行「不得使用 {已佔用名詞} 及其同義場景」。
2. **迷思碰撞**：同上處理。
3. **B 型別分布**：四張的 B 全部相同 → 挑一張重派，指定不同的 B#。
4. **黑名單複驗**：主流程自己再掃一次 `reserved_settings.md`，**不採信代理的自檢結果**。
5. **A_desc / B_desc 空洞**：拿掉數字就沒有內容的 A、或不能直接貼進題幹的 B → 重派該張。

**重派只做一輪。** 第二次還撞，就由主流程自己改寫那張卡，不要無限往返——把退回理由餵回去，代理會傾向去滿足那句理由而不是滿足背後的要求（同樣的病在關鍵詞檢查上已經發生過）。任一代理沒回傳、回傳的不是合法 JSON、或欄位缺漏，也一樣**由主流程自己補生那張卡**，不重試第三次。

主流程把四張 JSON 轉成 Step 1.2 的呈現格式，接著往下走。

#### Step 1.1 卡片內容規格

（以下是每個代理都要照著寫的規格；`--serial` 時由主流程自己照這份寫。）

How the four differ depends on whether a 主題 was given:

- **No 主題 (mode 1, code only)** → the four cards are **four *different* everyday settings**, one per context, all carrying the code's math. （e.g. N-7-9 → 個人：螢幕縮放；職業：影印放大；社會：地圖比例尺；科學：稀釋。）
- **主題 given (modes 2/3)** → the four cards are **four *framings of the same 主題*** across the four contexts. Keep the topic recognisably the same; only the life-setting (and thus the numbers and the core question) changes per context. (e.g. 主題=排隊時間 → 個人:手搖飲取餐等候;職業:客服通話等候;社會:醫院門診候診;科學:儀器反應時間。) If a code is also given (mode 3), **all four framings must carry that code's math**; if no code (mode 2), give each framing its own fitting math.

The four PISA contexts (the setting):

| 中文 | English | 涵蓋 |
|---|---|---|
| **個人** | Personal | 自己、家人、同儕、日常個人決定 |
| **職業** | Occupational | 工作、職場任務、薪資、專業流程 |
| **社會** | Societal | 社區、公共政策、經濟、公民議題 |
| **科學** | Scientific | 自然、科技、醫療、環境 |

**每個情境都要滿足的不可省略條件：**


1. **Everyday and concrete — small life events are encouraged.** This skill exists to reach the kind of *small, ordinary* situations a news feed never surfaces: 螢幕縮放、地圖放大、食譜加倍、影印機放大縮小、調飲料加水、手機電量、停車費、班費分攤。Prefer a tiny vivid situation with crisp numbers over a grand abstract one. State explicit numbers and rules in the scenario.
2. **非拆不可 (the math is structurally required).** The scenario must *force* the load-bearing math — the code's math if a code was given, otherwise the math this framing naturally needs — not merely decorate a bare calculation. Test: could a student answer the eventual 詮釋/評估 question **without** invoking that concept? If yes, the setting is a fake wrapper — replace it.
3. **帶得起一個迷思或操作型定義（選情境的首要篩選條件）.** Do NOT pick a setting and then hunt for a core afterward. **迷思來源的優先順序：先查 `references/error_types.md` 中主碼（給了代碼時）的官方「錯誤類型」段落**——課程手冊為每條學習內容整理的真實學生錯誤，是迷思鎖定的第一優先彈藥庫；從中挑一個該情境承載得起的錯誤類型當〔鎖定的迷思〕，並在卡片上照官方描述具體陳述（如「誤將放大率 k 當成面積放大率」而非泛稱「比例迷思」）。官方錯誤類型無合適者（或只給主題、無代碼），再用通用迷思清單或自創。**As you choose each context's setting, prefer the one that naturally hosts a stickable misconception** （縱軸不從0、同面積≠同周長、排序第一≠累積門檻、平均≠多數、賭徒謬誤、來回≠單程、放大率與面積混淆…） **or that can carry an operational definition** （a novel rule like 主打商品=累積>7/10）. This tension is the engine of a high-level 詮釋/評估 question, so it is a **primary selection criterion**, not an afterthought. If none of your candidate settings for a context has any such tension, that is the signal to look for a different setting — keep searching until the setting comes *with* its misconception/definition.
4. **Make the four cards genuinely distinct.**
   - *Code-only (mode 1)*: four **different everyday settings**, one per context — do not ship four flavours of one manipulation (e.g. four kinds of "zoom").
   - *主題 given (modes 2/3)*: keep the topic **recognisably the same**, but make the four contexts genuinely different life-situations — different actors, numbers, and **a different 核心問題 per card** — so the four are not near-duplicates with the label swapped.
5. **情境避免重複（不得重用 skill 內建範例，且盡量避開最近用過的）——含「迷思層級」的避免重複.** 每張卡的核心情境（它的關鍵載具/場景名）要過**兩道把關**:(a)**不得命中** `references/reserved_settings.md`（策展永久黑名單：調色盤/範例/標竿庫）——命中即 **FAIL(reserved_setting)**;(b)**盡量避開** `references/recent_settings.md`（最近 250 個自動累積的已用情境）——命中只 **WARN(recent_setting)**，提醒換新以維持跨批次多樣性，但不硬擋（讓真正最合適的情境冷卻、退出視窗後仍可重用，避免情境池被掏空）。選定情境前先自問：「這個載具/場景名是不是調色盤或範例裡出現過的（披薩、抽獎、無人機…）？是不是最近這幾批剛用過的？」兩者都盡量避開、一開始就選全新的。
   **迷思也要避免重複**:`recent_settings.md` 的每筆是「情境名|迷思」兩欄——選卡時同時掃第二欄，**盡量避開近期已用過的迷思/操作型定義**（連續多批都出「縱軸截斷」，情境再新老師也覺得公式化；迷思重複是題庫使用者最容易察覺的重複）。驗證器對命中者發 `recent_misconception`(WARN)。**生成交付後，要以「情境名|迷思」兩欄格式把這次用過的寫回 recent 清單**（見下方寫回步驟），讓情境與迷思都越用越不重複。

6. **情境的行動者動機必須真實（v3.1 新增，與 #2「非拆不可」同等重要）.** 現象真實 ≠ 情境真實。定稿每張卡之前，**逐字回答這三個問題**:
   - **(a) 這個角色為什麼要蒐集/使用這筆資料？** 他的動機是什麼？
   - **(b) 他的工作或生活裡，本來就會累積這筆資料嗎？** 還是要為了這道題特地去做一件平常沒人做的事？
   - **(c) 這個數量、頻率、精度在現實中合理嗎？**

   三題有任何一題答不出來，**換情境，不要硬套**。反例（真實發生過）：「早餐店店員把吐司每一次滑落的結果都記下來，連續 $200$ 次」——吐司奶油面朝下的**物理現象**是真的，但**沒有店員會為此建檔**,$200$ 次也是好幾個月的損耗量。正確做法是找**本來就會產生紀錄的角色與場景**：品管抽驗紀錄、機台維修單、售票或 POS 系統、觀測站、健檢報告、報修工單。

   **課綱條目的原生情境與指定的 PISA 情境衝突時，換碼或換情境類別，不要硬套。** 例：D-9-3「不具對稱性物體（圖釘、圓錐、爻杯）之機率探究」設想的是**課堂探究活動**，天生適合「科學」情境；硬塞進「職業」就會逼出一個沒人會做的觀測行為。

   驗證器 `scenario_plausibility` 會在「情境出現大量次數 + 個人記錄動詞」時 WARN 提醒你回答這三問（它只抓得到最典型的一種形態，**這條主要還是靠人判斷**）。

**Everyday-setting palette (inspiration only — vary it every run, never just copy):**

> ⚠️ **情境避免重複是強制規則（有關卡）。** 下表與本 skill 各範例檔裡出現過的情境名詞，都已收進
> `references/reserved_settings.md` 的黑名單；`validate_item.py` 會掃描題目的「標題 + 情境描述」,
> 命中任一保留詞即 **FAIL(reserved_setting)**。所以調色盤只示意「這個領域可以承載哪種數學」,
> **絕不可把表中的場景名直接拿來當情境**（例如 S 不可出「披薩」、D 不可出「抽獎」、不可沿用「無人機」）。
> 請把它當「已用過、請另想」的反例清單：看完後往**沒列在表上**的方向另闢生活場景。

| 領域 | 一些可承載該領域數學的生活場景（示意，勿照抄） |
|---|---|
| **N 比例/正比反比** | 螢幕/地圖縮放、食譜份量加倍、影印放大率、果汁加水稀釋、匯率換算、油耗、班費分攤 |
| **A 代數（方程式/不等式）** | 兩家方案費率比較、手搖飲買幾杯回本、停車計時收費、分期付款、加油站集點 |
| **F 函數** | 手機資費階梯、冷氣溫度與電費、存錢計畫、影片下載進度、彈簧伸長 |
| **D 機率/統計** | 抽獎、扭蛋、班級成績分布、體溫量測、超商集點中獎、問卷比例 |
| **S 空間與形狀** | 房間鋪地磚、包裝紙裁切、披薩大小划算、收納箱體積、太陽能板面積 |
| **G 座標幾何** | 地圖定位、捷運站相對位置、手機尋找裝置、寶可夢座標、停車場格位 |

For **each** of the four scenarios, write **five things — in this order (順序不可倒)**。
**核心問題是 A/B 的產物，不是它們的標籤**：先寫核心問題再回頭補一個 A/B 代號，只會得到
「填得漂亮但空洞」的宣告。規格見 `references/core_design.md`。

**1. 情境** —— a 2–3 sentence everyday situation with concrete numbers (this becomes the eventual 【情境描述】 seed).

**2.〔詮釋切入點〕(A1–A5)** —— 這個情境裡有什麼**數字之外的結構**可以被翻譯：
`A1` 不變量 / `A2` 約束·邊界 / `A3` 轉折·離散 / `A4` 分布 / `A5` 關係的方向或形狀。
**這一項補不出來**——詮釋要的是情境本身的結構，寫不出來就**換情境**。
判準：拿掉數字之後這句話還說得出東西嗎？（✅「比值不隨批量改變」/ ❌「每公升含 3/203 公升」）
**起手式看領域**（N→A1、A→A2、F→A3、D→A4、S/G→A2），但那只是菜單不是查表——
**依這一題實際關鍵的領域挑，不是依主碼的字母**；每格的備選見 `core_design.md` §3.1。

**3.〔評估依據〕(B1–B5)** —— 拿什麼來讓學生**下判斷**:
`B1` 判準·規格 / `B2` 競爭方案 / `B3` 可疑主張 / `B4` 假設變動 / `B5` 模型的簡化。
**這一項可以後補**，但必須現在就寫出**要補的那句話**，並標 `(現有)` 或 `(待補)`。
判準：寫出來的那句話能不能直接貼進 Q4 的題幹？不能就是還沒想清楚。
（❌「之後補一個濃度標準」「讓某人說一句錯的話」——沒有內容等於沒宣告）
**起手式看 PISA 情境類別**（個人→B2 抉擇、職業→B1 規格、社會→B3 主張、科學→B5 模型），
同樣只是菜單；選菜單以外的組合可以，**在卡片上補一句理由**即可（見 `core_design.md` §3.3）。
**四張卡的 B 不得全部相同**——多樣性顧在卡片集合這一層，不綁死任何一張卡的選擇。

**4.〔鎖定的迷思 / 或操作型定義〕** — name the specific misconception the core targets, or the operational definition it introduces. This is **shown on the card** so the user picks with the tension visible. (If, after a real search, a context genuinely cannot host one, say so explicitly and prefer a different setting per 不可省略的條件 #3 — do not silently drop it.)

**5. 核心問題（要標明「核心來自 A# 或 B#」）** = the item's 詮釋/評估 **destination** (NOT a computation). Read `references/pisa_processes.md` §詮釋 and §評估 first: a 核心問題 is "把數學結果翻譯回情境並判斷其意義/合理性", or "用數學證據評斷一個主張、比較或侷限". It is the high-cognitive question worth asking about this setting. **它必須從第 2 或第 3 步長出來**：來自 A 的核心由 Q3（詮釋）實現，來自 B 的核心由 Q4（評估）實現；寫不出來源，就表示這個核心是憑空想的，回頭檢查 A/B。
  - **Choose the core CONTENT-FIRST, aiming for the highest authentic cognitive demand.** Ask: *what is the most worthwhile 詮釋/評估 question THIS situation genuinely supports?* — then pick the one that demands the **highest-level reasoning** the situation can carry. The catalog (I1–I6 / E1–E5) is an **inspiration list, not a quota to fill**: use the strand→context columns to spot candidates, but let the situation (and the misconception it can host) decide. Don't force a situation into a type it can't carry (that produces fake 詮釋/評估).
  - **The core MUST clear the high-level bar** (this is what "good" means — match the expert v2 examples): it must require **判斷、說明理由、找反例、推廣、或批判**, with the **mathematics load-bearing** — NOT just compute or read off a value. Prefer cores that ask the student to *evaluate a claim, justify a decision, generalise a pattern, or expose a fallacy*. A core that a student can answer by a single calculation or by everyday common sense FAILS the bar — rewrite it.
  - **Anchor the core on ONE specific misconception where possible** (catalog §3: 縱軸不從0、同面積≠同周長、排序第一≠累積門檻、平均≠多數、賭徒謬誤、來回≠單程…) — a core built on a real misconception carries the most tension. Where it fits, use the **operational-definition technique** (catalog 技巧 A): introduce a novel rule (e.g. 主打商品=累積>7/10) in the scenario, have Q1/Q2 apply it, and the 評估題 judge a claim about it.
  - ✅ 評估 core （D-9-1 社會·某薪資報導）：「有人說『平均5.2萬代表多數人月薪約5萬』，請用盒狀圖評斷」（關鍵 = 中位數/離散）
  - ✅ 詮釋 core （N-7-9 科學·稀釋）：「把濃縮液加水變成 3 倍量後，濃度的變化代表什麼？」（關鍵 = 反比/比值）
  - ❌ NOT a core question:「求比例尺 1:30000 時螢幕顯示幾公分」← 那是運用（計算），是鋪路步驟，不是終點。

If a code was given, all four cards sit at the **same grade** (the code's grade) and use the code's concept as the load-bearing tool (RULE D-2). If only a 主題 was given, keep the four cards at a coherent grade band and let each card's core rest on its own fitting concept.

**Balance the 評估 core types across the four cards (this is what makes the 評估題 vary).** A 評估 核心問題 comes in two families — and you must NOT make every 評估 card the 主張 family:
- **主張評估 (claim)**:「某人說 X，評斷對不對」。
- **what-if / 抉擇評估 (hypothetical / decision)**:「如果情境改成 Y（假設變化），會發生什麼？該選哪一個？這樣好不好？」——以假設情境（what-if）或方案抉擇（decision）為驅動，而非評斷一句現成主張。

Among the four cards, make the 評估-type cores span **both** families (e.g. one 主張, one what-if/抉擇), alongside any 詮釋 cores. The catalog tags each 評估 type with its family (E1/E3/E4 = 主張;E2/E5 = 抉擇·what-if), so spanning families falls out of picking different E-types. **Do NOT let all 評估 cards default to the 主張 form** — that is exactly the homogenization to avoid. The family a user picks here is what Phase 2's 評估題 will realize, so the variety must be seeded at the menu.
- ✅ what-if/抉擇 core （N-7-9 社會·地圖）：「若某旅遊網站只能印一種比例尺的地圖給所有遊客，該選 1:25000 還是 1:50000？用數學理由說明」（關鍵 = 反比；抉擇驅動，非評斷主張）

### Step 1.2 — Present the four cards and wait for the pick

First **stream a short message** listing the four scenarios in readable detail （情境 · 一句場景 + 核心問題 + 〔鎖定的迷思/操作型定義〕 + **〔詮釋切入點〕與〔評估依據〕兩行宣告**）， so the user can read — and see each card's tension — before tapping。**那兩行是卡片之間最有鑑別度的資訊**：一張只寫得出「讓某人說錯話」的卡，跟一張寫得出具體規格的卡，使用者一眼就分得出哪個比較實。 Then call `ask_user_input_v0` (single_select) with one button per card.

Suggested button labels （context · 一詞場景 · 詮釋/評估）：
- `個人·(情境一詞)·評估|(短描述)`
- `職業·影印放大·詮釋|放大率與紙張用量的關係`
- `社會·(情境一詞)·評估|(短描述)`
- `科學·稀釋濃度·詮釋|加水後濃度怎麼變`

(`--context:[single]` and `--auto_pick` were already branched at Step 1.0.5 → AUTO MODE, so they never reach this presentation step. This step runs only in MENU MODE, i.e. `--context:all`.)

After the user picks, the chosen （context + everyday scenario + 詮釋/評估 核心問題 + **〔詮釋切入點〕/〔評估依據〕**） is **binding** for Phase 2 —— 那兩行會寫進題組的 `[基本資訊]`，並由驗證器回頭檢查有沒有兌現。

---

## PHASE 2 — 4-question generation & delivery

Phase 2 inherits two pins: the **everyday scenario** and the **詮釋/評估 核心問題**. The four questions are **ONE problem-solving arc on a single situation** — the 核心問題 is a real problem worth solving, and the mathematics is the **tool used to solve it**. Q3/Q4 (詮釋/評估) realize the core; Q1→Q2 (形成、運用) build the specific quantities, models, and insights that solving the core actually requires. **Every building question (Q1, Q2) must produce something that is genuinely USED on the way to the core** — if its result is never needed for the 詮釋/評估 questions, it is a disconnected textbook exercise and must be reworked to serve the core. All four questions interrogate the **same** situation; do NOT introduce a fresh unrelated sub-problem. All four are independent (RULE E). The grade and primary code are fixed by the user's input — do not drift to another strand or re-grade.

### The hard rules (A–E) — apply through all of Phase 2

Stated once here; full detail in `references/quality_guidelines.md`. The mechanical parts are enforced by `scripts/validate_item.py` (Step 2.8).

- **RULE A — clean scenario**: 【情境描述】 states facts only — zero questions/prompts, no source line.
- **RULE B — one ask per question**: each question asks exactly ONE thing — no (1)/(2)/(a)/(b), no two requests joined by 並/且/再; and in 詮釋/評估題 no explicit「請計算…」 (computation stays internalized).
- **RULE C — four processes in order**: exactly four questions — Q1 形成 / Q2 運用 (multi-step) / Q3 詮釋 / Q4 評估.
- **RULE D — information locality**: 【情境描述】 holds only data used by ≥2 questions; single-use data lives in its own question's body; the claim/comparison the 評估題 judges goes in Q4, not the scenario.
- **RULE D-2 — answer relevance**: every concept and every `[評量學習內容]` code must be load-bearing in the model answer — no decorative codes, no leaked tool/perspective hints in the prompt.
- **RULE E — independence**: Q2/Q3/Q4 must each be solvable even if an earlier answer was wrong. Achieve this by **restating the needed value/condition as a self-contained given, or by changing what is asked — always on the SAME core situation**. Never write「依第N題的答案/結果」. **重新陳述 ≠ 可以洩漏答案**:RULE E 管的是獨立性,不管劇透——把 Q2 算出來的數字印進 Q3/Q4 題幹,學生還沒被評到就先拿到答案。後題若本來就用不到那個值 → 刪掉;若真的需要 → 改成不必給出確切值的說法(「還差 1 公升」→「肥料不足以配足兩區」);值本來就在情境裡 → 不算洩漏答案。驗證器 `answer_leak_Qn`(WARN)會抓。 **Do NOT buy independence by importing a fresh, unrelated sub-problem** (a different trail, a third station, a separate dataset) — that snaps the scaffold toward the core and turns the set into disconnected textbook drills. Independence means *not chaining answers*, NOT *changing the problem*. Scaffolding is cognitive, not mechanical.

### Step 2.1 — Anchor the scenario

Turn the chosen everyday scenario into a concise 2–4 sentence 【情境描述】. State the setting and the key numbers/rules. **No questions, no source line** (RULE A). Keep only data that **≥2 questions** will use; push single-use data into the owning question (RULE D).

### Step 2.2 — Assign `[評量學習內容]` codes per question

**If a code was given**, it **is the primary load-bearing code** and anchors Q1–Q2 (and underlies the 詮釋/評估 questions). **If only a 主題 was given**, choose a primary code that the chosen card's core genuinely needs (the card already implied a concept) — that becomes this item's primary code. Either way, open `references/curriculum_content.csv` and give each of Q1–Q4 **1–3 codes**:
1. List the primary (load-bearing) code first.
2. Add a 2nd/3rd code only if the question genuinely uses it (RULE D-2) — verify by reading the code's description; never pad. **次碼優先取自主碼的「連結」欄**（課綱手冊明列的合法搭配）；要用連結欄以外的次碼時，須確認其在參考答案中確實是關鍵且不改變主碼的關鍵地位。**v3：驗證器 `secondary_code_linked_Qn` 會用 `kc_graph.json` 檢查次碼是否落在主碼的先備∪連結∪後續內，不在則 WARN。**
3. Keep load-bearing content within the primary code's strand and grade. A secondary cross-strand code is allowed only if genuinely used.

**適用年級** = the primary code's grade. The safety rule still holds: if any question legitimately needs a *higher*-grade code, 適用年級 becomes the **highest** grade among the chosen codes (a single grade, never a range) — but prefer to stay at the primary grade.

#### v3 接點 A — 每題加一行 `[知識成分]` KC 路徑（強制規則）

**先取子圖再標碼。** 在標碼之前先跑一次：

```bash
python3 scripts/kc_tools.py --code <主碼> --sub
```

拿到的一階子圖（約 2–4 KB）含主碼的條目、`kc_type`、先備/連結/後續、以及該碼的官方錯誤類型清單。**用這份子圖標碼，不要再翻 `content_links.md` / `error_types.md` 全文**——除非子圖不足以判斷。

然後**每題**在 `[題型]` 的下一行寫出 `[知識成分]`:**參考答案裡實際動用的 KC 序列**，由最關鍵的排到最輕：

```
[知識成分] N-7-9(principle) → N-6-6(concept,先備)
```

規則（驗證器強制檢查）：
- **路徑第一個 = 主 KC**，必須同時出現在該題的 `[評量學習內容]`(`kc_primary_in_codes_Qn`,FAIL)。
- **括號內的型別必須據實標註**，等於 `kc_types.csv` 記載的主型或次型；不可自創、不可為了通過 KLI 檢查而謊報（`kc_type_declared_*`,FAIL）。
- 路徑寫的是**參考答案真的用到的**知識，不是事後貼標。寫不出第二個 KC 就只寫一個——寧可短而真，不要長而假。
- 學生已具備、不必鋪墊的先備知識，在括號內加 `,先備` 標記（如 `N-6-6(concept,先備)`）。標了先備的節點**不納入超綱判定**。

#### v3 接點 B — 超綱自動判定（取代原本的人工對照）

原本要人工比對「後續」欄；現在改由 `kc_graph.json` 判：**路徑上任一未標「先備」的 KC，其年級高於適用年級 → `grade_overrun_Qn` FAIL。** 觸發時擇一處理：
- 改寫該題，讓解法回到適用年級的知識，或
- 把適用年級提高到路徑上的最高年級（仍是單一年級，不得寫成範圍）。

「先備」欄的概念仍可視為學生已具備、不必另行鋪墊。

#### v3.1 接點 H — 欠綱判定：關鍵知識必須留在本學段

超綱擋的是「太難」，欠綱擋的是「太淺」——後者更難察覺，因為它不會讓學生答不出來，只會讓題目看起來一切正常卻沒有評到該年級的內容。

**規則：`[知識成分]` 路徑上**未標「先備」**的 KC，年級必須 ≥ 本學段下限**（國中題 ≥ 7、高中題 ≥ 10）；違反 → `grade_underrun_Qn` **FAIL**。

- **往下取用是允許的**，但必須誠實標記：`S-5-2(procedure,先備)`。標了「先備」的節點不納入年級下限判定，也不納入超綱判定。
- 若某一題的數學**本來就只有國小程度**，那不是標記問題而是題目問題：換一個能作為關鍵的主碼，或改寫該題。
- 真實案例：八年級 S-8-11（梯形）題組的 Q2「兩款側板面積相差多少」，實際關鍵的是**國小 S-5-2 的梯形面積公式**，卻被硬掛在 S-8-7 上——這種題應該改寫成真正用到「中線 $=\dfrac{a+b}{2}$」這個八年級性質的問法。

### Step 2.2.5 — v3 接點 D:KLI 歷程—知識對齊（定核心之前先過這關）

**這是 v3 最重要的一條新規則。** 在往下設計 Q3/Q4 之前，先看主 KC 的 `kc_type`:

| Q3/Q4 主 KC 的型別 | 判定 | 怎麼辦 |
|---|---|---|
| `principle` | ✓ 最佳 | 直接做，核心落在律/定理/不變量/結構關係上 |
| `concept` | ✓ 可行 | 核心落在分類判準、表徵選擇、適用範圍上 |
| `procedure` | ✗ 危險 | 這題極可能退化成「情境常識題」——見下方處置 |
| `fact` | ✗ 不行 | 記憶型知識無法支撐任何詮釋/評估 |

**為什麼：** 程序型與事實型知識的學習歷程是「記憶與流暢」，它產出的是一個算得對或錯的結果，沒有可供詮釋的意義結構、也沒有可供評估的判準。硬要在上面出詮釋/評估題，學生真正拿來作答的會是生活常識，數學只是佈景——這正是素養題最常見、也最難自己察覺的失敗。

**主 KC 落在 procedure/fact 時的三個處置（擇一，不要硬出）：**
1. **換核心 KC** — 從子圖的「連結」欄找一個 concept/principle 型的鄰居當 Q3/Q4 的主 KC（Q1/Q2 仍可用原程序型碼）。例：主碼 `A-8-5 因式分解的方法`(procedure)→ Q3/Q4 改掛 `A-8-4 因式分解`(concept)。
2. **改寫核心問題** — 讓判斷落在**關係、不變量、適用範圍或判準**上，而不是落在算出來的那個數。
3. **承認這個碼不適合當素養題核心** — 純程序型代碼（如 `A-8-3 多項式四則運算`）本來就適合當 Q2 的關鍵內容，不適合當整組題的核心；此時把它降為次碼。

驗證器 `kli_alignment_Q3`/`kli_alignment_Q4` 只發 WARN 不硬擋（kc_type 分型初版必有爭議條目），但**看到這個 WARN 就要真的回頭看一遍，不要當雜訊放過**。`kli_alignment_Q1` 則檢查 Q1 的主 KC 不是 fact 型。

### Step 2.3 — Choose difficulty (by grade band)

Consult `references/pisa_levels.md` for the authoritative Level descriptors and the grade-band caps. Default distribution from `--L:` (base):

| 題號 | 歷程 | 預設 | 規則 |
|---|---|---|---|
| Q1 | 形成 | base | — |
| Q2 | 運用 | base+1 | **多步推理鏈**（≥2 步），比形成題高一級 |
| Q3 | 詮釋 | base+1 | — |
| Q4 | 評估 | base+1 或 +2 | 全組最高，受年級上限約束 |

Never exceed the grade band's hard cap (e.g. J1 cap = Level 4). If `--L:` would exceed the cap, generate at the cap and note the adjustment.

**v3 接點 E — 難度與知識深度的交叉驗證。** 驗證器 `level_kc_consistency_Qn` 會用 `[知識成分]` 路徑粗估一個 Level（型別權重 fact 1 / procedure 2 / concept 3 / principle 4，取最深者再加 0.5×（KC 數−1）），與該題宣告的 Level 相差 ≥2 時發 WARN。**這個粗估模型未經校準，只用來抓離譜情形**：宣告 Level 高而路徑淺，通常表示情境包裝厚、數學薄；宣告 Level 低而路徑深，可考慮調高。人工複核後可逕行忽略。

### Step 2.4 — Draft the four questions (work backwards from the core)

Read `references/pisa_processes.md` (the official four processes). **每題定稿時同步寫下 [題型] 標註行**（置於 [評量學習內容] 之後）：Q1 標 形成 F1–F7、Q2 標 運用的多步鏈型（算後比較/抽取套用/拆解合成/建模代入）、Q3 標 詮釋 I1–I6、Q4 標 評估 E1–E5 並附家族〔主張〕/〔抉擇〕——格式與慣例見 `references/interpret_evaluate_types.md` §〇之三（驗證器會檢查存在與格式）。標註必須忠實於題目實際的認知任務，不是事後貼標。**選型以「情境能設計出的合理問題」為主**；在同樣合理的候選類型中，參考 `references/recent_types.md`（最近用過的 F/I/E 代碼，自動滾動）**盡量避開剛用過的**——多樣性是次要考量，不得為了換型硬湊不合情境的題型（validator 命中僅 `recent_type` WARN，不硬擋）。Design the four questions as one arc on the **same** situation, so that working Q1→Q2 leaves the student holding exactly the tools the 詮釋/評估 questions need to settle the core — each question still standing alone via restated givens (RULE E), not via a new sub-problem.

- **Q1 形成 (Formulate)** — produces a **mathematical formulation**, NOT a number, NOT a judgement. **Pick the formulation type from `references/interpret_evaluate_types.md` §〇 (F1–F7) by 情境×strand, and do NOT default to F1 列式 every time** — formulating also means selecting a model (F2), picking the significant variables / discarding noise (F3), stating constraints & assumptions (F4), recognising the relationship type (F5), translating conditions into a table/diagram/inequality (F6), or **building/drawing the structure itself — partition a region, complete a calendar/table, mark a range on a map (F7)**. For geometry/chart/scheduling situations F7 is often the most authentic 形成. In a batch, spread the 形成 types across sets. If F1's model is trivial (<30 s for a typical student), prefer F2 (multiple-choice / multiple-true-false with **misconception-based distractors**, see `references/style_guide.md`) or another non-列式 type. **選擇題誘答的首選來源是該題所標代碼的官方「錯誤類型」**——依真實學生錯誤反推誘答選項(照該錯誤實際算一遍得到的錯誤值/錯誤式),優於憑空湊數字;style_guide 的誘答五類作為補充分類框架。

  **v3 接點 C — 誘答必須可追溯（強制規則）。** 官方錯誤類型現在掛在知識圖的節點上，每條有編號（`N-7-9-E1`、`N-7-9-E2`…），用 `python3 scripts/kc_tools.py --code <碼> --sub` 就能看到清單。凡是**選擇題**（≥3 個選項且非多重是非），必須在該題加一行：

  ```
  [誘答依據] N-7-9-E1、N-7-9-E2
  ```

  規則：引用的編號必須屬於該題 `[評量學習內容]` 列出的代碼（`distractor_basis_valid_Qn`,FAIL）；誘答的數值要**照那條錯誤實際算一遍**得出，不是隨手改個數字。若該碼在課程手冊沒有錯誤類型段落（288 條中有 77 條沒有），驗證器改發 WARN，此時依 `references/error_paths.md` §四 的 `RE-*` 推理型錯誤目錄、或 `style_guide.md` 的誘答五類設計。

  **v3.2 接點 K — 誘答必須能還原學生的想法（見 `references/error_paths.md`）。**「照那條錯誤實際算一遍」以前只是一句叮嚀，現在是一道會擋下來的門：每個誘答選項都要在 `[誘答分析]` 裡有一張**四欄卡**，其中「算式」欄必須可執行、算出來要正好等於選項上的數字（`error_path_calc_Qn`,FAIL）。四欄的意思見 Step 2.6.1 的錯誤路徑規範。
- **Q2 運用 (Employ — multi-step)** — a **substantive computation that chains ≥2 distinct reasoning steps** (compute-then-compare, extract-then-apply, decompose-then-combine, model-then-substitute). NOT a trivial single-step plug-in. **Stay on the SAME situation and compute exactly what the core needs** (e.g. the quantity Q3 interprets or the value Q4 evaluates) — do not spin up a fresh unrelated case. Difficulty from *chaining*, not bigger numbers; one Level above Q1. **No scaffolding leak**: never write 「步驟1…步驟2…」 in the prompt — the chain belongs in the 參考答案/規準.
- **Q3 詮釋 (Interpret)** — map a math result back to the situation's meaning; NOT yet judging. **Realize the 詮釋 type the chosen 核心問題 implies** (one of I1–I6 in `references/interpret_evaluate_types.md`, picked by 情境×strand). Strengthen it with a benchmark, a what-if, or a quantitative prediction (see `references/style_guide.md`) so it is not a mere restatement of Q2's number. **Phrasing rules for the prompt**: (a) give a **concrete mathematical target** — what relationship / pattern / quantity to interpret; **never use a directionless open prompt like 「…代表什麼意思?」** that leaves the student guessing what to answer; (b) **do NOT aim the target at an industry/professional practice** (「在校稿實務上代表什麼」) — that pulls the load-bearing reasoning off the math and into domain common sense. (c) **Do NOT name the mathematical tool** (RULE D-2): never write「請用正比/反比的語言/觀念說明」; ask only what the relationship/變化 is and why, and put the「反比/乘積定值」naming in the rubric. The student identifying that it is 反比 IS part of what's being assessed.

  **詮釋題問句公式（硬骨架，先套公式再談變化）。** 詮釋題的問句只有一種標準長相：

  > **〔把現象直接敘述出來〕。請說明為什麼〔這個現象〕。**

  前半句由**你**負責把要詮釋的現象講清楚——哪兩個量、差在哪裡、什麼變了什麼沒變；後半句才是學生的工作。這個順序不能顛倒：**要學生自己去找出「我在講哪個現象」，那不是詮釋，那是猜謎。**

  | | ❌ 猜謎式（學生得先猜標的） | ✅ 公式式（現象先給，只問為什麼） |
  |:---|:---|:---|
  | 分布 | 請說明這個差別會表現在他每天出門的哪一件事情上 | 兩線平均誤點都是 $4$ 分鐘，但這位通勤者搭乙線必須比搭甲線多預留十分鐘以上。請說明為什麼平均相同卻會有這個差別 |
  | 轉折 | 請說明這個改變是慢慢發生的還是一次換邊 | 「哪一種比較划算」的答案會在某一個入場次數上整個換邊，而不是隨次數慢慢改變。請說明為什麼 |
  | 不變量 | 請說明這個比值是由什麼決定的 | 兩座廠房一大一小，「升高 : 屋面板長」卻完全相同。請說明為什麼屋頂做多大都不會改變這個比值 |

  三條配套規則：

  1. **主問句只有一個。**「以及」「而且」「;」後面再開一個問句 → 違反一題一問（`single_question_Q3`）。要補佐證，用「並說明理由 / 並舉一例佐證」這種**佐證句**，不是第二個問句。
  2. **深度要長在主問句裡，不能靠尾巴補。** 驗證器的 `ambition_Q3_interpret` **只看「以及/;」之前的主問句**——把「不變 / 範圍 / 決定」這類高層字眼掛在尾巴子句上不算數。這是刻意的：關鍵詞湊字數過得了關鍵詞檢查，卻過不了讀題的老師，而且潤飾（Step 2.6.6）一把尾巴刪掉就原形畢露。要拉高深度，就把它寫進「請說明為什麼」的那個標的裡。
  3. **標的宇宙要有邊界。** 真的要問「哪一個」時，範圍必須是學生找得到的（「規則裡的哪一條」「表中的哪一欄」「甲、乙兩案中的哪一案」），不能是「他生活中的哪一件事」這種沒有邊界的集合。驗證器 `interpret_guessy_Q3` 對無邊界的「表現在…哪一件事上 / 哪裡」發 WARN，帶邊界詞的不發。**問對象時同理**：不要只寫「誰」——「說明它可能誤導誰」沒說要答到哪一層（人名？身分？一類使用者？），規準卻按「一類乘客」給分。要問對象就把層級寫出來：**哪一種乘客 / 哪一類使用者 / 哪一個方案**。驗證器 `vague_target_Q3`、`vague_target_Q4` 會抓子句結尾的裸「誰」與無邊界標的（Q3、Q4 都查）。
  4. **不要把核心設計行的話搬進題幹（設計語言外洩）。** 核心設計行與 `[分析]` 行是**寫給出題者看的內部語言**——「換邊」「切成兩段」「打平點」「不變量」「切入點」是結構的簡稱，對已經知道答案的人很好用，對還沒解題的學生是謎語：換的是哪一邊？邊是什麼？現象要用**學生在情境裡看得見的事實**敘述：誰比較便宜、要多留幾分鐘、線是直的還是彎的、比值一不一樣。

     ❌「而是在某一個入場次數上整個換邊」 → ✅「只要入場次數少於某個數，一律是次卡便宜；超過那個數之後，就一律是月卡便宜」

     這一條同時在平衡另一條檢查的誘因：`interpret_anchor_in_prompt_Q3` 要求宣告的切入點出現在題幹，**最省事的過關方式就是抄宣告原句**，而那正好製造這個毛病。兩條合起來才是完整的要求——**談同一件事，但用學生看得見的話講**。驗證器 `design_language_leak_Qn` 會抓題幹裡的內部術語，以及逐字搬運 A# 描述（B# 評估依據不在此限：判準那句話、兩個競爭方案、被質疑的主張**本來就該逐字寫進 Q4 題幹**）。
- **Q4 評估 (Evaluate)** — judge a claim, compare strategies, find a counterexample, name a limitation, or recommend a decision. **Realize the 評估 type the chosen 核心問題 implies** (one of E1–E5 in `references/interpret_evaluate_types.md`); its family tag (主張 vs 抉擇·what-if) is what keeps Q4 varied across runs — **never default to the 主張 form every time**:
  - **主張評估 (claim, E1/E3/E4 + Template A)**:「某人說 X / 這張圖 / 這個抽樣，評斷對不對」。
  - **what-if / 抉擇評估 (E2/E5 + Templates B/D/E)**:「如果情境改成 Y、該選哪個、結果在現實合不合理」——由假設情境或方案抉擇驅動。
  **Define any judgment criterion in the prompt.** If the 評估/抉擇 hinges on a 「好/夠/可接受/能不能/合不合格」 standard, **state that standard — a numeric threshold, rule, or spec — explicitly in the scenario or the question** (use the operational-definition technique). Never leave it to common sense or supply it only in the answer key (e.g. don't write a rubric that says「上千個錯字無法接受」when the prompt never gave an acceptable limit). With a stated threshold, the judgment becomes an objective math comparison (e.g.「漏 1600 個 > 規定上限 50 個 → 不合格」) instead of an opinion.
  **Q3 (詮釋) and Q4 (評估) must rest on DIFFERENT insights, not just different wording** — Q3 translates meaning, Q4 delivers a judgement (this split is hard). It is NOT enough for them to differ in phrasing while both hinging on the **same single key number/realization**; the 評估題 must bring something new — a stated threshold, a trade-off (cost/time), a comparison, or a counterexample — that requires reasoning Q3 did not already do. Different catalog types are *preferred* but not forced. Whichever Q4 family is used, the claim / hypothetical / options / **standard** being judged live **in Q4's body** (RULE D), and the load-bearing argument must be mathematical (Step 2.6.5).

  **深度層級 — 素養題最重要的就是 Q3、Q4，內容足以支撐時就往高層做（見 `references/interpret_evaluate_types.md`「深度層級」與標竿庫 `references/exemplars.md`）。** Q3 詮釋盡量爬到「**導出一個約束 / 結構不變量**」（不只翻譯單點意義）；Q4 評估盡量爬到「**反推**（由結果回推條件/分布）」或「**推廣/建構**（刻畫整個可能集合、舉例湊滿條件、用兩種方法驗算）」，不要停在「對不對 / 更多還是更少」的二元判斷層。**操作型定義是最強槓桿**：要做反推/推廣型 Q4，優先在情境先下一個操作型定義（判準明訂），讓 Q1–Q2 套用、Q4 反推。驗證器會以 `ambition_Q4_evaluate` 對「看不到反推/推廣/建構訊號」的 Q4 發出 WARN 提醒（非硬擋，但請認真考慮拉高）。**Q3 詮釋同樣把關**:`ambition_Q3_interpret` 對「看不到導出約束/不變量/結構性原因/唯一性/範圍」的 Q3 發 WARN（提醒往「導出約束/結構不變量」爬）；`interpret_directionless_Q3` 對無方向的「這個…是什麼意思？」開放問法直接 FAIL（問句必須帶明確數學標的）。

  **一題只問一個問題（Q3、Q4 都要）。** 每一題（尤其詮釋 Q3、評估 Q4）只問**一個**問題——一個詮釋、或一個判斷/反推/推廣。不要把「正向問一次 + 反向再問一次 + 比較兩者」「為什麼 A；並指出 B、理由為何」這種兩三個獨立問句疊在同一題；若發現問了兩個，**保留最高層的那一個**（通常是反推/推廣），其餘改寫成「請說明理由 / 舉例佐證」的**佐證句**，而不是再開一個問句。佐證式（「判斷X，並說明理由」「反推X，並舉兩例佐證」）算一個問題；範本如標竿庫的主打商品 Q4（問「反推分布」一件事 + 舉例）、母親節 Q4（問「落在哪幾天」一件事 + 說明推論方法）。驗證器 `single_question_Q3`、`single_question_Q4` 會在「出現 $\ge2$ 個問號」或「用『並/而且/以及/;』串接了兩個以上問句線索（去掉佐證片語後仍 $\ge2$）」時 WARN。

  **Q3 與 Q4 的分析必須不同，連用字都不該相似。** Q3（詮釋）在「為什麼/翻譯成約束」,Q4（評估）在「判斷/反推/推廣」；兩題若只是換句話說同一件事（例如 Q3 問「為什麼這個比值不變」、Q4 又問「為什麼這個比值相同」），就是失敗。設計 Q4 前先問自己：它需要的推理，是不是 Q3 已經做完的？若是，換一個方向（由結果反推、刻畫整個集合、舉反例、用第二種方法）。驗證器 `q3_q4_distinct` 會在兩題提問用字重疊過高（相似度 $\ge0.30$）時 WARN。

**作答載體（answer formats）— 不是每題都開放問答，選擇合適的作答格式可降低與構念無關的讀寫負荷、提高評分一致性：**
- **判斷+理由欄**（尤其適合 Q3/Q4 的判斷型題目）：題末給「□ 同意 □ 不同意（或 □ 正確 □ 不正確 / □ 甲案 □ 乙案）+ 理由：＿＿＿」的作答格式。勾選使判斷部分可客觀計分，理由欄承載數學論證；整體仍是**一個問題**（判斷+佐證），不違反 RULE B。規準對應：滿分=勾選正確且理由有數學為關鍵；（三級時）部分給分=勾選正確但理由不充分。
- **填表作答**（適合 Q1/Q2 的多情形計算或 F6/F7 形成題）：給一張留空表格（Markdown 表格即可，`generate_docx.py` 會轉成 Word 表格；結構化圖表用 `make_layout.py` 的挖空模式），學生逐格填答。多情形填表算**一個問題**（同一規則套用到多列）；規準以「正確填答 n 格以上」分級，天然支撐三級規準。
- 開放式問答仍是預設；只在上述格式**確實降低雜訊**時採用，不要為了用而用。

**The chosen 核心問題 is realized by Q3 (詮釋) and/or Q4 (評估).** If the core is primarily an 評估 task, Q4 carries it and Q3 is the matching 詮釋 one step below; if primarily 詮釋, Q3 carries it and Q4 escalates to evaluating a related claim.

**Independence and scaffolding work together, not against each other.** Keep every question on the **same core situation** so Q1–Q2 genuinely build toward the core; gain independence by **restating the needed value/condition as a given, or by varying what is asked** — never by chaining answers (「依第N題」) and never by switching to an unrelated sub-problem. If you find yourself inventing a "different" trail/station/dataset for Q2 just to keep it independent, stop: rephrase a question about the *same* situation instead.

### Step 2.4.4 — v3.1 接點 G：每題寫一行 `[分析]`，並確保四題各不相同（強制規則）

四題定稿後、進入排版前，**為每題在 `[知識成分]` 下一行寫一句 `[分析]`**：用**一句話**說出「學生答對這一題時，到底想通了什麼」。

```
[分析] 平均單價含一個攤不掉的固定成本,因此有下界而非趨近 0
```

規則：
- **四題的 `[分析]` 必須各自不同**（驗證器 `analysis_distinct_Qi_Qj` 以兩個互補量測把關：**內容詞重疊 ≥ 0.45** 或 **字面相似 ≥ 0.35** 即發 WARN）。兩者都只是輔助——「是不是同一個分析」終究是語意判斷，**真正的把關是你被迫把四句話寫下來、擺在一起看**。
- 寫的是**認知內容**，不是題目做了什麼動作。❌「算出兩個面積再相減」（那是解題步驟）/ ✅「面積是白邊寬的二次式，不隨寬度成比例」。
- **若兩題的分析寫起來幾乎一樣，那就是同一題**——保留層次較高的那一個，另一題重新設計。不要靠改寫問法蒙混：問法不同、分析相同，學生仍然是同一件事想兩次。
- 缺這一行 → `analysis_line_Qn` **FAIL**。

**特別留意「形成題與詮釋題撞車」這個結構性陷阱**:F3（篩選相關變數）與 F5（辨識結構/規律）產出的都是**一個關於相關性的判斷**，而「哪些量決定了結果」正是詮釋題最典型的提問——用 F3/F5 當 Q1、又讓 Q3 問「什麼因素決定…」，兩題必然同一個分析。驗證器 `formulate_interpret_collision_Qn` 會在這個組合出現時 WARN；處理方式是把 Q1 改成 F1/F6/F7，或把 Q3 的標的移到別的關係上。

（F1 產出「式子」、F7 產出「圖」，那是**形式**，與詮釋的「意義」不同層，不會撞車。）

### Step 2.4.5 — Lift shared setup; decide on diagrams

Scan Q1–Q4 for setups (coordinate systems, figures, model/variable conventions, units) used by ≥2 questions and **lift them to 【情境描述】** (RULE D for setups). For **S / G** codes, a diagram is usually helpful **in the scenario** — but **do NOT draw if the diagram lets students bypass the assessed skill** (e.g. eyeballing a distance the question wants computed by the distance formula). Diagrams use the `geometry` DSL → `scripts/geometry.py` (see `references/quality_guidelines.md` for the bypass rule and DSL).

### Step 2.5 — Verify RULE A–E

Most of A/B/C/E (and parts of D) are caught by the validator (Step 2.8). Two need a human read here:
- **RULE D**: re-scan 【情境描述】; move any datum used by 0–1 question into that question (or delete); ensure the 評估題's material sits in Q4.
- **RULE D-2**: write each model answer (at least mentally) and drop any code/framework not actually used.

### Step 2.6 — Reference answers and rubrics (skip rubrics if `--no_rubric`)

For each question write **[參考答案]** (full model answer, computations shown) and a **[評分規準]** with **specific behavioral descriptors**. No generic 「答對得 2 分」 — describe exactly what a full / partial / zero response looks like. Examples in `references/style_guide.md`.

**配分彈性 — 每題依作答狀態選「三級」或「二級」規準（不再強制三級）：**
- **三級（滿分2 / 部分給分1 / 不給分0）**：當作答**存在有意義的中間狀態**——列式正確但計算有誤、判斷正確但理由不充分、多格填答對了一部分、推理鏈完成一半。三級仍是預設。
- **二級（滿分1 / 不給分0）**：當作答**二分明確、沒有有意義的中間狀態**（單一數值、簡單判定）。**單選選擇題一律二級**（答案只有對或錯，不設部分給分——這是強制規則，validator `rubric_mc_binary` 會 FAIL）；填充題/建構反應題依中間狀態自行判斷，二級或三級皆可。為二分題硬湊部分給分級距只會降低評分信度——這正是專家卷 M13/M21 直接給「滿分1/零分」的原因。
- 判斷規則一句話：**先問「一份『對了一半』的學生卷長什麼樣？」——描述得出來就用三級，描述不出來就用二級；但單選選擇題不必問，一律二級。** 驗證器對填充/建構反應題放寬為兩者皆可，並對「滿分2分卻無部分給分 / 滿分1分卻有部分給分」的配分不一致發 WARN；對單選題出現部分給分則直接 FAIL(`rubric_mc_binary`)。
- **Q2（運用）的參考答案必須寫出完整推理鏈（≥2 個推理段/等式）**——多步題的解答本身就要多步，這既是教師用解答的品質要求，也是驗證器 `q2_multistep_answer` 的檢核依據。
- **Q1 若為選擇題，教師版須附 [誘答分析]**：在 [參考答案] 之後逐一說明每個誘答選項對應的迷思/錯誤來源（**首選 `references/error_types.md` 該碼的官方錯誤類型，並註明出處，如「N-7-9 錯誤類型 2」**；無合適官方類型時用 `references/error_paths.md` §四 的 `RE-*` 目錄或 `references/style_guide.md` 誘答設計五類）。這一方面是給老師的診斷資訊，一方面逼著選項真的按迷思設計而非隨手湊數字；缺漏時驗證器 `distractor_analysis_Q1` 會 WARN。

#### Step 2.6.1 — 錯誤路徑（接點 K，四題都要寫）

規格全文在 **`references/error_paths.md`**，出題到這一步時必須實際讀它。核心只有一句：

> **每一個誘答、每一條「不給分」，都要寫得出「這樣答的學生，腦子裡發生了什麼」。**

**寫在哪裡**
- **選擇題** → `[誘答分析]` 區塊（置於 `[參考答案]` 之後），每個非正解選項一張卡。
- **開放題（Q2/Q3/Q4）** → `[錯誤路徑]` 區塊（置於 `[評分規準]` 之後），至少一條；
  Q2 建議 1–2 條、Q3/Q4 建議 1–2 條。`error_path_present_Qn` 缺漏時 WARN。

**每張卡固定四欄**

```
(B) 27.6 ← N-7-9-E2                    ←(開放題寫成 `路徑1 · <名稱> ← <依據>`)
  想法:我看到「打八折」,八折就是少掉八,那應該是少 8%,所以原價乘以 (1−0.08)。
  觸發:題幹寫的是「八折」而不是「原價的 80%」,「折」這個字沒有把成數說破。
  算式:30*(1-0.08) = 27.6
  提示:先問「八折是付八成,還是省八成?」
```

| 欄位 | 要求 |
|---|---|
| **想法** | **第一人稱重演**，用學生自己會說的話。判準：這句話可以直接拿去問學生「你是不是這樣想的？」。❌「學生忽略了下限條件」（這是你對錯誤的命名） ✅「題目說『至少 3 人』，我看到 3 就當成人數」 |
| **觸發** | 情境裡**具體是哪個線索**誘發了這個想法。寫不出來 = 這是換到哪一題都成立的萬用誤答 |
| **算式** 或 **結論** | 二擇一。數值型錯誤用 `算式:`，必須是**可執行的純算術**（`<運算式> = <結果>`）；推理型錯誤（多見於 Q3/Q4）用 `結論:`，寫出學生因此下的**錯誤判斷**，不是錯誤數值 |
| **提示** | 給老師的下一句話——發現學生選了這個，該怎麼問 |

**強制規則（FAIL）**
- `error_path_calc_Qn`：凡有 `算式:` 欄，就必須算得動，而且**算出來要等於卡上宣稱的值**;
  選擇題再等於**選項上的數字**。允許依宣稱值的小數位數四捨五入（`30/9 = 3.3` 合格）。
  對不上，就代表這個誘答是把正解隨手改個數字生出來的。
- `distractor_calc_missing_Qn`：數值型選擇題的每個誘答，都必須有 `算式:` 欄。

**依據的優先序**：官方錯誤類型（`N-7-9-E1`）> `RE-*` 推理型錯誤 > style_guide 誘答五類。
**Q3/Q4 幾乎一定落在 `RE-*`** —— 詮釋與評估考的不是算錯，是**用同一組正確數字得出錯誤判斷**
（以平均代表個體、相關當因果、線性直覺套非線性、比較基準選錯…）。
`RE-*` 編號只能引用 `references/error_paths.md` §四 列出的 25 型，不可自創。

**為什麼值得花這個力氣**：一題若連學生會怎麼想錯都寫不出來，它八成是裝飾題——情境豐富但數學
不是關鍵。**錯誤路徑寫得出來，等於證明了這題的數學真的是關鍵。**

**Verify before finalizing:**
- **條件自足**: confirm each question is answerable from the given scenario/question text **without outside knowledge** (holiday dates, professional rules, course facts). If such a fact is needed, write it into the prompt; make every person/ticket/condition mapping unambiguous.

### Step 2.6.2 — 數值驗算腳本（強制關卡，`--download:none` 亦不可跳過）

**參考答案的每個數值都必須用「執行過的程式」驗過，不得只靠心算。** 這是堵住 v1 帆船題那類錯誤（漏算一張全票得到錯的 $1250$）的機械手段——歷史上最嚴重的品質事故都是算術錯，而算術正是不該交給心算的環節。

1. 為本題組寫一個小驗算腳本（如 `/tmp/check_item.py`）：**從題幹與情境給定的原始條件出發**重新計算每一題的答案數值（Q2 的多步鏈逐步算；Q3/Q4 若參考答案含數值也一併算），以 `assert` 對照參考答案中的數字，多人/多票種/多情形題**逐項列出逐項核對**。
2. `python3 /tmp/check_item.py` 必須**全部通過（exit 0）**才可進入 Step 2.8；任何 assert 失敗都表示參考答案算錯，修正後重跑。
3. 腳本是一次性的驗算工具，不交付給使用者、不寫進輸出檔。批次模式下**每一組**都要各自驗算（見 Step B3）。

#### 判定也要驗：評估題的「主張成立與否」必須寫成 assert

數值驗算擋得住**算錯**，擋不住**算對了卻講反了**——這是實測踩過的坑：腳本印出的數字完全正確，
參考答案的結論卻與它矛盾，而腳本照樣 exit 0。

**規則：凡 Q4（評估題）要評斷一個主張、規則或判準，腳本必須把「它成立與否」本身寫成一個會失敗的
`assert`，而不是只算出相關的數字。**

```python
# ❌ 只算數字:兩個值都對,但腳本不在乎你在參考答案裡怎麼下結論
sharp = 1 / (1 - Fraction(5, 100))          # 真正的界線 ≈ 1.0526
gap   = 1 - 1 / Fraction(105, 100)          # 助手規則邊界的實際差距 ≈ 4.76%

# ✅ 連判定一起驗:結論寫反就當場失敗
assert gap < Fraction(5, 100), "助手的規則應為安全的充分條件(不會放行不合格品)"
assert Fraction(105, 100) < sharp, "助手的界線應比規格緊,因此會誤殺合格批次"
```

寫這兩行的代價是幾秒鐘，擋掉的是最難自己發現的一類錯誤——**因為數字全對，人會直接相信自己的結論**。

**特別當心「充分條件」與「最緊界線」的混淆**（真實案例）：一句「只要 X 就一定合格」是**充分條件**,
它可以**成立但偏保守**;「不成立」與「不是最緊」是兩件不同的事，不可混為一談。評斷這類主張時，腳本
至少要分別 assert 兩件事：**(a) 它會不會出錯放**（充分性）、**(b) 它是不是最緊**（是否誤殺）。

### Step 2.6.5 — Cross-domain audit on Q3 & Q4 (詮釋/評估) (MANDATORY, silent)

Before streaming anything, audit Q3 (詮釋) and Q4 (評估) (the two questions where cross-domain leakage happens). For each, read your reference answer and apply the test:

> 「**若一個只懂另一個領域（政策/心理/倫理/工程/地理）、但完全不懂這題涉及的數學概念的人，能不能拿到滿分？**」

If **yes** → the question leaked. Rewrite so the cross-domain content is only background and the load-bearing argument is a **mathematical tool** (ratio reasoning, function behaviour, geometric theorem, distribution shape…), and add to the rubric「回答以跨域知識為主而無數學為關鍵 → 不給分」. Re-run until the answer is **no**. Do **not** narrate this audit; show only the final version. Full procedure + examples in `references/quality_guidelines.md` (跨域稽核).

**Principle**: 跨域**情境**永遠歡迎（這正是素養精神）；跨域**論證（答題必需）**永遠禁止。

### Step 2.6.6 — 詮釋題句式潤飾（MANDATORY，在驗證之前做）

草稿寫完、跨域稽核過了之後，**回頭把 Q3（詮釋）的問句再讀一次**，照 Step 2.4 的問句公式潤飾。

**為什麼一定要在這裡、不能放到驗證之後。** 潤飾若排在驗證之後，就成了幫兇：模型為了通過 `ambition_Q3_interpret` 而在句尾補一個含關鍵詞的子句 → 驗證放行 → 潤飾再把那個子句刪掉，同一道檢查被繞過兩次，成品比不潤飾更空洞。排在驗證之前，`ambition_Q3_interpret` 判的就是**潤飾後**的句子——這時它若發 WARN，說的正是真話：這一題的深度本來就靠那根尾巴撐著。**潤飾不是把問題藏起來，是把問題逼出來。**

**潤飾只有三種合法操作。** 詮釋題不是一個句子，是**四件綁在一起的東西**（問題／參考答案／評分規準／錯誤路徑）。純句子層的改寫會扯斷這個耦合——刪掉一個子問句，答案鍵和規準裡那一段就變成「沒人問卻有給分」。所以每一次潤飾都要先判斷屬於哪一種：

| 操作 | 判準 | 做法 | 答案鍵要不要動 |
|:---|:---|:---|:---|
| **OP1 合併** | 兩個問句其實指向答案鍵的**同一段**，後半只是前半答案的改寫 | 刪掉後半，留較具體的那一個 | 不用動 |
| **OP2 補述後聚焦** | 問句是「猜我在想什麼」句式 | 把現象敘述進題幹，只留「請說明為什麼」 | 通常不用動；規準若引用了原句用字，同步改 |
| **OP3 退回** | 兩個問句各自對應答案鍵的**不同段落**，兩段都有獨立評分點 | **不准潤飾**——退回 Step 2.4 重新決定要考哪一個切入點，重寫問題與規準 | 要重寫 |

判斷方法只有一個動作：**把 Q3 的參考答案攤開，逐段問「這一段是哪個問句在要的？」** 兩個問句要到同一段 → OP1；一個問句要不到任何一段 → 那個問句根本沒在考東西，刪；兩段各有各的問句 → OP3。

- ❌ **不要為了讓句子好看而偷偷改掉考點。** 沒有 OP3 這條出口，潤飾遲早會變成「刪掉比較難寫的那一半」。
- ❌ **不要在潤飾時增刪數學內容。** 潤飾只重組問句、把現象敘述進題幹；新的數字、新的條件、新的判準都不屬於潤飾，那是重新設計（回 Step 2.4）。

**潤飾之後、送驗之前，自己再確認一次**：Q3 的〔詮釋切入點〕（核心設計行宣告的那個 A#）還留在**題幹**裡嗎？潤飾唯一會製造的新缺陷就是把切入點合併掉、只剩答案與規準還在談它——那就成了「沒問卻要給分」。驗證器的 `interpret_anchor_in_prompt_Q3` 專門查這件事（WARN）。

**Q4（評估）同樣值得讀一次**，但潤飾的重心在 Q3：評估題的「判斷 + 佐證」本來就是一個問題的兩半，不像詮釋題那麼容易被拆成兩問。

### Step 2.7 — Stream the complete item to chat

Output in the format below. All math in LaTeX (`$...$` inline, `$$...$$` display).

### Step 2.7.5 — 統計圖出圖（當 D 領域是「圖即題目」時）

If the item's 【情境描述】 refers to a **statistical chart** (長條圖 / 折線圖 / 圓形圖 / 直方圖 — typical for D codes like D-7-1, D-7-2, D-9-1), generate that chart so the worksheet is self-contained:

1. Write a JSON **chart spec** whose numbers **exactly match the 情境's data**, then run:
   ```bash
   python3 /mnt/skills/user/pisa-math-gen-v4/scripts/make_chart.py \
     --spec /tmp/chart.json --output /mnt/user-data/outputs/[名稱]_圖.png
   ```
   Spec keys: `type` (bar/grouped_bar/line/pie/hist), `categories`, `series:[{name,values}]`, `title`, `ylabel`, `percent`, `annotate`, and for bar/line `y_start` (set **>0 to make a 縱軸截斷的誤導圖**), optional `y_end`.
2. **Insert the image into the .md** by replacing the chart placeholder line in 情境 with Markdown image syntax: `![圖說](檔名_圖.png)` (relative filename; `generate_docx.py` embeds it).
3. **誤導圖 rule**: the **student's** chart is the **single misleading** version (`y_start>0`, NOT `compare_axis`). Do **not** put the honest / side-by-side version in the student 情境 — it gives away the answer. If you want the contrast for the teacher, generate it separately (`compare_axis:true`) and mention it only in the 參考答案 / deliver it as an extra「教師對照圖」.
4. **Font**: `make_chart.py` auto-downloads a Traditional-Chinese font (Noto Sans CJK TC) on first use and caches it. If the download is blocked (offline), chart text may render as boxes — then use numeric / Latin labels (年份, %, etc.) and tell the user the labels can be relabeled.
5. `make_chart.py` covers **statistical graphics** only. For **semi-structured layouts** (月曆 / 直角坐標格 / 數線 / 列聯表) use `make_layout.py` — see Step 2.7.6. Only **free-form scenario art** (maps, 農地分區, 帆船場景) still can't be auto-drawn — keep those as an F7 build-task ("請畫出…") and note the teacher supplies the base image.

### Step 2.7.6 — 半結構版面出圖（月曆 / 坐標格 / 數線 / 列聯表）

If the 情境 needs a **規則化的格子**圖 — a 月曆， 直角坐標格， 數線， or 列聯表/雙向表 — generate it with `make_layout.py` (same interface as `make_chart.py`):

1. Write a JSON **layout spec** whose numbers/dates **exactly match the 情境**, then run:
   ```bash
   python3 /mnt/skills/user/pisa-math-gen-v4/scripts/make_layout.py \
     --spec /tmp/layout.json --output /mnt/user-data/outputs/[名稱]_圖.png
   ```
   `type`: `calendar` / `grid` / `numberline` / `table`. Key spec fields:
   - **calendar**: `year`,`month`,`week_start`(sun/mon),`highlight:[日]`,`marks:{"日":"標註"}`. 母親節題例：`{"type":"calendar","year":2026,"month":5,"highlight":[10],"marks":{"10":"母親節"}}`.
   - **grid**: `xrange`,`yrange`,`step`,`points:[{x,y,label}]`,`segments:[{from,to,dashed}]`.
   - **numberline**: `min`,`max`,`step`,`intervals:[{from,to,closed:[bool,bool]}]`（不等式），`points:[{x,label,filled}]`.
   - **table**: `columns`,`rows`,`data:[[…]]`,`col_header`,`row_header`,`totals:true`（自動算總計）.
2. **Insert the image** into the .md with `![圖說](檔名_圖.png)`(`generate_docx.py` embeds it), same as the chart step.
3. **F7 建構/補完題 → 留白模式**：出「請學生畫/填」的空圖，直接支援 F7。
   - 月曆 `"show_days":[1]` 或 `"blank":true`（留白讓學生補完整月）。
   - 坐標格 `"blank":true`（只給空格子，學生自己描點）。
   - 列聯表 `"blanks":[[列,欄],…]`（挖空指定格，學生回推填值）。
4. **不要洩題**：若該圖會讓學生「目測 / 量尺 / 數格子」就跳過被評量的計算（距離公式、畢氏…），改用留白/挖空模式只給空格子（同 §2.4.5 的繪圖洩題規則）。
5. **Font**: same auto-download/cache of Noto Sans CJK TC as `make_chart.py`; offline → 中文變方框時改用數字/拉丁標籤並告知使用者。

### Step 2.8 — Validate, save, deliver (MANDATORY unless `--download:none`)

0. **先過驗算腳本（Step 2.6.2）**:`/tmp/check_item.py` 未全數通過前，不進行以下任何步驟。
1. **Save Markdown** to `/mnt/user-data/outputs/[filename].md`.
1.5. **標點正規化（機械步驟，先跑再驗）**:
   ```bash
   python3 /mnt/skills/user/pisa-math-gen-v4/scripts/normalize_punct.py --input /mnt/user-data/outputs/[filename].md
   ```
   把中文行文裡的半形 `,;:?!()` 改成全形，自動避開 `$...$`、「算式：」欄、Markdown 語法與純英文行。跑完再驗，`fullwidth_punct` 就不會擋。
2. **Run the mechanical validator (GATE)**:
   ```bash
   python3 /mnt/skills/user/pisa-math-gen-v4/scripts/validate_item.py --input /mnt/user-data/outputs/[filename].md
   ```
   It checks: title; exactly 4 ordered 形成/運用/詮釋/評估 questions; codes exist in `curriculum_content.csv`; 1–3 codes/question; single 適用年級 (no range); 情境 has no source line and no question; **情境避免重複 （命中 `reserved_settings.md` 永久黑名單 → FAIL；命中 `recent_settings.md` 最近 250 個已用情境 → WARN；命中近期**迷思**欄 → `recent_misconception` WARN）**; RULE E (no cross-question dependency); RULE B (no sub-questions); 詮釋/評估題 demand no calculation; **Q3 詮釋 不得用無方向的「…什麼意思？」問法 (FAIL)**; **`interpret_guessy_Q3`(WARN)Q3 不得用無邊界的「表現在…哪一件事上」猜謎句式**; **`interpret_anchor_in_prompt_Q3`（WARN）核心設計宣告的詮釋切入點必須留在 Q3 **題幹**裡（潤飾一致性，Step 2.6.6）**; **`fullwidth_punct`（FAIL）中文行文的標點一律全形**; **`vague_target_Q3`/`vague_target_Q4`（WARN）提問標的講不清楚（裸的「誰」、無邊界的「哪一件事」）**; **`design_language_leak_Qn`（WARN）題幹出現核心設計行的內部術語或逐字搬運 A# 描述**; tool/meta-hint heuristics; **判準明訂（型別感知：E2/E5 一律要判準，其餘看判斷詞；題幹與情境找不到**帶數字的**門檻 → `criterion_stated_Q4` WARN）**; **核心設計（接點 L）：`[基本資訊]` 須有「核心設計」行且代號合法（各一個 A1–A5 / B1–B5）→ 缺漏或代號錯 FAIL；宣告的評估依據沒有出現在 Q4 題幹、宣告的詮釋切入點沒有出現在 Q3 → WARN**; **洩漏答案（後題題幹出現前題 `[參考答案]` 才算得出來、且不在情境也不在該題題幹的數值 → `answer_leak_Qn` WARN;RULE E 的「重新陳述」是為了獨立性，不等於可以把前題答案印在後題題幹上，見 quality_guidelines「重新陳述 ≠ 可以洩漏答案」）**; **Q2 參考答案 ≥2 推理段（`q2_multistep_answer` WARN）**; **選擇題 Q1 缺 [誘答分析] → WARN**;**錯誤路徑（接點 K）：卡片的「算式」欄無法還原或數值型誘答缺算式 → FAIL；卡片缺漏、四欄不齊、想法寫成診斷標籤、觸發未引用情境字詞、同題想法重疊、開放題缺 [錯誤路徑] → WARN**; **[題型] 標註（四題皆須有、格式對位：F1–F7 / 運用多步 / I1–I6 / E1–E5+家族〔主張/抉擇〕→ 缺漏或格式錯 FAIL）**; rubrics（**單選選擇題必須二級 0/1、出現部分給分 → `rubric_mc_binary` FAIL**；填充/建構反應題二級或三級皆可，至少含滿分與不給分，配分與級數不一致 → WARN）； **Q1/Q3/Q4 題型代碼命中 `recent_types.md` 近期清單 → `recent_type` WARN（僅提醒，合理性優先）**; math wrapped in `$...$`; **台灣用語（大陸用語命中 `taiwan_usage` FAIL；歧義詞 WARN）**. **深度 WARN**:Q3 無「為什麼/導出約束」訊號、或 Q4 無「反推/推廣/建構」訊號時，提醒可往高層拉（WARN，非硬擋）。

   **v3 新增（Ontology / KLI，接點 A–E）**:
   - `kc_path_Qn`（**FAIL**）每題須有 `[知識成分]` 路徑行；`kc_known_*`（FAIL）代碼須在 `kc_graph.json` 上；`kc_type_declared_*`（**FAIL**）標註的型別須等於 `kc_types.csv` 記載的主型或次型；`kc_primary_in_codes_Qn`（**FAIL**）路徑主 KC 須同時出現在 `[評量學習內容]`。
   - `grade_overrun_Qn`（**FAIL**）路徑上任一未標「先備」的 KC 年級 > 適用年級 → 超綱。
   - `distractor_basis_Qn` / `distractor_basis_valid_Qn`（**FAIL**）選擇題且主碼有官方錯誤類型時，須附 `[誘答依據]` 且編號合法；主碼無官方錯誤類型時降為 WARN。
   - **v3.2 接點 K 錯誤路徑**（規格見 `references/error_paths.md`）：
     - `error_path_calc_Qn`（**FAIL**）任何卡片的 `算式:` 欄都必須可執行，且算出來等於卡上宣稱的值；選擇題再等於選項上的數字（允許依宣稱值位數四捨五入）。
     - `distractor_calc_missing_Qn`（**FAIL**）數值型選擇題的每個誘答都要有 `算式:` 欄。
     - `distractor_card_Qn` / `distractor_card_fields_Qn`（WARN）每個非正解選項有卡、四欄齊備。
     - `distractor_basis_used_Qn`(WARN)`[誘答依據]` 列的編號都有卡真的用到（反向檢查）。
     - `error_path_present_Qn`（WARN）開放題 Q2/Q3/Q4 須有 `[錯誤路徑]`;`error_path_conclusion_Qn`(WARN)Q3/Q4 的路徑要有 `結論:` 欄。
     - `error_path_voice_*`(WARN)`想法:` 不得寫成診斷標籤；`error_path_trigger_*`(WARN)`觸發:` 須引用情境/題幹的實際字詞；`error_path_distinct_*`（WARN）同題各卡的想法不得高度重疊；`error_path_slip_cap_Qn`(WARN)`RE-X1` 每題至多一個；`error_path_id_valid_Qn`(WARN)`RE-*` 編號須存在。
   - `kli_alignment_Q3` / `kli_alignment_Q4`（WARN）核心題的主 KC 屬 fact/procedure 型 → 數學可能不是關鍵，回頭看 Step 2.2.5 的三個處置；`kli_alignment_Q1`(WARN)Q1 主 KC 不得是 fact 型。
   - `level_kc_consistency_Qn`（WARN）宣告 Level 與知識深度粗估相差 ≥2。
   - `secondary_code_linked_Qn`（WARN）次碼不在主碼的先備/連結/後續欄內。
   - `kc_graph_present`（WARN）找不到 `kc_graph.json` → 上述檢查全數跳過，此時**務必先跑 `build_kc_graph.py`** 再驗一次，不要當作通過。

   **v3.1 新增（題目設計面，接點 G–J）**:
   - `analysis_line_Qn`（**FAIL**）每題須有 `[分析]` 行；`analysis_distinct_Qi_Qj`（WARN）四題兩兩比對，相似度 ≥0.45 表示可能在考同一件事。
   - `formulate_interpret_collision_Qn`(WARN)Q1 用 F3/F5 而 Q3/Q4 又問「什麼決定/影響/因素」——結構性撞車。
   - `grade_underrun_Qn`（**FAIL**）未標「先備」的關鍵 KC 低於本學段下限（國中 ≥7、高中 ≥10）。
   - `code_content_match_<碼>`（WARN）某碼條目的鑑別性關鍵詞，在半數以上標註它的題裡完全沒出現 → 這個碼很可能標錯。
   - `scenario_plausibility`（WARN）情境出現「大量次數 + 個人記錄動詞」→ 回答 Step 1.1 不可省略的條件 #6 的三個問題。
   - **`RESULT: FAIL`** → fix the listed items and re-run until it passes. Do NOT proceed to the docx while any FAIL remains.
   - **WARN** = heuristic; read each and fix if it's a real violation.
3. **Generate Word (.docx)**:
   ```bash
   python3 /mnt/skills/user/pisa-math-gen-v4/scripts/generate_docx.py \
     --input /mnt/user-data/outputs/[filename].md \
     --output /mnt/user-data/outputs/[filename].docx \
     --title "[情境主題]"
   ```
4. **Call `present_files`** with both paths. Then a short delivery line (do not repeat the item content):
   > 「題組已生成完畢。下方有兩個下載連結：📄 Word 檔（列印發卷）、📝 Markdown 檔（存檔）。」
5. **寫回近期情境、迷思與題型**：把這題用過的核心情境名**與鎖定的迷思**（兩欄）以及三個題型代碼一起寫回滾動清單 —— `python scripts/update_recent.py --add "[情境主題]|[鎖定迷思/操作型定義]" --types "F2,I3,E2"`（情境以名避免重複、裁到最近 250；題型裁到最近 6）。下次生成就會自動避開這個情境、這個迷思**與這些題型**，維持跨次多樣性。
6. **寫回覆蓋矩陣（v3 接點 F）**:`python3 scripts/update_coverage.py --record /mnt/user-data/outputs/[filename].md` —— 依各題 `[知識成分]` 的主 KC，把「這個 KC 被哪個歷程考過」累積進 `references/coverage.md`。這是題庫長出結構的來源：下次批次規劃會優先挑「從沒被詮釋/評估考過」的 KC。

**Filename rule**: auto = `PISA_[情境主題]_[主碼].docx` (strip whitespace; replace `/ \ : ?` with `_`), e.g. `PISA_每月電費_F-9-1.docx`. If `--filename:` is given, use it. If `--download:none`, skip Step 2.8's file work and say 「已略過下載檔案產生(--download:none)」.

---

## Output format (Phase 2 chat output)

```
=== PISA 數學素養題:[情境主題] ===

[基本資訊]
- 適用年級:[國中七年級(J1) 之類的單一年級,即 Q1–Q4 課綱碼中最高的年級]
- 情境類別:[個人/職業/社會/科學]
- 主要學習內容:[主碼](條目摘要)
- 預設難度:Level X~Y
- 核心設計:A#(切入點名稱:一句具體描述) | B# 依據名稱(現有 或 待補:那句話) | 核心來自 A#(或 B#) ←(來自 Step 1.1 的推導鏈,見 `references/core_design.md`)

【情境描述】
(2–4 句。只放 ≥2 題會用到的數據與規則;不含任何問句;不放資料來源。)

────────────────────────────────────────

第一題:形成(Formulate) — Level X
[評量學習內容] X-Y-Z(條目名)[;X-Y-Z(條目名)]
[題型] 形成 F#(類型名,F1–F7 擇一)
[知識成分] X-Y-Z(kc_type) → A-B-C(kc_type,先備)
[分析] (一句話:學生答對這題時想通了什麼。四題必須各不相同)
[誘答依據] X-Y-Z-E1、X-Y-Z-E2      ←(僅選擇題;非選擇題省略此行)

問題:(僅一個問題,不含 a/b/c。產出模型,非數值。)

[參考答案]
...(選擇題另附 [誘答分析]:每個非正解選項一張四欄卡 — 想法/觸發/算式或結論/提示)
[評分規準](**單選選擇題一律二級:滿分(1分)/不給分(0分)**;填充/建構反應題視中間狀態用三級或二級)
- 滿分(2分):...
- 部分給分(1分):...
- 不給分(0分):...

────────────────────────────────────────

第二題:運用(Employ — multi-step) — Level X+1
[評量學習內容] ...
[題型] 運用(多步:算後比較/抽取套用/拆解合成/建模代入 擇一)
[知識成分] ...
[分析] ...
問題:(至少兩個不同步驟串接的實質計算,產出數值;勿在題幹寫出步驟。)
[參考答案] (在答案/規準裡寫出推理鏈) ...
[評分規準] - 滿分(2分):... - 部分給分(1分):... - 不給分(0分):...
[錯誤路徑]
路徑1 · (名稱) ← (官方錯誤編號 或 RE-*)
  想法:(第一人稱,學生自己會說的話)
  觸發:(情境裡誘發它的具體線索)
  算式:(可執行的純算術,如 45*1.2 = 54)
  提示:(給老師的下一句話)

────────────────────────────────────────

第三題:詮釋(Interpret) — Level X+1
[評量學習內容] ...
[題型] 詮釋 I#(類型名,I1–I6 擇一)
[知識成分] ...(主 KC 須為 concept 或 principle 型 — 見 Step 2.2.5)
[分析] ...
問題:(把數學結果翻譯回情境的意義;含比較基準/假設/量化預測之一;不要求計算。)
[參考答案] ...
[評分規準] ...
[錯誤路徑]
路徑1 · (名稱) ← RE-*      ←(詮釋/評估幾乎一定是推理型錯誤)
  想法:... / 觸發:... / 結論:(學生因此下的錯誤判斷,不是錯誤數值) / 提示:...

────────────────────────────────────────

第四題:評估(Evaluate) — Level X+1 或 X+2
[評量學習內容] ...
[題型] 評估 E#(類型名,E1–E5 擇一)〔主張 或 抉擇〕
[知識成分] ...(主 KC 須為 concept 或 principle 型 — 見 Step 2.2.5)
[分析] ...
問題:(主張/方案/限制在此敘述,不在情境裡;用 Template A–E 之一;不要求計算。)
[參考答案] ...
[評分規準] ...
[錯誤路徑] (同上,四欄制;結論欄)
```

**Formatting**: the metadata line（s）（「第N題…Level」、「[評量學習內容]…」、「[題型]…」、「[知識成分]…」、「[分析]…」與選擇題的「[誘答依據]…」）form one paragraph; leave a blank line, then start 「問題：」. 【情境描述】 carries no source line.

If `--no_rubric`, omit every `[參考答案]`、`[評分規準]`、`[誘答分析]` and `[錯誤路徑]` block （keep `[評量學習內容]`、`[題型]`、`[知識成分]`、`[分析]` 與 `[誘答依據]`）——錯誤路徑是教師版的診斷資訊，學生卷不放。

---

---

## 台灣用語（強制規則）

所有輸出——情境、題幹、選項、參考答案、評分規準、圖表標籤、檔名——一律使用**台灣慣用語與台灣度量衡稱法**，不得出現中國大陸用語。例：概率→機率、厘米→公分、千米→公里、信息→資訊、屏幕→螢幕、軟件→軟體、出租車→計程車、公交→公車、摩托車→機車、空調→冷氣、初中→國中。情境中的人物稱謂、商店、機構、幣值（新台幣）也用台灣常見寫法。完整對照表見 `references/taiwan_terms.md`（可自行增補）。**驗證器 `taiwan_usage` 會檢查**：高信心誤用詞直接 FAIL；歧義詞（質量、優化、初一、數字+米/升…）WARN 由人工判讀。


### 標點符號一律全形（強制規則）

中文行文的標點一律用**全形**:`,`→`，`、`;`→`；`、`:`→`：`、`?`→`？`、`!`→`！`、`()`→`（）`（句號本來就是 `。`）。半形標點夾在中文字之間，字距會塌掉，印出來一看就是機器生的。

**三個例外**（這些地方半形才是對的，驗證器與正規化腳本都會自動避開）：

- `$...$` / `$$...$$` 裡的 LaTeX——比例式 `$1 : 2$`、函數 `$f(x)$`、`$\frac{a,b}{c}$`。
- 錯誤路徑的「算式：」欄——規格就是純 ASCII 算術，如 `(3*150+4*135)/7`（**欄位標籤本身的冒號仍要全形**）。
- Markdown 語法本身：表格分隔列 `|:---|---:|`、圖片 `![說明](檔名.png)`、行內程式碼、檔名與路徑。
- 選項標記 `(A) (B) (C) (D)` 行首那一組不緊鄰中文，維持半形即可。

**這條規則是純機械的，不要靠出題時記得。** 送驗之前跑一次正規化腳本，它會把該換的換掉、該留的留著：

```bash
python3 /mnt/skills/user/pisa-math-gen-v4/scripts/normalize_punct.py --input /mnt/user-data/outputs/[filename].md
```

驗證器的 `fullwidth_punct` 是門（**FAIL**）：只要半形 `,;:?!()` 緊鄰一個中文字就擋下來。腳本是自動修門的工具——出題的注意力要留給數學，不要花在標點上。


## Reference files

- **`references/curriculum_content.csv`** — Taiwan 108 課綱 learning content, all grades 1–12 (382 rows). The ONLY authoritative source for resolving the user's code (Step 1.0) and assigning `[評量學習內容]` (Step 2.2). Index by 學習內容編碼. Always read; never guess.
- **`references/curriculum_performance.csv`** — performance indicators (e.g. `n-IV-4`); cross-reference from the content CSV's 對應學習表現 column for cognitive demand.
- **`references/error_types.md`** — 課程手冊「錯誤類型」對照表（年級×編碼×條目×錯誤類型，1–12 年級 288 條，211 條列有官方錯誤類型）。**迷思鎖定的第一優先來源**。**v3：本檔的內容已由 `build_kc_graph.py` 逐條編號並併入 `kc_graph.json`（如 `N-7-9-E1`），日常出題請透過 `kc_tools.py --code <碼> --sub` 取用，不必再讀全文**；需要看完整教學建議原文時才回查本檔。
- **`references/content_links.md`** — 學習內容連結對照（備註/對應學習表現/先備/連結/後續，依課程手冊）。**v3：本檔的先備/連結/後續已解析成 `kc_graph.json` 的邊，次碼合法性與超綱判定改由驗證器自動執行**；本檔保留為原文依據與重建來源（改過本檔要重跑 `build_kc_graph.py`）。
- **`references/kc_graph.json`** ⭐v3 — **知識成分圖**:288 個節點，每節點含條目、年級、`kc_type`/`kc_type_2nd`（KLI 分型）、先備/連結/後續邊、逐條編號的官方錯誤類型。由 `build_kc_graph.py` 從 `content_links.md` + `error_types.md` + `kc_types.csv` 產生，**不要手動編輯，也不要直接 Read 整個檔（約 330 KB，會灌爆脈絡）**——一律透過 `kc_tools.py --code <碼> --sub` 取子圖。驗證器的接點 A–E 全部依賴此檔。
- **`references/kc_types.csv`** ⭐v3 — **KLI 知識成分分型**:`code,kc_type,kc_type_2nd,note`。7–9 年級 73 條為逐條手標（note 標 `[手標]`），其餘 215 條為關鍵詞規則初標（`[初標]`，待校對）。這是**唯一該人工維護**的分型檔；改完務必重跑 `build_kc_graph.py`。
- **`references/coverage.md`** ⭐v3 — **KC × 歷程覆蓋矩陣**（自動累積）。記錄每個 KC 分別被 形成/運用/詮釋/評估 考過幾次，批次規劃（Step B1）時據以優先挑選缺口。由 `scripts/update_coverage.py` 維護，勿手改資料列。
- **`references/pisa_levels.md`** — PISA 2022 proficiency levels (1c–6) + grade-band caps. Authoritative for `--L:` / per-question levels (Step 2.3).
- **`references/pisa_processes.md`** — official definitions of the PISA processes (Section A verbatim OECD; Section B implementation). Read before drafting (Step 2.4) and before writing 核心問題 (Step 1.1). Section A wins if they conflict.
- **`references/error_paths.md`** ⭐v3.2 — **錯誤路徑規格（接點 K）**：四欄卡格式（想法/觸發/算式或結論/提示）、第一人稱語態規範與正反例、**25 型推理型錯誤目錄 `RE-*`**（代表性/比較基準/因果/模型外推/條件量綱/機率風險 六族 + 無故事型）、題型→路徑對照表、反例集。**寫 `[誘答分析]` 或 `[錯誤路徑]` 之前必讀**(Step 2.6.1)。官方錯誤類型涵蓋的是計算錯誤，本檔補的是 Q3/Q4 的**推理錯誤**——那才是詮釋與評估真正在測的東西。
- **`references/core_design.md`** ⭐ — **核心設計規格**:〔詮釋切入點〕`A1`–`A5`（不變量/約束/轉折/分布/關係形狀）與〔評估依據〕`B1`–`B5`（判準/方案/主張/假設變動/模型簡化）的分類、寫法判準、正反例，以及「宣告要在成品裡兌現」的交叉驗證對照表。**Step 1.1 選情境時必讀**——詮釋切入點補不出來（那是情境的結構，寫不出來就換情境），評估依據可以後補，但必須當場寫出要補的那句話。
- **`references/style_guide.md`** — Q1 distractor design, the five 評估 Templates A–E, 詮釋 strengthening strategies, rubric standards. Read when drafting 形成/詮釋/評估題.
- **`references/interpret_evaluate_types.md`** — task-type menus for all three PISA processes — 形成 (F1–F7), 詮釋 (I1–I6), 評估 (E1–E5, tagged 主張/抉擇) — plus the **3-step「依情境選用」rule** (strand → context → vary types) and the **深度層級** (how high Q3/Q4 should climb). Read in Step 1.1 (核心問題) and Step 2.4 (Q1 formulation type, 詮釋/評估 type selection).
- **`references/exemplars.md`** — 認知標竿庫：六題專家修訂版 v2 + 四題 N/A/F/G 領域補充標竿的拆解，示範操作型定義/反推/推廣/建構/多解法/舉例湊例等高層招式，並附「各領域的往上一階對照」。**只學認知設計，情境一律自創**（標竿情境已列入 `reserved_settings.md` 禁用）。要做高層次 Q3/Q4 時對著它模仿。
- **`references/format_examples.md`** — full mode-by-mode walkthroughs (modes 1–4) showing the end-to-end shape. **Format reference only — never reuse its scenarios as the actual item** unless the user's `--topic:` names one.
- **`references/quality_guidelines.md`** — canonical statement of RULE A–E + D-2, the cross-domain audit procedure and examples, the diagram-bypass rule. The authority for Step 2.5 and Step 2.6.5.
- **`references/quick_recipes.md`** — short worked patterns per domain.
- **`scripts/validate_item.py`** — 4-question mechanical gate (Step 2.8). Run BEFORE the docx; fix until it passes.
- **`scripts/normalize_punct.py`** — 標點正規化（Step 2.8 步驟 1.5）：把中文行文裡的半形 `,;:?!()` 改成全形，自動避開 `$...$`、「算式：」欄、Markdown 語法、純英文行。`--dry-run` 只報告不改檔。純機械規則交給腳本，出題的注意力留給數學。
- **`references/reserved_settings.md`** — 策展永久黑名單（調色盤/範例/標竿庫情境），`reserved_setting` 命中即 FAIL。
- **`references/recent_settings.md`** — 自動滾動的「最近 250 個已用情境」，每筆為「情境名|迷思」兩欄；情境命中 → `recent_setting` WARN，迷思命中 → `recent_misconception` WARN（皆會過期、可重用）。由 `scripts/update_recent.py` 維護。
- **`references/recent_types.md`** — 自動滾動的「最近用過的題型代碼」（F/I/E，最近 6 個）。Step 2.4 選型時參考；**情境合理性為主、避免重複為輔**;validator 命中只 WARN(`recent_type`)。由 `scripts/update_recent.py --types` 維護。
- **`scripts/update_recent.py`** — 生成交付後呼叫，把用過的「情境名|迷思」（`--add`，以情境名避免重複、裁到最近 250）與題型代碼（`--types`，裁到最近 6）分別追加進 `recent_settings.md` / `recent_types.md`。
- **`scripts/generate_docx.py`** — Markdown → Word with native OMML math (reads `$...$`). Also embeds images written as Markdown `![說明](path.png)` (used by the chart step). Run in Step 2.8.
- **`scripts/make_chart.py`** — 統計圖出圖 (Step 2.7.5): JSON spec → PNG for 長條圖/折線圖/圓形圖/直方圖， with `y_start` to make 縱軸截斷的誤導圖 and `compare_axis` for a 誤導 vs 誠實 對照. Auto-fetches a CJK font. Only for D-domain chart items.
- **`scripts/make_layout.py`** — 半結構版面出圖 (Step 2.7.6): JSON spec → PNG for 月曆/直角坐標格/數線/列聯表， each with a 留白/挖空 mode (`blank`/`show_days`/`blanks`) for F7 建構/補完 tasks. Same interface and CJK-font handling as `make_chart.py`.
- **`scripts/geometry.py`** — geometry DSL → PNG (only for S/G codes when a diagram is warranted and won't let students bypass the skill).
- **`scripts/build_kc_graph.py`** ⭐v3 — 由 `content_links.md` + `error_types.md` + `kc_types.csv` 建置 `kc_graph.json`。`--check` 只健檢；`--neighborhood <碼>` 印子圖。**改過任一來源檔後必跑。**
- **`scripts/kc_tools.py`** ⭐v3 — 知識圖的共用查詢與推理層（子圖擷取、先備閉包、型別查詢、Level 粗估），被 `validate_item.py` 與 `update_coverage.py` 共用。出題時用 `--code <碼> --sub` 取一階子圖。
- **`scripts/seed_kc_types.py`** ⭐v3 — 重新產生 `kc_types.csv` 的初始版本（7–9 年級手標表寫在腳本內）。**平時不要跑**；誤跑加 `--force` 會覆蓋人工校對成果。
- **`scripts/update_coverage.py`** ⭐v3 — `--record <題組.md>` 累積覆蓋矩陣；`--gaps` 查缺口；`--summary` 看摘要。交付後與 `update_recent.py` 一起呼叫。

---

## Worked examples

Full mode-by-mode walkthroughs (modes 1–4) live in **`references/format_examples.md`** — open it when you need to see the end-to-end shape. **Those examples are format illustrations only; never reuse their scenarios as the actual item** unless the user's `--topic:` names one. For every run, generate fresh scenarios from the user's code/topic via `references/interpret_evaluate_types.md`.

---

## What NOT to do

**v4 並行相關（新增）**

- ❌ **不要把情境交給一個代理、把題目交給另一個代理。** 核心設計的規則是「兩行宣告寫不出來就換情境」，情境與題目之間是回頭修改的關係。交棒之後下游只剩硬做或退回，硬做就會生出情境豐富但數學不是關鍵的題。**一個代理從情境做到第四題與驗證，中間不換手。**
- ❌ **不要一題派一個代理。** 四題共用同一組數字與同一個核心，還有 Q2→Q3 的洩漏答案限制；分開生成必然數字漂移。
- ❌ **不要把 `validate_item.py` 或數值驗算改成由代理判斷。** 確定性腳本在機械規則上嚴格較好。代理負責的是腳本檢查不了的東西。
- ❌ **不要跳過 Step 1.1c／B3 的主流程複驗。** 「代理說它跑過驗證了」不算跑過。並行之後，主流程是唯一還看得到全局的角色。
- ❌ **不要把退回理由當成修改指示餵回去、然後無限往返。** 代理會去滿足那句理由而不是滿足背後的要求（句尾補關鍵詞就是這樣來的）。**退回的顆粒是整組或整張卡重做，不是逐句修改；只退一輪，第二輪由主流程自己接手。**
- ❌ **不要讓並行的代理共用暫存檔名。** `/tmp/set_{k}/` 與 `set{k}_` 圖檔前綴是強制的，否則後跑完的會蓋掉先跑完的。
- ❌ **不要把數個代理呼叫分成數則訊息送出。** 那是依序執行，等於沒有並行。同一則訊息一次送出。
- ❌ **不要在沒有子代理工具時默默改成依序生成。** 退回 `--serial` 行為要在對話裡說一句，否則使用者會以為批次後段的品質衰退已經消失了。

**命題品質相關**

- ❌ **不要用「猜我在想什麼」句式寫詮釋題。**「請說明這個差別會表現在他每天出門的哪一件事情上」——現象要由出題者敘述出來，學生的工作是解釋為什麼，不是猜標的。套 Step 2.4 的問句公式：〔敘述現象〕。請說明為什麼〔這個現象〕。
- ❌ **不要用「以及」把兩個問句黏成一題。** 詮釋題最常見的破法就是「請說明為什麼 A，以及 B 是由什麼決定的」。要補佐證用佐證句（「並說明理由」），不要再開一個問句。
- ❌ **不要把深度掛在句尾的子句上騙檢查。** 在問句尾巴補一句含「不變 / 範圍 / 決定」的話，`ambition_Q3_interpret` 現在只看主問句，補了也沒用——而且潤飾一刪就露餡。深度要寫進「請說明為什麼」的那個標的裡。
- ❌ **不要在潤飾（Step 2.6.6）時增刪數學內容，也不要為了句子好看刪掉一半考點。** 兩個問句各自對應答案鍵不同段落時，那是 OP3「退回重新設計」，不是潤飾。
- ❌ **不要把核心設計行/`[分析]` 行的話原封不動搬進題幹。**「換邊」「切成兩段」「不變量」「切入點」是內部語言，學生指不出它對應情境裡的什麼。`interpret_anchor_in_prompt_Q3` 要的是談同一件事，不是抄同一句話。
- ❌ **不要只寫「誰」。**「說明它可能誤導誰」沒說要答到哪一層；改成「哪一種乘客／哪一類使用者」。
- ❌ **不要用半形標點寫中文。** 送驗前跑 `normalize_punct.py`，不要手改也不要靠記性。

Mechanical don'ts — wrong/invalid codes, 適用年級 as a range, sub-questions (1)/(a)/(b), any cross-question dependency (RULE E), more/fewer than 4 questions, a 請計算 demand in 詮釋/評估題, math as plain text, 規準級數/配分不一致 — are caught by `validate_item.py`. The judgment don'ts:

- ❌ Don't skip the menu when a context still has to be chosen — in MENU MODE (`--context:all`, no `--auto_pick`) the user picking one of the four PISA contexts is the point. (Only skip when `--context:` is a single context or `--auto_pick` is set.)
- ❌ Don't wrap a bare calculation in the scenario/topic — it must make the load-bearing math 非拆不可 (Step 1.1 #2).
- ❌ With a 主題, don't make the four framings near-duplicates — same topic, but genuinely different contexts, numbers, and core questions.
- ❌ When a code is given, don't bend the math: all four cards assess that code; variety lives in the setting, never in switching strands. (Topic-only runs may differ per card.)
- ❌ Don't put the 評估題's material (the claim/comparison) in 情境 — it belongs in Q4 (RULE D).
- ❌ Don't let the 詮釋/評估題 use cross-domain knowledge as the load-bearing argument (Step 2.6.5).
- ❌ Don't telegraph the tool in a prompt (「請用…公式/關係說明」「請用正比/反比的語言說明」) — judgment goes in the rubric (RULE D-2). The student naming the relationship is part of what's assessed.
- ❌ Don't let the 評估題 default to the 主張 form every time — balance 主張評估 with what-if/抉擇評估 (seed both at Step 1.1's core questions).
- ❌ Don't use multiple choice for Q2–Q4 (they need free-response reasoning); Q1 may, when the model is trivial.
- ❌ **別在寫不出〔評估依據〕的情境上硬出評估題。** 五類（判準/方案/主張/假設變動/模型簡化）都掛不上，代表這個情境沒有可爭議之處，硬出只會得到「你覺得好不好」這種意見題——**換情境**。同理，〔詮釋切入點〕寫不出來（或只寫得出一個數值而非結構）也是換情境的訊號，那是補不出來的東西。
- ❌ **別宣告了依據卻不兌現。** 卡片上寫「B1 判準（待補：誤差不得超過 5%）」,Q4 題幹卻沒有那條判準——這正是「你會不會接受這個建議」那種籠統評估題的來源（`eval_basis_delivered_Q4` 會抓）。
- ❌ **別讓參考答案的結論與驗算腳本的數字互相矛盾。** 腳本印出「差距 4.76% < 5%」，參考答案卻寫「不符合規格」——數字全對、結論講反，是最難自己發現的一類錯。評估題的判定要跟著寫成 `assert`(Step 2.6.2)。**「主張不成立」與「主張成立但不是最緊的界線」是兩件事**，不可混為一談。
- ❌ Don't write generic rubrics — be behaviorally specific; and don't force a partial-credit level onto a dichotomous answer (use 二級規準, see Step 2.6 配分彈性).
- ❌ **(v3) Don't fabricate the `[知識成分]` path.** 路徑寫的是參考答案**真的動用**的 KC，不是為了通過檢查而堆碼；型別更不可謊報（標 `principle` 只為避開 `kli_alignment` WARN，是最糟的作弊——它讓整套檢查失去意義，而且 `kc_type_declared_*` 會直接 FAIL）。寫不出第二個 KC 就只寫一個。
- ❌ **(v3) Don't force a 詮釋/評估 core onto a procedure-type KC.** 看到 `kli_alignment` WARN 時，正確反應是改核心或改問法（Step 2.2.5 三個處置），不是換句話說再送一次。
- ❌ **(v3.1) Don't let two questions test the same thing.** 「分析不同」不只適用 Q3↔Q4,**四題兩兩都要不同**。特別是 F3/F5 形成題 + 「什麼決定結果」詮釋題這個組合，幾乎必然重複。
- ❌ **(v3.1) Don't hang a question on 國小 knowledge and call it 國中.** 國中題的關鍵 KC 必須 ≥7 年級；國小內容只能以「先備」身分出現。「這個公式國中也會用到」不是理由——問的若是國小就會的事，那就是國小題。
- ❌ **(v3.1) Don't borrow a neighbouring code to carry content it doesn't cover.** 連結欄合法 ≠ 條目內容相符。標碼前回查條目原文，確認它真的涵蓋這題用到的知識。
- ❌ **(v3.1) Don't invent an observation nobody would actually perform.** 現象真實不等於情境真實。若情境需要某個角色累積一批他現實中不會累積的紀錄，換角色、換場景，或換一個本來就會產生紀錄的領域。
- ❌ **(v3) Don't invent 誘答依據 編號.** `[誘答依據]` 只能引用 `kc_graph.json` 上該題代碼底下真實存在的錯誤編號；`RE-*` 只能引用 `references/error_paths.md` §四 列出的 25 型。該碼沒有官方錯誤類型時就不要硬編一個，改用 `RE-*` 或 `style_guide` 的五類，並在 `[誘答分析]` 說明。
- ❌ **(v3) 錯誤路徑的「想法」欄不可寫成診斷標籤.** ❌「學生忽略了下限條件」「混淆算術平均與加權平均」——這些是你對錯誤的**命名**。✅ 要用學生自己會說的話**重演**他的推理：「題目說『至少 3 人』，我看到 3 就把它當成人數。」判準：這句話可以直接拿去問學生「你是不是這樣想的？」
- ❌ **(v3) 「算式」欄不可寫成文字敘述.** ❌「算式：計算錯誤」「算式:忘記除以總量」。這一欄的存在意義就是**被機器算一遍**,必須是純算術且結果對得上(`error_path_calc_Qn` FAIL)。這條錯誤如果本來就沒有數值,請改用 `結論:` 欄。
- ❌ **(v3) 四個誘答不可全是「計算滑手」.** `RE-X1` 每題至多一個；全都是手滑，等於這題什麼都沒診斷到。

---

## Final quality self-check (judgment only — mechanical rules are the validator's job)

The validator (Step 2.8) covers title, 4 ordered processes, code validity, single 適用年級， 情境 no-source/no-question, RULE E, RULE B, 詮釋/評估 calc-demand, tool-hint heuristics, 判準明訂 heuristic, Q2 多步解答， 選擇題誘答分析， [題型] 標註存在與格式， rubrics（二級或三級、配分一致性）， math in `$...$`. **Do not re-check those by hand.** 數值正確性由 Step 2.6.2 的驗算腳本把關（執行過、非心算）。**v4：這份自檢由「誰交出這一組，誰就要做」**——子代理交出前逐條做完，主流程收回來後對 1、3、4b 三條再看一次（那三條需要看得到整批或整組的全貌，是代理最容易自我放行的地方）。Only these judgment calls remain:

1. ☐ **高層次門檻（最重要，定義「好」）**：核心問題（Q3 詮釋 / Q4 評估）要學生**判斷 / 說明理由 / 找反例 / 推廣 / 批判**，且**數學是主要論證**——只要一次計算、或靠生活常識就能答的，不及格，須重寫。對齊專家 v2 範例（評斷主張、用兩種方法算、推論落在哪幾天…）的層次。**並依「深度層級」強制自評 Q3/Q4**：交付前**必須實際寫下（內部作業，不輸出給使用者）**Q3、Q4 各自的階梯層級（1–4）與一句理由——Q3 目標「導出約束/不變量」、Q4 目標「反推或推廣/建構」;**自評低於目標層且情境內容足以支撐時，先重寫再交付**，不要停在二元判斷層（對照 `references/exemplars.md`,N/A/F/G 領域另見標竿庫「各領域的往上一階對照」;Q4 無高層訊號時驗證器會 WARN）。純 checklist 容易滑過去，強制寫下層級與理由是為了讓這一步真的發生。
2b. ☐ **Q3≠Q4 且 Q4 擇一**:Q3（詮釋）與 Q4（評估）分析不同、連用字都不相似（`q3_q4_distinct` 會擋）；Q3、Q4 各只問一個問題（判斷/反推/推廣擇一，其餘當佐證；`single_question_Q3`/`single_question_Q4` 會擋，含「並/而且/以及/;」複合串接偵測）。
2. ☐ **認知任務正確**:Q1 產出**數學形式化**（模型/選量/變數/限制/規律/條件/**建構繪製**之一，**非總是列式**——見 F1–F7）、Q2 為**多步運用**、產出數值且比形成題高一級、Q3 把結果**翻譯回情境**、Q4 **評斷**一個主張/方案/侷限（對照 `pisa_processes.md`）.
3. ☐ **同一情境的解題弧線**：四題都在**同一個情境**上；Step 1.1 所選的詮釋/評估**核心問題**由詮釋/評估題實現；Q1（形成）、Q2（運用）各自產出的量/模型/分析，**確實有在通往核心時被用到**（沒有任何小題引入與核心無關的新情境/資料而變成課本式散題）；獨立性靠**重述條件或換問法**達成，而非換新題；四題關鍵內容都鎖在主碼與該年級.
4b. ☐ **（核心設計） 情境足以支撐 Q3/Q4，而且兌現了**:Step 1.1 的兩行宣告已寫進 `[基本資訊]`;〔詮釋切入點〕講的是**結構**而不是某個數值（拿掉數字還說得出東西），且 Q3 真的落在那個結構上；〔評估依據〕當初說要補的那句話**真的補進 Q4 題幹**了（判準要帶數字、方案要有兩個具名選項、主張要有引號）。兩者不指向同一件事（否則 Q3/Q4 撞車）。見 `references/core_design.md`.
4. ☐ **情境多元、非拆不可、且帶得起迷思**：選定的生活場景具體、數字明確，核心問題沒有這個數學概念就答不出來；**核心鎖在一個具體迷思或操作型定義上**（縱軸造假、同面積≠同周長、排序第一≠累積門檻、賭徒謬誤、主打商品=累積>7/10…）——這是**選情境時就該滿足的條件**（情境要自帶這個張力），而非泛泛詮釋或事後硬補；且**情境未重用 skill 內建範例**（關鍵載具/場景名不命中 `references/reserved_settings.md`，亦不沿用相同載具名——`reserved_setting` 關卡會擋）.
5. ☐ **跨域依賴**:Q3（詮釋）與 Q4（評估）都通過跨域測試（「只懂他科、完全不懂這個數學概念的人，能拿滿分嗎？」答「不能」）.
6. ☐ **詮釋/評估的提問與差異化**:(a) 詮釋題問句有**明確數學標的**，沒用「…代表什麼意思？」這種無方向開放問法（已由 `interpret_directionless_Q3` 機械擋，且 `ambition_Q3_interpret` 會提醒 Q3 往導出約束/不變量爬）、也沒把標的設在行業實務上；（b） 詮釋題在「翻譯意義」、評估題在「下判斷」（硬）；（c） 兩題**靠不同的分析/推理**，不是同一個關鍵數字換句話說——評估題有引入新的門檻/取捨/比較；（d） **評估題若用到「好/夠/可接受/合格」判準，該門檻已寫在題幹**，不是靠常識或只寫在參考答案.
7. ☐ **代碼皆為關鍵（RULE D-2）**：每個 `[評量學習內容]` 代碼都在該題參考答案中實際用到.
8. ☐ **資訊在地性（RULE D）**:【情境描述】每個數據都被 ≥2 題用到；只有 1 題用到的移進該題或刪除.
9. ☐ **條件自足、無歧義**：每題僅憑題目與情境給的資訊即可作答，**不需課外常識**（節日日期、專業規則、課外事實等）；若需要，必須寫進題幹；人物/票種/條件對應清楚、無歧義（對照 v1 月曆要學生自己知道夏至/端午、帆船題年齡對票種不清的毛病）.
10. ☐ **驗算腳本已通過（Step 2.6.2），且評估題的判定也寫成了 assert**——不只數值對，連「這個主張/規則成立與否」都被腳本驗過（算對了卻講反了，純數值驗算抓不到；尤其當心「充分條件成立」與「界線最緊」的混淆）
11. ☐ **規準具體且級數合理**：規準是行為描述（非「答對得 2 分」）；每題已依「有無有意義的中間作答狀態」選對級數——**單選選擇題一律二級 0/1**、填充/建構反應題依中間狀態選三級或二級（見 Step 2.6 配分彈性）；若附圖，移除會洩漏認知任務的裝飾圖.
6b. ☐ **（潤飾） 詮釋題句式已過一次 Step 2.6.6**:Q3 的問句符合問句公式〔敘述現象〕+〔請說明為什麼〕，沒有「猜我在想什麼」的無邊界標的、沒有用「以及」黏第二個問句；深度長在主問句而不是句尾子句；潤飾若合併了問句，已回頭確認參考答案與評分規準沒有留下「沒人問卻要給分」的評分點，且核心設計宣告的〔詮釋切入點〕仍留在**題幹**裡（`interpret_anchor_in_prompt_Q3`）；兩個問句各自對應答案鍵不同段落的情形，走的是 OP3 退回重新設計，不是硬刪一半.
6c. ☐ **（題幹用語）每個名詞學生都指得出來**：題幹沒有出現核心設計行/`[分析]` 行的內部術語（換邊、切成兩段、打平點、不變量、切入點、依據），現象是用學生在情境裡看得見的事實敘述的；問對象時寫出了層級（哪一種乘客／哪一類使用者／哪一個方案），沒有留下裸的「誰」；問「哪一個」時範圍學生找得到（`design_language_leak_Qn`、`vague_target_Q3`/`Q4` 會提醒）.
12b. ☐ **標點全形**：已跑 `normalize_punct.py`，中文行文的 `,;:?!()` 皆為全形；`$...$`、「算式：」欄、Markdown 語法與選項標記維持半形（`fullwidth_punct` 已通過）.
12. ☐ **台灣用語**：全篇無大陸用語（taiwan_usage 已機械擋高信心詞；歧義詞人工掃過）.
13. ☐ **E1/E4 保底（批次）**:N>6 → 批內至少一組 Q4 用 E1 或 E4;N>12（跨批彙整）→ 兩者各至少一組.
14. ☐ **(v3) KLI 對齊已實質處理**:Q3/Q4 的主 KC 是 `concept` 或 `principle` 型；若驗證器發了 `kli_alignment` WARN，已依 Step 2.2.5 改核心 KC、改寫核心問題、或明確判斷該碼分型有誤（後者請順手修 `kc_types.csv` 並重跑 `build_kc_graph.py`），而不是放著不管.
16. ☐ **(v3.1) 四題分析互異**：每題的 `[分析]` 已寫下，且四句話彼此不同；沒有任何兩題只是換個問法問同一件事（尤其 Q1 形成與 Q3 詮釋）.
17. ☐ **(v3.1) 關鍵留在本學段**：未標「先備」的 KC 都 ≥ 本學段下限；國小知識若有用到，已誠實標成「先備」且不是該題的主要關鍵.
18. ☐ **(v3.1) 標的碼與條目內容相符**：每個代碼的條目原文都涵蓋該題實際用到的知識，不是借鄰近的碼來裝載.
19. ☐ **(v3.1) 情境動機真實**：已逐字回答「這個角色為什麼要蒐集這筆資料 / 他本來就會累積嗎 / 這個數量合理嗎」三問，三題都答得出來.
15. ☐ **(v3) 知識路徑誠實**：每題 `[知識成分]` 的每個 KC 都能在該題參考答案中指出它關鍵在哪一步；標了「先備」的節點確實是學生已具備、不必鋪墊的內容.

If the validator FAILs or any judgment check fails, revise before delivering.
