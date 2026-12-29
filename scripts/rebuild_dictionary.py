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
VERSION = "2.2.1"
OPENCC_VERSION = "0.1.7"
HAN = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U000323af]+")
PINYIN = re.compile(r"[a-z]+")
EXCLUDED = {
    "对薄公堂",
    "他妈的", "混蛋", "婊子", "草泥马", "混蛋地", "王八蛋",
    "仿徨失措", "干干翼翼", "兢兢干干", "夏门市",
    "尢溪", "尢溪县",
    # Match standalone expressions so that names and ordinary compounds survive.
    "傻瓜", "贱人", "蠢货", "滚蛋", "狗屎", "我操", "傻帽儿",
    "狗屎堆", "傻瓜蛋", "卧槽", "尼玛", "狗屎运",
}
# Preserve the characters used for the musical note and the trigram.
STANDARD_FORMS = {
    "含商咀征": "含商咀徵", "含宫咀征": "含宫咀徵",
    "旋干转坤": "旋乾转坤", "干坤": "乾坤", "扭转干坤": "扭转乾坤",
    "整顿干坤": "整顿乾坤", "旋转干坤": "旋转乾坤", "颠倒干坤": "颠倒乾坤",
    "了望": "瞭望", "了望台": "瞭望台", "了望塔": "瞭望塔", "了望所": "瞭望所",
}
# Only normalize whole words. 抱着书 and 著书立说 have different readings.
ZHU_SPELLINGS = set("""
    专着 以微知着 仰屋着书 劣迹昭着 卓着 原着 原着者 声誉卓着 巨着 彰明较着
    恶迹昭着 所着 拙着 昭着 显着 显着性 深切着明 深切着白 着书立说 着作
    着作人 着作权 着作等身 着名 着名人物 着录 着称 着者 着述 睹着知微
    经典着作 臭名昭着 见微知着 遗着 鸿篇巨着 信誉卓着 成效卓着 笔名着作 皇皇巨着
""".split())
# OpenCC s2t preserves 着 in some expressions. Use the checked traditional
# spelling in both source normalization and traditional dictionary output.
TRADITIONAL_FORMS = {
    "尤溪县": "尤溪縣",
    "向着": "向著", "凭着": "憑著", "挨着": "挨著", "有着": "有著",
    "朝着": "朝著", "本着": "本著", "沉着": "沉著", "沿着": "沿著",
    "用不着": "用不著", "用得着": "用得著", "当着": "當著", "睡着": "睡著",
    "背着": "背著", "着力": "著力", "着急": "著急", "着想": "著想",
    "着手": "著手", "着火": "著火", "着眼": "著眼", "着落": "著落",
    "着重": "著重", "随着": "隨著", "顺着": "順著", "闹着玩儿": "鬧著玩兒",
    "意味着": "意味著", "穿着": "穿著", "紧接着": "緊接著",
    "着实": "著實", "着迷": "著迷", "着数": "著數",
    "点着": "點著", "引着": "引著", "着地": "著地", "黏着": "黏著",
}
TRADITIONAL_READING_FORMS = {
    # These historical characters are distinct from 廠, 聽 and 離.
    ("厂", "han"): "厂",
    ("厂", "an"): "厂",
    ("听", "yin"): "听",
    ("离", "chi"): "离",
    ("适", "kuo"): "适",
    ("李适", "li kuo"): "李适",
    ("宗李适", "zong li kuo"): "宗李适",
    ("广", "an"): "广",
    ("广", "yan"): "广",
    ("发卡", "fa ka"): "發卡",
    ("发卡", "fa qia"): "髮卡",
}
TRADITIONAL_ALIASES = {
    ("着", "zhe"): "着",
    ("着", "zhao"): "着",
    ("着", "zhuo"): "着",
    ("效仿", "xiao fang"): "傚仿",
    ("马后炮", "ma hou pao"): "馬後砲",
    ("麻痹", "ma bi"): "麻痺",
}
# Documented readings missing from the locked character data.
ADDITIONAL_CHARACTER_READINGS = {
    "厂": "han",
    "听": "yin",
    "离": "chi",
    "女": "ru",
    "蚵": "e",
    "咳": "ka",
    # Secondary readings listed in the 通用规范汉字字典 pronunciation appendix.
    "无": "mo",
    "戌": "qu",
    "拾": "she",
    "南": "na",
    "洞": "tong",
    "涌": "chong",
    "祭": "zhai",
    "豸": "zhai",
    "沌": "zhuan",
    "宓": "fu",
    "饹": "ge",
    "莨": "liang",
    "戛": "ga",
    "阇": "she",
    "馇": "zha",
    "嘚": "dei",
    "膻": "dan",
    "镡": "tan",
    "浰": "li",
    "耏": "er",
    "虷": "gan",
    # These readings are attested in the current Unihan data.
    "尢": "wang",
    "酂": "zan",
    "堨": "e",
    "楪": "die",
    "圫": "tuo",
    "穜": "tong",
    "咇": "bi",
    "埫": "tang",
    "峿": "wu",
    "淜": "peng",
    "碈": "hun",
    # Less common readings retained alongside the corrected primary reading.
    "鲌": "ba",
    "阘": "da",
    "梣": "cen",
    "𬕂": "long",  # Simplified form of 篢
    "㕥": "yi",  # Variant of 以
    "㧱": "na",  # Variant of 拿
    "㼝": "wan",  # Variant of 碗
    "冣": "zui",  # Variant of 最; also read ju
    "劵": "quan",  # Variant of 券; also read juan as a variant of 倦
    "广": "yan",  # Historical character and radical
    "畂": "mu",  # Variant of 畝
    "㳒": "fa",  # Variant of 法
    "祇": "zhi",  # Only; distinct from qi, an earth deity
    "衖": "long",  # An alley; also read xiang
    "閤": "he",  # Variant of 闔; also read ge
    "摃": "gang",  # Historical form of 扛
}
# In a word, these fragments have the stated reading in the specified context.
# Entries about a place and potentially ambiguous homographs use a longer key.
# Whole-word readings for inferred entries only. A character can occur twice
# with different readings (e.g. 好善恶恶), so mixed cases go in REVIEWED.
INFERRED_READINGS = {
    ("降", "xiang"): """
        归降 诱降 降顺 乞降 伏虎降龙 拱手而降 求降 请降 降龙十八掌 降魔
        宋降臣 秦降卒 诱降战术
    """,
    ("称", "chen"): """
        称身 不相称 侔色揣称 称体裁衣 称体载衣 称家有无 称手 能不称官 铢两悉称 铢两相称
    """,
    ("都", "du"): """
        都统 韦都统 都统军 定都 丽都 通都大邑 都中纸贵 元大都 药都 燕都 都司 洪都
        丽都饭店 洪都航空 洪都鸡 定都于 定都在 李都司 都统海 京顺路丽都饭店
        洪都街道 锦江丽都 鹏欣丽都
    """,
    ("圈", "juan"): """
        羊圈 鸡圈 牛圈 圈肥 圈舍 垫圈 弹簧垫圈 标准型弹簧垫圈 皮垫圈
        羊圈胡同 羊圈头 羊圈头村
    """,
    ("柞", "zuo"): "柞蚕 一化性柞蚕 柞树 柞木 柞丝 柞丝绸 柞蚕饰腹寄蝇 宽甸满族自治县柞蚕场管理条例",
    ("的", "di"): "可的松 氢化可的松 醋酸氢化可的松 丁酸氢化可的松 醋酸可的松 醋酸可的松滴眼液",
    ("朝", "zhao"): "以夜继朝 夏虫朝菌 月夜花朝 花朝月夜 翠影红霞映朝日 阳崖射朝日",
    ("着", "zhuo"): "吸着 固着 穿红着绿 先我着鞭 枝附叶着 着人先鞭 鞭辟着里 黏皮着骨",
    ("著", "zhuo"): "头上著头 枝附叶著 水中著盐 画蛇著足 魂不著体",
    ("着", "zhao"): "妙着 说不着 棋输先着 百下百着 走为上着",
    ("著", "zhao"): "一鞭先著 棋输先著",
    ("卜", "bu"): """
        问卜 求神问卜 卜夜卜昼 唯邻是卜 移日卜夜 吉卜赛 吉卜林 吉卜利 易卜
        阿卜杜 阿卜杜勒 阿卜杜尔 阿卜德 卜拉 卜拉姆 卜拉希米 卜拉欣 伊卜拉欣
        卜学亮 卜从善 李卜克 老卜 卜一卦 卜世仁 卜祥志 卜者 卜尼法 卜万苍
        凶吉难卜 卜凤波 卜将军 卜弥格 卜祝及 卜算 卜职司 卜问吉 吉凶难卜
        握粟出卜 李卜克内 李卜克内西 胜败可卜 贞卜文字 都卜勒 龟卜 近乎卜祝之间
        欲与元八卜邻先有是赠
    """,
    ("脯", "fu"): """
        苹果脯 梨脯 桃脯 杏脯 阳高杏脯 轻糖杏脯 脯氨酸 羟脯氨酸 聚脯氨酸 脯氨
        明溪肉脯干 黄金香肉脯 肉脯 束蒲为脯 玄酒瓠脯 肉山脯林 脯干
        沽酒市脯不食 果汁煎肉脯 靖江牛肉脯
    """,
    ("伺", "si"): "伺服机构 伺服系统 面伺服",
    ("藏", "zang"): """
        地藏王 地藏庵 地藏寺 地藏经 川藏公路 后藏 新藏公路 蒙藏 川藏线 康藏路
        汉藏 卫藏 蒙藏同胞 蒙藏委员 蒙藏院 赴藏 青康藏高 大藏寺
    """,
    ("攒", "cuan"): """
        攒眉 攒盒 攒机 攒竹 攒竹穴 乱箭攒心 众毛攒裘 四马攒蹄 圆攒尖 攒三聚五
        攒三集五 攒射 攒拢 攒盒一品 攒眉苦脸 攒眉蹙额 攒锋聚镝 百虑攒心 花攒锦簇
        花攒锦聚 花簇锦攒 蚁拥蜂攒 蜂攒蚁聚 蜂攒蚁集 蝇攒蚁聚 蝇攒蚁附 遥看一处攒云树
    """,
    ("塞", "se"): """
        哽塞 抑塞磊落 拔本塞原 拔本塞源 挨山塞海 昭德塞违 荆棘塞途 蔽塞
        蔽明塞聪 蔽聪塞明 赭衣塞路 闭明塞聪 闭目塞耳 闭门塞户
    """,
    ("没", "mo"): "辱没 辱没门庭 抄没 击排冒没 头出头没 头没杯案 槁项没齿 没金饮羽 没齿 没齿无怨 赍志而没",
    ("劲", "jing"): """
        遒劲 雄劲 劲健 劲骨丰肌 强弓劲弩 殊功劲节 贞松劲柏 陵劲淬砺 高风劲节
        千磨万击还坚劲
    """,
    ("给", "ji"): "进给 取给 人足家给 仰给 利口捷给 呼不给吸 家给民足 日不暇给 进给量 饔飧不给",
    ("阿", "e"): """
        刚直不阿 法不阿贵 依阿取容 公正不阿 奉公不阿 方正不阿 柴立不阿
        阿世取容 阿世媚俗 阿世盗名 阿党比周 阿党相为 阿意取容 阿时趋俗
    """,
    ("行", "hang"): """
        武行 雁行 行东 行帮 一目五行 一目数行 七行俱下 九行八业 五行并下 儿女成行
        十行俱下 大行大市 当行本色 搀行夺市 树行子 泣数行下 秀出班行 排成行
        鱼尾雁行 鱼贯雁行 千官列雁行 踌躇而雁行
    """,
    ("行", "xing"): "一行作吏 改玉改行 行号卧泣 行号巷哭",
    ("诘", "jie"): "诘责 究诘 聱牙诘屈 聱牙诘曲 謷牙诘屈 诘屈聱牙 诘屈謷牙 诘曲聱牙 诘诎聱牙 诘难",
    ("重", "chong"): """
        重数 双足重茧 叠矩重规 坐不重席 居不重席 居不重茵 手足重茧 方寸万重 昏镜重明
        昏镜重磨 百舍重茧 百舍重趼 累屋重架 规重矩叠 迭矩重规 重光累洽 重圭叠组
        重手累足 重明继焰 重珪叠组 重纸累札 重葩累藻 重裀列鼎 重足一迹 重足屏息
        重足屏气 重足累息 重足而立 重迹屏气 重金袭汤 食不重味 食不重肉 行行重行行
        帘幕无重数
    """,
    ("重", "zhong"): "言重九鼎",
    ("薄", "bo"): """
        广种薄收 日薄西山 身单力薄 临深履薄 厚今薄古 功薄蝉翼 变贪厉薄 尖嘴薄舌
        履薄临深 帷薄不修 悉索薄赋 慕古薄今 才疏德薄 才薄智浅 才轻德薄 材薄质衰
        材轻德薄 浇薄 浇风薄俗 激薄停浇 短见薄识 绵力薄材 绵里薄材 色厉胆薄
        薄寒中人 薄物细故 薄葬 轻傜薄赋 门单户薄 高义薄云 世风浇薄
    """,
    ("调", "tiao"): """
        调治 调合 调经 蜜里调油 雨顺风调 品竹调丝 弄管调弦 瑟调琴弄 胶柱调瑟
        调丝品竹 调光 调唇弄舌 调墨弄笔 调息 调护 调朱傅粉
        调朱弄粉 调神畅情 调脂弄粉 调舌弄唇 调良稳泛 调风变俗 调风弄月
        调优 调压 调香 调漆设备 调测 调蓄
        性能调优 数据库调优 活血调经 养血调经 肝郁调经膏 油品调合 调光师
        调压井 调压器 调压室 调压阀 调合漆 调治法 调经至宝丸 调经促孕丸
        调经补血丸 调经止痛胶囊 调经活血片 调经益母片 调经益灵片 调经祛斑胶囊
    """,
    ("弹", "tan"): """
        以珠弹雀 击石弹丝 古调不弹 古调单弹 吹弹 吹弹得破 吹弹歌舞 吹竹弹丝
        品竹弹丝 弹丝品竹 弹冠振衣 弹冠结绶 弹剑作歌 弹斤估两 弹空说嘴 弹腿
        抨弹 明珠弹雀 贡禹弹冠 隋珠弹雀 随珠弹雀
    """,
    ("了", "liao"): """
        了悟 直接了当 一了百当 一死了之 不了而了 了不可见 了不长进 了无惧色
        了身脱命 了身达命 千了百了 千了百当 明白了当 百了千当 简切了当 简截了当 简捷了当
    """,
    ("恶", "wu"): """
        羞恶 众好众恶 好佚恶劳 恶居下流 恶湿居下 恶紫夺朱 爱生恶死 贪生恶死
        无羞恶之心 羞恶之心 是以君子恶居下流
    """,
    ("率", "shuai"): """
        督率 相率 大率 整躬率物 普天率土 正身率下 溥天率土 率以为常 率土同庆
        率土宅心 率土归心 率尔 率尔成章 率由旧则 率马以骥 百兽率舞 适情率意
    """,
    ("度", "duo"): """
        以己度人 度德量力 不可揆度 审己度人 度己以绳 揆情度理 揆理度情 揣时度力
        昼度夜思 称德度功 窥度 臆度 量力度德 鉴影度形
    """,
    ("乐", "yue"): """
        鼓乐 乐舞 打击乐 乐工 乐歌 西乐 管乐 乐毅 鼓乐齐鸣 鼓乐喧天 乐池 乐官
        乐户 靡靡之乐 鼓乐声 乐声 铜管乐 乐工舞 诸乐调 乐段 乐评 乐评人 乐评家 乐调 吹乐 室乐
        乐毅攻 乐毅则 乐毅卒 乐毅子 乐毅畏 乐毅离 于乐毅 封乐毅
    """,
    ("参", "shen"): """
        太子参 红参 参商 动如参商 参商之虞 参回斗转 参横斗转 参辰卯酉 参辰日月
        扪参历井 斗转参横 日月参辰 月落参横 刺参 海刺参 拳参 山参 岑参
        元参 生晒参 白参 洋参 猪婆参 干烧辽参 灰刺参 南沙参 野山参 仿刺参 华山参
        四叶参 婆罗门参 小红参 手参 珠子参 竹节参 蟹黄海参 长白参 黄刺参
        刺参科 洋参丸 牛手参 红参片 复方太子参颗粒 鹿茸洋参片 龙眼洋参饮
        复方太子参止咳益气散 复方手参益智胶囊 太子参无花果瘦肉汤 太子参百合田鸡汤
        岑参兄弟皆好奇 手参肾宝胶囊 扪参历井仰胁息 洋参保肺丸 洋参保肺胶囊
        洋参雪哈口服液 洋参雪耳炖燕窝 洋参龟灵口服液 虫草洋参胶囊 金刺参九正合剂 银杏洋参胶囊
    """,
    ("否", "pi"): """
        臧否人物 臧否 否去泰来 否往泰来 否极泰回 否极阳回 否终则泰 否终复泰
        泰来否往 泰来否极 泰极而否
    """,
    ("校", "jiao"): "校点 校注 校核 编校 审校 勘校 参校 犯而不校 黑马编校 校注妇人良方",
    ("省", "xing"): "人事不省 三省吾身 一日三省 深省 日省月修 日省月试 日省月课 昏迷不省 温凊定省 省墓 令人发深省",
    ("泊", "bo"): """
        靠泊 锚泊 东飘西泊 凤泊鸾漂 凤泊鸾飘 湾泊 澹泊寡欲 雁泊人户 鸾漂凤泊
        夜泊 门泊东吴万里船 夜泊秦淮近酒家 泊地 泊岸 泊松括号 泊松核 泊松比
        泊秦淮 澹泊明志 碇泊费 羁泊 夜泊牛渚怀古 家家门外泊舟航 旅泊穷清渭 移舟泊烟渚
    """,
    ("贾", "gu"): "巨贾 南贩北贾 多财善贾 良贾深藏 行贾 贾人 鸿商富贾",
}

