#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
kc_tools.py — 知識成分圖 (kc_graph.json) 的共用讀取與推理工具

給 validate_item.py / update_coverage.py 共用，也可單獨當查詢工具用：

  python3 kc_tools.py --code N-7-9              # 看單一節點
  python3 kc_tools.py --code N-7-9 --sub        # 出題用的一階子圖（精簡）
  python3 kc_tools.py --reachable N-7-9 --grade 7   # 該年級可及的先備閉包
"""

import json
import re
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
GRAPH_PATH = SKILL_ROOT / "references" / "kc_graph.json"

CODE_RE = re.compile(r"([NSGAFDR])-(\d{1,2}[AB甲乙]?)-(\d+)")

KC_TYPES = ("fact", "procedure", "concept", "principle")
# KLI：型別 → 主要學習歷程（用於解釋 WARN 訊息）
KC_PROCESS = {
    "fact": "記憶與流暢",
    "procedure": "記憶與流暢／部分歸納",
    "concept": "歸納與精緻化",
    "principle": "理解與意義建構",
}
# 接點 E 的粗估權重（未經校準，只用來抓「宣告 Level 與知識深度差 ≥2」的離譜情形）
KC_WEIGHT = {"fact": 1, "procedure": 2, "concept": 3, "principle": 4}

_CJK_NUM = {
    "一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6,
    "七": 7, "八": 8, "九": 9, "十": 10, "十一": 11, "十二": 12,
}

# 學段下限:關鍵(未標「先備」)的知識成分至少要落在該學段
# 國小 1–6 / 國中 7–9 / 高中 10–12。用於「欠綱」判定:
# 往下取用國小知識是允許的,但必須標成「先備」;關鍵內容須留在本學段。
def band_floor(grade):
    """由適用年級推該學段的關鍵年級下限。"""
    if grade is None:
        return None
    if grade >= 10:
        return 10
    if grade >= 7:
        return 7
    return 1


def band_name(grade):
    if grade is None:
        return ""
    return "高中" if grade >= 10 else ("國中" if grade >= 7 else "國小")


_graph_cache = None
_term_index = None


def load_graph():
    """讀 kc_graph.json；未建置時回傳 None（呼叫端須容忍缺圖）。"""
    global _graph_cache
    if _graph_cache is None:
        if not GRAPH_PATH.exists():
            return None
        _graph_cache = json.loads(GRAPH_PATH.read_text(encoding="utf-8"))
    return _graph_cache


def node(code):
    g = load_graph()
    if not g:
        return None
    return g["nodes"].get(code)


def grade_of(code):
    n = node(code)
    if n:
        return n["grade"]
    m = CODE_RE.fullmatch(code)
    if m:
        return int(re.match(r"\d+", m.group(2)).group(0))
    return None


def kc_type(code):
    n = node(code)
    return (n or {}).get("kc_type", "")


def kc_type_2nd(code):
    n = node(code)
    return (n or {}).get("kc_type_2nd", "")


def declared_type_ok(code, declared):
    """題目上標的型別必須等於該碼的主型或次型。"""
    if not declared:
        return False
    return declared in {kc_type(code), kc_type_2nd(code)} - {""}


def error_ids(code):
    n = node(code)
    return [e["id"] for e in (n or {}).get("errors", [])]


def errors_of(code):
    n = node(code)
    return (n or {}).get("errors", [])


def parse_grade_token(text):
    """「國中七年級(J1)」→7；「國小三年級」→3；「9年級」→9。取不到回 None。"""
    if not text:
        return None
    m = re.search(r"(\d{1,2})\s*年級", text)
    if m:
        return int(m.group(1))
    m = re.search(r"([一二三四五六七八九]|十[一二]?)\s*年級", text)
    if m:
        return _CJK_NUM.get(m.group(1))
    m = re.search(r"\bJ([123])\b", text)
    if m:
        return int(m.group(1)) + 6
    return None


def parse_kc_path(line):
    """
    「[知識成分] N-7-9(principle) → N-6-6(concept,先備)」
      → [{'code':'N-7-9','type':'principle','tags':[]},
         {'code':'N-6-6','type':'concept','tags':['先備']}]
    """
    out = []
    for seg in re.split(r"→|->|＞|>", line):
        seg = seg.strip()
        if not seg:
            continue
        m = CODE_RE.search(seg)
        if not m:
            continue
        code = m.group(0)
        paren = re.search(r"[（(]([^）)]*)[）)]", seg[m.end():])
        typ, tags = "", []
        if paren:
            parts = [p.strip() for p in re.split(r"[,，、]", paren.group(1)) if p.strip()]
            for p in parts:
                if p in KC_TYPES:
                    typ = p
                else:
                    tags.append(p)
        out.append({"code": code, "type": typ, "tags": tags, "raw": seg})
    return out


def prereq_closure(code, max_depth=6):
    """該碼往下的先備閉包（含手冊「先備」欄與反推得到的 prereq_implied）。"""
    g = load_graph()
    if not g:
        return set()
    seen, frontier = set(), {code}
    for _ in range(max_depth):
        nxt = set()
        for c in frontier:
            n = g["nodes"].get(c)
            if not n:
                continue
            nxt |= set(n.get("prereq", [])) | set(n.get("prereq_implied", []))
        nxt -= seen | {code}
        if not nxt:
            break
        seen |= nxt
        frontier = nxt
    return seen


def linked_codes(code):
    """主碼在手冊上明列的合法搭配：先備 ∪ 連結 ∪ 後續。"""
    n = node(code)
    if not n:
        return set()
    return set(n.get("prereq", [])) | set(n.get("links", [])) | set(n.get("next", []))


# ------------------------------------------------------------------
# 條目關鍵詞索引:判斷「標的碼的條目內容,是否真的出現在這一題裡」
# ------------------------------------------------------------------
_TERM_SPLIT = re.compile(r"[：:；;，,、。（）()\[\]【】「」『』/／\s\d]+")
_CJK_RUN = re.compile(r"[一-鿿]{2,8}")
# 跨條目高頻、無鑑別度的通用詞:出現在多少條條目中就算「不具鑑別度」
DISTINCTIVE_MAX_CODES = 6


# 條目文字中的連接詞/虛詞/泛用動詞——切詞時當分隔符,不進關鍵詞
_CONNECTIVES = (
    "及其相關之|以及|並能|其相關|及其|之相關|相關的|相關|"
    "的|與|及|之|和|或|且|並|其|含|以|為|在|可|等|如|用|做|至|由|對|時|不|只|限|則|上述|"
    "認識|理解|處理|計算|應用|操作活動|操作|活動|教學|學習|意義|問題|解題|說明|介紹|"
    "簡單|基本|相關名詞|名詞|情境|方法|性質|公式|運算|概念|以上|以下"
)
_CONN_RE = re.compile(_CONNECTIVES)
TERM_MIN = 2


def _terms_of_title(title):
    """
    把條目切成語意完整的關鍵詞:先依標點斷句,再用連接詞/虛詞切開,
    留下長度 >=2 的內容詞。
    例 S-8-7「平面圖形的面積:正三角形的高與面積公式,及其相關之複合圖形的面積。」
       → 平面圖形、面積、正三角形、高、複合圖形
    """
    out = []
    for clause in _TERM_SPLIT.split(title):
        for m in _CJK_RUN.finditer(clause):
            for chunk in _CONN_RE.split(m.group(0)):
                chunk = chunk.strip()
                if len(chunk) >= TERM_MIN and chunk not in out:
                    out.append(chunk)
    return out


def _build_term_index():
    """term -> 出現該詞的代碼集合(倒排索引)。用來挑每個碼的「鑑別性關鍵詞」。"""
    g = load_graph()
    if not g:
        return {}
    idx = {}
    for c, n in g["nodes"].items():
        for w in _terms_of_title(n["title"]):
            idx.setdefault(w, set()).add(c)
    # 泛用詞另以「出現在多少條條目中」判定,見 distinctive_terms
    return idx


def term_index():
    global _term_index
    if _term_index is None:
        _term_index = _build_term_index()
    return _term_index


def distinctive_terms(code, max_codes=DISTINCTIVE_MAX_CODES, limit=12):
    """
    該碼條目中「有鑑別度」的關鍵詞——出現在 <= max_codes 個條目裡的詞。
    例:S-8-7「平面圖形的面積:正三角形的高與面積公式…」→ 正三角形、面積公式…
    (「面積」因為橫跨數十條條目,不具鑑別度,會被排除。)
    """
    n = node(code)
    if not n:
        return []
    idx = term_index()
    out = [w for w in _terms_of_title(n["title"])
           if len(idx.get(w, ())) <= max_codes]
    return out[:limit]


MATCH_MAX_CODES = 25


def match_terms(code, limit=24):
    """
    比對用的詞形集合 = 鑑別性關鍵詞 + 其長度 >=2 的連續子詞(子詞本身仍須不過於泛用)。
    條目常以完整名詞片語書寫(「平面直角坐標系」),題目裡卻只會出現「坐標」;
    允許子詞比對可大幅降低誤報,同時保留「條目內容完全沒現身」的偵測力。
    """
    idx = term_index()
    out = []
    for w in distinctive_terms(code):
        if w not in out:
            out.append(w)
        for n in range(2, len(w)):
            for i in range(len(w) - n + 1):
                s = w[i:i + n]
                if s in out:
                    continue
                if len(idx.get(s, ())) <= MATCH_MAX_CODES:
                    out.append(s)
    return out[:limit]


def content_terms(text):
    """把一句話切成內容詞(去掉連接詞/虛詞,保留長度 >=2 的語塊)。"""
    out = []
    for clause in _TERM_SPLIT.split(text or ""):
        for m in _CJK_RUN.finditer(clause):
            for chunk in _CONN_RE.split(m.group(0)):
                chunk = chunk.strip()
                if len(chunk) >= 2 and chunk not in out:
                    out.append(chunk)
    return out


def analysis_overlap(a, b):
    """
    兩句 [分析] 的內容詞重疊率,回傳 (重疊率, 共同詞數)。以包含關係比對,取較短一邊為分母。
    共同詞數要一併回傳,是因為分析句很短:只湊到 1 個共同詞時分母也小,
    比率會虛高(1/2 = 0.5),必須配合「至少 2 個共同詞」才判定為重複。
    比字元 bigram 更貼近語意:「中線長只需要兩底」與「中線長只由兩底之和決定」
    在 bigram 上相似度僅 0.11,但內容詞重疊高達 0.5。
    """
    A, B = content_terms(a), content_terms(b)
    if not A or not B:
        return 0.0, 0
    shared = sum(1 for x in A if any(x in y or y in x for y in B))
    return shared / min(len(A), len(B)), shared


def bigram_jaccard(a, b):
    """字元 bigram 的 Jaccard 相似度,用於偵測兩題是否在講同一件事。"""
    def bg(s):
        s = re.sub(r"\s+", "", s or "")
        return {s[i:i + 2] for i in range(len(s) - 1)}
    A, B = bg(a), bg(b)
    if not A or not B:
        return 0.0
    return len(A & B) / len(A | B)


def estimate_level(path_codes):
    """
    接點 E 的粗估：最深 KC 型別權重 + 0.5×(相異 KC 數 − 1)，夾在 1–6。
    僅用於抓「宣告 Level 與知識深度差 ≥2」的離譜情形，不是正式難度模型。
    """
    codes = [c for c in dict.fromkeys(path_codes) if node(c)]
    if not codes:
        return None
    w = max(KC_WEIGHT.get(kc_type(c), 2) for c in codes)
    est = w + 0.5 * (len(codes) - 1)
    return max(1, min(6, int(round(est))))


def subgraph(code, hops=1):
    """出題階段取用：主碼 + n 階鄰居的精簡子圖（約 2–4 KB）。"""
    g = load_graph()
    if not g or code not in g["nodes"]:
        return None
    seen, frontier = {code}, {code}
    for _ in range(hops):
        nxt = set()
        for c in frontier:
            n = g["nodes"][c]
            nxt |= set(n["prereq"]) | set(n["links"]) | set(n["next"])
        nxt = {c for c in nxt if c in g["nodes"]} - seen
        seen |= nxt
        frontier = nxt
    out = {}
    for c in sorted(seen):
        n = g["nodes"][c]
        out[c] = {
            "grade": n["grade"],
            "title": n["title"][:80],
            "kc_type": n["kc_type"],
            "kc_type_2nd": n["kc_type_2nd"],
            "prereq": n["prereq"],
            "links": n["links"],
            "next": n["next"],
        }
        if c == code:
            out[c]["errors"] = [{"id": e["id"], "summary": e["summary"]} for e in n["errors"]]
    return {"center": code, "hops": hops, "nodes": out}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--code")
    ap.add_argument("--sub", action="store_true")
    ap.add_argument("--hops", type=int, default=1)
    ap.add_argument("--reachable")
    ap.add_argument("--grade", type=int)
    a = ap.parse_args()
    if a.code and a.sub:
        print(json.dumps(subgraph(a.code, a.hops), ensure_ascii=False, indent=2))
    elif a.code:
        print(json.dumps(node(a.code), ensure_ascii=False, indent=2))
    elif a.reachable:
        cl = prereq_closure(a.reachable)
        if a.grade:
            cl = {c for c in cl if grade_of(c) and grade_of(c) <= a.grade}
        print("、".join(sorted(cl)))


# 舊名(v3.1 用 [洞見] 時的函式名),保留為別名以免外部呼叫斷掉
insight_overlap = analysis_overlap
