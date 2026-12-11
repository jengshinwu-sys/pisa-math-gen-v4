#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
normalize_punct.py — 把中文行文裡的半形標點改成全形(台灣書面體例)。

為什麼要有這支腳本
------------------
「標點用全形」是一條**純機械**的規則:不需要理解題目在說什麼,就能百分之百判對。
凡是這種規則,都不該靠出題時記得,而該讓腳本掃一遍——出題的注意力要留給數學。
驗證器的 `fullwidth_punct` 是門,這支是自動修門的工具。

規則
----
半形 , ; : ? ! ( ) 只要**緊鄰**一個中日韓字元,就改成對應全形:
    ,→, ;→; :→: ?→? !→! ()→()
括號採**成對判定**:一對括號只要任一邊緊鄰 CJK、或括號內含 CJK,就整對一起換,
不會出現「(半形開、全形關」這種瘸腿的組合。

以下區域一律不動(這些地方半形才是對的):
  * ``` 圍起來的程式碼區塊、`行內程式碼`
  * $...$ / $$...$$ 的 LaTeX(比例式 1 : 2、函數 f(x)、\\frac{a,b})
  * 「算式:」欄——規格就是純 ASCII 算術,如 (3*150+4*135)/7
  * Markdown 表格分隔列 |:---|---:|、圖片與連結語法 ![說明](檔名.png)
  * 網址、檔名/路徑(foo/bar.py)、YAML frontmatter
  * 純英文行文(半形逗號本來就對,靠「緊鄰 CJK」這條自然排除)

用法
----
    python3 normalize_punct.py --input 題組.md              # 就地改寫
    python3 normalize_punct.py --input 題組.md --dry-run    # 只列出會改哪幾處
    python3 normalize_punct.py --input a.md --input b.md    # 可給多個檔
"""

import argparse
import re
import sys
from pathlib import Path

FULL = {",": "，", ";": "；", ":": "：", "?": "？", "!": "！"}
PAREN_FULL = {"(": "（", ")": "）"}
HALF_CLASS = ",;:?!"

CJK = "\u3400-\u9fff\u3005\u3007\u30fb\uff01-\uff65"
IS_CJK = re.compile("[" + CJK + "]")

# 保護區:比對到就整段換成不可能被誤判的佔位符,處理完再換回來。
PROTECT = [
    re.compile(r"```.*?```", re.S),            # fenced code
    # YAML frontmatter 只認**檔首**那一組;若寫成 ^---...^--- 會把正文裡的
    # 水平分隔線兩兩配對,整段吞掉不做正規化。
    re.compile(r"\A---\s*\n.*?\n---\s*$", re.M | re.S),
    re.compile(r"`[^`\n]*`"),                  # inline code
    re.compile(r"\$\$.*?\$\$", re.S),          # display math
    re.compile(r"\$[^$\n]*\$"),                # inline math
    # 錯誤路徑的算式欄:只保護冒號**後面**的算術,標籤本身的冒號仍要全形化,
    # 才不會出現「想法:…」全形、「算式:…」半形的瘸腿排版。
    re.compile(r"(?<=算式[:：]).*$", re.M),
    re.compile(r"^\s*\|[\s:\-|]+\|\s*$", re.M),        # table delimiter row
    re.compile(r"!?\[[^\]\n]*\]\([^)\n]*\)"),  # markdown link / image
    re.compile(r"https?://\S+"),               # URL
    re.compile(r"[\w./-]+\.(?:md|py|json|csv|png|jpg|docx|zip|skill|txt)\b"),
    re.compile(r"<[^<>\n]{1,60}>"),            # html-ish / placeholder tags
]

SENTINEL = "\uE000"  # private-use area — 不會出現在正常文本裡


def _mask(text):
    store = []

    def repl(m):
        store.append(m.group(0))
        return f"{SENTINEL}{len(store) - 1}{SENTINEL}"

    for rx in PROTECT:
        text = rx.sub(repl, text)
    return text, store


def _unmask(text, store):
    """
    反覆展開直到沒有佔位符為止。保護區會**巢狀**——後一條規則可能把含有前一條
    佔位符的片段整個再包一次;單趟 sub 只會展開外層,內層的佔位符就會以字面留在
    輸出裡(表現為檔案莫名變短、內容被吃掉)。所以要迴圈展開。
    """
    rx = re.compile(SENTINEL + r"(\d+)" + SENTINEL)

    def repl(m):
        return store[int(m.group(1))]

    for _ in range(len(PROTECT) + 2):
        text, n = rx.subn(repl, text)
        if not n:
            break
    return text


def _adjacent_cjk(s, i):
    """位置 i 的字元左右是否緊鄰 CJK。"""
    if i > 0 and IS_CJK.match(s[i - 1]):
        return True
    if i + 1 < len(s) and IS_CJK.match(s[i + 1]):
        return True
    return False


def _convert_parens(s):
    """成對判定括號:任一邊緊鄰 CJK、或括號內含 CJK → 整對換全形。"""
    chars = list(s)
    stack = []
    to_full = set()
    for i, c in enumerate(chars):
        if c == "(":
            stack.append(i)
        elif c == ")" and stack:
            j = stack.pop()
            inner = s[j + 1:i]
            if _adjacent_cjk(s, j) or _adjacent_cjk(s, i) or IS_CJK.search(inner):
                to_full.add(j)
                to_full.add(i)
    for i in to_full:
        chars[i] = PAREN_FULL[chars[i]]
    return "".join(chars)


def normalize(text):
    masked, store = _mask(text)
    out = []
    for line in masked.split("\n"):
        # 以英文為主的行不動:那裡的半形逗號本來就是對的。判準是「拉丁字母數量
        # 超過中日韓字元的 4 倍」——足以放過整句英文,又不會誤放
        # 「第一題:形成(Formulate) — Level 2」這種中文為主、夾帶術語的行。
        n_cjk = len(IS_CJK.findall(line))
        n_lat = len(re.findall(r"[A-Za-z]", line))
        if n_cjk == 0 or n_lat > n_cjk * 4:
            out.append(line)
            continue
        line = _convert_parens(line)
        chars = list(line)
        for i, c in enumerate(chars):
            if c in HALF_CLASS and _adjacent_cjk(line, i):
                chars[i] = FULL[c]
        out.append("".join(chars))
    return _unmask("\n".join(out), store)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True, action="append",
                    help="要正規化的檔案(可重複給)")
    ap.add_argument("--dry-run", action="store_true", help="只報告,不寫檔")
    args = ap.parse_args()

    total = 0
    for name in args.input:
        p = Path(name)
        if not p.exists():
            print(f"[skip] {p} 不存在", file=sys.stderr)
            continue
        src = p.read_text(encoding="utf-8")
        dst = normalize(src)
        n = sum(1 for a, b in zip(src, dst) if a != b)
        total += n
        if n and not args.dry_run:
            p.write_text(dst, encoding="utf-8")
        status = "would change" if args.dry_run else ("changed" if n else "clean")
        print(f"[{status}] {p} — {n} 處半形標點")
    print(f"合計 {total} 處")
    return 0


if __name__ == "__main__":
    sys.exit(main())