REVIEWED = {
    "含商咀徵": "han shang ju zhi",
    "含宫咀徵": "han gong ju zhi",
    "旋乾转坤": "xuan qian zhuan kun",
    "整顿乾坤": "zheng dun qian kun",
    "瞭望塔": "liao wang ta",
    "瞭望所": "liao wang suo",
    "沈溺": "chen ni",
    "沈睡不醒": "chen shui bu xing",
    "沈鱼落雁": "chen yu luo yan",
    "沈淀": "chen dian",
    "沈淀出来": "chen dian chu lai",
    "沈淀物": "chen dian wu",
    "沈淀法": "chen dian fa",
    "好将沈醉酬佳节": "hao jiang chen zui chou jia jie",
    "未成沈醉意先融": "wei cheng chen zui yi xian rong",
    "粘皮带骨": "nian pi dai gu",
    "干么": "gan ma",
    "公合": "gong ge",
    "派司": "pa si",
    "择日子": "zhai ri zi",
    "拗不过": "niu bu guo",
    "重光": "chong guang",
    "冷颤": "leng zhan",
    "打冷颤": "da leng zhan",
    "寒颤": "han zhan",
    "咋呼": "zha hu",
    "咋咋呼呼": "zha zha hu hu",
    "核儿": "hu er",
    "煤核儿": "mei hu er",
    "便溺": "bian niao",
    "堡子": "bu zi",
    "图穷匕见": "tu qiong bi xian",
    "图穷匕首见": "tu qiong bi shou xian",
    "大伯子": "da bai zi",
    "仔密": "zi mi",
    "埋天怨地": "man tian yuan di",
    "爪尖儿": "zhua jian er",
    "大排长龙": "da pai chang long",
    "对称": "dui chen",
    "不对称性": "bu dui chen xing",
    "反对称性": "fan dui chen xing",
    "杜塞": "du se",
    "高句丽": "gao gou li",
    "高句丽王城": "gao gou li wang cheng",
    "大宛": "da yuan",
    "大宛国": "da yuan guo",
    "大宛马": "da yuan ma",
    "胡马大宛名": "hu ma da yuan ming",
    "登阵常骑大宛马": "deng zhen chang qi da yuan ma",
    "薄一波": "bo yi bo",
    "李重茂": "li chong mao",
    "宗李适": "zong li kuo",
    "柏柏尔": "bo bo er",
    "柏柏尔人": "bo bo er ren",
    "牛扒": "niu pa",
    "黑椒牛扒": "hei jiao niu pa",
    "茄汁牛扒": "qie zhi niu pa",
    "茄汁": "qie zhi",
    "蚵仔煎": "e zi jian",
    "蚵仔面线": "e zi mian xian",
    "粘虫": "nian chong",
    "小麦粘虫": "xiao mai nian chong",
    "谷粘虫": "gu nian chong",
    "巷弄": "xiang long",
    "金匮": "jin gui",
    "金匮要略": "jin gui yao lve",
    "金匮肾气丸": "jin gui shen qi wan",
    "石室金匮": "shi shi jin gui",
    "石缄金匮": "shi jian jin gui",
    "青龙金匮": "qing long jin gui",
    "嘁嘁喳喳": "qi qi cha cha",
    "一匙": "yi chi",
    "一匙之量": "yi chi zhi liang",
    "杓子": "shao zi",
    "饭匙": "fan chi",
    "羹匙": "geng chi",
    "药匙": "yao chi",
    "餐匙": "can chi",
    "大匙": "da chi",
    "小匙": "xiao chi",
    "匙子": "chi zi",
    "匙吻鲟": "chi wen xun",
    "匙状甲": "chi zhuang jia",
    "五匙": "wu chi",
    "十匙": "shi chi",
    "满匙": "man chi",
    "整匙": "zheng chi",
    "刮匙": "gua chi",
    "汞合金匙": "gong he jin chi",
    "一口两匙": "yi kou liang chi",
    "菰米新炊滑上匙": "gu mi xin chui hua shang chi",
    "一人口插几张匙": "yi ren kou cha ji zhang chi",
    "着紧": "zhao jin",
    "着劲儿": "zhuo jin er",
    "女神蛤": "nv shen ge",
    "厚薄规": "hou bo gui",
    "德莱塞": "de lai se",
    "四行程引擎": "si xing cheng yin qing",
    "一家之长": "yi jia zhi zhang",
    "根不固而求木之长": "gen bu gu er qiu mu zhi zhang",
    "斯堪的纳": "si kan di na",
    "实弹射击": "shi dan she ji",
    "仔仔细细": "zi zi xi xi",
    "可变长参数": "ke bian chang can shu",
    "古长堤": "gu chang di",
    "劲舞团": "jing wu tuan",
    "两肋": "liang lei",
    "长谷": "chang gu",
    "长明": "chang ming",
    "夜长": "ye chang",
    "南长街": "nan chang jie",
    "有所长": "you suo chang",
    "十四行": "shi si hang",
    "茅塞": "mao se",
    "都江": "du jiang",
    "伺服": "si fu",
    "削面": "xiao mian",
    "胳肢": "ga zhi",
    "乳臭": "ru xiu",
    "拉什莫尔": "la shi mo er",
    "不相称地": "bu xiang chen de",
    "吸着剂": "xi zhuo ji",
    "吸着物": "xi zhuo wu",
    "暖暖和和": "nuan nuan huo huo",
    "袅袅娜娜": "niao niao nuo nuo",
    "路卡诺夫": "lu ka nuo fu",
    "冷杉木": "leng shan mu",
    "黄杉木店": "huang shan mu dian",
    "黄杉木店村": "huang shan mu dian cun",
    "杉木河": "shan mu he",
    "东躲西藏": "dong duo xi cang",
    "断臂": "duan bi",
    "断臂山": "duan bi shan",
    "胳臂": "ge bei",
    "呢绒": "ni rong",
    "骠骑": "piao qi",
    "海参崴": "hai shen wei",
    "呜呜咽咽": "wu wu ye ye",
    "叽里呱啦": "ji li gua la",
    "刀削面": "dao xiao mian",
    "刀削": "dao xiao",
    "四角蛤蜊": "si jiao ge li",
    "说蛤蜊": "shuo ge li",
    "注水巷道": "zhu shui hang dao",
    "何必降魔调伏身": "he bi xiang mo tiao fu shen",
    "劲松": "jing song",
    "亏折": "kui she",
    "重装备": "zhong zhuang bei",
    "重装机兵": "zhong zhuang ji bing",
    "校短推长": "jiao duan tui chang",
    "校短量长": "jiao duan liang chang",
    "善善恶恶": "shan shan wu e",
    "好善恶恶": "hao shan wu e",
    "恶恶从短": "wu e cong duan",
    "晦盲否塞": "hui mang pi se",
    "月没参横": "yue mo shen heng",
    "朝三而暮四": "zhao san er mu si",
    "朝真暮伪何人辨": "zhao zhen mu wei he ren bian",
    # https://zhongguodiqing.cn/dmty/202012/t20201207_5229704.shtml
    "通什": "tong za",
    "通什市": "tong za shi",
    "朝如青丝暮成雪": "zhao ru qing si mu cheng xue",
    "朝暮": "zhao mu",
    "朝闻": "zhao wen",
    "算不了什": "suan bu liao shen",
    "东京都": "dong jing du",
    "彷佛": "fang fu",
    "雅鲁藏布": "ya lu zang bu",
    "鲁藏布": "lu zang bu",
    "帕隆藏布": "pa long zang bu",
    "易贡藏布": "yi gong zang bu",
    "深恶": "shen wu",
    "深恶痛疾": "shen wu tong ji",
    "畜产": "xu chan",
    "露头角": "lu tou jiao",
    "山重水复": "shan chong shui fu",
    "行伍": "hang wu",
    "七十二行": "qi shi er hang",
    "三十六行": "san shi liu hang",
    "诗行": "shi hang",
    "行款": "hang kuan",
    "佛头著粪": "fo tou zhuo fen",
    "朝发夕至": "zhao fa xi zhi",
    "朝发暮至": "zhao fa mu zhi",
    "朝不保暮": "zhao bu bao mu",
    "朝不及夕": "zhao bu ji xi",
    "朝不谋夕": "zhao bu mou xi",
    "朝闻夕死": "zhao wen xi si",
    "朝令暮改": "zhao ling mu gai",
    "夜长梦短": "ye chang meng duan",
    "家长里短": "jia chang li duan",
    "博采众长": "bo cai zhong chang",
    "各有所长": "ge you suo chang",
    "不着陆": "bu zhuo lu",
    "着着实实": "zhuo zhuo shi shi",
    "着丝点": "zhuo si dian",
    "着丝粒": "zhuo si li",
    "着丝基因": "zhuo si ji yin",
    "着儿": "zhao er",
    "着风": "zhao feng",
    "穿着者": "chuan zhuo zhe",
    "本行政区域": "ben xing zheng qu yu",
    "人行天桥": "ren xing tian qiao",
    "规划人行天桥": "gui hua ren xing tian qiao",
    "外行星": "wai xing xing",
    "内行星": "nei xing xing",
    "任我行": "ren wo xing",
    "复行数十步": "fu xing shu shi bu",
    "兵车行": "bing che xing",
    "结伴同行": "jie ban tong xing",
    "同行者": "tong xing zhe",
    "戍鼓断人行": "shu gu duan ren xing",
    "人行明镜中": "ren xing ming jing zhong",
    "我行殊未已": "wo xing shu wei yi",
    "我行畏人知": "wo xing wei ren zhi",
    "一刹": "yi cha",
    "大都城": "da du cheng",
    "长调": "chang diao",
    "长吁望青云": "chang xu wang qing yun",
    "长吁短气": "chang xu duan qi",
    "婚姻登记工作暂行规范": "hun yin deng ji gong zuo zan xing gui fan",
    "对外贸易壁垒调查暂行规则": "dui wai mao yi bi lei diao cha zan xing gui ze",
    "反倾销退税暂行规则": "fan qing xiao tui shui zan xing gui ze",
    "农村商业银行管理暂行规定": "nong cun shang ye yin hang guan li zan xing gui ding",
    "重檐": "chong yan",
    "九重": "jiu chong",
    "重唱": "chong chang",
    "第一重": "di yi chong",
    "第二重": "di er chong",
    "重绘": "chong hui",
    "重用性": "chong yong xing",
    "重定义": "chong ding yi",
    "重传": "chong chuan",
    "重定位": "chong ding wei",
    "代码重用": "dai ma chong yong",
    "可重入": "ke chong ru",
    "重见": "chong jian",
    "重用机制": "chong yong ji zhi",
    "重采样": "chong cai yang",
    "自动重连": "zi dong chong lian",
    "重登": "chong deng",
    "可重入函数": "ke chong ru han shu",
    "重入锁": "chong ru suo",
    "重放攻击": "chong fang gong ji",
    "重出": "chong chu",
    "八重": "ba chong",
    "重签名": "chong qian ming",
    "重配置": "chong pei zhi",
    "动态重定位": "dong tai chong ding wei",
    "重熔": "chong rong",
    "四重": "si chong",
    "五重": "wu chong",
    "重山": "chong shan",
    "重上井冈山": "chong shang jing gang shan",
    "静态重定位": "jing tai chong ding wei",
    "七重": "qi chong",
    "重接": "chong jie",
    "重睑": "chong jian",
    "九重天": "jiu chong tian",
    "重睑术": "chong jian shu",
    "第三重": "di san chong",
    "重办": "chong ban",
    "重吸收": "chong xi shou",
    "重言式": "chong yan shi",
    "重定时": "chong ding shi",
    "程序重定位": "cheng xu chong ding wei",
    "重定义数组": "chong ding yi shu zu",
    "七重唱": "qi chong chang",
    "六重唱": "liu chong chang",
    "十二重": "shi er chong",
    "十重": "shi chong",
    "四重唱": "si chong chang",
    "第五重": "di wu chong",
    "第四重": "di si chong",
    "重三叠四": "chong san die si",
    "重三迭四": "chong san die si",
    "重上": "chong shang",
    "重作": "chong zuo",
    "重作冯妇": "chong zuo feng fu",
    "重入": "chong ru",
    "重兴旗鼓": "chong xing qi gu",
    "重刷": "chong shua",
    "重叙旧好": "chong xu jiu hao",
    "重号": "chong hao",
    "重圆": "chong yuan",
    "重垣叠锁": "chong yuan die suo",
    "重垣迭锁": "chong yuan die suo",
    "重嫁": "chong jia",
    "重学": "chong xue",
    "重山复岭": "chong shan fu ling",
    "重山复水": "chong shan fu shui",
    "重山峻岭": "chong shan jun ling",
    "重岩叠嶂": "chong yan die zhang",
    "重峦叠𪩘": "chong luan die yan",
    "重峦复嶂": "chong luan fu zhang",
    "重峦迭𪩘": "chong luan die yan",
    "重床叠屋": "chong chuang die wu",
    "重床叠架": "chong chuang die jia",
    "重床迭屋": "chong chuang die wu",
    "重床迭架": "chong chuang die jia",
    "重归": "chong gui",
    "重录": "chong lu",
    "重抄": "chong chao",
    "重描": "chong miao",
    "重摄取": "chong she qu",
    "重放": "chong fang",
    "重施故技": "chong shi gu ji",
    "重游": "chong you",
    "重游旧地": "chong you jiu di",
    "重熙累叶": "chong xi lei ye",
    "重熙累盛": "chong xi lei sheng",
    "重理旧业": "chong li jiu ye",
    "重画": "chong hua",
    "重编目": "chong bian mu",
    "重编页码": "chong bian ye ma",
    "重考": "chong kao",
    "重考生": "chong kao sheng",
    "重见光明": "chong jian guang ming",
    "重规叠矩": "chong gui die ju",
    "重规沓矩": "chong gui ta ju",
    "责重山岳": "ze zhong shan yue",
    "沓冈复岭": "ta gang fu ling",
    "沓杂": "ta za",
    "沓来踵至": "ta lai zhong zhi",
    "沓至": "ta zhi",
    "纷沓": "fen ta",
    "飒沓如流星": "sa ta ru liu xing",
    "重规累矩": "chong gui lei ju",
    "重规袭矩": "chong gui xi ju",
    "重规迭矩": "chong gui die ju",
    "重选一次": "chong xuan yi ci",
    "重陷囹圄": "chong xian ling yu",
    "重湖叠𪩘清嘉": "chong hu die yan qing jia",
    "重睑成形术": "chong jian cheng xing shu",
    "重上君子堂": "chong shang jun zi tang",
    "重门深锁无寻处": "chong men shen suo wu xun chu",
    "稳稳重重": "wen wen zhong zhong",
    "重弹老调": "chong tan lao diao",
    "不重复随机数": "bu chong fu sui ji shu",
    "不重生男重生女": "bu zhong sheng nan zhong sheng nv",
    "改行为善": "gai xing wei shan",
    "改行迁善": "gai xing qian shan",
    "改行自新": "gai xing zi xin",
    "判工行为": "pan gong xing wei",
    "拌和": "ban huo",
    "和牌": "hu pai",
    "没奈何": "mo nai he",
    "没入": "mo ru",
    "没顶": "mo ding",
    "没世": "mo shi",
    "耙子": "pa zi",
    "模压": "mu ya",
    "模压机": "mu ya ji",
    "模压门": "mu ya men",
    "寒伧": "han chen",
    "重排": "chong pai",
    "秦都": "qin du",
    "三都": "san du",
    "葵涌": "kui chong",
    "两重": "liang chong",
    "长班": "chang ban",
    "刹时": "cha shi",
    "莎草": "suo cao",
    "骨殖": "gu shi",
    "薄瑞光": "bo rui guang",
    "龟裂": "jun lie",
    "模版": "mu ban",
    "纤纤": "xian xian",
    "吴堡": "wu bu",
    "魏都": "wei du",
    "长荣": "chang rong",
    "寻的": "xun di",
    "系泊": "ji bo",
    "重楼": "chong lou",
    "重码": "chong ma",
    "薄厚": "bo hou",
    "薄地": "bo di",
    "龙门刨": "long men bao",
    "薄烤饼": "bo kao bing",
    "塞勒姆": "sai le mu",
    "藤蔓": "teng wan",
    "文蛤": "wen ge",
    "蒙古红鲌": "meng gu hong bo",
    "青梢红鲌": "qing shao hong bo",
    "鼠蹊": "shu xi",
    "鸾飘凤泊": "luan piao feng bo",
    "霓裳": "ni chang",
    "从一重处断": "cong yi zhong chu duan",
    "多重": "duo chong",
    "露出": "lu chu",
    "劲爆": "jing bao",
    "埋怨": "man yuan",
    "脖颈": "bo geng",
    "吐谷浑": "tu yu hun",
    "还有": "hai you",
    "咱们": "zan men",
    "一模一样": "yi mu yi yang",
    "泄露": "xie lou",
    "怎么着": "zen me zhao",
    "说服": "shuo fu",
    "赚钱": "zhuan qian",
    "南无": "na mo",
    "得很": "de hen",
    "好似": "hao si",
    "给与": "ji yu",
    "给付": "ji fu",
    "露面": "lou mian",
    "咱俩": "zan lia",
    "供给": "gong ji",
    "补给": "bu ji",
    "仔猪": "zi zhu",
    "光纤": "guang xian",
    "相称": "xiang chen",
    "溃脓": "hui nong",
    "阻吓": "zu he",
    "龈炎": "yin yan",
    "鼎铛玉石": "ding cheng yu shi",
    "蓝额长脚地鸲": "lan e chang jiao di qu",
    "着恼": "zhuo nao",
    "系上": "ji shang",
    "腌臜": "a za",
    "薄田": "bo tian",
    "薄酬": "bo chou",
    "薄面": "bo mian",
    "藏象": "zang xiang",
    "蛤蚌": "ge bang",
    "蛤蛎": "ge li",
    "螵蛸": "piao xiao",
    "行员": "hang yuan",
    "行栈": "hang zhan",
    "衣单食薄": "yi dan shi bo",
    "裁度": "cai duo",
    "西门町": "xi men ding",
    "覃塘区": "qin tang qu",
    "誓死不降": "shi si bu xiang",
    "论长道短": "lun chang dao duan",
    "调准": "tiao zhun",
    "调嘴学舌": "tiao zui xue she",
    "调校": "tiao jiao",
    "调谑": "tiao xue",
    "调资": "tiao zi",
    "谷梁传": "gu liang zhuan",
    "豁拳": "hua quan",
    "贝克勒尔": "bei ke le er",
    "贫嘴薄舌": "pin zui bo she",
    "贲临": "bi lin",
    "贾祸": "gu huo",
    "轻口薄舌": "qing kou bo she",
    "轻嘴薄舌": "qing zui bo she",
    "较短絜长": "jiao duan xie chang",
    "较长絜短": "jiao chang xie duan",
    "重制": "chong zhi",
    "重映": "chong ying",
    "重样": "chong yang",
    "重睹天日": "chong du tian ri",
    "重茬": "chong cha",
    "重获": "chong huo",
    "重译": "chong yi",
    "重述": "chong shu",
    "重造": "chong zao",
    "金匮石室": "jin gui shi shi",
    "铜臭味": "tong xiu wei",
    "铣铁": "xian tie",
    "镐京": "hao jing",
    "长情": "chang qing",
    "长揖": "chang yi",
    "长柄": "chang bing",
    "长毛象": "chang mao xiang",
    "长洲区": "chang zhou qu",
    "长片": "chang pian",
    "长筒袜": "chang tong wa",
    "长逝": "chang shi",
    "长针": "chang zhen",
    "长钉": "chang ding",
    "长靴": "chang xue",
    "闭门塞窦": "bi men se dou",
    "阿堵物": "e du wu",
    "阿尔都塞": "a er du sai",
    "阿难": "e nan",
    "陂陀": "po tuo",
    "降妖": "xiang yao",
    "隔行": "ge hang",
    "雀盲眼": "qiao mang yan",
    "霍林郭勒": "huo lin guo le",
    "露富": "lou fu",
    "露苗": "lou miao",
    "露风": "lou feng",
    "靓妹": "liang mei",
    "飞短流长": "fei duan liu chang",
    "饶舌调唇": "rao she tiao chun",
    "饼铛": "bing cheng",
    "饿莩载道": "e piao zai dao",
    "饿莩遍野": "e piao bian ye",
    "鸟蛤": "niao ge",
    "失着": "shi zhao",
    "夹肢窝": "ga zhi wo",
    "奇函数": "ji han shu",
    "奠都": "dian du",
    "宏都拉斯": "hong du la si",
    "宕昌县": "tan chang xian",
    "家给人足": "jia ji ren zu",
    "将伯之助": "qiang bo zhi zhu",
    "尧都区": "yao du qu",
    "尺短寸长": "chi duan cun chang",
    "层出叠见": "ceng chu die xian",
    "层见叠出": "ceng xian die chu",
    "层见迭出": "ceng xian die chu",
    "屏退": "bing tui",
    "岗卡": "gang qia",
    "差派": "chai pai",
    "强似": "qiang si",
    "当行出色": "dang hang chu se",
    "得亏": "dei kui",
    "德薄能鲜": "de bo neng xian",
    "愚氓": "yu meng",
    "戎行": "rong hang",
    "扒高踩低": "pa gao cai di",
    "技俩": "ji liang",
    "折秤": "she cheng",
    "折耗": "she hao",
    "拣佛烧香": "jian fo shao xiang",
    "捋胳膊": "luo ge bo",
    "推度": "tui duo",
    "掺沙子": "chan sha zi",
    "提溜": "di liu",
    "攒聚": "cuan ju",
    "攒集": "cuan ji",
    "支差": "zhi chai",
    "料度": "liao duo",
    "日月重光": "ri yue chong guang",
    "日薄崦嵫": "ri bo yan zi",
    "昆都仑区": "kun du lun qu",
    "昏定晨省": "hun ding chen xing",
    "曾外祖父": "zeng wai zu fu",
    "曾孝谷": "zeng xiao gu",
    "术赤": "zhu chi",
    "朴硝": "po xiao",
    "柞栎": "zuo li",
    "格子呢": "ge zi ni",
    "梵刹": "fan cha",
    "槛花笼鹤": "jian hua long he",
    "槛车": "jian che",
    "殷都区": "yin du qu",
    "民乐县": "min le xian",
    "沦没": "lun mo",
    "泊船": "bo chuan",
    "泊车": "bo che",
    "泯没": "min mo",
    "活似": "huo si",
    "浮薄": "fu bo",
    "清风劲节": "qing feng jing jie",
    "牛轧糖": "niu ga tang",
    "猛省": "meng xing",
    "猪扒": "zhu pa",
    "率兽食人": "shuai shou shi ren",
    "率由旧章": "shuai you jiu zhang",
    "疙疸": "ge da",
    "疟子": "yao zi",
    "痛恶": "tong wu",
    "白鹄": "bai hu",
    "目下十行": "mu xia shi hang",
    "直捷了当": "zhi jie liao dang",
    "真率": "zhen shuai",
    "着忙": "zhao mang",
    "瞓觉": "fen jiao",
    "短中取长": "duan zhong qu chang",
    "禅位": "shan wei",
    "称多县": "chen duo xian",
    "称愿": "chen yuan",
    "窨井": "yin jing",
    "窨井盖": "yin jing gai",
    "笼鸟槛猿": "long niao jian yuan",
    "粮行": "liang hang",
    "红殷殷": "hong yan yan",
    "纸短情长": "zhi duan qing chang",
    "织田信长": "zhi tian xin chang",
    "翟志刚": "zhai zhi gang",
    "脖颈儿": "bo geng er",
    "脖颈子": "bo geng zi",
    "腹笥便便": "fu si pian pian",
    "舍车保帅": "she ju bao shuai",
    "苣荬菜": "qu mai cai",
    "药师佛": "yao shi fo",
    "莱佛士": "lai fo shi",
    "莲都区": "lian du qu",
    "落价": "lao jia",
    "落泊": "luo bo",
    "薄产": "bo chan",
    "薄待": "bo dai",
    "薄明": "bo ming",
    "薄晓": "bo xiao",
    "翟理斯": "zhai li si",
    "折本": "she ben",
    "曾参": "zeng shen",
    "枸橼": "ju yuan",
    "没没无闻": "mo mo wu wen",
    "绥棱": "sui ling",
    "豪商巨贾": "hao shang ju gu",
    "配称": "pei chen",
    "重结晶": "chong jie jing",
    "长统袜": "chang tong wa",
    "音长": "yin chang",
    "八行书": "ba hang shu",
    "兵差": "bing chai",
    "劲草": "jing cao",
    "大埔县": "da bu xian",
    "委蛇": "wei yi",
    "屏除": "bing chu",
    "海螵蛸": "hai piao xiao",
    "秦都区": "qin du qu",
    "薄伽丘": "bo jia qiu",
    "袷袢": "qia pan",
    "重访": "chong fang",
    "重霄": "chong xiao",
    "长板": "chang ban",
    "长统靴": "chang tong xue",
    "阿兰若": "a lan re",
    "一暴十寒": "yi pu shi han",
    "万古长新": "wan gu chang xin",
    "不着痕迹": "bu zhuo hen ji",
    "不长进": "bu zhang jin",
    "两重天": "liang chong tian",
    "九重霄": "jiu chong xiao",
    "了了": "liao liao",
    "了此残生": "liao ci can sheng",
    "争长论短": "zheng chang lun duan",
    "产仔": "chan zi",
    "人给家足": "ren ji jia zu",
    "仔畜": "zi chu",
    "仔肩": "zi jian",
    "众星攒月": "zhong xing cuan yue",
    "优酪乳": "you luo ru",
    "伺隙": "si xi",
    "余勇可贾": "yu yong ke gu",
    "佛口蛇心": "fo kou she xin",
    "佛心": "fo xin",
    "佛性": "fo xing",
    "佛语": "fo yu",
    "佛骨": "fo gu",
    "侯门似海": "hou men si hai",
    "俟机": "si ji",
    "俸给": "feng ji",
    "倒嚼": "dao jiao",
    "僧伽": "seng qie",
    "光波长": "guang bo chang",
    "入行": "ru hang",
    "公了": "gong liao",
    "公石": "gong dan",
    "公筷母匙": "gong kuai mu chi",
    "六合区": "lu he qu",
    "刨工": "bao gong",
    "利什曼病": "li shi man bing",
    "利勒哈默尔": "li le ha mo er",
    "刻鹄类鹜": "ke hu lei wu",
    "削尖": "xiao jian",
    "削铅笔": "xiao qian bi",
    "削铅笔机": "xiao qian bi ji",
    "剿袭": "chao xi",
    "劲直": "jing zhi",
    "勒逼": "le bi",
    "匆卒": "cong cu",
    "半间不界": "ban gan bu ga",
    "参谋总长": "can mou zong zhang",
    "吃拿卡要": "chi na qia yao",
    "吖啶": "a ding",
    "吖嗪": "a qin",
    "吴堡县": "wu bu xian",
    "呱呱堕地": "gu gu duo di",
    "命薄": "ming bo",
    "嚼子": "jiao zi",
    "嚼蜡": "jiao la",
    "回笼觉": "hui long jiao",
    "囤货": "tun huo",
    "多重国籍": "duo chong guo ji",
    "多重性": "duo chong xing",
    "多钱善贾": "duo qian shan gu",
    "够得着": "gou de zhao",
    "克勒": "ke le",
    "克孜勒苏柯尔克孜自治州": "ke zi le su ke er ke zi zi zhi zhou",
    "没齿难忘": "mo chi nan wang",
    "目不暇给": "mu bu xia ji",
    "神差鬼使": "shen chai gui shi",
    "穆棱": "mu ling",
    "肥差": "fei chai",
    "行辈": "hang bei",
    "轧辊": "zha gun",
    "马圈": "ma juan",
    "一朝天子一朝臣": "yi chao tian zi yi chao chen",
    "捋虎须": "luo hu xu",
    "曾朴": "zeng pu",
    "枳壳": "zhi qiao",
    "棋高一着": "qi gao yi zhao",
    "没齿不忘": "mo chi bu wang",
    "省察": "xing cha",
    "一物降一物": "yi wu xiang yi wu",
    "克孜勒": "ke zi le",
    "八竿子打不着": "ba gan zi da bu zhao",
    "噶厦": "ga xia",
    "奥古斯都": "ao gu si du",
    "疲沓": "pi ta",
    "篇什": "pian shi",
    "絮聒": "xu guo",
    "肋木": "lei mu",
    "重版": "chong ban",
    "三都水族自治县": "san du shui zu zi zhi xian",
    "人模狗样": "ren mu gou yang",
    "克什克腾": "ke shi ke teng",
    "勒克斯": "le ke si",
    "博闻强识": "bo wen qiang zhi",
    "厚古薄今": "hou gu bo jin",
    "喷薄": "pen bo",
    "山长水远": "shan chang shui yuan",
    "数得着": "shu de zhao",
    "梵呗": "fan bai",
    "荤粥": "xun yu",
    "赤嵌楼": "chi kan lou",
    "都庞岭": "du pang ling",
    "长庚": "chang geng",
    "阿图什": "a tu shi",
    "露相": "lou xiang",
    "魏都区": "wei du qu",
    "鸿鹄": "hong hu",
    "什邡": "shi fang",
    "刨刀": "bao dao",
    "归省": "gui xing",
    "拓印": "ta yin",
    "薄利": "bo li",
    "蜚短流长": "fei duan liu chang",
    "露怯": "lou qie",
    "鸠摩罗什": "jiu mo luo shi",
    "五行八作": "wu hang ba zuo",
    "兰若": "lan re",
    "凭藉": "ping jie",
    "叶韵": "xie yun",
    "困觉": "kun jiao",
    "心宿二": "xin xiu er",
    "截长补短": "jie chang bu duan",
    "拉什莫尔山": "la shi mo er shan",
    "擘画": "bo hua",
    "数见不鲜": "shuo jian bu xian",
    "旧调重弹": "jiu diao chong tan",
    "普里什蒂纳": "pu li shi di na",
    "毕宿五": "bi xiu wu",
    "法勒斯": "fa le si",
    "盛器": "cheng qi",
    "聒耳": "guo er",
    "膻中": "dan zhong",
    "膻中穴": "dan zhong xue",
    "赛璐玢": "sai lu fen",
    "长方体": "chang fang ti",
    "雪佛龙": "xue fo long",
    "万俟": "mo qi",
    "俞穴": "shu xue",
    "兼差": "jian chai",
    "扎鲁特旗": "za lu te qi",
    "萨格勒布": "sa ge le bu",
    "轧制": "zha zhi",
    "长岭": "chang ling",
    "天长": "tian chang",
    "莫泊桑": "mo bo sang",
    "制服呢": "zhi fu ni",
    "华达呢": "hua da ni",
    "审度": "shen duo",
    "干着急": "gan zhao ji",
    "开都河": "kai du he",
    "望都": "wang du",
    "薄酒": "bo jiu",
    "丹棱": "dan ling",
    "光阴似箭": "guang yin si jian",
    "咬嚼": "yao jiao",
    "尾椎": "wei zhui",
    "朝歌": "zhao ge",
    "省视": "xing shi",
    "真人不露相": "zhen ren bu lou xiang",
    "穆棱市": "mu ling shi",
    "芫花": "yuan hua",
    "荨麻": "qian ma",
    "都兰": "du lan",
    "锡林郭勒": "xi lin guo le",
    "长蛇阵": "chang she zhen",
    "不看僧面看佛面": "bu kan seng mian kan fo mian",
    "佛香阁": "fo xiang ge",
    "喷薄欲出": "pen bo yu chu",
    "扒灰": "pa hui",
    "策勒": "ce le",
    "苦参": "ku shen",
    "说长道短": "shuo chang dao duan",
    "贪多嚼不烂": "tan duo jiao bu lan",
    "重峦叠嶂": "chong luan die zhang",
    "重迭": "chong die",
    "长鼻目": "chang bi mu",
    "一丘之貉": "yi qiu zhi he",
    "一无所长": "yi wu suo chang",
    "伺服电机": "si fu dian ji",
    "倘佯": "chang yang",
    "削球": "xiao qiu",
    "召陵": "shao ling",
    "啜饮": "chuo yin",
    "富商巨贾": "fu shang ju gu",
    "张僧繇": "zhang seng you",
    "强嘴": "jiang zui",
    "怨艾": "yuan yi",
    "拉呱": "la gua",
    "择菜": "zhai cai",
    "朴智星": "piao zhi xing",
    "栅极": "shan ji",
    "格勒诺布尔": "ge le nuo bu er",
    "炮烙": "pao luo",
    "着慌": "zhao huang",
    "细嚼慢咽": "xi jiao man yan",
    "肋间肌": "lei jian ji",
    "重九": "chong jiu",
    "重洋": "chong yang",
    "重聚": "chong ju",
    "重起炉灶": "chong qi lu zao",
    "钉耙": "ding pa",
    "长物": "chang wu",
    "齿龈": "chi yin",
    "倒打一耙": "dao da yi pa",
    "粗率": "cu shuai",
    "长舌": "chang she",
    "伽师": "jia shi",
    "吡咯": "bi luo",
    "啁啾": "zhou jiu",
    "轧机": "zha ji",
    "黄柏": "huang bo",
    "义薄云天": "yi bo yun tian",
    "佛州": "fo zhou",
    "刨花板": "bao hua ban",
    "卒中": "cu zhong",
    "地久天长": "di jiu tian chang",
    "塔那那利佛": "ta na na li fo",
    "天长市": "tian chang shi",
    "扒窃": "pa qie",
    "比佛利山": "bi fo li shan",
    "长海": "chang hai",
    "高丽参": "gao li shen",
    "于都": "yu du",
    "句读": "ju dou",
    "如胶似漆": "ru jiao si qi",
    "引吭高歌": "yin hang gao ge",
    "拾级": "she ji",
    "曾巩": "zeng gong",
    "枞阳": "zong yang",
    "阏氏": "yan zhi",
    "乐亭": "lao ting",
    "佛坪": "fo ping",
    "佛牙": "fo ya",
    "参茸": "shen rong",
    "巨擘": "ju bo",
    "扒糕": "pa gao",
    "摸得着": "mo de zhao",
    "虚与委蛇": "xu yu wei yi",
    "都昌": "du chang",
    "长武": "chang wu",
    "陈省身": "chen xing shen",
    "呢子": "ni zi",
    "圣赫勒拿岛": "sheng he le na dao",
    "曾纪泽": "zeng ji ze",
    "薄技": "bo ji",
    "辟谷": "bi gu",
    "伏尔加格勒": "fu er jia ge le",
    "加里宁格勒": "jia li ning ge le",
    "吃里扒外": "chi li pa wai",
    "尼勒克": "ni le ke",
    "情非得已": "qing fei de yi",
    "拾级而上": "she ji er shang",
    "掺水": "chan shui",
    "曼德勒": "man de le",
    "来日方长": "lai ri fang chang",
    "精雕细琢": "jing diao xi zhuo",
    "藏青": "zang qing",
    "藏青色": "zang qing se",
    "虾蟆": "ha ma",
    "锁钥": "suo yue",
    "属意": "zhu yi",
    "忖度": "cun duo",
    "最大似然估计": "zui da si ran gu ji",
    "校释": "jiao shi",
    "泌阳": "bi yang",
    "牟平": "mu ping",
    "盘诘": "pan jie",
    "筠连": "jun lian",
    "苍术": "cang zhu",
    "颠茄": "dian qie",
    "麦盖提": "mai ge ti",
    "乐亭县": "lao ting xian",
    "仔鸡": "zi ji",
    "刨床": "bao chuang",
    "刨花": "bao hua",
    "势单力薄": "shi dan li bo",
    "反诘": "fan jie",
    "味同嚼蜡": "wei tong jiao la",
    "女红": "nv gong",
    "子长": "zi chang",
    "山高水长": "shan gao shui chang",
    "惠斯勒": "hui si le",
    "扎染": "za ran",
    "掸邦": "shan bang",
    "曾子": "zeng zi",
    "枕藉": "zhen jie",
    "犯得着": "fan de zhao",
    "莞尔": "wan er",
    "菲薄": "fei bo",
    "落枕": "lao zhen",
    "蛤蚧": "ge jie",
    "长毛绒": "chang mao rong",
    "尉犁": "yu li",
    "柏辽兹": "bo liao zi",
    "沙参": "sha shen",
    "牧畜": "mu xu",
    "繁峙": "fan shi",
    "纰缪": "pi miu",
    "藏羚": "zang ling",
    "酬酢": "chou zuo",
    "长命": "chang ming",
    "雾都": "wu du",
    "便宜行事": "bian yi xing shi",
    "加缪": "jia miu",
    "否极泰来": "pi ji tai lai",
    "奇蹄目": "ji ti mu",
    "校阅": "jiao yue",
    "砌末": "qie mo",
    "芍陂": "que bei",
    "霍林郭勒市": "huo lin guo le shi",
    "借花献佛": "jie hua xian fo",
    "粘乎乎": "nian hu hu",
    "郭嵩焘": "guo song tao",
    "咋舌": "ze she",
    "长清": "chang qing",
    "伽蓝": "qie lan",
    "贾平凹": "jia ping wa",
    "刨子": "bao zi",
    "吟哦": "yin e",
    "和面": "huo mian",
    "怪模怪样": "guai mu guai yang",
    "露马脚": "lou ma jiao",
    "长丰": "chang feng",
    "黄澄澄": "huang deng deng",
    "脑卒中": "nao cu zhong",
    "飘泊": "piao bo",
    "乐陵": "lao ling",
    "刘禅": "liu shan",
    "天长日久": "tian chang ri jiu",
    "尖沙咀": "jian sha zui",
    "长谷川": "chang gu chuan",
    "露底": "lou di",
    "鸡枞": "ji zong",
    "捆扎": "kun za",
    "浚县": "xun xian",
    "和稀泥": "huo xi ni",
    "夜长梦多": "ye chang meng duo",
    "关云长": "guan yun chang",
    "唱喏": "chang re",
    "蔚县": "yu xian",
    "地窨子": "di yin zi",
    "盛饭": "cheng fan",
    "党参": "dang shen",
    "扁舟": "pian zhou",
    "莞尔一笑": "wan er yi xiao",
    "含情脉脉": "han qing mo mo",
    "填塞": "tian se",
    "扬长": "yang chang",
    "朴正熙": "piao zheng xi",
    "着法": "zhao fa",
    "细水长流": "xi shui chang liu",
    "罗勒": "luo le",
    "叨扰": "tao rao",
    "洪洞": "hong tong",
    "蕴藉": "yun jie",
    "与世长辞": "yu shi chang ci",
    "中牟": "zhong mu",
    "嫌恶": "xian wu",
    "拓本": "ta ben",
    "珲春": "hun chun",
    "珲春市": "hun chun shi",
    "好逸恶劳": "hao yi wu lao",
    "犍为": "qian wei",
    "白术": "bai zhu",
    "脉脉": "mo mo",
    "川芎": "chuan xiong",
    "揣度": "chuai duo",
    "碌碡": "liu zhou",
    "薄命": "bo ming",
    "鞭长莫及": "bian chang mo ji",
    "厚此薄彼": "hou ci bo bi",
    "薄暮": "bo mu",
    "锡林郭勒盟": "xi lin guo le meng",
    "长汀": "chang ting",
    "交恶": "jiao wu",
    "绵薄": "mian bo",
    "缪斯": "miu si",
    "莲花落": "lian hua lao",
    "袅娜": "niao nuo",
    "辉长岩": "hui chang yan",
    "金蝉脱壳": "jin chan tuo qiao",
    "没药": "mo yao",
    "荥经": "ying jing",
    "西洋参": "xi yang shen",
    "都匀": "du yun",
    "长明灯": "chang ming deng",
    "万柏林": "wan bai lin",
    "荸荠": "bi qi",
    "长垣": "chang yuan",
    "咬文嚼字": "yao wen jiao zi",
    "柞蚕丝": "zuo can si",
    "泊松分布": "bo song fen bu",
    "绑扎": "bang za",
    "茄科": "qie ke",
    "薪给": "xin ji",
    "长泰": "chang tai",
    "长跪": "chang gui",
    "吁请": "yu qing",
    "套色": "tao shai",
    "宝坻": "bao di",
    "富商大贾": "fu shang da gu",
    "帝都": "di du",
    "涡阳": "guo yang",
    "温情脉脉": "wen qing mo mo",
    "玄参": "xuan shen",
    "卡子": "qia zi",
    "卡住": "qia zhu",
    "哨卡": "shao qia",
    "卡脖子": "qia bo zi",
    "边卡": "bian qia",
    "大模大样": "da mu da yang",
    "椎骨": "zhui gu",
    "给药": "ji yao",
    "给水": "ji shui",
    "甲壳虫": "jia qiao chong",
    "胳肢窝": "ga zhi wo",
    "抛头露面": "pao tou lu mian",
    "桑给巴尔": "sang ji ba er",
    "宏碁": "hong ji",
    "刨冰": "bao bing",
    "着数": "zhao shu",
    "弹压": "tan ya",
    "美差": "mei chai",
    "向着": "xiang zhe", "凭着": "ping zhe", "挨着": "ai zhe", "有着": "you zhe",
    "朝着": "chao zhe", "本着": "ben zhe", "沉着": "chen zhuo", "沿着": "yan zhe",
    "用不着": "yong bu zhao", "用得着": "yong de zhao", "当着": "dang zhe",
    "睡着": "shui zhao", "背着": "bei zhe", "着力": "zhuo li", "着急": "zhao ji",
    "着想": "zhuo xiang", "着手": "zhuo shou", "着火": "zhao huo", "着眼": "zhuo yan",
    "着落": "zhuo luo", "着重": "zhuo zhong", "随着": "sui zhe", "顺着": "shun zhe",
    "闹着玩儿": "nao zhe wan er", "意味着": "yi wei zhe", "紧接着": "jin jie zhe",
    "着实": "zhuo shi", "着迷": "zhao mi",
    "啜泣": "chuo qi",
    "封禅": "feng shan",
    "丹参": "dan shen",
    "软和": "ruan huo",
    "掺和": "chan huo",
    "孱弱": "chan ruo",
    "蹊径": "xi jing",
    "杂沓": "za ta",
    "潦草": "liao cao",
    "曾孙": "zeng sun",
    "古刹": "gu cha",
    "大藏经": "da zang jing",
    "窥伺": "kui si",
    "趔趄": "lie qie",
    "恫吓": "dong he",
    "花呢": "hua ni",
    "诘问": "jie wen",
    "校场": "jiao chang",
    "桔梗": "jie geng",
    "拓片": "ta pian",
    "取长补短": "qu chang bu duan",
    "聒噪": "guo zao",
    "人行横道": "ren xing heng dao",
    "人行横道线": "ren xing heng dao xian",
    "另辟蹊径": "ling pi xi jing",
    "屏气": "bing qi",
    "椎间盘": "zhui jian pan",
    "绵长": "mian chang",
    "圈养": "juan yang",
    "率直": "shuai zhi",
    "称心": "chen xin",
    "长臂猿": "chang bi yuan",
    "禅让": "shan rang",
    "曾祖": "zeng zu",
    "长拳": "chang quan",
    "胸椎": "xiong zhui",
    "久长": "jiu chang",
    "尉迟": "yu chi",
    "大腹便便": "da fu pian pian",
    "小便宜": "xiao pian yi",
    "校样": "jiao yang",
    "介壳": "jie qiao",
    "厚朴": "hou po",
    "长吁短叹": "chang xu duan tan",
    "掺假": "chan jia",
    "磅礴": "pang bo",
    "胜似": "sheng si",
    "薄礼": "bo li",
    "抽咽": "chou ye",
    "阿勒泰": "a le tai",
    "乍暖还寒": "zha nuan huan han",
    "官差": "guan chai",
    "拖长": "tuo chang",
    "泊头": "bo tou",
    "猜度": "cai duo",
    "轧钢": "zha gang",
    "长葛": "chang ge",
    "端的": "duan di",
    "扒手": "pa shou",
    "大乘": "da sheng",
    "小乘": "xiao sheng",
    "戛纳": "ga na",
    "的哥": "di ge",
    "颤栗": "zhan li",
    "雅鲁藏布江": "ya lu zang bu jiang",
    "攒动": "cuan dong",
    "信差": "xin chai",
    "校勘": "jiao kan",
    "卡壳": "qia ke",
    "打颤": "da zhan",
    "削除": "xue chu",
    "豆豉": "dou chi",
    "藏文": "zang wen",
    "威吓": "wei he",
    "隐没": "yin mo",
    "给排水": "ji pai shui",
    "狗仔": "gou zai",
    "重罚": "zhong fa",
    "两肋插刀": "liang lei cha dao",
    "长号": "chang hao",
    "仓卒": "cang cu",
    "车行道": "che xing dao",
    "不着边际": "bu zhuo bian ji",
    "回纥": "hui he",
    "藏红花": "zang hong hua",
    "二十八宿": "er shi ba xiu",
    "嚼舌": "jiao she",
    "色子": "shai zi",
    "正着": "zheng zhao",
    "像模像样": "xiang mu xiang yang",
    "奇偶": "ji ou",
    "校订": "jiao ding",
    "称心如意": "chen xin ru yi",
    "什刹海": "shi cha hai",
    "角斗": "jue dou",
    "强劲": "qiang jing",
    "卜辞": "bu ci",
    "斯堪的纳维亚": "si kan di na wei ya",
    "弹回": "tan hui",
    "弹词": "tan ci",
    "降服": "xiang fu",
    "苍劲": "cang jing",
    "吉卜赛人": "ji bu sai ren",
    "易卜拉欣": "yi bu la xin",
    "还嘴": "huan zui",
    "劲射": "jing she",
    "弹唱": "tan chang",
    "的黎波里": "di li bo li",
    "调酒师": "tiao jiu shi",
    "阿卜杜拉": "a bu du la",
    "调制解调器": "tiao zhi jie tiao qi",
    "卜卦": "bu gua",
    "易卜生": "yi bu sheng",
    "阿胶": "e jiao",
    "名角": "ming jue",
    "亚的斯亚贝巴": "ya di si ya bei ba",
    "刚劲": "gang jing",
    "未卜": "wei bu",
    "旦角": "dan jue",
    "蒙得维的亚": "meng de wei di ya",
    "东阿": "dong e",
    "讨还": "tao huan",
    "降伏": "xiang fu",
    "丑角": "chou jue",
    "角力": "jue li",
    "还账": "huan zhang",
    "一语中的": "yi yu zhong di",
    "卜筮": "bu shi",
    "回弹": "hui tan",
    "刚正不阿": "gang zheng bu e",
    "调幅": "tiao fu",
    "调唆": "tiao suo",
    "阿谀": "e yu",
    "返老还童": "fan lao huan tong",
    "还本": "huan ben",
    "评弹": "ping tan",
    "还愿": "huan yuan",
    "调酒": "tiao jiu",
    "未卜先知": "wei bu xian zhi",
    "角抵": "jue di",
    "无的放矢": "wu di fang shi",
    "调焦": "tiao jiao",
    "调音": "tiao yin",
    "的里雅斯特": "di li ya si te",
    "解调": "jie tiao",
    "调相": "tiao xiang",
    "角斗场": "jue dou chang",
    "调摄": "tiao she",
    "以眼还眼": "yi yan huan yan",
    "调弄": "tiao nong",
    "还阳": "huan yang",
    "预卜": "yu bu",
    "卜骨": "bu gu",
    "弹冠相庆": "tan guan xiang qing",
    "弹拨": "tan bo",
    "弹涂鱼": "tan tu yu",
    "男儿有泪不轻弹": "nan er you lei bu qing tan",
    "弹拨乐器": "tan bo yue qi",
    "买椟还珠": "mai du huan zhu",
    "疾风知劲草": "ji feng zhi jing cao",
    "拉卜楞寺": "la bu leng si",
    "一语破的": "yi yu po di",
    "加的斯": "jia di si",
    "劲吹": "jing chui",
    "朝乾夕惕": "zhao qian xi ti",
    "朝秦暮楚": "zhao qin mu chu",
    "卜甲": "bu jia",
    "太阿": "tai e",
    "朝生暮死": "zhao sheng mu si",
    "速调管": "su tiao guan",
    "卜居": "bu ju",
    "泰阿": "tai e",
    "调协": "tiao xie",
    "倒持泰阿": "dao chi tai e",
    "卜昼卜夜": "bu zhou bu ye",
    "弹窗": "tan chuang",
    "捧角": "peng jue",
    "替角": "ti jue",
    "朝日新闻": "zhao ri xin wen",
    "朝曦": "zhao xi",
    "朝花夕拾": "zhao hua xi shi",
    "朝过夕改": "zhao guo xi gai",
    "朝闻夕改": "zhao wen xi gai",
    "朝阳产业": "zhao yang chan ye",
    "纠弹": "jiu tan",
    "调三窝四": "tiao san wo si",
    "调光器": "tiao guang qi",
    "还席": "huan xi",
    "阿其所好": "e qi suo hao",
    "阿的平": "a di ping",
    "阿附": "e fu",
    "不得了": "bu de liao",
    "了事": "liao shi",
    "乐感": "yue gan",
    "弥勒": "mi le",
    "托勒密": "tuo le mi",
    "江都": "jiang du",
    "列宁格勒": "lie ning ge le",
    "扬长而去": "yang chang er qu",
    "片长": "pian chang",
    "疏勒": "shu le",
    "长崎": "chang qi",
    "佛兰德": "fo lan de",
    "四重奏": "si chong zou",
    "斯大林格勒": "si da lin ge le",
    "洪都拉斯": "hong du la si",
    "塔什干": "ta shi gan",
    "瘦长": "shou chang",
    "佛朗哥": "fo lang ge",
    "着意": "zhuo yi",
    "巴勒莫": "ba le mo",
    "正传": "zheng zhuan",
    "死不了": "si bu liao",
    "长舌妇": "chang she fu",
    "边长": "bian chang",
    "马勒": "ma le",
    "从长计议": "cong chang ji yi",
    "经传": "jing zhuan",
    "库尔勒": "ku er le",
    "一走了之": "yi zou liao zhi",
    "宁都": "ning du",
    "深长": "shen chang",
    "石勒": "shi le",
    "长平": "chang ping",
    "长白": "chang bai",
    "长波": "chang bo",
    "长谈": "chang tan",
    "佛跳墙": "fo tiao qiang",
    "充塞": "chong se",
    "敷衍了事": "fu yan liao shi",
    "终了": "zhong liao",
    "劳什子": "lao shi zi",
    "新都": "xin du",
    "扬长避短": "yang chang bi duan",
    "长顺": "chang shun",
    "长驱直入": "chang qu zhi ru",
    "佛得角": "fo de jiao",
    "加德满都": "jia de man du",
    "比勒陀利亚": "bi le tuo li ya",
    "知了": "zhi liao",
    "胡乐": "hu yue",
    "席勒": "xi le",
    "彼得格勒": "bi de ge le",
    "商都": "shang du",
    "了无生趣": "liao wu sheng qu",
    "老调重弹": "lao diao chong tan",
    "陪都": "pei du",
    "库尔勒市": "ku er le shi",
    "武都": "wu du",
    "重印": "chong yin",
    "卡拉什尼科夫": "ka la shi ni ke fu",
    "科迪勒拉": "ke di le la",
    "了却": "liao que",
    "二重": "er chong",
    "千佛洞": "qian fo dong",
    "都安": "du an",
    "开普勒": "kai pu le",
    "塔勒": "ta le",
    "室内乐": "shi nei yue",
    "故都": "gu du",
    "什叶": "shi ye",
    "佛洛伊德": "fo luo yi de",
    "故地重游": "gu di chong you",
    "易传": "yi zhuan",
    "远渡重洋": "yuan du chong yang",
    "着床": "zhuo chuang",
    "乐理": "yue li",
    "丰都": "feng du",
    "乌什": "wu shi",
    "家什": "jia shi",
    "怎么得了": "zen me de liao",
    "卡文迪什": "ka wen di shi",
    "壅塞": "yong se",
    "弥勒佛": "mi le fo",
    "茅塞顿开": "mao se dun kai",
    "乐都": "le du",
    "佛手": "fo shou",
    "敷衍塞责": "fu yan se ze",
    "仙乐": "xian yue",
    "典当行": "dian dang hang",
    "旧地重游": "jiu di chong you",
    "昌都": "chang du",
    "佛光": "fo guang",
    "佛号": "fo hao",
    "什邡市": "shi fang shi",
    "佛冈": "fo gang",
    "军乐": "jun yue",
    "重奏": "chong zou",
    "塔什库尔干": "ta shi ku er gan",
    "重影": "chong ying",
    "胶着": "jiao zhuo",
    "乌尔都语": "wu er du yu",
    "一笑了之": "yi xiao liao zhi",
    "二重性": "er chong xing",
    "堰塞湖": "yan se hu",
    "旧都": "jiu du",
    "立传": "li zhuan",
    "逐行扫描": "zhu hang sao miao",
    "柔佛": "rou fo",
    "盐都": "yan du",
    "佛典": "fo dian",
    "佛龛": "fo kan",
    "阿图什市": "a tu shi shi",
    "小传": "xiao zhuan",
    "神佛": "shen fo",
    "行行出状元": "hang hang chu zhuang yuan",
    "重孙": "chong sun",
    "卧佛": "wo fo",
    "了若指掌": "liao ruo zhi zhang",
    "白蛇传": "bai she zhuan",
    "隔行扫描": "ge hang sao miao",
    "塞音": "se yin",
    "着墨": "zhuo mo",
    "乐句": "yue ju",
    "克什克腾旗": "ke shi ke teng qi",
    "拥塞": "yong se",
    "比什凯克": "bi shi kai ke",
    "爱乐乐团": "ai yue yue tuan",
    "隔行如隔山": "ge hang ru ge shan",
    "国乐": "guo yue",
    "爱乐": "ai yue",
    "草草了事": "cao cao liao shi",
    "临了": "lin liao",
    "树碑立传": "shu bei li zhuan",
    "着笔": "zhuo bi",
    "塔什库尔干县": "ta shi ku er gan xian",
    "行距": "hang ju",
    "别传": "bie zhuan",
    "礼崩乐坏": "li beng yue huai",
    "重设": "chong she",
    "印古什": "yin gu shi",
    "琴行": "qin hang",
    "重审": "chong shen",
    "一目十行": "yi mu shi hang",
    "了局": "liao ju",
    "欺行霸市": "qi hang ba shi",
    "艾尔米塔什": "ai er mi ta shi",
    "闭目塞听": "bi mu se ting",
    "塞擦音": "se ca yin",
    "逐行": "zhu hang",
    "柳毅传": "liu yi zhuan",
    "不见经传": "bu jian jing zhuan",
    "史传": "shi zhuan",
    "顿开茅塞": "dun kai mao se",
    "传赞": "zhuan zan",
    "公羊传": "gong yang zhuan",
    "史传小说": "shi zhuan xiao shuo",
    "圣经贤传": "sheng jing xian zhuan",
    "塞责": "se ze",
    "弹拨乐": "tan bo yue",
    "礼坏乐崩": "li huai yue beng",
    "穿着打扮": "chuan zhuo da ban",
    "聊以塞责": "liao yi se ze",
    "郁塞": "yu se",
    "黏着性": "nian zhuo xing",
    "黏着语": "nian zhuo yu",
    "成熟": "cheng shu",
    "丹佛": "dan fo",
    "巴尔的摩": "ba er di mo",
    "宜都": "yi du",
    "体长": "ti chang",
    "受得了": "shou de liao",
    "重归于好": "chong gui yu hao",
    "上都": "shang du",
    "劲舞": "jing wu",
    "俄勒冈州": "e le gang zhou",
    "俄勒冈": "e le gang",
    "张国焘": "zhang guo tao",
    "呜咽": "wu ye",
    "都柏林": "du bo lin",
    "长凳": "chang deng",
    "克什米尔": "ke shi mi er",
    "多佛": "duo fo",
    "回鹘": "hui hu",
    "纤夫": "qian fu",
    "米芾": "mi fu",
    "弹球": "tan qiu",
    "模子": "mu zi",
    "关卡": "guan qia",
    "什锦": "shi jin",
    "雪佛兰": "xue fo lan",
    "商贾": "shang gu",
    "弄堂": "long tang",
    "曾都区": "zeng du qu",
    "田长霖": "tian chang lin",
    "乳臭未干": "ru xiu wei gan",
    "塞缪尔": "sai miu er",
    "鸭绿江": "ya lu jiang",
    "佛罗伦斯": "fo luo lun si",
    "劲风": "jing feng",
    "勒马": "le ma",
    "弹射": "tan she",
    "执著": "zhi zhuo",
    "劲敌": "jing di",
    "拿撒勒": "na sa le",
    "那不勒斯": "na bu le si",
    "铤而走险": "ting er zou xian",
    "露一手": "lou yi shou",
    "审时度势": "shen shi duo shi",
    "亲家": "qing jia",
    "众矢之的": "zhong shi zhi di",
    "绿林": "lu lin",
    "躯壳": "qu qiao",
    "龟兹": "qiu ci",
    "般若": "bo re",
    "回调函数": "hui diao han shu",
    "洛克菲勒": "luo ke fei le",
    "省悟": "xing wu",
    "崆峒": "kong tong",
    "差使": "chai shi",
    "搀和": "chan huo",
    "长存": "chang cun",
    "藏语": "zang yu",
    "都尉": "du wei",
    "朴刀": "po dao",
    "曾祖母": "zeng zu mu",
    "胡佛": "hu fo",
    "给养": "ji yang",
    "布尔什维克": "bu er shi wei ke",
    "长命百岁": "chang ming bai sui",
    "屏息": "bing xi",
    "佛蒙特": "fo meng te",
    "好恶": "hao wu",
    "布加勒斯特": "bu jia le si te",
    "阿谀奉承": "e yu feng cheng",
    "模样": "mu yang",
    "着陆": "zhuo lu",
    "暖和": "nuan huo",
    "煖和": "nuan huo",
    "成都": "cheng du",
    "殷红": "yan hong",
    "果脯": "guo fu",
    "自怨自艾": "zi yuan zi yi",
    "丢三落四": "diu san la si",
    "呱呱坠地": "gu gu zhui di",
    "心宽体胖": "xin kuan ti pan",
    "薄利多销": "bo li duo xiao",
    "心广体胖": "xin guang ti pan",
    "暴虎冯河": "bao hu ping he",
    "人缘儿": "ren yuan er",
    "低碳": "di tan",
    "做证": "zuo zheng",
    "别提了": "bie ti le",
    "吹了": "chui le",
    "哪知道": "na zhi dao",
    "正能量": "zheng neng liang",
    "真是的": "zhen shi de",
    "老实说": "lao shi shuo",
    "茶馆儿": "cha guan er",
    "表面上": "biao mian shang",
    "三藏": "san zang",
    "黄陂": "huang pi",
    "似的": "shi de",
    "建都": "jian du",
    "统率": "tong shuai",
    "罗刹": "luo cha",
    "受不了": "shou bu liao",
    "都察院": "du cha yuan",
    "钦差": "qin chai",
    "自给": "zi ji",
    "波罗的海": "bo luo di hai",
    "给予": "ji yu",
    "洋行": "yang hang",
    "长眠": "chang mian",
    "长衫": "chang shan",
    "三长两短": "san chang liang duan",
    "长诗": "chang shi",
    "长笛": "chang di",
    "长袜": "chang wa",
    "身长": "shen chang",
    "长石": "chang shi",
    "重操旧业": "chong cao jiu ye",
    "二重唱": "er chong chang",
    "重婚": "chong hun",
    "重围": "chong wei",
    "破镜重圆": "po jing chong yuan",
    "重提": "chong ti",
    "重见天日": "chong jian tian ri",
    "二重奏": "er chong zou",
    "鄙薄": "bi bo",
    "如履薄冰": "ru lv bo bing",
    "薄雾": "bo wu",
    "薄幸": "bo xing",
    "厚积薄发": "hou ji bo fa",
    "妄自菲薄": "wang zi fei bo",
    "薄情": "bo qing",
    "瘠薄": "ji bo",
    "行话": "hang hua",
    "十四行诗": "shi si hang shi",
    "行号": "hang hao",
    "行间": "hang jian",
    "随行就市": "sui hang jiu shi",
    "三百六十行": "san bai liu shi hang",
    "行市": "hang shi",
    "未了": "wei liao",
    "私了": "si liao",
    "末了": "mo liao",
    "了不得": "liao bu de",
    "一了百了": "yi liao bai liao",
    "佛塔": "fo ta",
    "老佛爷": "lao fo ye",
    "佛寺": "fo si",
    "佛珠": "fo zhu",
    "佛爷": "fo ye",
    "礼佛": "li fo",
    "抱佛脚": "bao fo jiao",
    "如来佛": "ru lai fo",
    "调停": "tiao ting",
    "调羹": "tiao geng",
    "调色": "tiao se",
    "调笑": "tiao xiao",
    "风调雨顺": "feng tiao yu shun",
    "调适": "tiao shi",
    "调谐": "tiao xie",
    "众口难调": "zhong kou nan tiao",
    "栓塞": "shuan se",
    "淤塞": "yu se",
    "堵塞": "du se",
    "语塞": "yu se",
    "梗塞": "geng se",
    "鼻塞": "bi se",
    "阻塞": "zu se",
    "朝思暮想": "zhao si mu xiang",
    "朝三暮四": "zhao san mu si",
    "朝令夕改": "zhao ling xi gai",
    "朝不保夕": "zhao bu bao xi",
    "朝露": "zhao lu",
    "朝朝暮暮": "zhao zhao mu mu",
    "还魂": "huan hun",
    "送还": "song huan",
    "还乡": "huan xiang",
    "还俗": "huan su",
    "奉还": "feng huan",
    "还给": "huan gei",
    "还礼": "huan li",
    "神出鬼没": "shen chu gui mo",
    "湮没": "yan mo",
    "覆没": "fu mo",
    "籍没": "ji mo",
    "罚没": "fa mo",
    "浸没": "jin mo",
    "鬼使神差": "gui shi shen chai",
    "差役": "chai yi",
    "开小差": "kai xiao chai",
    "苦差": "ku chai",
    "似笑非笑": "si xiao fei xiao",
    "如饥似渴": "ru ji si ke",
    "如花似玉": "ru hua si yu",
    "似懂非懂": "si dong fei dong",
    "如狼似虎": "ru lang si hu",
    "归心似箭": "gui xin si jian",
    "礼乐": "li yue",
    "乐府": "yue fu",
    "奏乐": "zou yue",
    "乐师": "yue shi",
    "乐音": "yue yin",
    "乐律": "yue lv",
    "雅乐": "ya yue",
    "左传": "zuo zhuan",
    "纪传体": "ji zhuan ti",
    "名不见经传": "ming bu jian jing zhuan",
    "传略": "zhuan lve",
    "劝降": "quan xiang",
    "招降": "zhao xiang",
    "受降": "shou xiang",
    "诈降": "zha xiang",
    "纳降": "na xiang",
    "降龙伏虎": "xiang long fu hu",
    "发人深省": "fa ren shen xing",
    "省亲": "xing qin",
    "内省": "nei xing",
    "音乐": "yin yue", "重庆": "chong qing", "银行": "yin hang", "厦门": "xia men",
    "番茄": "fan qie", "调控": "tiao kong", "西藏自治区": "xi zang zi zhi qu",
    "藏族": "zang zu", "薄荷": "bo he", "会计师": "kuai ji shi", "会计学": "kuai ji xue",
    "恐吓": "kong he", "喀什": "ka shi", "长江": "chang jiang", "长长的": "chang chang de",
    "忘不了": "wang bu liao", "单县": "shan xian", "铅山": "yan shan", "东阿县": "dong e xian",
    "落地灯": "luo di deng", "德配天地": "de pei tian di", "乾乾翼翼": "qian qian yi yi",
    "兢兢乾乾": "jing jing qian qian", "彷徨失措": "pang huang shi cuo",
    "查查": "cha cha", "希特勒": "xi te le",
    "泰勒": "tai le", "米勒": "mi le", "佛罗里达": "fo luo li da",
    "说来话长": "shuo lai hua chang", "长话短说": "chang hua duan shuo",
    "没完没了": "mei wan mei liao", "甲壳": "jia qiao", "包扎": "bao za",
    "看似": "kan si", "邮差": "you chai", "不省人事": "bu xing ren shi",
    "弹奏": "tan zou", "以牙还牙": "yi ya huan ya", "大都会": "da du hui",
    "曾祖父": "zeng zu fu", "长椅": "chang yi", "迫击炮": "pai ji pao",
    "着魔": "zhao mo", "言归正传": "yan gui zheng zhuan",
    "献血": "xian xue", "屏住": "bing zhu", "里弄": "li long",
    "漯河": "luo he", "长治": "chang zhi", "解数": "xie shu",
    "加长": "jia chang",
    "身着": "shen zhuo", "交还": "jiao huan", "重塑": "chong su",
    "命令行": "ming ling hang", "差遣": "chai qian", "配给": "pei ji",
    "潦倒": "liao dao", "结扎": "jie za", "马尾": "ma wei", "寻思": "xun si",
    "昌都市": "chang du shi", "洪洞县": "hong tong xian",
    "六安": "lu an", "六安市": "lu an shi",
    "西藏": "xi zang",
}
# Floors for direct single-character input only. Do not propagate a ranking
# adjustment to secondary pronunciations or other words containing the character.
SINGLE_READING_FLOORS = {
    ("己", "ji"): 31000, ("堂", "tang"): 7500,
    ("高", "gao"): 120000, ("无", "wu"): 60000, ("西", "xi"): 40000,
    ("卷", "juan"): 16000, ("模", "mo"): 10000, ("常", "chang"): 70000,
    ("马", "ma"): 115000, ("鱼", "yu"): 110000, ("猪", "zhu"): 26000,
    ("羊", "yang"): 18000, ("鸡", "ji"): 80000, ("脚", "jiao"): 32000,
    ("胃", "wei"): 100000, ("盐", "yan"): 6000,
    ("皮", "pi"): 16000, ("蓝", "lan"): 18000, ("搜", "sou"): 10000,
    ("灭", "mie"): 10000, ("聊", "liao"): 20000, ("应", "ying"): 55000,
}

