"""
Zero-dependency Chinese Pinyin Initials & Fuzzy Subsequence Matcher for PathNote.
Uses China's GB2312 Tier-1 strict alphabetical encoding table (covering all 3,755
most frequent Chinese characters) plus polyphone & Tier-2 technical character overrides,
so users can search 'wsdj' -> '无刷电机' or 'jlc' -> '嘉立创' without switching IME.
"""

from __future__ import annotations

from functools import lru_cache


# Standard GB2312 Tier-1 Pinyin initial boundaries (23 initials; i/u/v have no Mandarin initials)
_GBK_BOUNDARIES: tuple[tuple[int, str], ...] = (
    (0xB0A1, "a"),
    (0xB0C5, "b"),
    (0xB2C1, "c"),
    (0xB4EE, "d"),
    (0xB6EA, "e"),
    (0xB7A2, "f"),
    (0xB8C1, "g"),
    (0xB9FE, "h"),
    (0xBBF7, "j"),
    (0xBFA6, "k"),
    (0xC0AC, "l"),
    (0xC2E8, "m"),
    (0xC4C3, "n"),
    (0xC5B6, "o"),
    (0xC5BE, "p"),
    (0xC6DA, "q"),
    (0xC8BB, "r"),
    (0xC8F6, "s"),
    (0xCBFA, "t"),
    (0xCDDA, "w"),
    (0xCEF4, "x"),
    (0xD1B9, "y"),
    (0xD4D1, "z"),
)

# Common polyphones & Tier-2 engineering/everyday characters outside GB2312 Tier-1 (0xB0A1..0xD7FA)
_EXTRA_CHAR_INITIALS: dict[str, tuple[str, ...]] = {
    # Common polyphones (primary + secondary initial)
    "重": ("z", "c"),
    "长": ("c", "z"),
    "行": ("x", "h"),
    "调": ("t", "d"),
    "传": ("c", "z"),
    "查": ("c", "z"),
    "校": ("x", "j"),
    "乐": ("l", "y"),
    "差": ("c",),
    "数": ("s",),
    "模": ("m",),
    "参": ("c",),
    "率": ("l", "s"),
    "解": ("j",),
    "藏": ("c", "z"),
    "给": ("g", "j"),
    "弹": ("t", "d"),
    "降": ("j", "x"),
    "载": ("z",),
    "折": ("z",),
    "露": ("l",),
    "卡": ("k", "q"),
    "秘": ("m",),
    "泊": ("b", "p"),
    "粘": ("z", "n"),
    "屏": ("p", "b"),
    "省": ("s", "x"),
    "系": ("x", "j"),
    "划": ("h",),
    "应": ("y",),
    "单": ("d",),
    "都": ("d",),
    # Tier-2 technical & daily characters
    "帧": ("z",),
    "锂": ("l",),
    "耦": ("o",),
    "硅": ("g",),
    "熵": ("s",),
    "焓": ("h",),
    "炫": ("x",),
    "鑫": ("x",),
    "睿": ("r",),
    "皓": ("h",),
    "瀚": ("h",),
    "梓": ("z",),
    "沐": ("m",),
    "宸": ("c",),
    "曜": ("y",),
    "祺": ("q",),
    "哔": ("b",),
    "哩": ("l",),
    "喵": ("m",),
    "啥": ("s",),
    "嗨": ("h",),
    "哒": ("d",),
    "咚": ("d",),
    "咔": ("k",),
    "嗯": ("n", "e"),
    "噢": ("o",),
    "啰": ("l",),
    "阈": ("y",),
    "畸": ("j",),
    "耦": ("o",),
    "焊": ("h",),
    "镀": ("d",),
    "锡": ("x",),
    "铝": ("l",),
    "铜": ("t",),
    "钛": ("t",),
    "镍": ("n",),
    "锰": ("m",),
    "锌": ("x",),
    "磷": ("l",),
    "硫": ("l",),
    "氯": ("l",),
    "氟": ("f",),
    "氩": ("y",),
    "氦": ("h",),
    "氖": ("n",),
    "氙": ("x",),
    "硅": ("g",),
    "锗": ("z",),
    "砷": ("s",),
    "镓": ("j",),
    "铟": ("y",),
    "铌": ("n",),
    "钽": ("t",),
    "钨": ("w",),
    "铂": ("b",),
    "汞": ("g",),
    "铅": ("q",),
    "铋": ("b",),
    "铀": ("y",),
    "钚": ("b",),
    "泵": ("b",),
    "阀": ("f",),
    "缸": ("g",),
    "轴": ("z",),
    "齿": ("c",),
    "轮": ("l",),
    "舵": ("d",),
    "翼": ("y",),
    "桨": ("j",),
    "螺": ("l",),
    "栓": ("s",),
    "垫": ("d",),
    "簧": ("h",),
    "槽": ("c",),
    "孔": ("k",),
    "焊": ("h",),
    "铣": ("x",),
    "刨": ("b", "p"),
    "磨": ("m",),
    "镗": ("t",),
    "铰": ("j",),
    "铆": ("m",),
    "钣": ("b",),
    "锻": ("d",),
    "铸": ("z",),
    "淬": ("c",),
    "渗": ("s",),
    "蚀": ("s",),
    "噪": ("z",),
    "谐": ("x",),
    "振": ("z",),
    "幅": ("f",),
    "频": ("p",),
    "相": ("x",),
    "阻": ("z",),
    "抗": ("k",),
    "感": ("g",),
    "容": ("r",),
    "栅": ("s", "z"),
    "漏": ("l",),
    "源": ("y",),
    "集": ("j",),
    "基": ("j",),
    "射": ("s",),
    "晶": ("j",),
    "闸": ("z",),
    "稳": ("w",),
    "逆": ("n",),
    "整": ("z",),
    "滤": ("l",),
    "斩": ("z",),
    "馈": ("k",),
    "闭": ("b",),
    "环": ("h",),
    "矢": ("s",),
    "磁": ("c",),
    "通": ("t",),
    "矩": ("j",),
    "转": ("z",),
    "速": ("s",),
    "刷": ("s",),
    "步": ("b",),
    "伺": ("s",),
    "服": ("f",),
    "绘": ("h",),
    "嘉": ("j",),
    "创": ("c",),
}


