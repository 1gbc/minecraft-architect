"""Locate short passages in the local architecture library without third-party packages."""

import argparse
import re
import sys
import unicodedata
from pathlib import Path

LIBRARY = Path(__file__).resolve().parents[1] / "references"
IGNORE = {"architecture", "toolkit", "photography"}
# Terms are alternative entry points for search, not assertions of historical equivalence.
ALIASES = {
    "bauhaus": "包豪斯",
    "gothic": "哥特",
    "brutalism": "粗野主义",
    "romanesque": "罗曼式",
    "machiya": "町家",
    "minka": "民居",
    "hanok": "韩屋",
    "shophouse": "店屋",
    "iwan": "伊旺",
    "postmodernism": "后现代",
    "modernism": "现代主义",
    "baroque": "巴洛克",
    "rococo": "洛可可",
    "neoclassical": "新古典",
    "persian": "伊朗",
    "mughal": "莫卧儿",
    "raumplan": "错层",
    "artdeco": "装饰艺术",
    "artnouveau": "新艺术",
    "中式": "中国",
    "江南": "苏州",
    "韩式": "韩屋",
    "日式": "日本",
    "英式": "英国",
    "日照": "采光",
    "锯齿屋面": "锯齿顶",
    "尖拱": "尖券",
    "马蹄券": "马蹄拱",
    "castle": "城堡",
    "keep": "城堡",
    "stepwell": "阶井",
    "caravanserai": "驿馆",
    "andes": "安第斯",
    "tower": "高塔",
    "granary": "粮仓",
    "farmstead": "农庄",
    "dogleg": "折返梯",
    "谷仓": "粮仓",
    "存储": "储物",
    "要塞": "城堡",
    "阶梯井": "阶井",
    "城门": "门楼",
    "京町家": "町家",
    "京都町家": "町家",
    "日式塔": "五重塔",
    "唐风": "唐代",
    "折返梯": "折返楼梯",
    "折返楼梯": "折返梯",
    "塔楼": "高塔",
    "斗栱": "斗拱",
    "斗拱": "斗栱",
    "东罗马": "拜占庭",
    "steampunk": "蒸汽朋克",
    "cyberpunk": "赛博朋克",
    "minimalism": "极简主义",
    "victorian": "维多利亚",
    "dougong": "斗拱",
    "karesansui": "枯山水",
    "serambi": "前廊",
    "venice": "威尼斯",
    "byzantine": "拜占庭",
    "renaissance": "文艺复兴",
    "constructivism": "构成主义",
    "metabolism": "新陈代谢派",
    "internationalstyle": "国际式",
    "organicarchitecture": "有机建筑",
    "hightech": "高技派",
    "deconstructivism": "解构",
    "siheyuan": "四合院",
    "tulou": "土楼",
    "architectureatlas": "世界建筑展",
    "atlas": "世界建筑展",
    "paris": "巴黎",
    "eiffeltower": "埃菲尔铁塔",
    "louvre": "卢浮宫",
    "arcdetriomphe": "凯旋门",
    "toweroflondon": "伦敦塔",
    "palaceofwestminster": "威斯敏斯特宫",
    "koelnerdom": "科隆大教堂",
    "kölnerdom": "科隆大教堂",
    "colognecathedral": "科隆大教堂",
    "notredame": "圣母院",
    "notredame2019": "灾后对照",
    "圣母院2019": "灾后对照",
    "duomomilano": "米兰大教堂",
    "notre-dame": "圣母院",
    "duomodimilano": "米兰大教堂",
    "sensoji": "浅草寺",
    "kuonji": "久远寺",
    "fushimiinari": "伏见稻荷",
    "templeofheaven": "天坛",
    "forbiddencity": "故宫",
    "紫禁城": "故宫",
    "kremlin": "克里姆林宫",
    "moscowkremlin": "克里姆林宫",
    "redsquare": "红场",
    "stbasil": "圣瓦西里",
    "圣巴西尔": "圣瓦西里",
    "gum": "古姆商场",
    "santamariadelfiore": "圣母百花大教堂",
    "sanpietro": "圣彼得大教堂",
    "vittoriano": "维托里亚诺",
    "reggiadicaserta": "卡塞塔王宫",
    "colosseum": "斗兽场",
    "colosseo": "斗兽场",
    "卡萨塔": "卡塞塔",
    "uscapitol": "国会大厦",
    "whitehouse": "白宫",
    "washingtonmonument": "华盛顿纪念碑",
    "reflectingpool": "林肯倒影池",
    "lincolnmemorial": "林肯纪念堂",
    "pentagon": "五角大楼",
    "haussmann": "奥斯曼式",
    "艾菲尔": "埃菲尔",
    "tp": "传送",
    "口字形": "口字型",
    "回字型": "口字型",
    "艾菲尔铁塔": "埃菲尔铁塔",
    "圣巴西尔大教堂": "圣瓦西里大教堂",
    "卡萨塔王宫": "卡塞塔王宫",
    "卡塞塔皇宫": "卡塞塔王宫",
    "踏板": "压力板",
    "断路": "断头路",
    "白边": "路缘",
    "路沿": "路缘",
    "踩错板": "压力板",
    "口字": "口字型",
}
MAX_ALIAS_LENGTH = max(map(len, ALIASES))


