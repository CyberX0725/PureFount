# 第三方来源与许可声明

PureFount 2.0 词典数据已从来源清晰、许可兼容 MIT 开源协议的上游项目重新构建（经合并、去重、拼音规范化、简繁转换与权重整理）。本仓库已移除所有无明确授权、含非商用限制或强传染性/弱传染性协议（如 LGPL、GPL、CC BY-SA 等）的上游数据。

第三方内容仍归原作者及贡献者所有，并遵循各自的许可条款；下列所有上游项目均采用宽松开源协议，与 MIT 协议兼容。

## jieba（结巴分词）

- 项目：https://github.com/fxsjy/jieba
- 作者：Sun Junyi 及贡献者
- 许可证：MIT License
- 用途：通用中文高频词表与词频权重来源（`jieba/dict.txt`）

```text
Copyright (c) 2013 Sun Junyi

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## THUOCL（清华大学开放中文词库）

- 项目：https://github.com/thunlp/THUOCL
- 作者：清华大学自然语言处理与社会人文计算实验室（THUNLP）及贡献者
- 许可证：MIT License
- 用途：IT、财经、成语、地名、诗词、医学、法律、饮食、汽车、动物、历史名人等分类词表与词频数据

```text
Copyright (c) 2018 THUNLP

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

THUOCL 建议在论文或科研成果中注明使用了清华大学开放中文词库，引用格式请参阅其上游 README。

## mozillazg/pinyin-data

- 项目：https://github.com/mozillazg/pinyin-data
- 作者：mozillazg 及贡献者
- 许可证：MIT License（`Copyright (c) 2016 mozillazg`，其中 Unihan 基础数据遵循 Unicode License v3）
- 用途：单字拼音映射与《通用规范汉字表》8105 字覆盖
- 范围说明：仅使用基于 Unicode Unihan Database 与项目维护者手工校正的文件（`kMandarin_8105.txt`、`kMandarin_overwrite.txt`、`kMandarin.txt`、`kTGHZ2013.txt`、`kXHC1983.txt`、`kHanyuPinlu.txt`、`kHanyuPinyin.txt`、`overwrite.txt`），已排除 `cc_cedict.txt` 与 `zdic.txt`。

## mozillazg/phrase-pinyin-data

- 项目：https://github.com/mozillazg/phrase-pinyin-data
- 作者：mozillazg 及贡献者
- 许可证：MIT License（`Copyright (c) 2017 mozillazg`）
- 用途：常用词语的多音字准确注音数据
- 范围说明：仅使用项目自身的 `pinyin.txt`、`overwrite.txt` 与 `di.txt`，已排除包含 CC BY-SA 4.0 或网站抓取来源的 `cc_cedict.txt`、`zdic_cibs.txt`、`zdic_cybs.txt` 与 `large_pinyin.txt`。

## Administrative-divisions-of-China

- 项目：https://github.com/modood/Administrative-divisions-of-China
- 作者：modood 及贡献者
- 许可证：WTFPL / MIT License
- 用途：中国省级、地级、县级与乡级行政区划地名补充词库

## OpenCC（简繁转换工具）

- 项目：https://github.com/BYVoid/OpenCC（经由 `opencc-python-reimplemented` 调用）
- 许可证：Apache License 2.0
- 用途：将简体词条转换为繁体词条以生成 `purefount_traditional.dict.yaml`