# Individually checked conversational phrases, with independently chosen
# ranking floors so that sentence fragments stay usable without old weights.
CONVERSATIONAL = {
    "喝可乐": ("he ke le", 350),
    "一杯可乐": ("yi bei ke le", 180),
    "杯子": ("bei zi", 6200),
    "常联系": ("chang lian xi", 2200),
    "保持联系": ("bao chi lian xi", 2600),
    "这辈子": ("zhe bei zi", 3200),
    "加油干巴爹": ("jia you gan ba die", 120),
    "商场": ("shang chang", 4500),
    "被子": ("bei zi", 6400),
    "季度": ("ji du", 7000),
    "可乐": ("ke le", 4200),
    "你说得对": ("ni shuo de dui", 4800),
    "今天几号": ("jin tian ji hao", 2300),
    "记得带伞": ("ji de dai san", 800),
    "我累了": ("wo lei le", 4200),
    "交个朋友吧": ("jiao ge peng you ba", 600),
    "在干嘛": ("zai gan ma", 5500),
    "不好意思啦": ("bu hao yi si la", 700),
    "学业进步": ("xue ye jin bu", 500),
    "网红": ("wang hong", 3200),
    "弹幕": ("dan mu", 2800),
    "解析": ("jie xi", 3600),
    "萝卜": ("luo bo", 1800),
    "省钱": ("sheng qian", 1700),
    "酱油": ("jiang you", 1000),
    "冰雹": ("bing bao", 1300),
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
    "渴了": ("ke le", 3200),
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
    return sorted(INPUTS / path for path in sources)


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
    inputs = verify_inputs()
    REPORTS.mkdir(parents=True, exist_ok=True)
    standard = load_characters(INPUTS / "pinyin/kMandarin_8105.txt")
    assert len(standard) == 8105
    chars = load_characters(INPUTS / "pinyin/kMandarin.txt")
    # Keep the locked base readings where the older 8105 overlay disagrees
    # with current Unihan for these uncommon characters.
    for char in ("𫐓", "𬘭", "𬭬", "𬮿", "鲌", "阘", "梣"):
        standard[char] = chars[char]
    chars.update(standard)
    s2t = OpenCC("s2t").convert
    t2s = OpenCC("t2s").convert
    word_sources = defaultdict(dict)
    exact = defaultdict(dict)

    def add(word, weight, source, spelling=None):
        if not HAN.fullmatch(word) or len(word) > 40 or weight <= 0:
            return
        word = unicodedata.normalize("NFC", word)
        if len(word) > 1:
            word = t2s(word)
            word = STANDARD_FORMS.get(word, word)
            if word in ZHU_SPELLINGS:
                if spelling and len(spelling.split()) == len(word):
                    spelling = " ".join("zhu" if c == "着" else p
                                        for c, p in zip(word, spelling.split()))
                word = word.replace("着", "著")
            with_simplified_zhe = word.replace("著", "着")
            if with_simplified_zhe in TRADITIONAL_FORMS:
                word = with_simplified_zhe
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

    for file in (path for path in inputs if path.parent == INPUTS / "thuocl/data"):
        for line in file.read_text(encoding="utf-8-sig").splitlines():
            cols = line.split()
            if len(cols) >= 2 and cols[1].isdigit() and int(cols[1]) > 0:
                add(cols[0], max(1, isqrt(int(cols[1]))), file.stem)

    for file in (path for path in inputs if path.parent == INPUTS / "aime/feeds"):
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
    exact["穿着"] = {"chuan zhe": (100, "reviewed"), "chuan zhuo": (50, "reviewed")}
    exact["发卡"] = {"fa ka": (100, "reviewed"), "fa qia": (50, "reviewed")}
    exact["驮子"] = {"duo zi": (100, "reviewed"), "tuo zi": (50, "reviewed")}
    exact["点着"] = {"dian zhao": (100, "reviewed"), "dian zhe": (50, "reviewed")}
    exact["引着"] = {"yin zhe": (100, "reviewed"), "yin zhao": (50, "reviewed")}
    exact["装模作样"] = {"zhuang mu zuo yang": (100, "reviewed"), "zhuang mo zuo yang": (50, "reviewed")}
    exact["茶匙"] = {"cha shi": (100, "reviewed"), "cha chi": (50, "reviewed")}
    exact["重读"] = {"chong du": (100, "reviewed"), "zhong du": (50, "reviewed")}
    exact["露头"] = {"lou tou": (100, "reviewed"), "lu tou": (50, "reviewed")}
    exact["着地"] = {"zhuo di": (100, "reviewed"), "zhao di": (50, "reviewed")}
    exact["黏着"] = {"nian zhe": (100, "reviewed"), "nian zhuo": (50, "reviewed")}
    exact["鸡爪"] = {"ji zhua": (100, "reviewed"), "ji zhao": (50, "reviewed")}
    exact["凤爪"] = {"feng zhua": (100, "reviewed"), "feng zhao": (50, "reviewed")}
    exact["验血"] = {"yan xie": (100, "reviewed"), "yan xue": (50, "reviewed")}
    exact["血淋淋"] = {"xie lin lin": (100, "reviewed"), "xue lin lin": (50, "reviewed")}
    exact["茅厕"] = {"mao ce": (100, "reviewed"), "mao si": (50, "reviewed")}
    exact["桑葚"] = {"sang shen": (100, "reviewed"), "sang ren": (50, "reviewed")}
    exact["咯血"] = {"ka xie": (100, "reviewed"), "luo xue": (50, "reviewed")}
    exact["咳血"] = {"ke xue": (100, "reviewed"), "ka xie": (50, "reviewed"),
                     "ka xue": (50, "reviewed")}
    exact["混和"] = {"hun he": (100, "reviewed"), "hun huo": (50, "reviewed")}
    exact["天和"] = {"tian he": (100, "reviewed"), "tian hu": (50, "reviewed")}
    for word, primary, secondary in (
        ("喳喳", "zha zha", "cha cha"),
        ("挖角", "wa jue", "wa jiao"),
        ("屈戌儿", "qu qu er", "qu xu er"),
        ("摩挲", "mo suo", "ma sa"),
        ("必得", "bi dei", "bi de"),
        ("大埔", "da bu", "da pu"),
        ("尿泡", "sui pao", "niao pao"),
        ("雀子", "qiao zi", "que zi"),
        ("放血", "fang xue", "fang xie"),
        ("便血", "bian xue", "bian xie"),
        ("洒狗血", "sa gou xie", "sa gou xue"),
        ("鹿死谁手", "lu si shui shou", "lu si shei shou"),
        ("谁料", "shui liao", "shei liao"),
        ("花落谁家", "hua luo shui jia", "hua luo shei jia"),
        ("李适", "li kuo", "li shi"),
        ("栅格", "shan ge", "zha ge"),
        ("栅格数据", "shan ge shu ju", "zha ge shu ju"),
        ("栅格系统", "shan ge xi tong", "zha ge xi tong"),
        ("槟城", "bin cheng", "bing cheng"),
        ("谜儿", "mei er", "mi er"),
        ("猜谜儿", "cai mei er", "cai mi er"),
        ("轧空", "ga kong", "ya kong"),
        ("轧空头", "ga kong tou", "ya kong tou"),
        ("着边", "zhuo bian", "zhao bian"),
        ("露背", "lou bei", "lu bei"),
        ("露脐装", "lou qi zhuang", "lu qi zhuang"),
        ("藏经", "zang jing", "cang jing"),
        ("藏经阁", "zang jing ge", "cang jing ge"),
        ("藏经殿", "zang jing dian", "cang jing dian"),
        ("藏经洞", "cang jing dong", "zang jing dong"),
        ("阿弥陀", "e mi tuo", "a mi tuo"),
        ("四行", "si hang", "si xing"),
        ("月氏", "yue zhi", "rou zhi"),
        ("大月氏", "da yue zhi", "da rou zhi"),
        ("吐蕃", "tu bo", "tu fan"),
        ("蛤蜊", "ge li", "ha li"),
        ("公差", "gong cha", "gong chai"),
        ("巷道", "xiang dao", "hang dao"),
        ("路卡", "lu qia", "lu ka"),
        ("咱家", "zan jia", "za jia"),
        ("见长", "jian chang", "jian zhang"),
        ("总长", "zong chang", "zong zhang"),
        ("长毛", "zhang mao", "chang mao"),
        ("哀乐", "ai yue", "ai le"),
        ("说客", "shuo ke", "shui ke"),
        ("朝日", "zhao ri", "chao ri"),
        ("杉木", "sha mu", "shan mu"),
        ("剥皮", "bao pi", "bo pi"),
        ("落了", "luo le", "la le"),
    ):
        exact[word] = {primary: (100, "reviewed"), secondary: (50, "reviewed")}
    exact["模具"] = {"mu ju": (100, "reviewed"), "mo ju": (50, "reviewed")}
    exact["没过"] = {"mei guo": (100, "reviewed"), "mo guo": (50, "reviewed")}
    exact["成行"] = {"cheng xing": (100, "reviewed"), "cheng hang": (50, "reviewed")}
    exact["重犯"] = {"zhong fan": (100, "reviewed"), "chong fan": (50, "reviewed")}
    exact["重头"] = {"zhong tou": (100, "reviewed"), "chong tou": (50, "reviewed")}
    exact["阿房"] = {"a fang": (100, "reviewed"), "e pang": (50, "reviewed")}
    exact["阿房宫"] = {"e pang gong": (100, "reviewed"), "a fang gong": (50, "reviewed")}
    exact["阿房宫赋"] = {"e pang gong fu": (100, "reviewed"), "a fang gong fu": (50, "reviewed")}
    exact["秦阿房宫"] = {"qin e pang gong": (100, "reviewed"), "qin a fang gong": (50, "reviewed")}
    exact["阿房宫遗址"] = {"e pang gong yi zhi": (100, "reviewed"), "a fang gong yi zhi": (50, "reviewed")}
    exact["重装"] = {"chong zhuang": (100, "reviewed"), "zhong zhuang": (50, "reviewed")}
    exact["测度"] = {"ce du": (100, "reviewed"), "ce duo": (50, "reviewed")}
    exact["调嘴调舌"] = {"tiao zui tiao she": (100, "reviewed"), "diao zui diao she": (50, "reviewed")}
    exact["调嘴弄舌"] = {"tiao zui nong she": (100, "reviewed"), "diao zui nong she": (50, "reviewed")}
    exact["重弹"] = {"chong tan": (100, "reviewed"), "zhong dan": (50, "reviewed")}
    exact["重选"] = {"chong xuan": (100, "reviewed"), "zhong xuan": (50, "reviewed")}
    exact["重载"] = {"chong zai": (100, "reviewed"), "zhong zai": (50, "reviewed")}
    exact["重用"] = {"zhong yong": (100, "reviewed"), "chong yong": (50, "reviewed")}
    exact["一重"] = {"yi chong": (100, "reviewed"), "yi zhong": (50, "reviewed")}
    for word, spelling in reviewed.items():
        if word not in word_sources:
            add(word, 25, "reviewed")
        if word in word_sources:
            exact[word] = {" ".join(spelling): (max(word_sources[word].values()), "reviewed")}

    best = {word: max(readings, key=lambda r: readings[r][0]).split() for word,readings in exact.items()}
    # Standalone readings do not always apply inside a larger word. For
    # example, 必得 means “must”, but 得 in 志在必得 means “obtain”.
    compound_readings = best.copy()
    for fragment, reading in {
        "必得": "bi de", "李适": "li shi", "大埔": "da pu", "尿泡": "niao pao",
        "杜塞": "du sai", "大宛": "da wan", "堡子": "bao zi",
    }.items():
        compound_readings[fragment] = reading.split()
    if best:
        longest = min(8, max(map(len,best)))
    else:
        longest = 1

    # Inferred compounds need different defaults from isolated characters.
    long_prefixes = tuple("""
        长岛 长堤 长滩 长啸 长辛店 长街 长驱 长连接 长鸣 长流 长绳 长鞭 长臂 长住 长丝
        长盛 长野 长三 长嘴 长卷 长整数 长庆 长轴 长编 长镜头 长按 长衣 长文 长方
        长桌 长亭 长路 长坂 长洲 长轮询 长恨 长虫 长话 长毛猫 长桥 长链接 长此 长骨
        长绒棉 长句 长椿街 长鼓 长巷 长金发 长毛兔
        长歌 长缨 长津湖 长太息 长使 长泽 长吨 长干里 长毛犀牛 长斋 长须鲸 长时记忆
        长串 长伴 长卷发 长叶松 长吟 长嚎 长围巾 长圆 长夏 长大衣 长射程 长山岛 长径
        长戟 长日照 长曲棍球 长杆 长枕 长程 长蛇 长褂 长词组 长辞 长音 长颈
        长鼻 长烟 长梯 长毛蟹 长毛蜘蛛 长无绝 长川泻 长记 长铗
    """.split())

    long_words = set("""
        短长 中长 问长问短 长随 长门 颀长 儿女情长 纤长 各取所长 寸有所长 长法 长项
        用其所长 从长计较 长川 七长八短 三长四短 不遗寸长 丰草长林 争短论长 争长竞短
        从长商议 凫短鹤长 十里长亭 发短心长 取长弃短 喉长气短 喙长三尺 嘴快舌长
        嫌长道短 家长礼短 寸长尺技 寸长尺短 封豕长蛇 尽其所长 山长水阔 弃短就长
        弃短用长 引短推长 心长力短 心长绠短 情长纸短 愁多夜长 扣壶长吟 折长补短
        数短论长 断长续短 断长补短 日久岁长 日短心长 日长一线 日长似岁 水远山长
        深山长谷 溘然长往 短叹长吁 竞短争长 箸长碗短 绝长继短 绝长续短 绝长补短
        舍短取长 衡短论长 裁长补短 论短道长 论长说短 话长说短 语短情长 语长心重
        说短论长 说短道长 说长论短 说长话短 说长说短 赌长较短 较短比长 较短量长
        遁世长往 道长争短 道长论短 长七短八 长往远引 长念却虑 长性 长才广度
        长才短驭 长材小试 长材茂学 长林丰草 长目飞耳 长算远略 长统 长虑却顾
        长虑后顾 长虑顾后 长计远虑 长驾远驭 闲言长语 阑风长雨 鞭长不及 鞭长驾远
        飞流短长 鹤短凫长 鹤长凫短 黄钟长弃 流长
    """.split())
    return_words = set("""
        发还 还我河山 索还 赔还 父债子还 一报还一报 天道好还 一还一报 倦鸟知还
        却老还童 反老还童 合浦还珠 告老还家 往渚还汀 故态复还 断还归宗 有借无还
        束缊还妇 枕席还师 返本还元 返本还源 返朴还真 还元返本 还年却老 还年驻色
        还朴反古 还淳反古 还淳反朴 还淳反素 还淳返朴 还珠合浦 还珠返璧 还醇返朴 锦囊还矢
    """.split())
    tibetan_prefixes = tuple("""
        藏传 藏北 藏医 藏药 藏学 藏历 藏刀 藏王 藏僧 藏式 藏戏 藏香 藏狐 藏胞
        藏袍 藏密 藏汉 藏毯 藏蓝 藏装 藏南 藏布 藏服 藏獚 藏边 藏菖蒲 藏锦鸡儿
    """.split())

    inferred = {word: pair for pair, words in INFERRED_READINGS.items() for word in words.split()}

    def fallback(word):
        result, offset = [], 0
        while offset < len(word):
            stop = min(len(word),offset+longest)
            while stop > offset+1 and word[offset:stop] not in compound_readings:
                stop -= 1
            if stop > offset+1:
                result.extend(compound_readings[word[offset:stop]])
            elif word[offset] in chars:
                result.append(chars[word[offset]][0])
            elif word[offset] in best:
                result.extend(best[word[offset]])
            else:
                return None
            offset = stop
        if word in inferred:
            char, reading = inferred[word]
            for match in re.finditer(char, word):
                result[match.start()] = reading
        if word.startswith(long_prefixes):
            result[0] = "chang"
        if word.startswith(tibetan_prefixes):
            result[0] = "zang"
        for i, char in enumerate(word):
            if char == "长" and word in long_words:
                result[i] = "chang"
            if char == "还" and word in return_words:
                result[i] = "huan"
            if char == "佛" and not (i and word[i-1] in "仿彷髣"):
                result[i] = "fo"
            if char == "朝" and len(word) == 4 and ("暮" in word or "夕" in word):
                result[i] = "zhao"
            if (char == "什" and result[i] == "shen"
                    and not word.startswith(("什么", "什麼", "什莫"), i)
                    and word not in {"为什", "有什", "不什", "算不了什"}):
                result[i] = "shi"
            if char == "似" and not word.startswith(("似的", "似地"), i) and not word.startswith("飞也似"):
                result[i] = "si"
            if char == "勒" and not word.startswith(("勒紧", "勒死", "勒住", "勒头", "勒腰", "勒绳"), i):
                result[i] = "le"
        return result

    # Terms that change readings depending on context are matched as whole words.
    use_in_phrases = {"劲松", "音乐", "银行", "厦门", "番茄", "茄汁", "调控", "西藏自治区", "藏族",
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
            # Character totals include occurrences inside words, e.g. 己 in 自己.
            # Prefer standalone counts and keep a smaller fallback for rare words.
            if len(word) == 1 and "SUBTLEX-CH-CHR" in scores:
                total = scores["SUBTLEX-CH-CHR"]
                scores["SUBTLEX-CH-CHR"] = min(total, 1000 + total // 10)
            main_weight=max(scores.values())
            if len(word)==1 and word in chars:
                raw_variants={p:(main_weight if i==0 else max(1,main_weight//10),"pinyin-data") for i,p in enumerate(chars[word])}
                if word in ADDITIONAL_CHARACTER_READINGS:
                    reading = ADDITIONAL_CHARACTER_READINGS[word]
                    raw_variants.setdefault(reading, (min(10, max(1, main_weight // 10)), "reviewed character reading"))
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
            # Keep both Mandarin readings available inside compounds as well.
            if len(word) > 2 and "模具" in word:
                index = word.index("模具")
                for spelling in list(raw_variants):
                    parts = spelling.split()
                    if parts[index:index+2] == ["mu", "ju"]:
                        parts[index] = "mo"
                        raw_variants.setdefault(" ".join(parts), (max(1, main_weight // 10), "reviewed 模具"))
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
                if len(word) == 1:
                    weight = max(weight, SINGLE_READING_FLOORS.get(key, 0))
                if weight <= simplified.get(key,0):
                    continue
                simplified[key]=weight
                trad_word = TRADITIONAL_READING_FORMS.get(key, TRADITIONAL_FORMS.get(word))
                if trad_word is None:
                    trad_word = unicodedata.normalize("NFC", s2t(word))
                if word != "着晓乡":
                    trad_word = trad_word.replace("着", "著")
                if len(trad_word)!=len(word):
                    raise ValueError(f"OpenCC conversion changes syllable alignment: {word}")
                tkey=(trad_word,key[1])
                traditional[tkey]=max(weight,traditional.get(tkey,0))
                if key in TRADITIONAL_ALIASES:
                    alias_key = (TRADITIONAL_ALIASES[key], key[1])
                    traditional[alias_key] = max(max(1, weight // 10), traditional.get(alias_key, 0))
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
