#!/usr/bin/env python3
"""
validate_item.py — Mechanical gate for a generated PISA item (pisa-math-gen_v3)

Run this on the produced markdown BEFORE saving the docx / calling present_files.
It checks every rule that can be verified by parsing the text, so those rules can
never be silently dropped. Judgment-only rules (cross-domain load-bearing, Q3/Q4
differentiation, rubric specificity, scaffolding toward the core) are NOT checked
here — they stay in the short self-check, because they need reading, not grepping.

This is the FOUR-question variant (形成 / 運用 / 詮釋 / 評估), built on
the pisa_math_gen 5-question structure. Valid 課綱 codes are the full Taiwan 108
K-12 set, read from references/curriculum_content.csv (column 3).

Usage:
    python3 scripts/validate_item.py --input <item.md>

Exit code 0 = all hard checks PASS (warnings allowed); 1 = at least one FAIL.
FAIL = a clear mechanical violation; WARN = heuristic, eyeball it.
"""
import argparse
import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kc_tools as KC  # noqa: E402  v3:知識成分圖 (Ontology) 與 KLI 分型

# Domains A D F G N R S ; grade 1-12 optionally suffixed 甲/乙 ; item number.
CODE_RE = re.compile(r'([NSGAFDR])-(\d{1,2}[甲乙]?)-(\d+)')
Q_HEADERS = [
    ("第一題", "形成", "Formulate"),
    ("第二題", "運用", "Employ"),
    ("第三題", "詮釋", "Interpret"),
    ("第四題", "評估", "Evaluate"),
]
# Indices of the questions that must NOT demand a calculation in the prompt
# (詮釋 = Q3 = index 2, 評估 = Q4 = index 3). Q2 (運用) is allowed to compute.
NO_CALC_INDICES = (2, 3)

results = []  # (level, name, msg)  level in {PASS, WARN, FAIL}


def check(level, name, ok, msg_fail, msg_pass="ok"):
    results.append((level if not ok else "PASS", name, msg_fail if not ok else msg_pass))


def warn(name, ok, msg_fail):
    results.append(("PASS" if ok else "WARN", name, "ok" if ok else msg_fail))


def load_valid_codes(skill_root: Path):
    """Read the authoritative code list from curriculum_content.csv column 3."""
    csv_path = skill_root / "references" / "curriculum_content.csv"
    codes = set()
    with csv_path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        for row in reader:
            if len(row) >= 3:
                m = CODE_RE.search(row[2])
                if m:
                    codes.add(f"{m.group(1)}-{m.group(2)}-{m.group(3)}")
    return codes


def _load_terms(path: Path, marker: str):
    """Read scenario terms under a '## <marker>' header. '#'-comment and blank
    lines are ignored. Returns a list of terms (deduped, order preserved)."""
    terms = []
    if not path.exists():
        return terms
    in_terms = False
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line.startswith("## " + marker):
            in_terms = True
            continue
        if not in_terms:
            continue
        if not line or line.startswith("#"):
            continue
        if line not in terms:
            terms.append(line)
    return terms


def load_reserved_settings(skill_root: Path):
    """Curated permanent blacklist (palette + examples + exemplars) → FAIL."""
    return _load_terms(skill_root / "references" / "reserved_settings.md", "TERMS")


def load_recent_settings(skill_root: Path):
    """Rolling list of recently-generated scenarios (auto-accumulated, capped
    at the most recent 250) → WARN only. Entries may be two-column
    "情境名|迷思"; this returns column 1 (setting names)."""
    terms = _load_terms(skill_root / "references" / "recent_settings.md", "RECENT")
    return [t.split("|", 1)[0].strip() for t in terms if t.split("|", 1)[0].strip()]


def load_recent_misconceptions(skill_root: Path):
    """Column 2 (迷思/操作型定義) of the rolling recent list → WARN only."""
    terms = _load_terms(skill_root / "references" / "recent_settings.md", "RECENT")
    out = []
    for t in terms:
        if "|" in t:
            m = t.split("|", 1)[1].strip()
            if m:
                out.append(m)
    return out


# ======================================================================
# 錯誤路徑 (Error Paths) — 誘答/錯誤路徑卡的解析與驗算
# 規格見 references/error_paths.md
# ======================================================================
# 寬鬆比對:任何 RE-<字母><數字> 都會被認出來,再比對合法清單,
# 這樣打錯族別字母(RE-Z9)會被抓到,而不是靜靜地消失。
RE_ID_RE = re.compile(r'RE-[A-Z]\d')
KNOWN_TAGS = ("評量學習內容", "題型", "知識成分", "分析", "洞見", "誘答依據",
              "參考答案", "評分規準", "誘答分析", "錯誤路徑", "圖示")
TAG_LINE_RE = re.compile(r'^\s*\[(' + "|".join(KNOWN_TAGS) + r')\]')
FIELD_RE = re.compile(r'^\s*(想法|觸發|算式|結論|提示)\s*[：:]\s*(.*)$')
MC_CARD_RE = re.compile(r'^\s*[（(]([A-D])[）)]\s*(.*?)\s*$')
PATH_CARD_RE = re.compile(r'^\s*路徑\s*(\d+)\s*[·・.、]?\s*(.*?)\s*$')
# 「學生…」「忽略/混淆/誤把…」= 教師視角的診斷標籤,不是學生的內在推理
VOICE_BAD_RE = re.compile(r'^\s*(學生|考生|受試者|部分學生)|'
                          r'(忽略|混淆|誤把|誤將|誤認|未考慮|未能|不理解|缺乏|'
                          r'錯誤地|不會|沒有掌握|不清楚)')
# 學生自述會出現的理由連接
VOICE_GOOD_RE = re.compile(r'我|因為|所以|當然|應該|以為|覺得|就是|反正|那就|看到')


def load_re_ids(skill_root: Path):
    """Legal RE-* ids, read from references/error_paths.md §四."""
    p = skill_root / "references" / "error_paths.md"
    if not p.exists():
        return set()
    return set(RE_ID_RE.findall(p.read_text(encoding="utf-8")))


def _normalize_expr(s: str) -> str:
    """LaTeX / 全形 / 千分位 → 可 eval 的算術字串。"""
    s = s.strip()
    s = re.sub(r'（|）', lambda m: "(" if m.group(0) == "（" else ")", s)
    s = s.replace("$", "").replace("\\,", "").replace("\\!", "").replace("\\ ", "")
    s = re.sub(r'\\d?frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}', r'((\1)/(\2))', s)
    s = s.replace("\\times", "*").replace("\\div", "/").replace("\\cdot", "*")
    s = s.replace("×", "*").replace("÷", "/").replace("−", "-").replace("–", "-")
    s = re.sub(r'(?<=\d),(?=\d{3}\b)', "", s)          # 1,000 → 1000
    s = re.sub(r'(\d+(?:\.\d+)?)\s*%', r'(\1/100)', s)  # 8% → (8/100)
    return s.strip()


_SAFE_NODES = None


def safe_eval(expr: str):
    """Evaluate a pure-arithmetic expression. Returns float, or None if the
    string is not machine-checkable arithmetic (text, variables, functions…)."""
    global _SAFE_NODES
    import ast
    if _SAFE_NODES is None:
        _SAFE_NODES = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Constant,
                       ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow,
                       ast.USub, ast.UAdd, ast.Mod, ast.FloorDiv)
    e = _normalize_expr(expr)
    if not e or not re.fullmatch(r'[\d\s.+\-*/()%^]+', e.replace("**", "*")):
        return None
    e = e.replace("^", "**")
    try:
        tree = ast.parse(e, mode="eval")
    except SyntaxError:
        return None
    for node in ast.walk(tree):
        if not isinstance(node, _SAFE_NODES):
            return None
    try:
        v = eval(compile(tree, "<expr>", "eval"), {"__builtins__": {}}, {})
    except Exception:
        return None
    return float(v) if isinstance(v, (int, float)) else None


def value_of(text: str):
    """Best-effort numeric value of an option label / answer fragment.
    Returns None for anything carrying a variable or an unresolved LaTeX
    command — a formula option ($f = \\frac{3V}{203}$) is NOT a number, and
    must not be pulled into the numeric closed-loop check."""
    if not text:
        return None
    v = safe_eval(text)
    if v is not None:
        return v
    t = _normalize_expr(text)
    if re.search(r'[A-Za-z\\]', t):
        return None
    m = re.search(r'-?\d+(?:\.\d+)?', t)
    return float(m.group(0)) if m else None


def close(a, b):
    if a is None or b is None:
        return False
    return abs(a - b) <= max(1e-9, 1e-6 * max(abs(a), abs(b)))


def value_prec(text):
    """(value, decimals-as-written). 小數位數用來容許合理的四捨五入 ——
    誘答值寫 3.3 而算式是 30/9 = 3.333… 是正常的,不該當成無法還原。"""
    v = value_of(text)
    if v is None:
        return None, None
    m = re.search(r'-?\d+(?:\.(\d+))?', _normalize_expr(text or ""))
    return v, (len(m.group(1)) if (m and m.group(1)) else 0)


def num_match(val, target_v, target_d):
    """算出來的值是否對得上宣稱值(允許依宣稱值的位數四捨五入)。"""
    if val is None or target_v is None:
        return False
    if close(val, target_v):
        return True
    return target_d is not None and close(round(val, target_d), target_v)


def extract_block(qtext: str, tag: str) -> str:
    """Text of a [tag] block: from its marker line to the next known [tag]."""
    if not qtext:
        return ""
    lines = qtext.splitlines()
    out, on = [], False
    for ln in lines:
        m = TAG_LINE_RE.match(ln)
        if m:
            if m.group(1) == tag:
                on = True
                out.append(re.sub(r'^\s*\[' + tag + r'\]\s*', "", ln))
                continue
            if on:
                break
            continue
        if on:
            out.append(ln)
    return "\n".join(out).strip()


def parse_cards(block: str, kind: str):
    """Parse an error-path block into cards.

    kind='mc'   → header `(B) 27.6 ← N-7-9-E2`   key = option letter
    kind='open' → header `路徑1 · 只結算去程 ← RE-R1`  key = path number
    Each card: {key, label, basis[], 想法, 觸發, 算式, 結論, 提示}
    """
    cards, cur = [], None
    for raw in (block or "").splitlines():
        ln = raw.rstrip()
        if not ln.strip():
            continue
        f = FIELD_RE.match(ln)
        if f and cur is not None:
            cur[f.group(1)] = f.group(2).strip()
            continue
        head = MC_CARD_RE.match(ln) if kind == "mc" else PATH_CARD_RE.match(ln)
        if head:
            rest = head.group(2)
            basis = []
            if "←" in rest or "<-" in rest:
                rest, tail = re.split(r'←|<-', rest, 1)
                basis = (re.findall(r'[NSGAFDR]-\d{1,2}[AB甲乙]?-\d+-E\d+', tail)
                         + RE_ID_RE.findall(tail))
            cur = {"key": head.group(1), "label": rest.strip(), "basis": basis,
                   "想法": "", "觸發": "", "算式": "", "結論": "", "提示": ""}
            cards.append(cur)
    return cards