def plain(s):
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    return " ".join(re.sub(r"[*#`|>]", " ", s).split())


def compact(s):
    return "".join(unicodedata.normalize("NFKC", s).casefold().split())


def passages(path):
    title, section, block, first, code = "", "", [], 0, False
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    for i, line in enumerate([*lines, "## "], 1):
        if line.startswith("```"):
            code = not code
            continue
        if code or not line.strip() or re.match(r"^[\s|:-]+$", line):
            continue
        if line.startswith("#"):
            if block:
                yield path.name, first, title, section, block
            if line.startswith("# "):
                title, section = plain(line), ""
            else:
                section = plain(line)
            first, block = i, []
        else:
            block.append((i, plain(line)))


def query_words(terms):
    """Keep multiword aliases together even when followed by a component name."""
    parts = [compact(w) for w in terms if w.strip()]
    words = []
    i = 0
    while i < len(parts):
        # For example, "Kölner Dom 塔梯" is one place and one component.
        word = parts[i]
        end = i + 1
        candidate = word
        for j in range(end, len(parts)):
            candidate += parts[j]
            if candidate in ALIASES:
                word, end = candidate, j + 1
            if len(candidate) >= MAX_ALIAS_LENGTH:
                break
        words.append(word)
        i = end
    return list(dict.fromkeys(words))


def find(terms, limit=6):
    words = query_words(terms)
    if not words:
        return []
    patterns = [tuple(dict.fromkeys((word, ALIASES.get(word, word)))) for word in words]
    results = []
    for path in sorted(LIBRARY.glob("*.md")):
        if path.stem in IGNORE:
            continue
        for filename, start, title, section, lines in passages(path):
            title_key, section_key = compact(title), compact(section)
            body = [(i, text, compact(text)) for i, text in lines]

            def quality(key):
                return sum(
                    4 if variants[0] in key else 3 if variants[-1] in key else 0
                    for variants in patterns
                )

            def matches(key):
                return sum(
                    any(value in key for value in variants) for variants in patterns
                )

            def priority(key):
                return tuple(any(x in key for x in pair) for pair in patterns)

            prefix = title_key + "\n" + section_key + "\n"
            # A table may contain unrelated cases. Do not combine separate rows into one hit.
            i, text, key = max(
                body,
                key=lambda r: (
                    matches(prefix + r[2]),
                    quality(r[2]),
                    quality(r[2][:28]),
                    priority(r[2]),
                ),
            )
            n = matches(prefix + key)
            if not n:
                continue
            if not quality(key):
                i, text = start, body[0][1]
            score = (
                n,
                priority(prefix + key),
                int(any(pair[0] in (section_key, title_key) for pair in patterns)),
                2 * quality(section_key) + quality(key) + quality(title_key),
                int(any(title_key.startswith(v) for pair in patterns for v in pair)),
                quality(key),
                quality(key[:28]),
            )
            where = [
                text.casefold().find(x)
                for pair in patterns
                for x in pair
                if x in text.casefold()
            ]
            left = max(0, min(where, default=0) - 26)
            snippet = (
                ("…" if left else "")
                + text[left : left + 108]
                + ("…" if len(text) > left + 108 else "")
            )
            results.append((score, filename, i, section or title, snippet))
    frequency = [sum(hit[0][1][i] for hit in results) for i in range(len(patterns))]

    def rank(row):
        count, matched, *weights = row[0]
        # A specific place or component is more informative than a ubiquitous word.
        rarity = sum(1 / n for hit, n in zip(matched, frequency, strict=True) if hit)
        return count, rarity, *weights

    return sorted(results, key=rank, reverse=True)[:limit]


def main():
    p = argparse.ArgumentParser(
        description="按地点、时期、流派或玩法在本地资料中定位段落。用空格分开关键词。"
    )
    p.add_argument("keywords", nargs="+", help="如 苏州 借景 或 北窗 夹层")
    p.add_argument("-n", "--limit", type=int, default=6, help="最多列出几节，默认 6")
    args = p.parse_args()
    if not 1 <= args.limit <= 30:
        p.error("数量需在 1 到 30 之间。")
    found = find(args.keywords, args.limit)
    if not found:
        print("没有匹配。可拆成较短的地名、年代、构件或用途，再查世界建筑索引。")
    for score, filename, i, section, st in found:
        print(f"references/{filename}:{i}  {section}  ·  匹配 {score[0]} 词\n  {st}")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
