"""Rebuild PureFount from locked upstream sources and independently checked readings."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from importlib.metadata import version
from math import isqrt
from pathlib import Path
import csv
import json
import re
import unicodedata
from zipfile import ZipFile

from opencc import OpenCC


ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / ".source-inputs"
REPORTS = INPUTS / "reports"
VERSION = "2.2.0"
OPENCC_VERSION = "0.1.7"
HAN = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U000323af]+")
PINYIN = re.compile(r"[a-z]+")
EXCLUDED = {"他妈的", "混蛋", "婊子", "草泥马", "混蛋地", "王八蛋", "仿徨失措", "干干翼翼", "兢兢干干"}
# In a word, these fragments have the stated reading in the specified context.
# Entries about a place and potentially ambiguous homographs use a longer key.
REVIEWED = {
    "音乐": "yin yue", "重庆": "chong qing", "银行": "yin hang", "厦门": "xia men",
    "番茄": "fan qie", "调控": "tiao kong", "西藏自治区": "xi zang zi zhi qu",
    "藏族": "zang zu", "薄荷": "bo he", "会计师": "kuai ji shi", "会计学": "kuai ji xue",
    "恐吓": "kong he", "喀什": "ka shi", "长江": "chang jiang", "长长的": "chang chang de",
    "忘不了": "wang bu liao", "单县": "shan xian", "铅山": "yan shan", "东阿县": "dong e xian",
    "落地灯": "luo di deng", "德配天地": "de pei tian di", "乾乾翼翼": "qian qian yi yi",
    "兢兢乾乾": "jing jing qian qian", "彷徨失措": "pang huang shi cuo",
    "查查": "cha cha", "用不着": "yong bu zhao", "希特勒": "xi te le",
    "泰勒": "tai le", "米勒": "mi le", "佛罗里达": "fo luo li da",
    "说来话长": "shuo lai hua chang", "长话短说": "chang hua duan shuo",
    "没完没了": "mei wan mei liao", "甲壳": "jia qiao", "包扎": "bao za",
    "看似": "kan si", "邮差": "you chai", "不省人事": "bu xing ren shi",
    "弹奏": "tan zou", "以牙还牙": "yi ya huan ya", "大都会": "da du hui",
    "曾祖父": "zeng zu fu", "长椅": "chang yi", "迫击炮": "pai ji pao",
    "着魔": "zhao mo", "言归正传": "yan gui zheng zhuan",
    "献血": "xian xue", "屏住": "bing zhu", "里弄": "li long",
    "漯河": "luo he", "长治": "chang zhi", "解数": "xie shu",
    "装模作样": "zhuang mu zuo yang", "加长": "jia chang", "着实": "zhuo shi",
    "身着": "shen zhuo", "交还": "jiao huan", "重塑": "chong su",
    "命令行": "ming ling hang", "差遣": "chai qian", "配给": "pei ji",
    "潦倒": "liao dao", "结扎": "jie za", "马尾": "ma wei", "寻思": "xun si",
    "昌都市": "chang du shi", "洪洞县": "hong tong xian",
    "六安": "lu an", "六安市": "lu an shi", "模具": "mu ju",
    "西藏": "xi zang",
}
# Individually checked conversational phrases, with independently chosen
# ranking floors so that sentence fragments stay usable without old weights.
CONVERSATIONAL = {
    "不知道": ("bu zhi dao", 65000),
    "知道了": ("zhi dao le", 42000),
    "怎么了": ("zen me le", 42000),
    "我不知道": ("wo bu zhi dao", 35000),
    "没问题": ("mei wen ti", 35000),
    "行了": ("xing le", 32000),
    "明白了": ("ming bai le", 32000),
    "谢谢你": ("xie xie ni", 32000),
    "等一下": ("deng yi xia", 32000),
    "不客气": ("bu ke qi", 28000),
    "什么事": ("shen me shi", 28000),
    "在哪里": ("zai na li", 28000),
    "我来了": ("wo lai le", 22000),
    "我来": ("wo lai", 22000),
    "饿了": ("e le", 18000),
    "困了": ("kun le", 18000),
    "我饿了": ("wo e le", 18000),
    "我困了": ("wo kun le", 18000),
    "我们一起": ("wo men yi qi", 18000),
    "一起去": ("yi qi qu", 18000),
    "我明白了": ("wo ming bai le", 18000),
    "我是一个": ("wo shi yi ge", 18000),
    "去吃饭": ("qu chi fan", 16000),
    "我渴了": ("wo ke le", 16000),
    "辛苦了": ("xin ku le", 16000),
    "一会儿见": ("yi hui er jian", 16000),
    "不用谢": ("bu yong xie", 16000),
    "等会儿": ("deng hui er", 16000),
    "我饿": ("wo e", 12000),
    "在路上": ("zai lu shang", 12000),
    "我到了": ("wo dao le", 12000),
    "早点睡": ("zao dian shui", 12000),
    "渴了": ("ke le", 12000),
    "下午好": ("xia wu hao", 8000),
    "发微信": ("fa wei xin", 7000),
    "今天星期几": ("jin tian xing qi ji", 6000),
    "回消息": ("hui xiao xi", 6000),
    "拿快递": ("na kuai di", 6000),
    "点外卖": ("dian wai mai", 6000),
    "快递员": ("kuai di yuan", 5000),
    "星期几": ("xing qi ji", 5000),
    "短视频": ("duan shi pin", 5000),
    "充电宝": ("chong dian bao", 4000),
    "外卖员": ("wai mai yuan", 4000),
    "寄快递": ("ji kuai di", 4000),
    "一下儿": ("yi xia er", 4000),
    "有一些": ("you yi xie", 4000),
    "请坐": ("qing zuo", 4000),
    "网约车": ("wang yue che", 3500),
    "不一定": ("bu yi ding", 3500),
    "手机壳": ("shou ji ke", 3000),
    "收货地址": ("shou huo di zhi", 3000),
    "有一点儿": ("you yi dian er", 2500),
    "有空儿": ("you kong er", 2500),
    "笑话儿": ("xiao hua er", 2200),
    "能不能": ("neng bu neng", 1800),
    "名牌儿": ("ming pai er", 900),
    "有劲儿": ("you jin er", 900),
    "系领带": ("ji ling dai", 900),
    "胡同儿": ("hu tong er", 800),
}
PLACE_NAMES = {
    "三沙": "san sha", "三沙市": "san sha shi", "山南市": "shan nan shi",
    "昌都市": "chang du shi", "林芝市": "lin zhi shi", "海东市": "hai dong shi",
    "襄阳市": "xiang yang shi", "那曲市": "na qu shi",
    "果洛藏族自治州": "guo luo zang zu zi zhi zhou",
    "海北藏族自治州": "hai bei zang zu zi zhi zhou",
    "海南藏族自治州": "hai nan zang zu zi zhi zhou",
    "海西蒙古族藏族自治州": "hai xi meng gu zu zang zu zi zhi zhou",
    "玉树藏族自治州": "yu shu zang zu zi zhi zhou",
    "甘南藏族自治州": "gan nan zang zu zi zhi zhou",
    "甘孜藏族自治州": "gan zi zang zu zi zhi zhou",
    "迪庆藏族自治州": "di qing zang zu zi zhi zhou",
    "阿坝藏族羌族自治州": "a ba zang zu qiang zu zi zhi zhou",
    "黄南藏族自治州": "huang nan zang zu zi zhi zhou",
    "临夏回族自治州": "lin xia hui zu zi zhi zhou",
    "伊犁哈萨克自治州": "yi li ha sa ke zi zhi zhou",
    "凉山彝族自治州": "liang shan yi zu zi zhi zhou",
    "大理白族自治州": "da li bai zu zi zhi zhou",
    "延边朝鲜族自治州": "yan bian chao xian zu zi zhi zhou",
    "西双版纳傣族自治州": "xi shuang ban na dai zu zi zhi zhou",
    "省直辖县级行政区划": "sheng zhi xia xian ji xing zheng qu hua",
    "自治区直辖县级行政区划": "zi zhi qu zhi xia xian ji xing zheng qu hua",
}
UMLAUT = {"lue": "lve", "nue": "nve"}
ABUSIVE = re.compile(
    r"草泥[马馬]|傻[逼屄]|[操肏艹]你[妈媽]|[干幹]你[妈媽]|"
    r"他[妈媽]的|[妈媽]逼|婊子|狗日的|王八蛋|混蛋|去死吧|死全家"
)
CONVENTIONAL = {
    ("定", "deng"): "ding", ("帝", "de"): "di", ("弟", "de"): "di",
    ("递", "de"): "di", ("第", "de"): "di", ("蒂", "de"): "di",
}


def plain_reading(spelling):
    letters = unicodedata.normalize("NFD", spelling).replace("u\u0308", "v")
    return "".join(c for c in letters if not unicodedata.combining(c))


def load_characters(path):
    out = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        m = re.match(r"^U\+([0-9A-F]+):\s*([^\s#]+)", line)
        if not m:
            continue
        char = chr(int(m[1], 16))
        readings = tuple(
            spelling for value in m[2].split(",")
            if PINYIN.fullmatch(spelling := plain_reading(value))
        )
        if readings:
            out[char] = readings
    return out


def verify_inputs():
    sources = json.loads((ROOT / "sources.lock.json").read_text(encoding="utf-8"))
    for path, meta in sources.items():
        body = (INPUTS / path).read_bytes()
        assert len(body) == meta["bytes"] and sha256(body).hexdigest() == meta["sha256"], path


def write_dictionary(name, entries, check):
    header = (
        "# Rime dictionary maintained by PureFount\n"
        "# Attribution: https://github.com/CyberX0725/PureFount/blob/main/THIRD_PARTY_NOTICES.md\n"
        f"name: {name}\nversion: \"{VERSION}\"\nsort: by_weight\n"
        "use_preset_vocabulary: false\n...\n"
    )
    records = sorted(entries.items(), key=lambda item: (-item[1], item[0]))
    path = ROOT / f"{name}.dict.yaml"
    output = header + "".join(
        f"{word}\t{spelling}\t{weight}\n" for (word, spelling), weight in records
    )
    if check:
        if path.read_bytes() != output.encode("utf-8"):
            raise SystemExit(f"{path.name} does not match the pinned build")
    else:
        path.write_text(output, encoding="utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare without replacing the dictionaries")
    args = parser.parse_args()
    if version("opencc-python-reimplemented") != OPENCC_VERSION:
        parser.error(f"Install opencc-python-reimplemented=={OPENCC_VERSION}")
    verify_inputs()
    REPORTS.mkdir(parents=True, exist_ok=True)
    standard = load_characters(INPUTS / "pinyin/kMandarin_8105.txt")
    assert len(standard) == 8105
    chars = load_characters(INPUTS / "pinyin/kMandarin.txt")
    chars.update(standard)
    s2t = OpenCC("s2t").convert
    t2s = OpenCC("t2s").convert
    word_sources = defaultdict(dict)
    exact = defaultdict(dict)

    def add(word, weight, source, spelling=None):
        if not HAN.fullmatch(word) or len(word) > 40 or weight <= 0:
            return
        word = t2s(word) if len(word) > 1 else word
        if word in EXCLUDED or ABUSIVE.search(word):
            return
        weights = word_sources[word]
        weights[source] = max(weight, weights.get(source, 0))
        if spelling and len(spelling.split()) == len(word) and all(PINYIN.fullmatch(p) for p in spelling.split()):
            spelling = " ".join(UMLAUT.get(part,part) for part in spelling.split())
            variants = exact[word]
            prior = variants.get(spelling)
            if prior is None or weight > prior[0]:
                variants[spelling] = (weight, source)

    for char in chars:
        add(char, 1, "pinyin-data")

    for line in (INPUTS / "aosp/jni/data/rawdict_utf16_65105_freq.txt").read_text(encoding="utf-16").splitlines():
        cols = line.split()
        if len(cols) >= 4:
            word, frequency = cols[:2]
            add(word, max(1, int(float(frequency))), "AOSP", " ".join(cols[3:]))

    with ZipFile(INPUTS / "subtlex/Files_S1.zip") as archive:
        for filename, multiplier in [("SUBTLEX-CH-WF", 6), ("SUBTLEX-CH-CHR", 4)]:
            for line in archive.read(filename).decode("gb18030").splitlines()[3:]:
                row = line.split("\t")
                if len(row) > 1 and row[1].isdigit():
                    add(row[0], int(row[1]) * multiplier, filename)

    for line in (INPUTS / "jieba/jieba/dict.txt").read_text(encoding="utf-8").splitlines():
        cols = line.split()
        if len(cols) >= 2 and cols[1].isdigit() and int(cols[1]) > 2:
            add(cols[0], int(cols[1]), "jieba")

    for file in sorted((INPUTS / "thuocl/data").glob("*.txt")):
        for line in file.read_text(encoding="utf-8-sig").splitlines():
            cols = line.split()
            if len(cols) >= 2 and cols[1].isdigit() and int(cols[1]) > 0:
                add(cols[0], max(1, isqrt(int(cols[1]))), file.stem)

    for file in sorted((INPUTS / "aime/feeds").glob("*.txt")):
        for line in file.read_text(encoding="utf-8-sig").splitlines():
            if line.startswith("#"):
                continue
            cols = line.split("\t")
            if len(cols) == 3 and cols[2].isdigit():
                add(cols[0], int(cols[2]) * 24, file.stem, cols[1])

    # Exact checked readings also disambiguate known constituents in longer words.
    reviewed = {word: spelling.split() for word, spelling in REVIEWED.items()}
    for word, (spelling, weight) in CONVERSATIONAL.items():
        add(word, weight, "reviewed conversational", spelling)
        exact[word] = {spelling: (weight, "reviewed conversational")}
    for word, spelling in PLACE_NAMES.items():
        add(word, 650, "reviewed administrative name", spelling)
        exact[word] = {spelling: (650, "reviewed administrative name")}
    exact["流血"] = {"liu xue": (8000, "reviewed"), "liu xie": (7000, "reviewed")}
    for word, spelling in reviewed.items():
        if word not in word_sources:
            add(word, 25, "reviewed")
        if word in word_sources:
            exact[word] = {" ".join(spelling): (max(word_sources[word].values()), "reviewed")}

    best = {word: max(readings, key=lambda r: readings[r][0]).split() for word,readings in exact.items()}
    if best:
        longest = min(8, max(map(len,best)))
    else:
        longest = 1

    def fallback(word):
        result, offset = [], 0
        while offset < len(word):
            stop = min(len(word),offset+longest)
            while stop > offset+1 and word[offset:stop] not in best:
                stop -= 1
            if stop > offset+1:
                result.extend(best[word[offset:stop]])
            elif word[offset] in chars:
                result.append(chars[word[offset]][0])
            elif word[offset] in best:
                result.extend(best[word[offset]])
            else:
                return None
            offset = stop
        return result

    # Terms that change readings depending on context are matched as whole words.
    use_in_phrases = {"音乐", "银行", "厦门", "番茄", "调控", "西藏自治区", "藏族",
                      "薄荷", "会计师", "会计学", "恐吓", "喀什", "长江", "铅山", "东阿县",
                      "重庆", "佛罗里达", "昌都市", "长治", "漯河", "命令行", "西藏", "六安市"}
    phrase_rules = [(word, reviewed[word]) for word in sorted(use_in_phrases,key=lambda w: (-len(w),w))]
    simplified, traditional = {}, {}
    modes = Counter()
    skipped = []
    with (REPORTS / "词条来源.tsv").open("w",encoding="utf-8-sig",newline="") as handle:
        proven = csv.writer(handle,delimiter="\t")
        proven.writerow(["词条","拼音","权重","词条和词频来源","注音来源"])
        for word,scores in word_sources.items():
            main_weight=max(scores.values())
            if len(word)==1 and word in chars:
                raw_variants={p:(main_weight if i==0 else max(1,main_weight//10),"pinyin-data") for i,p in enumerate(chars[word])}
                for reading,meta in exact[word].items():
                    raw_variants.setdefault(reading,meta)
            elif word in exact:
                raw_variants={reading:(main_weight if reading==" ".join(best[word]) else max(1,main_weight//10),source)
                              for reading,(_,source) in exact[word].items()}
            else:
                parts=fallback(word)
                if parts is None:
                    skipped.append(word)
                    continue
                raw_variants={" ".join(parts):(main_weight,"AOSP/单字推导")}
            for spelling,(weight,origin) in raw_variants.items():
                parts = spelling.split()
                assert len(parts) == len(word)
                for fragment,replacement in phrase_rules:
                    if fragment in {"重庆", "长治", "西藏"}:
                        matches = re.finditer("^" + fragment, word)
                    else:
                        matches = re.finditer(fragment, word)
                    for match in matches:
                        if parts[match.start():match.end()] != replacement:
                            parts[match.start():match.end()] = replacement
                            origin += "+reviewed"
                parts = [CONVENTIONAL.get((c,p),UMLAUT.get(p,p)) for c,p in zip(word,parts)]
                key=(word," ".join(parts))
                if weight <= simplified.get(key,0):
                    continue
                simplified[key]=weight
                trad_word = s2t(word)
                if len(trad_word)!=len(word):
                    raise ValueError(f"OpenCC conversion changes syllable alignment: {word}")
                tkey=(trad_word,key[1])
                traditional[tkey]=max(weight,traditional.get(tkey,0))
                proven.writerow([*key,weight,"; ".join(sorted(scores)),origin])
                modes[origin]+=1

    assert standard.keys() <= {word for word,_ in simplified}
    write_dictionary("purefount", simplified, args.check)
    write_dictionary("purefount_traditional", traditional, args.check)
    coverage=dict(simplified_rows=len(simplified),traditional_rows=len(traditional),
                  source_words=len(word_sources),unsupported_words=len(skipped),
                  generated_readings=modes,standard_simplified_characters=len(standard))
    (REPORTS / "未收录词条.txt").write_text("\n".join(sorted(skipped))+"\n",encoding="utf-8")
    (REPORTS / "重建统计.json").write_text(json.dumps(coverage,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(coverage,ensure_ascii=False))


if __name__=="__main__":
    main()
