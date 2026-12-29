# 第三方来源与许可声明

本声明适用于 PureFount 2.2.1。PureFount 自有部分采用 [MIT](LICENSE)，第三方数据适用各自的许可。分发词库时，请随附本声明、项目 LICENSE、AOSP-NOTICE.txt 和 UNICODE-LICENSE.txt。准确的下载地址、文件长度与 SHA-256 见 [sources.lock.json](sources.lock.json)。

词表使用锁定输入重新生成。处理包括取样、汉字过滤、注音规范化、权重换算、简繁转换和同词同码合并。2.1 或 2.1.1 的成品词库仅作为回归比较参照。

| 来源 | 授权与处理范围 |
| --- | --- |
| AOSP PinyinIME | © 2009 The Android Open Source Project，Apache-2.0。读取指定原始词表的词条、频率和拼音音节，转换为 Rime 三列格式并加入校正。[锁定源码](https://android.googlesource.com/platform/packages/inputmethods/PinyinIME/+/49aebad1c1cfbbcaa9288ffed5161e79e57c3679/) · [原始授权和声明](AOSP-NOTICE.txt) |
| SUBTLEX-CH | © 2010 Qing Cai 和 Marc Brysbaert，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。读取 Files_S1.zip 中 SUBTLEX-CH-WF 的词条和词数，以及 SUBTLEX-CH-CHR 的单字及字数，按脚本转换权重。PLOS 附件的 MD5 `b2152c246d69c7c2b0bc01b67369a345` 与 Figshare 条目一致。[论文](https://doi.org/10.1371/journal.pone.0010729) · [PLOS Figshare 记录](https://api.figshare.com/v2/articles/143218) |
| jieba | © 2013 Sun Junyi，MIT。读取默认 `jieba/dict.txt` 的词条及频率，不使用第三列词性。[锁定版本](https://github.com/fxsjy/jieba/tree/67fa2e36e72f69d9134b8a1037b83fbb070b9775) |
| THUOCL | © 2018 THUNLP，MIT。读取锁定的领域词表中的词条及文档频次，频次取整数平方根。[锁定版本](https://github.com/thunlp/THUOCL/tree/a30ce79d895d01ab5132a5c74c29703ff7efb4cc) |
| pinyin-data 和 Unicode Unihan | © 2016 mozillazg，MIT。Unicode 来源数据见 [Unicode License V3](UNICODE-LICENSE.txt)。使用 `kMandarin.txt` 的单字注音和 `kMandarin_8105.txt` 的规范字参考注音。[锁定版本](https://github.com/mozillazg/pinyin-data/tree/056e333e26926c3f532519264ec32a6c71aafed2) |
| AIME 词表 | © 2026 Luo Lei 及贡献者，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。读取锁定的三个 feeds 文件中的全汉字词条、拼音和权重，重新换算权重。[锁定版本](https://github.com/zoolapp/aime-dicts/tree/6dc3b90e9936c6d87ea9c9297565f42c6b98f7c1) |
| OpenCC | 使用 `opencc-python-reimplemented==0.1.7` 的 t2s 和 s2t 配置。转换库本身及其运行数据未随词库 ZIP 提供。[转换包装库](https://pypi.org/project/opencc-python-reimplemented/0.1.7/) · [OpenCC](https://github.com/BYVoid/OpenCC) |

常用口语例句、部分读音和正式地名为独立复核后收录。人工修正与采用的词频规则见 [构建脚本](https://github.com/CyberX0725/PureFount/blob/main/scripts/rebuild_dictionary.py)。地名核对参考民政部区划数据和主管部门对地名读音的说明。[区划数据引用](https://std.samr.gov.cn/dcpspTools/gbPlan/download?path=%2Fzxd%2F2023000895%2F20_%E6%A0%87%E5%87%86%E8%B5%B7%E8%8D%89%2F20_WD_2023000895_%E5%9F%8E%E9%95%87%E5%9B%AD%E6%9E%97%E7%BB%BF%E5%8C%96%E6%A0%91%E7%A7%8D%E5%8C%BA%E5%88%92%E6%8C%87%E5%8D%97.pdf#page=25) · [六安市读音](https://www.moe.gov.cn/fbh/live/2021/53486/mtbd/202106/t20210602_535146.html)

## MIT 上游授权全文

### jieba

```text
The MIT License (MIT)

Copyright (c) 2013 Sun Junyi

Permission is hereby granted, free of charge, to any person obtaining a copy of
this software and associated documentation files (the "Software"), to deal in
the Software without restriction, including without limitation the rights to
use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of
the Software, and to permit persons to whom the Software is furnished to do so,
subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS
FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER
IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN
CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
```

### THUOCL

```text
MIT License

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

### pinyin-data

```text
The MIT License (MIT)

Copyright (c) 2016 mozillazg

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