def _char_initials(ch: str) -> tuple[str, ...]:
    """Return tuple of candidate lowercase Pinyin initial(s) for a single character."""
    if not ch:
        return ()
    if ch.isascii():
        if ch.isalnum():
            return (ch.lower(),)
        return ()
    if ch in _EXTRA_CHAR_INITIALS:
        return _EXTRA_CHAR_INITIALS[ch]
    try:
        raw = ch.encode("gbk")
    except UnicodeEncodeError:
        return ()
    if len(raw) != 2:
        return ()
    code = (raw[0] << 8) | raw[1]
    if code < 0xB0A1 or code > 0xD7FA:
        return ()
    # Binary / reverse scan on 23 boundaries (tiny fixed tuple, ultra fast)
    for boundary, letter in reversed(_GBK_BOUNDARIES):
        if code >= boundary:
            return (letter,)
    return ()


@lru_cache(maxsize=4096)
def extract_pinyin_initials(text: str) -> str:
    """
    Extract primary compact lowercase Pinyin initials + ASCII alphanumerics for `text`.
    Example: '无刷电机闭环源码' -> 'wsdjbhym', 'YOLOv8 论文终稿' -> 'yolov8lwzg'.
    """
    out: list[str] = []
    for ch in text:
        inits = _char_initials(ch)
        if inits:
            out.append(inits[0])
    return "".join(out)


@lru_cache(maxsize=4096)
def extract_pinyin_initial_sets(text: str) -> tuple[tuple[str, ...], ...]:
    """Extract per-character candidate initial tuples (supporting polyphones)."""
    seq: list[tuple[str, ...]] = []
    for ch in text:
        inits = _char_initials(ch)
        if inits:
            seq.append(inits)
    return tuple(seq)


def match_pinyin_initials(token: str, text: str) -> int:
    """
    Match an ASCII alphanumeric search token against Chinese text's Pinyin initials.
    Returns ranking score:
      - 95: exact initials match
      - 78: initials prefix match (e.g. 'wsdj' matches '无刷电机闭环源码')
      - 62: contiguous initials substring (e.g. 'bhym' matches '无刷电机闭环源码')
      - 42: ordered initials subsequence for >=2 chars (e.g. 'wdym' matches '无刷电机闭环源码')
      -  0: no match
    """
    tok = token.strip().lower()
    if not tok or not tok.isascii() or not any(c.isalpha() for c in tok):
        return 0
    if not text:
        return 0

    sets = extract_pinyin_initial_sets(text)
    n = len(sets)
    m = len(tok)
    if n < m:
        return 0

    # 1. Exact or contiguous match (supports polyphones at every position)
    for start in range(n - m + 1):
        ok = True
        for j in range(m):
            if tok[j] not in sets[start + j]:
                ok = False
                break
        if ok:
            if start == 0 and m == n:
                return 95
            if start == 0:
                return 78
            return 62

    # 2. Ordered subsequence match for tokens of length >= 2 (e.g. 'jlc' or 'wsm')
    if m >= 2:
        ti = 0
        for s in sets:
            if tok[ti] in s:
                ti += 1
                if ti == m:
                    return 42

    return 0