def calc_of(card):
    """(expr, stated_value, stated_decimals, evaluated) from a card's 算式 field.
    `30*(1-0.08) = 27.6` → ('30*(1-0.08)', 27.6, 1, 27.6)."""
    txt = card.get("算式", "")
    if not txt:
        return None, None, None, None
    txt = re.sub(r'[（(]\s*正解.*$', "", txt)       # drop trailing 「(正解 …)」note
    parts = [p for p in re.split(r'=', txt) if p.strip()]
    if not parts:
        return None, None, None, None
    if len(parts) == 1:
        return parts[0].strip(), None, None, safe_eval(parts[0])
    expr, stated = parts[-2].strip(), parts[-1].strip()
    sv, sd = value_prec(stated)
    return expr, sv, sd, safe_eval(expr)



# ======================================================================
# 核心設計(Step 1.1 的兩行宣告)—— 規格見 references/core_design.md
# 卡片端宣告「這個情境足以支撐 Q3/Q4」,成品端檢查有沒有兌現。
# ======================================================================
ANCHOR_NAMES = {"A1": "不變量", "A2": "約束/邊界", "A3": "轉折/離散",
                "A4": "分布", "A5": "關係的方向或形狀"}
BASIS_NAMES = {"B1": "判準/規格", "B2": "競爭方案", "B3": "可疑主張",
              "B4": "假設變動", "B5": "模型的簡化"}
# 每種依據在 Q4 題幹裡「兌現」長什麼樣
BASIS_EVIDENCE = {
    "B2": (re.compile(r"[甲乙丙丁][案方案]|方案\s*[一二三四1-4]|[（(][甲乙丙AB][)）]"),
           "兩個以上具名選項(甲案/乙案、方案一/方案二)"),
    "B3": (re.compile(r"[「『][^」』]{6,}[」』]"),
           "一句引號包住的宣稱"),
    "B4": (re.compile(r"若|假如|如果|改成|換成|倘若"),
           "以 若/假如/如果/改成 開頭的假設條件"),
    "B5": (re.compile(r"忽略|假設|簡化|沒有考慮|未考慮|侷限|局限|限制|前提"),
           "質疑模型前提的用語(忽略/假設/簡化/侷限)"),
}


def numeric_criterion(text):
    """帶數字的門檻才算判準:門檻詞附近 12 字內須出現數字。回傳命中的門檻詞或 None。"""
    t = re.sub(r"[\s$]", "", text or "")
    for mm in re.finditer(r"門檻|標準|規定|上限|下限|至少|最多|不得超過|不超過|不低於|"
                          r"以內|以上|以下|容許|誤差|規格|基準|安全值|建議值", t):
        a, b = max(0, mm.start() - 12), min(len(t), mm.end() + 12)
        if re.search(r"\d", t[a:b]):
            return mm.group(0)
    if re.search(r"[≥≤]\s*\d|\d\s*%\s*(以內|以上|以下)", t):
        return "不等式門檻"
    return None


def split_blocks(md: str):
    """Return (basic_info_text, scenario_text, [q1..q5 texts])."""
    scen = ""
    m = re.search(r'【情境描述】(.*?)(?:─{5,}|第一題)', md, re.S)
    if m:
        scen = m.group(1).strip()
    qtexts = []
    headers = [h[0] for h in Q_HEADERS]
    for i, h in enumerate(headers):
        start = md.find(h + "：")
        if start == -1:
            start = md.find(h + ":")
        if start == -1:
            qtexts.append(None)
            continue
        end = len(md)
        for nh in headers[i + 1:]:
            j = md.find(nh + "：", start)
            if j == -1:
                j = md.find(nh + ":", start)
            if j != -1:
                end = min(end, j)
                break
        qtexts.append(md[start:end])
    basic = ""
    mb = re.search(r'\[基本資訊\](.*?)【情境描述】', md, re.S)
    if mb:
        basic = mb.group(1)
    return basic, scen, qtexts


