#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
seed_kc_types.py — 產生 references/kc_types.csv（KLI 知識成分分型）

分型依 Koedinger, Corbett & Perfetti (2012) KLI framework，簡化為四型：

  fact       條件固定、反應固定。名詞、符號、術語、須背誦的對應關係。
             學習歷程：記憶與流暢(memory & fluency)。
  procedure  條件變動、反應形式固定。有明確演算步驟的計算、解法、作圖。
             學習歷程：記憶與流暢 + 部分歸納。
  concept    條件變動、須做分類或辨認。判斷某物是否符合定義、選擇合適表徵。
             學習歷程：歸納與精緻化(induction & refinement)。
  principle  條件變動、反應變動且須理由。律、定理、不變量、結構性關係。
             學習歷程：理解與意義建構(understanding & sense-making)。

7–9 年級（73 條）逐條手標，於 note 標記 [手標]。
1–6 及 10–12 年級以關鍵詞規則初標，於 note 標記 [初標]，供日後校對。

用法：
  python3 seed_kc_types.py            # 產生 references/kc_types.csv
  python3 seed_kc_types.py --force    # 覆蓋既有檔案（會遺失人工修改！）
"""

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_kc_graph import parse_content_links, REF  # noqa: E402

# --------------------------------------------------------------------------
# 7–9 年級手標表： code: (主型, 次型, 說明)
# --------------------------------------------------------------------------
JH = {
    # ---- 7 年級 ----
    "N-7-1": ("concept", "procedure", "判定質數/合數屬分類判斷；篩法為程序"),
    "N-7-2": ("procedure", "concept", "標準分解式為演算程序；因倍數結構為概念"),
    "N-7-3": ("procedure", "concept", "四則混合為程序；以正負表徵生活量為概念"),
    "N-7-4": ("principle", "procedure", "交換/結合/分配律為運算原理"),
    "N-7-5": ("concept", "principle", "數線表徵與絕對值意義為概念；|a-b|表距離為結構關係"),
    "N-7-6": ("concept", "procedure", "指數的意義為概念；次方運算為程序"),
    "N-7-7": ("principle", "procedure", "指數律為結構性原理"),
    "N-7-8": ("procedure", "concept", "科學記號改寫為程序；數量級意義為概念"),
    "N-7-9": ("principle", "procedure", "正比/反比即比值或乘積不變的關係原理；比例式運算為程序"),
    "A-7-1": ("procedure", "concept", "一次式化簡與同類項為程序；以符號記錄情境為概念"),
    "A-7-2": ("concept", "principle", "方程式與其解的意義為概念；情境列式牽涉等量關係"),
    "A-7-3": ("procedure", "principle", "移項解法為程序；等量公理為其原理"),
    "A-7-4": ("concept", "principle", "二元一次方程組與解的意義為概念"),
    "A-7-5": ("procedure", "principle", "代入/加減消去為程序；消去法的合理性為原理"),
    "A-7-6": ("principle", "concept", "代數解與幾何交點的對應為結構性原理"),
    "A-7-7": ("concept", "principle", "不等式的意義與情境列式為概念"),
    "A-7-8": ("procedure", "concept", "求解為程序；解集合在數線上的範圍表徵為概念"),
    "G-7-1": ("concept", "procedure", "坐標系作為位置表徵屬概念；標點為程序"),
    "S-7-1": ("fact", "concept", "點線角與符號的名詞與記法屬事實層"),
    "S-7-2": ("concept", "procedure", "三視圖為立體與平面的對應概念；繪製為程序"),
    "S-7-3": ("concept", "principle", "垂直、中垂線、點到直線距離的意義為概念"),
    "S-7-4": ("principle", "concept", "對稱性質（等長、相等、垂直平分）為原理"),
    "S-7-5": ("concept", "fact", "辨認線對稱基本圖形屬分類；圖形名稱屬事實"),
    "D-7-1": ("concept", "procedure", "圖表的選用與判讀屬分類/表徵概念；繪製為程序"),
    "D-7-2": ("concept", "principle", "代表值的意義與適用時機為概念；受極端值影響為原理"),
    # ---- 8 年級 ----
    "A-8-1": ("procedure", "principle", "乘法公式套用為程序；恆等式結構為原理"),
    "A-8-2": ("fact", "concept", "多項式相關名詞屬事實層"),
    "A-8-3": ("procedure", "", "多項式四則運算為演算程序"),
    "A-8-4": ("concept", "principle", "因式的意義與因式分解的意義為概念"),
    "A-8-5": ("procedure", "", "提公因式、十字交乘為方法性程序"),
    "A-8-6": ("concept", "principle", "一元二次方程式與其解的意義為概念"),
    "A-8-7": ("procedure", "principle", "因式分解/配方/公式解為程序；配方法的合理性為原理"),
    "N-8-1": ("concept", "procedure", "二次方根的意義為概念；根式化簡為程序"),
    "N-8-2": ("procedure", "concept", "十分逼近法為程序；近似與誤差為概念"),
    "N-8-3": ("concept", "principle", "辨認數列規律屬歸納性概念"),
    "N-8-4": ("principle", "procedure", "等差結構與一般項為原理；代入計算為程序"),
    "N-8-5": ("principle", "procedure", "求和公式的配對結構為原理"),
    "N-8-6": ("principle", "procedure", "等比結構與一般項為原理"),
    "F-8-1": ("concept", "principle", "以對應關係認識函數屬概念；一次關係的意義為原理"),
    "F-8-2": ("principle", "procedure", "圖形與係數（斜率、截距）的對應為結構性原理"),
    "G-8-1": ("principle", "procedure", "兩點距離公式源自畢氏定理，屬原理；代入為程序"),
    "S-8-1": ("concept", "fact", "角的種類與兩角關係屬分類；名詞屬事實"),
    "S-8-2": ("principle", "procedure", "內角和公式為可推導的原理"),
    "S-8-3": ("principle", "concept", "平行線截角性質為原理"),
    "S-8-4": ("concept", "principle", "全等的意義與對應關係為概念"),
    "S-8-5": ("principle", "concept", "SAS/SSS/ASA/AAS/RHS 為判定原理"),
    "S-8-6": ("principle", "procedure", "畢氏定理及其逆敘述為原理；求邊長為程序"),
    "S-8-7": ("procedure", "principle", "面積計算為程序；正三角形高的推導為原理"),
    "S-8-8": ("principle", "concept", "大角對大邊、兩邊和大於第三邊等為性質原理"),
    "S-8-9": ("principle", "concept", "平行四邊形的邊角對角線性質為原理"),
    "S-8-10": ("principle", "concept", "特殊四邊形的對角線性質為原理"),
    "S-8-11": ("principle", "concept", "等腰梯形與中線性質為原理"),
    "S-8-12": ("procedure", "principle", "尺規作圖為程序；幾何推理須說明依據為原理"),
    "D-8-1": ("concept", "procedure", "累積次數/相對次數的意義為概念；製表繪圖為程序"),
    # ---- 9 年級 ----
    "N-9-1": ("principle", "procedure", "連比推理為關係原理；連比例式運算為程序"),
    "F-9-1": ("concept", "principle", "二次函數的意義與情境列式為概念"),
    "F-9-2": ("principle", "concept", "圖形、對稱軸、頂點與極值的結構關係為原理"),
    "S-9-1": ("concept", "principle", "相似的意義與對應關係為概念；比例不變為原理"),
    "S-9-2": ("principle", "procedure", "AA/SAS/SSS 判定與邊長比、面積比關係為原理"),
    "S-9-3": ("principle", "procedure", "平行線截比例線段為結構性原理"),
    "S-9-4": ("principle", "concept", "邊長比值為不變量——課綱條目直接以不變性陳述"),
    "S-9-5": ("procedure", "principle", "弧長與扇形面積計算為程序；與圓心角成比例為原理"),
    "S-9-6": ("principle", "concept", "圓心角/圓周角關係、內接四邊形對角互補為原理"),
    "S-9-7": ("concept", "principle", "點/直線與圓的位置關係為分類概念；切線性質為原理"),
    "S-9-8": ("principle", "concept", "外心等距性質為原理"),
    "S-9-9": ("principle", "procedure", "內心等距與面積＝周長×內切圓半徑÷2 為原理"),
    "S-9-10": ("principle", "concept", "重心分中線 2:1 與面積六等分為原理"),
    "S-9-11": ("principle", "procedure", "證明的意義——須說明所依據的性質，屬意義建構層"),
    "S-9-12": ("concept", "principle", "線與線、線與面的位置關係為分類概念"),
    "S-9-13": ("procedure", "concept", "表面積體積計算為程序；展開圖對應為概念"),
    "D-9-1": ("concept", "procedure", "全距/四分位距/盒狀圖的意義與適用為概念"),
    "D-9-2": ("concept", "principle", "機率的意義為概念；樹狀圖窮舉的完備性為原理"),
    "D-9-3": ("principle", "concept", "古典機率的對稱性假設為原理；經驗機率探究亦然"),
}

# --------------------------------------------------------------------------
# 非國中段的關鍵詞初標規則（依序比對，先中先得）
# --------------------------------------------------------------------------
RULES = [
    ("fact", r"以熟練為目標|十十乘法|用語|報讀|名詞|符號的介紹|唱數|背誦"),
    ("principle", r"律|定理|性質|不變|恆等|證明|推理|公式|之間的關係|互逆|遞移"),
    ("concept", r"意義|定義|認識|辨認|分類|判斷|概念|比較|表徵|區別|位置關係"),
    ("procedure", r"計算|解法|化簡|運算|作圖|求解|操作活動|繪製|換算|直式|實測|估算|解題"),
]
SECOND = [
    ("procedure", r"計算|運算|解法|作圖|化簡|直式|繪製|換算"),
    ("concept", r"意義|認識|辨認|分類|判斷|表徵"),
    ("principle", r"律|定理|性質|公式|關係"),
]


def heuristic(title):
    t = title
    main = "procedure"
    for kind, pat in RULES:
        if re.search(pat, t):
            main = kind
            break
    second = ""
    for kind, pat in SECOND:
        if kind != main and re.search(pat, t):
            second = kind
            break
    return main, second


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    out = REF / "kc_types.csv"
    if out.exists() and not args.force:
        sys.exit(f"{out} 已存在。要重新產生請加 --force（會覆蓋人工修改）。")

    nodes = parse_content_links(REF / "content_links.md")

    def sort_key(c):
        n = nodes[c]
        return (n["grade"], n["strand"], int(c.rsplit("-", 1)[1]))

    lines = [
        "# KLI 知識成分分型 — kc_type / kc_type_2nd / note",
        "# fact=事實·聯結  procedure=程序·技能  concept=概念·分類  principle=原理·結構",
        "# [手標]=7–9 年級逐條人工判定   [初標]=關鍵詞規則初標，待校對",
        "# 改這個檔之後要重跑 build_kc_graph.py 才會進 kc_graph.json",
        "code,kc_type,kc_type_2nd,note",
    ]
    hand = auto = 0
    for c in sorted(nodes, key=sort_key):
        if c in JH:
            t1, t2, note = JH[c]
            note = f"[手標] {note}"
            hand += 1
        else:
            t1, t2 = heuristic(nodes[c]["title"])
            note = "[初標] 關鍵詞規則，未經人工校對"
            auto += 1
        lines.append(f"{c},{t1},{t2},{note}")

    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"→ {out}  手標 {hand} 條、初標 {auto} 條，合計 {hand+auto}")


if __name__ == "__main__":
    main()