def question_prompt(qtext: str) -> str:
    if not qtext:
        return ""
    m = re.search(r'問題[：:](.*?)(?:\[參考答案\]|$)', qtext, re.S)
    return m.group(1).strip() if m else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args()
    p = Path(args.input)
    md = p.read_text(encoding="utf-8")
    skill_root = Path(__file__).resolve().parent.parent
    valid_codes = load_valid_codes(skill_root)

    basic, scen, qtexts = split_blocks(md)
    prompts = [question_prompt(q) for q in qtexts]

    # 1. Title line
    check("FAIL", "title",
          bool(re.search(r'===\s*PISA 數學素養題', md)),
          "title line must contain '=== PISA 數學素養題:'")

    # 2. Exactly four question blocks, in order
    missing = [Q_HEADERS[i][0] for i, q in enumerate(qtexts) if q is None]
    check("FAIL", "four_questions_in_order", not missing,
          f"missing or out-of-order question block(s): {missing}")
    for i, q in enumerate(qtexts):
        if q is None:
            continue
        zh, en = Q_HEADERS[i][1], Q_HEADERS[i][2]
        check("FAIL", f"process_label_Q{i+1}", (zh in q.splitlines()[0]),
              f"Q{i+1} header must declare 歷程「{zh}({en})」")

    # 3. Codes: valid + 1-3 per question
    all_codes = []
    for i, q in enumerate(qtexts):
        if not q:
            continue
        ml = re.search(r'\[評量學習內容\](.*)', q)
        codes = []
        if ml:
            codes = [f"{a}-{b}-{c}" for a, b, c in CODE_RE.findall(ml.group(1))]
        all_codes += codes
        check("FAIL", f"codes_count_Q{i+1}", 1 <= len(codes) <= 3,
              f"Q{i+1} must list 1-3 課綱 codes (found {len(codes)}: {codes})")
        for c in codes:
            check("FAIL", f"code_exists_{c}_Q{i+1}", c in valid_codes,
                  f"code {c} not found in curriculum_content.csv")

    # 4. 適用年級 present + not a range (K-12, so accept any single grade token)
    has_grade = bool(re.search(r'適用年級[：:]', basic) or re.search(r'年級[：:]', basic))
    warn("grade_present", has_grade,
         "基本資訊 should name a single 適用年級 (e.g. 國中七年級 / 國小三年級)")
    rng = bool(re.search(r'(適用)?年級[：:][^\n|]*[~～到][^\n|]*年級', md))
    check("FAIL", "grade_not_range", not rng,
          "適用年級 must be a single grade, not a range (no ~ / 到)")

    # 5. Scenario: no source line, no question/prompt (RULE A)
    check("FAIL", "scenario_no_source", "資料來源" not in scen,
          "【情境描述】 must NOT contain 「資料來源」")
    check("FAIL", "scenario_no_question",
          ("?" not in scen and "？" not in scen and "請" not in scen),
          "【情境描述】 must contain no question/prompt (RULE A): found ? or 請")

    # 5b. 情境避免重複 (reserved settings): the central setting (title + 情境描述) must
    # not reuse a scenario already baked into the skill's palette/examples.
    reserved = load_reserved_settings(skill_root)
    title_m = re.search(r'===\s*PISA 數學素養題[：:](.*?)===', md)
    title_txt = title_m.group(1) if title_m else ""
    setting_text = title_txt + "\n" + scen
    hits = sorted({t for t in reserved if t in setting_text})
    check("FAIL", "reserved_setting", not hits,
          "情境與 skill 內建範例/調色盤重疊,請改用全新情境;命中保留詞: "
          + "、".join(hits)
          + "(清單見 references/reserved_settings.md)")

    # 5c. 近期已用情境 (rolling, WARN): the central setting matches a scenario
    # used in the last ~250 generations → prefer a fresh one. WARN, not FAIL, so
    # a best-fit setting can return after it ages out of the window.
    recent = load_recent_settings(skill_root)
    rhits = sorted({t for t in recent if t in setting_text})
    warn("recent_setting", not rhits,
         "情境與『最近 250 個已用情境』重疊(" + "、".join(rhits) + ");建議換一個"
         "全新情境以維持跨批次多樣性(清單見 references/recent_settings.md,會自動滾動過期)")

    # 5d. 近期迷思避免重複 (WARN):鎖定的迷思/操作型定義與近期清單第二欄重疊
    recent_mis = load_recent_misconceptions(skill_root)
    mhits = sorted({t for t in recent_mis if t and t in md})
    warn("recent_misconception", not mhits,
         "鎖定的迷思/操作型定義與近期已用清單重疊(" + "、".join(mhits) + ");"
         "迷思重複比情境重複更容易被使用者察覺,建議換一個迷思(不硬擋)")

    # 6. RULE E: prompts must not depend on a previous question's answer
    dep = re.compile(r'(依|根據|用|延續|承)\s*第[一二三四五1-5]+題|'
                     r'第[一二三四五1-5]+題(的|求得|算出)|上一題|前一題')
    for i, pr in enumerate(prompts):
        if not pr:
            continue
        m = dep.search(pr)
        check("FAIL", f"rule_E_independent_Q{i+1}", m is None,
              f"Q{i+1} prompt references another question ('{m.group(0) if m else ''}') — restate as a given (RULE E)")

    # 6b. 洩漏答案(answer leak):後題題幹不得出現前題「導出」的數值
    #     RULE E 要求「把需要的值重新陳述成條件」以維持獨立性,但它管的是**獨立性**,
    #     不管**劇透**——把 Q2 的答案寫進 Q3 題幹,學生還沒被評到就先拿到答案。
    #     兩個目標有真實張力,處理方式依情況分三類(見 quality_guidelines RULE E)。
    def _ans_block(qtext):
        if not qtext:
            return ""
        mm = re.search(r'\[參考答案\](.*?)(?=\n\s*\[|\Z)', qtext, re.S)
        return mm.group(1) if mm else ""

    def _nums(t):
        t = re.sub(r"[\s$,]", "", t or "")
        return set(re.findall(r"\d+(?:\.\d+)?", t))

    # 「給定值」= 情境裡的數字 + 該題自己題幹給的數字(RULE D 的單題用資料)。
    # 不含 [基本資訊],那裡的 Level/年級/課綱碼會夾帶一堆無關數字,
    # 曾讓「還差 1 公升」被 J1 的那個 1 意外洗掉。
    given_nums = _nums(scen)
    seen_derived = {}          # 值 → 它是哪一題導出的
    for i in range(len(qtexts)):
        pr = prompts[i] if i < len(prompts) else ""
        if pr and seen_derived:
            flat = re.sub(r"[\s$,]", "", pr)
            hits = []
            for v, src in sorted(seen_derived.items(), key=lambda kv: -len(kv[0])):
                if re.search(r"(?<![\d.])" + re.escape(v) + r"(?![\d.]*\d)", flat):
                    ctx = re.search(r".{0,12}" + re.escape(v) + r".{0,12}", flat)
                    hits.append(f"{v}(Q{src} 的答案)→「…{ctx.group(0) if ctx else v}…」")
            warn(f"answer_leak_Q{i+1}", not hits,
                 f"Q{i+1} 題幹出現了前題才算得出來的數值:" + ";".join(hits) +
                 "。學生還沒被評到那一題,就先在這裡看到答案了。"
                 "RULE E 的「重新陳述條件」是為了獨立性,不等於可以劇透——請依情況處理:"
                 "(1) 這個值本題根本用不到 → 直接刪掉,零成本;"
                 "(2) 本題需要,但它是前題導出的 → 改成不必給出確切值的說法"
                 "(例如把「還差 1 公升」改成「肥料不足以配足兩區」);"
                 "(3) 值本來就寫在情境裡 → 不算洩漏答案,可自由重述。")
        blk = _ans_block(qtexts[i]) if i < len(qtexts) else ""
        for v in (_nums(blk) - given_nums - _nums(pr)):
            seen_derived.setdefault(v, i + 1)

    # 7. RULE B: one question, no explicit sub-questions / joined requirements
    for i, pr in enumerate(prompts):
        if not pr:
            continue
        subq = re.search(r'[（(][1-3a-cａ-ｃ][)）]', pr)
        check("FAIL", f"rule_B_no_subquestion_Q{i+1}", subq is None,
              f"Q{i+1} prompt has an explicit sub-question marker '{subq.group(0) if subq else ''}' (RULE B)")
        multi_req = len(re.findall(r'請[^,，。?？]{0,12}(計算|寫出|求|說明|比較|評斷|列出)', pr)) >= 2
        warn(f"rule_B_single_request_Q{i+1}", not multi_req,
             f"Q{i+1} prompt may join two requests (並/且/再) — should ask exactly one thing")

    # 8. Q3/Q4 (詮釋/評估): no explicit calculation demand in the prompt
    calc = re.compile(r'請計算|大多少|四捨五入|請寫出[^。]{0,8}的?數值|算出[^。]{0,6}的?值')
    for i in NO_CALC_INDICES:
        pr = prompts[i] if i < len(prompts) else ""
        if not pr:
            continue
        m = calc.search(pr)
        check("FAIL", f"no_calc_demand_Q{i+1}", m is None,
              f"Q{i+1}(詮釋/評估) prompt must not demand a calculation ('{m.group(0) if m else ''}') — keep computation internalized")

    # 9. No tool/perspective/meta hints in any prompt (RULE D-2)
    tool_hint = re.compile(r'(請(使用|用)|並用|並以)[^。?？]{0,20}(公式|定理|觀念|性質|方法|角度|關係|比例|比值|正比|反比|語言)[^。?？]{0,8}(說明|反駁|支持|論證|證明)|'
                           r'從[^。?？]{0,12}的?角度|憑直覺|正確地|錯誤地|'
                           r'[（(]?你?可以用[^。]{0,30}任一')
    for i, pr in enumerate(prompts):
        if not pr:
            continue
        m = tool_hint.search(pr)
        warn(f"no_tool_or_meta_hint_Q{i+1}", m is None,
             f"Q{i+1} prompt may telegraph a tool/approach or leak design ('{m.group(0) if m else ''}') — move to rubric (RULE D-2)")

    # 9b. 深度層級(Q4 評估):heuristic WARN if the 評估 prompt shows no
    # high-tier signal (反推/推廣/建構/舉例/反例/多解) — i.e. it may be a plain
    # binary judgment that could climb higher. WARN only; reviewer decides.
    q4 = prompts[3] if len(prompts) > 3 and prompts[3] else ""
    if q4:
        high_tier = re.search(
            r'舉(出|一|兩|例|個)|找出|列舉|任舉|湊|反推|回推|推測|推論|推估|'
            r'哪些|所有|凡是|共同特徵|一定(有|具|會|落|是).{0,8}(特徵|範圍|之間|哪)|'
            r'可能(的|有|狀況|情形|分布)|範圍|反例|兩種(方法|不同)|各代表|反過來|不變|唯一|無限多|相似族|構成|排成|形狀|推廣',
            q4)
        warn("ambition_Q4_evaluate", bool(high_tier),
             "Q4(評估)未見反推/推廣/建構/舉例/反例/多解的訊號,可能停在二元判斷層;"
             "參見『深度層級』,內容足以支撐時優先做反推或推廣(見 references/exemplars.md)")

    # 9c. 詮釋題提問規範(Q3 詮釋):FAIL on the directionless「…是什麼意思?」open
    # prompt — a VAGUE subject (這/那/它/這樣 + 結果/數字/答案…) asking 什麼意思 with
    # no concrete target. A prompt naming a concrete target (「斜率代表什麼意思」) is
    # fine and must NOT fail (interpret_evaluate_types.md 強制規則 #4).
    q3 = prompts[2] if len(prompts) > 2 and prompts[2] else ""
    if q3:
        directionless = re.search(
            r'(這|那|此|它|這樣|這種)(個|些)?\s*的?\s*'
            r'(結果|數字|數值|答案|值|資料|數據|圖|比例|情形|現象|東西|樣子)?'
            r'[^。?？]{0,6}(代表|表示|意味|是)\s*什麼\s*(意思|意涵)?\s*[?？]',
            q3)
        check("FAIL", "interpret_directionless_Q3", directionless is None,
              "Q3(詮釋)用了無方向的開放問法(『這個…是什麼意思?』);改成有明確數學"
              "標的的問句(問哪個關係/規律/量,為什麼),題型目錄強制規則 #4")

        # 9c-2. 「猜我在想什麼」句式(WARN)。無方向不只是用了「是什麼意思」這個詞,
        # 更常見的是要學生從一個沒有邊界的宇宙裡把標的找出來:
        #   ❌「請說明這個差別會表現在他每天出門的哪一件事情上」
        #   ✅「…他每天必須比另一條多預留十分鐘。請說明為什麼」(現象先講出來,再問為什麼)
        # 例外:標的宇宙已經被界定(規則裡/表中/圖中/下列/這三段…)時,學生找得到範圍,
        #      那不是猜謎,不發 WARN。詳見 SKILL.md「詮釋題問句公式」。
        TARGET = (r'哪一?[個件種條]?(事情?|地方|方面|部分|環節|欄|列)|哪裡|什麼地方')
        guessy = re.search(
            r'(表現|反映|呈現|展現|影響|作用|差別|不同|變化)[^。?？]{0,12}在[^。?？]{0,16}(' + TARGET + r')|'
            r'(' + TARGET + r')[^。?？]{0,4}(上|裡|中)[^。?？]{0,4}[。?？]', q3)
        bounded = None
        if guessy:
            head = q3[max(0, guessy.start() - 14):guessy.end()]
            bounded = re.search(
                r'規則(裡|中)|表(中|裡|上)|圖(中|裡|上)|情境(中|裡)|清單(中|裡)|'
                r'下列|以下|上述|前面|這[一二兩三四五六]|其中', head)
        warn("interpret_guessy_Q3", (guessy is None) or bool(bounded),
             "Q3(詮釋)用了『猜我在想什麼』句式(要學生從沒有邊界的範圍裡找出標的,"
             "如「會表現在哪一件事情上」);改用問句公式:先把現象敘述出來,再問「為什麼」"
             "——或把標的宇宙界定清楚(規則裡的哪一條、表中的哪一欄)。見 SKILL.md 詮釋題問句公式")

        # 9d. 深度層級(Q3 詮釋):heuristic WARN when the 詮釋 prompt carries no
        # high-tier signal — 導出約束/不變量、結構性原因、唯一性、範圍、或「為何不/卻/
        # 而不是」的結構對比。Absence ⇒ it may be a read-off / single-point restatement
        # that could climb to 「導出約束 / 結構不變量」. WARN only; reviewer decides.
        # (Deliberately does NOT count 為什麼/說明/理由/對應/哪 — those appear in almost
        #  every 詮釋 prompt and would make the check never fire.)
        # 防關鍵詞湊字數:只看「以及/;」之前的主問句。把高層訊號用尾巴子句補上去
        # (「…,以及這個總數是由什麼決定的」)不算數——深度要長在主問句裡,
        # 否則潤飾時把尾巴刪掉,這一題就原形畢露了。
        # 只在「以及」和「;+請/並/再」這種**接第二個問句**的地方切,不要把中文行文
        # 裡當作並列符號用的分號也切掉——「…一律是次卡便宜;超過那個數之後就一律是
        # 月卡便宜。請說明為什麼…」的分號是敘述現象,不是接第二問,切掉會把主問句整個
        # 切沒了,反而誤殺照公式寫的好題。
        q3_main = re.split(r'以及|[;；]\s*(?:請|並|再|又)', q3)[0]
        q3_high = re.search(
            r'不變|不會改變|不影響|始終|永遠|總是|一定|必然|無論|不論|任何|所有|凡是|'
            r'唯一|決定|不變量|約束|結構|導出|推得|範圍|區間|而不是|而是|'
            r'卻[^。]{0,6}(不|沒|幾乎)|為(什麼|何)[^。?？]{0,15}(不|卻|而)|之間的?關係|無限多|排成|構成|形狀|趨勢|遞增|遞減|單調',
            q3_main)
        warn("ambition_Q3_interpret", bool(q3_high),
             "Q3(詮釋)未見『導出約束/不變量/結構性原因/唯一性/範圍/結構對比』等高層"
             "訊號,可能停在『讀數值/翻譯單點』層;參見『深度層級』,內容足以支撐時把詮釋"
             "拉到『導出一個約束或結構不變量』(見 references/exemplars.md)")

    # 9e. 一題一問(Q3、Q4):一題只問一個問題。觸發 WARN 的情形:
    #   (a) 問句出現 >=2 個問號,或
    #   (b) 用「並/而且/以及/;」串接,且(去掉「說明理由/舉例/佐證」等佐證片語後)
    #       還殘留 >=2 個「真問句線索」(為什麼/能不能/是否/幾個/多少/哪些…)。
    # 佐證式的「請說明理由 / 舉例佐證 / 並用此判斷」不算第二個問題。
    SUPPORT = re.compile(
        r'(請|並|再|且|也)*說明(你的|其|這個)?(理由|原因|推論方法|想法)|'
        r'(其|這個|背後|造成[^。]{0,12}的)?(理由|原因)(是什麼|為何|何在)|'
        r'舉(出|例|一|兩|幾|個)[^。]{0,30}|佐證|驗算|檢核|'
        r'用[^。]{0,12}(特徵|性質|關係|方法|這|它)[^。]{0,25}(判斷|說明)[^。]{0,25}')
    # 中性化:這些片段裡的「哪/什麼」是讓步或引號標籤,不是在問問題。
    #   「不管圍成哪一種形狀」= 讓步子句;「哪一種比較划算」(引號內)= 被引用的標籤。
    NEUTRAL = re.compile(r'(不管|不論|無論)[^,，。;；]{0,16}|「[^」]{0,40}」|『[^』]{0,40}』')
    # 什麼/哪一 必須排在 為什麼/為何 之後,才不會把「為什麼」拆成兩個線索。
    CUE = re.compile(r'為什麼|為何|是否|能不能|可不可以|存不存在|對不對|是不是|會不會|'
                     r'幾個|幾天|幾種|幾倍|多少|哪些|哪個|哪幾|哪一|哪裡|'
                     r'如何|怎麼|什麼樣|什麼|多大|多長|多久')
    # 「(是) A 還是 B」的選擇句式本身就是一個獨立問句。
    CHOICE = re.compile(r'是[^。?？]{1,24}?[,，]?\s*還是[^。?？]{1,24}')
    JOIN = re.compile(r'並|而且|以及|；|;')

    def _cue_count(p):
        core = NEUTRAL.sub('', p)
        core = SUPPORT.sub('', core)
        return len(CUE.findall(core)) + len(CHOICE.findall(core))

    def _too_many(p):
        marks = len(re.findall(r'[?？]', p))
        if marks >= 2:
            return True, f"{marks} 個問號"
        n = _cue_count(p)
        if JOIN.search(p) and n >= 2:
            return True, f"以『並/而且/以及/;』串接了 {n} 個問句線索"
        if n >= 3:
            return True, f"同一句裡出現 {n} 個問句線索"
        return False, ""

    for idx, label in ((2, "Q3(詮釋)"), (3, "Q4(評估)")):
        p = prompts[idx] if len(prompts) > idx and prompts[idx] else ""
        if not p:
            continue
        bad, why = _too_many(p)
        warn(f"single_question_Q{idx+1}", not bad,
             f"{label}疑似一題問了多個問題({why});一題只問一個問題,擇較高層的"
             "那一個(判斷/反推/推廣)保留,其餘改寫成『請說明理由 / 舉例佐證』的佐證句")
    q4p = prompts[3] if len(prompts) > 3 and prompts[3] else ""

    # 9e-2. 標的講不清楚(Q3、Q4):題幹裡的每個名詞,學生都要能在情境裡指出它是什麼。
    # 兩種常見的講不清楚:
    #   (a) 裸的「誰」——「說明它可能誤導誰。」沒說要答到哪一層(人名?身分?一類使用者?),
    #       規準卻按「一類乘客」給分。要問對象就把層級寫出來:哪一種乘客/哪一類使用者。
    #   (b) 無邊界的標的——「會表現在哪一件事情上」。這一條 Q3 已由 interpret_guessy_Q3
    #       擋,但評估題一樣會犯,所以在這裡對 Q3/Q4 一起再查一次。
    # 例外:標的宇宙已被界定(規則裡/表中/甲乙兩案/這三段…)或題幹已列出候選對象時不罰。
    _T = r'哪一?[個件種條]?(事情?|地方|方面|部分|環節|欄|列)|哪裡|什麼地方'
    _BOUND = re.compile(r'規則(裡|中)|表(中|裡|上)|圖(中|裡|上)|情境(中|裡)|清單(中|裡)|'
                        r'下列|以下|上述|前面|這[一二兩三四五六]|其中')
    _WHO = re.compile(r'誰')
    _WHO_OK = re.compile(r'[甲乙丙丁]|兩人|兩位|兩者|和|與|、|哪一')

    def _vague(prompt):
        why = []
        for m in _WHO.finditer(prompt):
            head = prompt[max(0, m.start() - 12):m.start()]
            if not _WHO_OK.search(head):
                why.append("裸的「誰」(沒說要答到哪一層:哪一種人?哪一類使用者?)")
                break
        g = re.search(r'(' + _T + r')[^。?？]{0,4}(上|裡|中)?[^。?？]{0,4}[。?？]', prompt)
        if g and not _BOUND.search(prompt[max(0, g.start() - 14):g.end()]):
            why.append("無邊界的標的「" + g.group(0).strip() + "」")
        return why

    for _idx, _label in ((2, "Q3(詮釋)"), (3, "Q4(評估)")):
        _pr = prompts[_idx] if len(prompts) > _idx and prompts[_idx] else ""
        if not _pr:
            continue
        _why = _vague(_pr)
        warn(f"vague_target_Q{_idx+1}", not _why,
             f"{_label}的提問標的講不清楚:" + "、".join(_why) +
             "。題幹裡的每個名詞,學生都要能在情境裡指出它是什麼——"
             "問對象請寫出層級(哪一種乘客/哪一類使用者/哪一個方案),"
             "問「哪一個」時範圍要學生找得到(規則裡的哪一條、表中的哪一欄)")


    # 9f. Q3 / Q4 分析不同:兩題的提問用字若高度重疊,常代表它們其實在問同一件事
    # (只是換句話說)。以字元 bigram 的 Jaccard 相似度粗估,過高則 WARN。
    if q3 and q4p:
        def _bg(s):
            s = re.sub(r'[\s。,，、!?？!:：「」『』()()$\\]+', '', s)
            return set(s[i:i+2] for i in range(len(s) - 1))
        A, B = _bg(q3), _bg(q4p)
        sim = (len(A & B) / len(A | B)) if (A | B) else 0.0
        warn("q3_q4_distinct", sim < 0.30,
             f"Q3 與 Q4 提問用字重疊偏高(相似度 {sim:.2f}),兩題可能在問同一件事;"
             "Q3 詮釋『為什麼/翻譯意義』、Q4 評估『判斷/反推/推廣』的分析必須不同(見深度層級)")
    # 10a. [題型] line per question: Q1=形成 F1–F7, Q2=運用, Q3=詮釋 I1–I6, Q4=評估 E1–E5
    QTYPE_RULES = [
        (r"形成\s*F[1-7]", "形成 F1–F7(如「[題型] 形成 F2(選模型/選量)」)"),
        (r"運用",          "運用+多步鏈型(如「[題型] 運用(多步:算後比較)」)"),
        (r"詮釋\s*I[1-6]", "詮釋 I1–I6(如「[題型] 詮釋 I3(統計指標解讀)」)"),
        (r"評估\s*E[1-5].*[主張抉擇]", "評估 E1–E5+家族(如「[題型] 評估 E2(多方案決策)〔抉擇〕」)"),
    ]
    CHAIN_TYPES = r"算後比較|抽取套用|拆解合成|建模代入"
    qtype_codes = {}   # question index -> code (F2/I3/E2/...)
    for i, q in enumerate(qtexts):
        if not q:
            continue
        m = re.search(r"^\s*\[題型\]\s*(.+)$", q, re.M)
        check("FAIL", f"qtype_line_Q{i+1}", m is not None,
              f"Q{i+1} 缺 [題型] 行 — 於 [評量學習內容] 下一行標出歷程與類型,"
              f"格式:{QTYPE_RULES[i][1]}")
        if m:
            pat, desc = QTYPE_RULES[i]
            check("FAIL", f"qtype_match_Q{i+1}", re.search(pat, m.group(1)) is not None,
                  f"Q{i+1} 的 [題型] 應為 {desc},目前是「{m.group(1).strip()}」")
            cm = re.search(r"\b([FIE][1-7])\b", m.group(1))
            if cm:
                qtype_codes[i] = cm.group(1)
            if i == 1:
                warn("qtype_chain_Q2", re.search(CHAIN_TYPES, m.group(1)) is not None,
                     "Q2 的 [題型] 建議標明多步鏈型(算後比較/抽取套用/拆解合成/建模代入 擇一)")

    # 10b. 跨次題型多樣性:Q1/Q3/Q4 的代碼命中 recent_types.md 近期清單 → WARN
    recent_types = _load_terms(
        skill_root / "references" / "recent_types.md", "RECENT")
    recent_set = {t.strip().upper() for t in recent_types}
    for i in (0, 2, 3):
        code = qtype_codes.get(i)
        if code:
            warn(f"recent_type_Q{i+1}", code not in recent_set,
                 f"Q{i+1} 題型 {code} 最近幾次生成剛用過(recent_types.md);"
                 "若情境足以支撐其他類型,建議換型以維持跨次多樣性(情境合適性優先,不硬擋)")

    # 10c. Rubrics:單選選擇題兩級 0/1;非選擇題三級 2/1/0
    rubric_present = any(q and "滿分" in q for q in qtexts if q)
    if rubric_present:
        for i, q in enumerate(qtexts):
            if not q:
                continue
            opt_letters = set(re.findall(r"[(（]([A-D])[)）]", q))
            is_multi_tf = re.search(r"可複選|多重是非", q) is not None
            is_mc = len(opt_letters) >= 3 and not is_multi_tf
            if is_mc:
                ok = ("滿分" in q) and ("不給分" in q) and ("部分給分" not in q)
                check("FAIL", f"rubric_mc_binary_Q{i+1}", ok,
                      f"Q{i+1} 為單選選擇題,評分規準一律兩級 0/1:滿分(1分)=選出正確選項/"
                      "不給分(0分)=其他選項;不得出現部分給分")
                warn(f"rubric_mc_score1_Q{i+1}",
                     re.search(r"滿分\s*[(（]\s*1\s*分", q) is not None,
                     f"Q{i+1} 單選題滿分建議標示為「滿分(1分)」")
                warn(f"distractor_analysis_Q{i+1}", "[誘答分析]" in q,
                     f"Q{i+1} 為選擇題,教師版建議附 [誘答分析](逐選項說明迷思來源,"
                     "見 style_guide 誘答設計)")
            else:
                has2 = ("滿分" in q) and ("不給分" in q)
                check("FAIL", f"rubric_levels_Q{i+1}", has2,
                      f"Q{i+1} rubric 至少須含 滿分 與 不給分 兩級(填充/建構反應題可用"
                      "三級 2/1/0 或二級 1/0)")
                is2 = re.search(r"滿分\s*[(（]\s*1\s*分", q) is not None
                has_partial = "部分給分" in q
                warn(f"rubric_consistency_Q{i+1}",
                     not ((is2 and has_partial) or
                          (not is2 and not has_partial and "滿分" in q)),
                     f"Q{i+1} 配分與級數不一致(滿分1分卻有部分給分,或滿分2分卻無部分給分)"
                     "——二級用 1/0、三級用 2/1/0")

    # 10d. Q2 參考答案須含 ≥2 個推理段(多步題的解答本身要多步)
    if len(qtexts) > 1 and qtexts[1] and "[參考答案]" in qtexts[1]:
        ans2 = qtexts[1].split("[參考答案]", 1)[1].split("[評分規準]", 1)[0]
        segs = len(re.findall(r"=", ans2)) + len(
            [l for l in ans2.splitlines() if re.search(r"(第[一二三12]步|→|因此|所以|再|接著)", l)])
        warn("q2_multistep_answer", segs >= 2,
             "Q2(運用)的參考答案看起來只有一個推理段;多步題的解答須寫出完整推理鏈(≥2 段/等式)")

    # 10e. 判準明訂(型別感知的 opt-out)
    #      舊版是 opt-in:認得出價值判斷詞才問「判準在哪」,認不出就當沒事——
    #      「你會不會接受這個建議」這種最自然的中文問法反而漏掉。現在改成:
    #      E2(多方案決策)與 E5(合理性反思)一律要判準(不看用詞),
    #      其餘題型靠加寬後的判斷詞表觸發;E1(誤導圖表)、E3(邏輯謬誤)、
    #      E4(抽樣代表性)的判準本來就不是數字(圖表誠不誠實、推論成不成立、
    #      抽樣具不具代表性),予以豁免。
    if len(prompts) > 3 and prompts[3]:
        judgy = re.search(
            r"划算|值得|比較好|更好|夠(用|不夠)?|合格|可接受|接受|同意|贊成|反對|採納|"
            r"應該選|該不該|要不要|會不會|好不好|行不行|可不可以|能不能|贊不贊成|同不同意|"
            r"合理|恰當|妥當|妥不妥|對不對|正不正確|是否可行|是否恰當|是否合理|能否接受",
            prompts[3])
        mt4 = re.search(r"^\s*\[題型\](.*)$", qtexts[3] or "", re.M)
        etype = ""
        if mt4:
            me = re.search(r"\bE([1-5])\b", mt4.group(1))
            etype = f"E{me.group(1)}" if me else ""
        ALWAYS = {"E2", "E5"}          # 抉擇/反思:判準是題目的一部分
        EXEMPT = {"E1", "E3", "E4"}    # 主張型:判準是質性的,不需要數字門檻
        needs = (etype in ALWAYS) or (bool(judgy) and etype not in EXEMPT)

        # 判準要「有數字」才算數:門檻詞附近 12 字內必須出現數字,
        # 否則「符合規定」「達到標準」這種空話也會被當成有判準。
        q4_and_scen = re.sub(r"[\s$]", "", (prompts[3] or "") + "\n" + (scen or ""))
        crit = None
        for mm in re.finditer(r"門檻|標準|規定|上限|下限|至少|最多|不得超過|不超過|不低於|"
                              r"以內|以上|以下|容許|誤差|規格|基準|安全值|建議值", q4_and_scen):
            a, b = max(0, mm.start() - 12), min(len(q4_and_scen), mm.end() + 12)
            if re.search(r"\d", q4_and_scen[a:b]):
                crit = mm.group(0)
                break
        if crit is None and re.search(r"[≥≤]\s*\d|\d\s*%\s*(以內|以上|以下)", q4_and_scen):
            crit = "不等式門檻"

        warn("criterion_stated_Q4", not (needs and crit is None),
             f"Q4({etype or '評估'})要求下判斷"
             + (f"(「{judgy.group(0)}」)" if judgy else "(此題型的判斷一定要有標準)")
             + ",但題幹與情境裡找不到帶數字的判準——"
             "沒有標準,學生的答案就只能是意見加上算術裝飾,評分也無從客觀。"
             "請用操作型定義把判準寫進題幹,例如「濃度誤差需在 ±5% 以內」"
             "「每人每日至少 2000 大卡」「總費用不得超過 3000 元」,"
             "讓判斷變成一次客觀的數學比較。")

    # ==================================================================
    # 11. v3 新增 — Ontology / KLI 檢查(接點 A–E)
    #     A 知識成分路徑  B 超綱自動判定  C 誘答可追溯
    #     D KLI 歷程—知識對齊  E 難度與知識深度交叉驗證
    #     依賴 references/kc_graph.json(由 scripts/build_kc_graph.py 產生)
    # ==================================================================
    graph = KC.load_graph()
    warn("kc_graph_present", graph is not None,
         "找不到 references/kc_graph.json — 請先執行 scripts/build_kc_graph.py;"
         "缺圖時 A–E 五項檢查全數跳過")

    item_grade = KC.parse_grade_token(basic)
    kc_paths = {}          # question index -> parsed KC path

    if graph:
        for i, q in enumerate(qtexts):
            if not q:
                continue
            qn = i + 1
            codes_line = re.search(r'\[評量學習內容\](.*)', q)
            qcodes = ([f"{a}-{b}-{c}" for a, b, c in CODE_RE.findall(codes_line.group(1))]
                      if codes_line else [])

            # ---- 接點 A:[知識成分] 路徑行 ----
            ml = re.search(r"^\s*\[知識成分\](.*)$", q, re.M)
            check("FAIL", f"kc_path_Q{qn}", ml is not None,
                  f"Q{qn} 缺 [知識成分] 行 — 於 [題型] 下一行寫出參考答案實際動用的 KC 序列,"
                  "格式:[知識成分] N-7-9(principle) → N-6-6(concept,先備)")
            if not ml:
                continue
            path = KC.parse_kc_path(ml.group(1))
            kc_paths[i] = path
            check("FAIL", f"kc_path_nonempty_Q{qn}", len(path) >= 1,
                  f"Q{qn} 的 [知識成分] 未解析出任何課綱代碼")
            if not path:
                continue

            # 每個 KC 必須在圖上,且標註的型別必須等於該碼的主型或次型
            for item in path:
                c = item["code"]
                known = KC.node(c) is not None
                check("FAIL", f"kc_known_{c}_Q{qn}", known,
                      f"Q{qn} 的 [知識成分] 含未知代碼 {c}(不在 kc_graph.json)")
                if not known:
                    continue
                check("FAIL", f"kc_type_declared_{c}_Q{qn}",
                      KC.declared_type_ok(c, item["type"]),
                      f"Q{qn} 的 {c} 標為「{item['type'] or '(未標)'}」,"
                      f"但 kc_types.csv 記載主型 {KC.kc_type(c)}"
                      + (f"、次型 {KC.kc_type_2nd(c)}" if KC.kc_type_2nd(c) else "")
                      + " — 型別須據實標註,不可自創")

            primary = path[0]["code"]
            # 路徑第一個 KC(主 KC)必須也出現在該題的 [評量學習內容]
            check("FAIL", f"kc_primary_in_codes_Q{qn}",
                  (not qcodes) or (primary in qcodes),
                  f"Q{qn} 的主 KC {primary} 未出現在 [評量學習內容] {qcodes} — 兩行必須一致")

            # ---- 接點 B:超綱自動判定 ----
            if item_grade:
                over = [it["code"] for it in path
                        if KC.node(it["code"])
                        and KC.grade_of(it["code"]) > item_grade
                        and "先備" not in it["tags"]]
                check("FAIL", f"grade_overrun_Q{qn}", not over,
                      f"Q{qn} 超綱:解題路徑動用 {over},其年級高於適用年級 {item_grade} "
                      "— 改寫該題,或把適用年級提高到路徑上的最高年級")

            # ---- 次碼合法性:非主碼應落在主碼的先備/連結/後續 ----
            legal = KC.linked_codes(primary)
            stray = [c for c in qcodes if c != primary and c not in legal and KC.node(c)]
            warn(f"secondary_code_linked_Q{qn}", not stray,
                 f"Q{qn} 的次碼 {stray} 不在主碼 {primary} 的先備/連結/後續欄內"
                 "(課程手冊未明列此搭配)— 請確認該碼在參考答案中確實是關鍵")

            # ---- 接點 C:誘答可追溯(選擇題) ----
            opt_letters = set(re.findall(r"[(（]([A-D])[)）]", q))
            is_multi_tf = re.search(r"可複選|多重是非", q) is not None
            is_mc = len(opt_letters) >= 3 and not is_multi_tf
            if is_mc:
                pool = []
                for c in (qcodes or [primary]):
                    pool += KC.error_ids(c)
                dl = re.search(r"^\s*\[誘答依據\](.*)$", q, re.M)
                cited = re.findall(r"[NSGAFDR]-\d{1,2}[AB甲乙]?-\d+-E\d+", dl.group(1)) if dl else []
                if pool:
                    check("FAIL", f"distractor_basis_Q{qn}", bool(cited),
                          f"Q{qn} 為選擇題,且 {primary} 在課程手冊列有官方錯誤類型"
                          f"({len(pool)} 條)— 必須加 [誘答依據] 行,引用錯誤編號"
                          f"(如 [誘答依據] {pool[0]}),誘答值須照該錯誤實際算一遍得出")
                    bad = [c for c in cited if c not in pool]
                    check("FAIL", f"distractor_basis_valid_Q{qn}", not bad,
                          f"Q{qn} 的 [誘答依據] 引用了不屬於本題代碼的錯誤編號 {bad};"
                          f"合法範圍:{pool}")
                else:
                    warn(f"distractor_basis_Q{qn}", bool(cited),
                         f"Q{qn} 為選擇題,但 {primary} 在課程手冊無官方錯誤類型段落;"
                         "誘答請依 style_guide 的誘答五類設計,並於 [誘答分析] 說明來源")

        # ---- 接點 D:KLI 歷程—知識對齊 ----
        SHALLOW = {"fact", "procedure"}
        for i, label in ((2, "詮釋"), (3, "評估")):
            path = kc_paths.get(i)
            if not path:
                continue
            pc = path[0]["code"]
            t = KC.kc_type(pc)
            warn(f"kli_alignment_Q{i+1}", t not in SHALLOW,
                 f"Q{i+1}({label})的主 KC {pc} 屬 {t} 型"
                 f"(KLI 學習歷程:{KC.KC_PROCESS.get(t,'')})——"
                 "程序/事實型知識無法支撐詮釋與評估,這類題容易退化成「情境常識題」:"
                 "情境豐富但數學不是關鍵。請改以 concept/principle 型的 KC 當核心"
                 f"(可從 {pc} 的連結欄找),或改寫核心問題讓判斷落在關係、不變量或結構上")
        p1 = kc_paths.get(0)
        if p1:
            t1 = KC.kc_type(p1[0]["code"])
            warn("kli_alignment_Q1", t1 != "fact",
                 f"Q1(形成)的主 KC {p1[0]['code']} 屬 fact 型(記憶性知識)——"
                 "形成題掛在事實型知識上必然太淺,請改掛 concept/procedure 以上的 KC")

        # ---- 接點 E:宣告 Level 與知識深度的粗略一致性 ----
        for i, q in enumerate(qtexts):
            path = kc_paths.get(i)
            if not q or not path:
                continue
            mlv = re.search(r"Level\s*([1-6])", q.splitlines()[0])
            if not mlv:
                continue
            declared = int(mlv.group(1))
            est = KC.estimate_level([it["code"] for it in path])
            if est is None:
                continue
            warn(f"level_kc_consistency_Q{i+1}", abs(declared - est) < 2,
                 f"Q{i+1} 宣告 Level {declared},但知識成分路徑粗估約 Level {est}"
                 f"(路徑:{'→'.join(it['code'] for it in path)})——"
                 "粗估模型未經校準,僅供人工複核:若 Level 偏高而路徑淺,"
                 "多半是情境包裝厚而數學薄;若 Level 偏低而路徑深,可考慮調高")

    # ==================================================================
    # 13. v3.1 新增 — 題目設計面的四道把關
    #     13a 分析避免重複(擴及四題兩兩,不再只看 Q3/Q4)
    #     13b 欠綱:關鍵知識須留在本學段(國中題不得由國小內容為關鍵)
    #     13c 標的碼的條目內容,是否真的出現在這一題
    #     13d 情境合理性:資料的來源與蒐集行為是否可信
    # ==================================================================
    META_LINE = re.compile(r"^\s*\[(評量學習內容|題型|知識成分|誘答依據|分析|洞見)\].*$", re.M)

    def q_body(q):
        """題目本文(問題+參考答案+規準),排除 metadata 行以免自我命中。"""
        return META_LINE.sub("", q or "")

    # ---- 13a-1:每題須寫一行 [分析],用一句話說出這題到底在考什麼 ----
    #      (舊版標成 [洞見],仍相容讀入;新產出一律用 [分析])
    analyses = {}
    for i, q in enumerate(qtexts):
        if not q:
            continue
        m = re.search(r"^\s*\[(?:分析|洞見)\](.*)$", q, re.M)
        check("FAIL", f"analysis_line_Q{i+1}", m is not None,
              f"Q{i+1} 缺 [分析] 行 — 於 [知識成分] 下一行用**一句話**寫出這題的分析"
              "(學生答對時到底想通了什麼)。四題的分析必須各自不同;寫不出差異,"
              "就表示這兩題其實是同一題。")
        if m and m.group(1).strip():
            analyses[i] = m.group(1).strip()

    # ---- 13a-2:四題兩兩比對分析,過度重疊 → WARN ----
    # 兩個互補的量測:內容詞重疊(貼語意)與字元 bigram(抓近乎逐字重述)。
    # 兩者都只是輔助——「是不是同一件事」終究是語意判斷,真正的把關
    # 是出題者被迫把四句話寫下來、放在一起看。
    for i in range(4):
        for j in range(i + 1, 4):
            a, b = analyses.get(i), analyses.get(j)
            if not a or not b:
                continue
            ov, shared = KC.analysis_overlap(a, b)
            bg = KC.bigram_jaccard(a, b)
            dup = (ov >= 0.45 and shared >= 2) or bg >= 0.35
            warn(f"analysis_distinct_Q{i+1}_Q{j+1}", not dup,
                 f"Q{i+1} 與 Q{j+1} 的 [分析] 過於接近(內容詞重疊 {ov:.2f}、"
                 f"字面相似 {bg:.2f})——兩題可能在考同一件事,只是換個問法。"
                 f"Q{i+1}:「{a}」/ Q{j+1}:「{b}」。"
                 "請保留層次較高的那一題,另一題重新設計。")

    # ---- 13a-3:F3/F5 形成題與「哪些量決定結果」型詮釋/評估題的結構性撞車 ----
    m1 = re.search(r"^\s*\[題型\](.*)$", qtexts[0], re.M) if qtexts and qtexts[0] else None
    if m1 and re.search(r"\bF[35]\b", m1.group(1)):
        DECIDE = re.compile(r"決定|取決|影響|因素|無關|有關|相關")
        for idx, label in ((2, "Q3(詮釋)"), (3, "Q4(評估)")):
            p = prompts[idx] if len(prompts) > idx else ""
            hit = DECIDE.search(p or "")
            warn(f"formulate_interpret_collision_Q{idx+1}", hit is None,
                 f"Q1 用了 F3(篩選相關變數)或 F5(辨識結構),而 {label} 又在問"
                 f"「{hit.group(0) if hit else ''}」這類『哪些量決定結果』的問題 — "
                 "這兩者本質上是同一個分析(F3/F5 產出的就是一個關於相關性的判斷)。"
                 "請改 Q1 的形成型(如 F1/F6/F7),或把該題的標的移到別的關係上。")

    # ---- 13b:欠綱 — 關鍵(未標「先備」)的 KC 須留在本學段 ----
    if graph and item_grade:
        floor = KC.band_floor(item_grade)
        bname = KC.band_name(item_grade)
        for i, path in kc_paths.items():
            low = [it["code"] for it in path
                   if KC.node(it["code"]) and "先備" not in it["tags"]
                   and KC.grade_of(it["code"]) < floor]
            check("FAIL", f"grade_underrun_Q{i+1}", not low,
                  f"Q{i+1} 欠綱:關鍵知識成分 {low} 低於{bname}範圍(需 ≥ {floor} 年級)。"
                  "往下取用較低學段的知識是允許的,但必須在 [知識成分] 標成「先備」"
                  f"(如 `S-5-2(procedure,先備)`),且該題真正關鍵的內容要留在{bname};"
                  "若這題的數學本來就只有國小程度,請換一個能作為關鍵的主碼或改寫題目。")

    # ---- 13c:標的碼的條目內容,是否真的出現在這一題 ----
    if graph:
        declared, missed = {}, {}
        for i, q in enumerate(qtexts):
            if not q:
                continue
            ml = re.search(r'\[評量學習內容\](.*)', q)
            if not ml:
                continue
            text = q_body(q)
            for c in [f"{a}-{b}-{c_}" for a, b, c_ in CODE_RE.findall(ml.group(1))]:
                terms = KC.match_terms(c)
                if not terms:
                    continue
                declared.setdefault(c, []).append(i + 1)
                if not any(t in text for t in terms):
                    missed.setdefault(c, []).append(i + 1)
        # 只在「該碼在半數以上標註它的題裡都看不到蹤影」時提醒,避免逐題洗版
        for c, qs in declared.items():
            bad = missed.get(c, [])
            terms = KC.distinctive_terms(c)  # 訊息只列完整關鍵詞,較好讀
            warn(f"code_content_match_{c}", len(bad) * 2 <= len(qs),
                 f"{c} 標在 Q{'、Q'.join(map(str, qs))},但該碼條目的鑑別性關鍵詞"
                 f"({'、'.join(terms[:6])})在 Q{'、Q'.join(map(str, bad))} 的題幹、"
                 "參考答案與規準裡一個都沒出現 — 這個碼很可能標錯了"
                 "(常見情形:借用鄰近的碼,來裝載它條目其實不涵蓋的內容)。"
                 "請回查條目原文,改標真正涵蓋這題知識的碼,或改寫該題讓這個碼真的是關鍵。")

    # ---- 13d:情境合理性 — 資料是誰、為什麼、怎麼累積出來的 ----
    scen_plain = re.sub(r"\$", "", scen or "")
    bigcount = re.search(r"(\d{2,})\s*(次|筆|回|天|人次|份)", scen_plain)
    recording = re.search(r"記錄|紀錄|記下|統計|觀察|實驗|試驗|測試|抽驗|普查", scen_plain)
    implausible = bool(bigcount and recording and int(bigcount.group(1)) >= 30)
    warn("scenario_plausibility", not implausible,
         f"情境宣稱某人「{recording.group(0) if recording else ''}」了"
         f"{bigcount.group(0) if bigcount else ''}的資料 — 請先回答三個問題:"
         "(1) 這個角色為什麼要蒐集這筆資料?(2) 他的工作/生活裡本來就會累積這筆資料嗎?"
         "(3) 這個數量在現實中合理嗎? 三題有一題答不出來,就換一個「本來就會產生紀錄」"
         "的角色或場景(品管抽驗、機台維修紀錄、售票系統、觀測站),"
         "不要為了湊數學而虛構一個沒人會做的觀測行為。")

    # ==================================================================
    # 14. 錯誤路徑(Error Paths)—— 誘答/錯誤路徑卡必須能還原學生的想法
    #     規格:references/error_paths.md
    #     14a 選擇題:每個誘答一張卡、四欄齊備、[誘答依據] 反向被用到
    #     14b 選擇題數值可還原(FAIL):算式算出來 == 選項標示的值
    #     14c 開放題(Q2/Q3/Q4):須有 [錯誤路徑],詮釋/評估用「結論」欄
    #     14d 全體卡片:第一人稱語態、情境觸發、互異、RE-X1 上限、編號合法
    # ==================================================================
    legal_re_ids = load_re_ids(skill_root)
    scen_pool = (scen or "") + "\n" + "\n".join(p or "" for p in prompts)
    scen_pool = re.sub(r'\s|\$', "", scen_pool)

    for i, q in enumerate(qtexts):
        if not q:
            continue
        qn = i + 1
        prompt = prompts[i] or ""
        opts = dict(re.findall(r'^\s*[（(]([A-D])[）)]\s*(.*)$', prompt, re.M))
        is_multi_tf = re.search(r'可複選|多重是非', q) is not None
        is_mc = len(opts) >= 3 and not is_multi_tf

        ansblk = extract_block(q, "參考答案")
        ma = (re.search(r'[（(]([A-D])[）)]', ansblk)
              or re.search(r'^\s*([A-D])\s*[。.]?\s*$', ansblk, re.M)
              or re.search(r'滿分[^\n]*?[（(]([A-D])[）)]', q))
        correct = ma.group(1) if ma else None

        mc_cards = parse_cards(extract_block(q, "誘答分析"), "mc")
        open_cards = parse_cards(extract_block(q, "錯誤路徑"), "open")
        cards = mc_cards + open_cards

        # ---- 14a/14b 選擇題 ----
        if is_mc and correct:
            by_letter = {c["key"]: c for c in mc_cards}
            distractors = [L for L in sorted(opts) if L != correct]
            opt_val = {L: value_prec(opts[L])[0] for L in opts}
            opt_prec = {L: value_prec(opts[L])[1] for L in opts}
            numeric_mc = sum(1 for L in opts if opt_val[L] is not None) >= 2

            missing = [L for L in distractors if L not in by_letter]
            warn(f"distractor_card_Q{qn}", not missing,
                 f"Q{qn} 誘答選項 {missing} 沒有對應的錯誤路徑卡 —— "
                 "[誘答分析] 裡每個非正解選項都要有一張卡"
                 "(想法/觸發/算式或結論/提示 四欄),見 references/error_paths.md")
            thin = [L for L in distractors if L in by_letter
                    and not (by_letter[L]["想法"] and by_letter[L]["觸發"]
                             and (by_letter[L]["算式"] or by_letter[L]["結論"])
                             and by_letter[L]["提示"])]
            warn(f"distractor_card_fields_Q{qn}", not thin,
                 f"Q{qn} 選項 {thin} 的卡片欄位不齊 —— 四欄都要有:"
                 "「想法」(學生第一人稱的內在推理)、「觸發」(情境裡誘發它的具體線索)、"
                 "「算式」或「結論」、「提示」(給老師的下一句話)")

            if numeric_mc:
                for L in distractors:
                    if opt_val.get(L) is None or L not in by_letter:
                        continue
                    by_letter[L]["_opt_val"] = (opt_val[L], opt_prec[L])
                nocard = [L for L in distractors
                          if opt_val.get(L) is not None
                          and (L not in by_letter or not by_letter[L]["算式"])]
                check("FAIL", f"distractor_calc_missing_Q{qn}", not nocard,
                      f"Q{qn} 誘答 {nocard} 是數值選項,卻沒有可執行的「算式」欄 —— "
                      "數值型誘答必須照那條錯誤想法實際算一遍,不能只寫敘述"
                      "(見 references/error_paths.md §一)")

            dl = re.search(r'^\s*\[誘答依據\](.*)$', q, re.M)
            if dl:
                cited = re.findall(r'[NSGAFDR]-\d{1,2}[AB甲乙]?-\d+-E\d+', dl.group(1)) \
                    + RE_ID_RE.findall(dl.group(1))
                used = {b for c in cards for b in c["basis"]}
                unused = [x for x in cited if x not in used]
                warn(f"distractor_basis_used_Q{qn}", not unused,
                     f"Q{qn} 的 [誘答依據] 列了 {unused},但沒有任何一張卡真的用到 —— "
                     "編號要掛在具體的選項上(如 `(B) 27.6 ← N-7-9-E2`),"
                     "否則只是把編號列出來充數")

        # ---- 14c 開放題 ----
        if not is_mc and i in (1, 2, 3):
            label = Q_HEADERS[i][1]
            warn(f"error_path_present_Q{qn}", len(open_cards) >= 1,
                 f"Q{qn}({label})缺 [錯誤路徑] 區塊 —— 開放題也要寫出學生會怎麼想錯:"
                 "在 [評分規準] 之後加 [錯誤路徑],至少一條"
                 "(格式 `路徑1 · <名稱> ← <依據>` 加四欄)。"
                 + ("詮釋/評估題的錯誤多半不是算錯而是推理錯,"
                    "請從 references/error_paths.md §四 的 RE-* 目錄挑,並用「結論」欄"
                    "寫出學生因此得到的錯誤判斷" if i in (2, 3) else
                    "運用題請用「算式」欄,照那條錯誤路徑實際算一遍"))
            if i in (2, 3) and open_cards:
                nocon = [c["key"] for c in open_cards if not c["結論"]]
                warn(f"error_path_conclusion_Q{qn}", not nocon,
                     f"Q{qn}({label})的路徑 {nocon} 只有算式沒有「結論」欄 —— "
                     "詮釋/評估題考的是『用同一組正確數字得出錯誤判斷』,"
                     "請寫出學生因此下的錯誤結論,而不是算錯的數字")

        # ---- 14b 數值可還原(FAIL)—— 全題所有卡片,不分選擇題/開放題 ----
        if not cards:
            continue
        broken = []
        for c in cards:
            expr, stated, sdec, val = calc_of(c)
            if not expr:
                continue
            if val is None:
                broken.append(f"{c['key']}:「{expr}」不是可執行的算術"
                              "(只允許數字與 + - * / ( ) % 及 \\frac \\times \\div;"
                              "若這條錯誤本來就沒有數值,請改用「結論」欄)")
                continue
            if stated is not None and not num_match(val, stated, sdec):
                broken.append(f"{c['key']}:算式「{expr}」算出 {val:g},卻寫成 {stated:g}")
                continue
            ov, od = c.get("_opt_val", (None, None))
            if ov is not None and not num_match(val, ov, od):
                broken.append(f"{c['key']}:算式算出 {val:g},但選項標的是 {ov:g}")
        check("FAIL", f"error_path_calc_Q{qn}", not broken,
              f"Q{qn} 錯誤路徑無法還原 —— " + ";".join(broken) +
              "。「算式」欄的意思是:照這張卡上的想法**實際算一遍**,"
              "算出來必須正好等於卡上宣稱的值(選擇題則等於選項上的數字)。"
              "對不上,就代表這個誘答是把正解隨手改個數字生出來的,"
              "不是真的從那條錯誤路徑長出來的(見 references/error_paths.md §七 反例 3)")

        # ---- 14d 全體卡片的共同檢查 ----
        slips = [c["key"] for c in cards if "RE-X1" in c["basis"]]
        warn(f"error_path_slip_cap_Q{qn}", len(slips) <= 1,
             f"Q{qn} 有 {len(slips)} 張卡標成 RE-X1(計算滑手):{slips} —— "
             "每題至多一個無故事型;全都是手滑等於這題什麼都沒診斷到")

        bad_ids = sorted({x for c in cards for x in c["basis"]
                          if x.startswith("RE-") and legal_re_ids
                          and x not in legal_re_ids})
        warn(f"error_path_id_valid_Q{qn}", not bad_ids,
             f"Q{qn} 引用了不存在的推理型錯誤編號 {bad_ids} —— "
             "RE-* 只能引用 references/error_paths.md §四 列出的 25 型,不可自創")

        for c in cards:
            if not c["想法"] or "RE-X1" in c["basis"]:
                continue
            tag = f"Q{qn}_{c['key']}"
            diag = VOICE_BAD_RE.search(c["想法"])
            warn(f"error_path_voice_{tag}",
                 diag is None and VOICE_GOOD_RE.search(c["想法"]) is not None,
                 f"Q{qn} 卡片 {c['key']} 的「想法」寫成了診斷標籤"
                 + (f"(命中「{diag.group(0)}」)" if diag else "(沒有學生的理由語氣)")
                 + " —— 這一欄要用**學生自己會說的話**重演他的推理,"
                 "判準是這句話可以直接拿去問學生「你是不是這樣想的?」。"
                 "❌「學生忽略了下限條件」 ✅「題目說『至少 3 人』,我看到 3 就當成人數」"
                 "(見 references/error_paths.md §二)")

        for c in cards:
            if not c["觸發"]:
                continue
            t = re.sub(r'\s|\$|[，。、；：「」『』()（）]', "", c["觸發"])
            grams = {t[k:k + 3] for k in range(max(0, len(t) - 2))}
            warn(f"error_path_trigger_Q{qn}_{c['key']}",
                 any(g in scen_pool for g in grams),
                 f"Q{qn} 卡片 {c['key']} 的「觸發」沒有引用到情境或題幹的任何實際字詞 —— "
                 "這代表它是一個換到哪一題都成立的萬用誤答。"
                 "請指出這個情境裡**具體是哪個線索**誘發了這個想法"
                 "(見 references/error_paths.md §七 反例 2)")

        ideas = [(c["key"], c["想法"]) for c in cards if c["想法"]]
        for a in range(len(ideas)):
            for b in range(a + 1, len(ideas)):
                ka, ta = ideas[a]
                kb, tb = ideas[b]
                sim = KC.bigram_jaccard(ta, tb)
                warn(f"error_path_distinct_Q{qn}_{ka}_{kb}", sim < 0.5,
                     f"Q{qn} 卡片 {ka} 與 {kb} 的「想法」高度重疊(字面相似 {sim:.2f}) —— "
                     "兩張卡診斷到的是同一格,等於浪費一個選項/路徑。"
                     f"{ka}:「{ta}」/ {kb}:「{tb}」。請換掉其中一個的迷思來源")


    # ==================================================================
    # 15. 核心設計(Step 1.1 的兩行宣告)—— 承諾要在成品裡兌現
    #     規格:references/core_design.md
    # ==================================================================
    mcd = re.search(r"核心設計[：:](.*)$", basic, re.M)
    check("FAIL", "core_design_present", mcd is not None,
          "[基本資訊] 缺「核心設計」行 —— 這是 Step 1.1 選情境時就該寫下的兩行宣告:"
          "〔詮釋切入點〕(A1–A5,情境裡有什麼數字之外的結構可被翻譯)與"
          "〔評估依據〕(B1–B5,拿什麼來讓學生下判斷)。格式:"
          "`- 核心設計:A1(不變量:比值不隨批量改變) | B1 判準(待補:含量差距 ≤ 5%)`。"
          "寫不出來就代表這個情境無法支撐詮釋/評估題,該換情境(見 references/core_design.md)")
    if mcd:
        cd = mcd.group(1)
        # 先取出「核心來自 X#」再把它從行內移除,否則來源標記會被當成第二個 A/B 宣告
        msrc = re.search(r"核心來自\s*([AB][1-9])", cd)
        cd_decl = re.sub(r"[|｜]?\s*核心來自\s*[AB][1-9]", "", cd)
        a_ids = re.findall(r"\bA[1-9]\b", cd_decl)
        b_ids = re.findall(r"\bB[1-9]\b", cd_decl)
        check("FAIL", "core_design_ids", len(a_ids) == 1 and len(b_ids) == 1,
              f"核心設計行須剛好各有一個切入點與依據代號(找到 A={a_ids}、B={b_ids})——"
              "一個 A 對一個 B;兩個 A 表示還沒收斂,沒有 B 表示評估題沒有判斷對象")
        check("FAIL", "core_source_declared", msrc is not None,
              "核心設計行缺「核心來自 A# / B#」—— 核心問題必須從切入點或依據**長出來**,"
              "不是先想好核心再回頭補一個代號當標籤(那種宣告對品質沒有約束力)。"
              "來自 A 的核心由 Q3(詮釋)實現,來自 B 的核心由 Q4(評估)實現;"
              "指不出來源就表示這個核心是憑空想的,回頭檢查 A/B(見 references/core_design.md §4.0)")
        if msrc:
            src = msrc.group(1)
            pool = (a_ids + b_ids)
            warn("core_source_matches", src in pool,
                 f"宣告「核心來自 {src}」,但這一行列的是 {pool} —— 來源必須是本行宣告的那一個")
        bad = ([x for x in a_ids if x not in ANCHOR_NAMES]
               + [x for x in b_ids if x not in BASIS_NAMES])
        check("FAIL", "core_design_id_valid", not bad,
              f"核心設計引用了不存在的代號 {bad} —— 切入點只有 A1–A5"
              f"({'、'.join(f'{k} {v}' for k, v in ANCHOR_NAMES.items())}),"
              f"依據只有 B1–B5({'、'.join(f'{k} {v}' for k, v in BASIS_NAMES.items())}),不可自創")

        # ---- 設計語言外洩:核心設計行的用語不得原封不動搬進題幹 ----
        # 核心設計行是**寫給出題者看的內部語言**——「換邊」「切成兩段」「不變量」
        # 是結構的簡稱,對已經知道答案的人很好用,對還沒解題的學生是謎語。潤飾時把現象
        # 敘述進題幹,最容易順手把這些術語一起搬過去。
        #
        # 這條檢查同時在平衡 interpret_anchor_in_prompt_Q3 的誘因:那一條要求切入點
        # 出現在題幹,最省事的過關方式就是抄宣告原句。兩條合起來才是完整的要求——
        # **談同一件事,但用學生在情境裡看得見的話講**。
        #
        # 只查 A(詮釋切入點)那一半,不查 B(評估依據)。B 的內容——判準那句話、
        # 兩個競爭方案、被質疑的主張——**本來就該逐字寫進 Q4 題幹**(見
        # eval_basis_delivered_Q4),對 B 做逐字比對會把正確行為判成錯誤。
        DESIGN_WORDS = re.compile(
            r'不變量|詮釋切入點|評估依據|切入點|核心設計|核心問題|操作型定義|'
            r'換邊|切成兩段|可疑主張|競爭方案|假設變動|模型的?簡化|深度')
        m_a = re.search(r"A[1-9]\s*[（(]([^)）|]+)", cd_decl)
        a_desc = m_a.group(1) if m_a else ""
        a_desc = re.sub(r'^[^:：]{0,12}[:：]', '', a_desc)   # 去掉「不變量:」這類前綴
        # 拿掉「」引起來的量名。A 描述一定會提到題目在談的那個量
        # (「升高 : 屋面板長」這個比值),題幹也一定要提到它——那是**量的名字**,
        # 不是設計術語,兩邊重複是必然的,不能算搬運。
        scen_flat = re.sub(r"[\s$]", "", scen or "")
        # A 描述裡 >=6 個中文字、且不是情境本來就有的說法 → 逐字出現在題幹就是搬運
        a_desc = re.sub(r'[「『][^」』]{0,20}[」』]', ' ', a_desc)
        # 門檻設 12 個中文字:量名與情境名詞通常短(「屋面板長這個比值」),
        # 真正被整句搬過去的結構描述長(「形狀怎麼排都只是在這筆總額裡重新分配」)。
        MIN_RUN = 12
        frags = [f.strip() for f in re.split(r'[|｜()（）,，、;；。]+', a_desc)
                 if len(re.findall(r'[\u3400-\u9fff]', f)) >= MIN_RUN]

        def _verbatim(frag, pr):
            for L in range(len(frag), MIN_RUN - 1, -1):
                for k in range(len(frag) - L + 1):
                    sub = frag[k:k + L]
                    if len(re.findall(r'[\u3400-\u9fff]', sub)) < MIN_RUN:
                        continue
                    if sub in pr and sub not in scen_flat:
                        return sub
            return None

        for qi in range(4):
            pr = prompts[qi] if len(prompts) > qi and prompts[qi] else ""
            if not pr:
                continue
            prf = re.sub(r"[\s$]", "", pr)
            leaks = []
            w = DESIGN_WORDS.search(pr)
            if w:
                leaks.append("內部術語「" + w.group(0) + "」")
            for f in frags:
                hit = _verbatim(re.sub(r"[\s$]", "", f), prf)
                if hit:
                    leaks.append("逐字搬運切入點描述「" + hit + "」")
                    break
            warn(f"design_language_leak_Q{qi+1}", not leaks,
                 f"Q{qi+1} 題幹出現核心設計行的內部語言(" + "、".join(leaks) + ")。"
                 "核心設計行是寫給出題者看的,學生指不出「換邊/切成兩段/不變量」對應"
                 "情境裡的什麼。請改用學生看得見的事實敘述(誰比較便宜、要多留幾分鐘、"
                 "線是直的還是彎的)——`interpret_anchor_in_prompt_Q3` 要的是**談同一件事**,"
                 "不是**抄同一句話**")

        # ---- 依據兌現:宣告的 B 型要真的出現在 Q4 題幹 ----
        q4p = prompts[3] if len(prompts) > 3 and prompts[3] else ""
        if b_ids and b_ids[0] in BASIS_NAMES and q4p:
            b = b_ids[0]
            if b == "B1":
                hit = numeric_criterion(q4p + "\n" + (scen or ""))
                warn("eval_basis_delivered_Q4", hit is not None,
                     "核心設計宣告了 B1(判準/規格),但 Q4 題幹與情境裡找不到**帶數字**的門檻 —— "
                     "當初說要補的那句判準沒有補進去,Q4 就退回「你覺得好不好」的意見題。"
                     "請把它寫進 Q4 題幹(如「誤差不得超過 5%」「總費用不得超過 3000 元」)")
            else:
                rx, desc = BASIS_EVIDENCE[b]
                warn("eval_basis_delivered_Q4", rx.search(q4p) is not None,
                     f"核心設計宣告了 {b}({BASIS_NAMES[b]}),但 Q4 題幹裡看不到它的痕跡"
                     f"——應該找得到{desc}。卡片上的宣告要在成品裡兌現;"
                     f"若實際改用了別種依據,請把核心設計行一併改掉")

        # ---- 切入點兌現:宣告的 A 型描述,其內容詞要出現在 Q3 ----
        m_desc = re.search(r"A[1-9]\s*[（(]?[^:：)）|]*[:：]([^|)）]+)", cd_decl)
        if m_desc and len(qtexts) > 2 and qtexts[2]:
            terms = [t for t in KC.content_terms(m_desc.group(1)) if len(t) >= 2]
            q3all = re.sub(r"[\s$]", "", qtexts[2])
            # 潤飾一致性(Step 2.6.6):切入點不只要出現在這一題,更要留在**題幹**裡。
            # 潤飾允許合併問句,但如果合併時把切入點刪出題幹、只剩答案與規準還在談它,
            # 就變成「沒問卻要給分」——那是潤飾唯一會製造的新缺陷,所以單獨查一次。
            q3prompt = re.sub(r"[\s$]", "", q3)
            # 以「共同連續字串 >= 3 字」判定,不用逐字相等。宣告與題幹幾乎不會
            # 寫成同一句(宣告「一個入場次數上打平」、題幹「在某一個入場次數上整個
            # 換邊」),但只要談的是同一個結構,必然共用一段連續字詞;真的沒兌現時
            # 連 3 個字都對不上。內容詞切塊偏長,單向 substring 會誤殺改寫過的好題。
            def _shares_run(t, hay, n=3):
                return any(t[i:i + n] in hay for i in range(len(t) - n + 1))
            hit = any(_shares_run(t, q3prompt) for t in terms if len(t) >= 3)
            warn("interpret_anchor_in_prompt_Q3",
                 (not terms) or hit,
                 f"核心設計宣告的詮釋切入點「{m_desc.group(1).strip()}」在 Q3 的**題幹**裡"
                 f"看不到({'、'.join(terms[:5])}),只出現在參考答案或規準。"
                 "常見成因是潤飾(Step 2.6.6)合併問句時把切入點刪出了題幹——"
                 "學生沒被問到的東西不能給分,請把它寫回題幹")
            # 與 interpret_anchor_in_prompt_Q3 用同一個「共同連續 3 字」判準,
            # 兩條檢查對「算不算談同一件事」不該有兩套標準。
            warn("interpret_anchor_used_Q3",
                 (not terms) or any(_shares_run(t, q3all) for t in terms if len(t) >= 3),
                 f"核心設計宣告的詮釋切入點「{m_desc.group(1).strip()}」,"
                 f"其關鍵詞({'、'.join(terms[:5])})在 Q3 的題幹、參考答案與規準裡一個都沒出現 —— "
                 "當初說這個情境的可詮釋結構是它,Q3 卻沒有在談這件事。"
                 "請改寫 Q3 讓它真的落在這個結構上,或修正核心設計行")

    # 12. 台灣用語 (taiwan_usage):高信心大陸用語 → FAIL;歧義詞 → WARN
    tw_path = skill_root / "references" / "taiwan_terms.md"
    tw_fail, tw_warn = [], []
    if tw_path.exists():
        sec = None
        for raw in tw_path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if line.startswith("## FAIL"):
                sec = "F"; continue
            if line.startswith("## WARN"):
                sec = "W"; continue
            if not line or line.startswith("#") or "|" not in line:
                continue
            cn, tw = (x.strip() for x in line.split("|", 1))
            if sec == "F":
                tw_fail.append((cn, tw))
            elif sec == "W":
                tw_warn.append((cn, tw))
    fhits = [(c, t) for c, t in tw_fail if c in md]
    check("FAIL", "taiwan_usage", not fhits,
          "出現中國大陸用語,請改用台灣慣用語:"
          + "、".join(f"「{c}」→「{t}」" for c, t in fhits)
          + "(對照表:references/taiwan_terms.md)")
    whits = [(c, t) for c, t in tw_warn if c in md]
    if re.search(r"\d\s*米(?!粉|飯|酒|糕|其林)", md):
        whits.append(("<數字>米", "<數字>公尺(單位用公尺;白米等食物不在此限)"))
    if re.search(r"\d\s*升(?!級|學|旗|等)", md):
        whits.append(("<數字>升", "<數字>公升"))
    warn("taiwan_usage_ambiguous", not whits,
         "疑似大陸用語(歧義,請人工判讀):"
         + "、".join(f"「{c}」→「{t}」" for c, t in whits))

    # 12b. 全形標點(fullwidth_punct):中文行文一律用全形標點。
    # 掃描前先移除三種「半形是對的」的地方,否則會誤判:
    #   (a) $...$ / $$...$$ 內的 LaTeX(比例式 1 : 2、函數 f(x)、\frac{a,b});
    #   (b) 「算式:」欄——規格就是純 ASCII 算術((3*150+4*135)/7);
    #   (c) Markdown 表格分隔列 |:---|---:| 與圖片/連結語法。
    # 判準:半形 , ; : ? ! ( ) 只要緊鄰(前或後)一個中日韓字元,就是中文標點誤用。
    pun = re.sub(r'\$\$.*?\$\$', ' ', md, flags=re.S)
    pun = re.sub(r'\$[^$\n]*\$', ' ', pun)
    pun = re.sub(r'^\s*算式\s*[:：].*$', '', pun, flags=re.M)
    pun = re.sub(r'^\s*\|[\s:\-|]+\|\s*$', '', pun, flags=re.M)
    pun = re.sub(r'!?\[[^\]]*\]\([^)]*\)', ' ', pun)
    pun = re.sub(r'`[^`\n]*`', ' ', pun)
    CJK = r'\u3400-\u9fff\u3005\u3007'
    HALF = r',;:?!()'
    hits, seen_p = [], set()
    for m in re.finditer(r'[' + CJK + r'][' + HALF + r']|[' + HALF + r'][' + CJK + r']', pun):
        ch = next(c for c in m.group(0) if c in HALF)
        if ch in seen_p:
            continue
        seen_p.add(ch)
        ctx = pun[max(0, m.start() - 6):m.end() + 6].replace("\n", " ")
        hits.append(f"「{ch}」(…{ctx.strip()}…)")
    full_map = {",": "，", ";": "；", ":": "：", "?": "？",
                "!": "！", "(": "（", ")": "）"}
    check("FAIL", "fullwidth_punct", not hits,
          "中文行文出現半形標點,請一律改用全形("
          + "、".join(f"{k}→{v}" for k, v in full_map.items()) + "):"
          + " ".join(hits)
          + "(例外:$...$ 內的 LaTeX、「算式:」欄、Markdown 表格語法不受此限)")

    # 11. Math notation: warn on bare ^ or digit/digit fractions outside $...$
    # 「算式:」欄依規格就是純算術(不包 $...$),不納入 bare-math 掃描,
    # 否則 `算式:203*3/203 = 3` 會被誤判成漏包 LaTeX。
    stripped = re.sub(r'^\s*算式\s*[：:].*$', '', md, flags=re.M)
    stripped = re.sub(r'\$[^$]*\$', '', stripped)
    bare = re.search(r'[0-9A-Za-z]\^[0-9A-Za-z]|\b\d+/\d+\b|\\sqrt|\bsqrt\(', stripped)
    warn("math_in_latex", bare is None,
         f"possible bare math outside $...$ ('{bare.group(0) if bare else ''}') — wrap in $...$ for OMML")

    # ---- report ----
    fails = [r for r in results if r[0] == "FAIL"]
    warns = [r for r in results if r[0] == "WARN"]
    for level, name, msg in results:
        if level != "PASS":
            print(f"[{level}] {name}: {msg}")
    print(f"\n{'='*48}")
    print(f"PASS: {sum(1 for r in results if r[0]=='PASS')}  "
          f"WARN: {len(warns)}  FAIL: {len(fails)}")
    if fails:
        print("RESULT: FAIL — fix the above before delivering.")
        sys.exit(1)
    print("RESULT: PASS" + (" (review WARNs by eye)" if warns else ""))
    sys.exit(0)


if __name__ == "__main__":
    main()
