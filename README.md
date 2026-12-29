# 璞源词库（PureFount）

> 汇字成泉，返璞成章。

**PureFount（璞源词库）** 是作者为自研开源输入法 **[泰璞输入法（Typure）](https://github.com/CyberX0725/Typure)** 打造的原生词库。项目使用多份上游词表与注音数据，经清洗去重、多音字注音校准、简繁转换与**重新权重编排**构建而成。PureFount 自有部分采用 **MIT License**，第三方数据适用各自的许可条款。

PureFount 与具体输入法皮肤、按键和候选栏配置解耦，仓库只提供可直接复用的简体/繁体 Rime 词典及授权说明文件；每条数据均包含词条、完整拼音和权重。

## 配套项目：Typure

如果你希望直接获得完整、简洁的中文输入体验，推荐使用 **[泰璞输入法（Typure）](https://github.com/CyberX0725/Typure)**。

Typure 是 PureFount 的原生应用与孵化项目，两者分别提供输入法程序与词库数据：

- **Typure** 提供完整的输入法程序、输入流程和交互体验，适合希望开箱使用的用户；
- **PureFount** 专注于通用词条、拼音与词频权重编排，适合作为 Typure、Rime 方案或其他自研输入法及中文 NLP 项目的底层词库。

欢迎访问 [CyberX0725/Typure](https://github.com/CyberX0725/Typure) 了解项目、试用输入法或参与开发。

## 内容

| 文件 | 词条数 | 格式 | 用途 |
| --- | ---: | --- | --- |
| `purefount.dict.yaml` | 496,114 | `词条<Tab>拼音<Tab>权重` | 简体中文词库 |
| `purefount_traditional.dict.yaml` | 492,368 | `词条<Tab>拼音<Tab>权重` | 繁体中文词库 |

简体词库区分「看着」「着急」和「显著」「著作」。繁体词库采用「看著」「著急」「顯著」「著作」的写法，同时保留单字「着」供选用。

仓库不包含输入方案、键位、标点、候选栏、主题、用户配置、OpenCC 运行文件或特定输入法安装包。你可以把 PureFount 接入自己的 Rime 方案，而不会覆盖原有输入法配置。

## 获取

### 方式一：从 Releases 直接下载（推荐）

前往 [GitHub Releases](https://github.com/CyberX0725/PureFount/releases) 下载简体或繁体 ZIP 压缩包，解压后将其中的 `.dict.yaml` 放入 Rime 用户目录。分发时一并提供包内的许可证和第三方说明。

### 方式二：Git 克隆

```bash
git clone https://github.com/CyberX0725/PureFount.git
```

## 在 Rime 中使用

### 方法一：直接作为方案主词典

将选定的词典文件复制到 Rime 用户目录，然后在你自己的 `*.schema.yaml` 中引用它：

```yaml
translator:
  dictionary: purefount
```

繁体词库对应：

```yaml
translator:
  dictionary: purefount_traditional
```

保存后重新部署 Rime。

### 方法二：合并进你已有的词典

如果你想保留当前方案的主词典，可以在自己的聚合词典中通过 `import_tables` 引入 PureFount。下面以现有词典 `luna_pinyin` 为例：

```yaml
---
name: my_merged_dictionary
version: "1.0"
sort: by_weight
use_preset_vocabulary: false
import_tables:
  - luna_pinyin
  - purefount
...
```

再让自己的输入方案引用聚合词典：

```yaml
translator:
  dictionary: my_merged_dictionary
```

请同时把 `purefount.dict.yaml` 放在 Rime 用户目录，并重新部署。繁体版本只需把导入项替换为 `purefount_traditional`。

## 其他程序

词典正文位于 YAML 头部结束标记 `...` 之后，采用 UTF-8 编码，每行三列：

```text
词条<Tab>拼音<Tab>权重
```

不使用 Rime 的程序可以跳过头部，按制表符解析正文。权重为正整数，数值越大通常表示优先级越高。

单字排序优先参考独立成词的频次，降低字在其他词中出现次数的影响。例如「自己」中的「己」不会按同等权重计入单字候选。部分常用单字和口语词组另设最低权重，具体数值见[构建脚本](scripts/rebuild_dictionary.py)。

「模具」及其复合词支持 `mu ju` 和 `mo ju` 两种输入，主读音采用 `mu ju`。读音参考[《人民日报海外版》](https://paper.people.com.cn/rmrbhwb/html/2023-03/18/content_25970923.htm)和[《國語辭典簡編本》](https://dict.concised.moe.edu.tw/dictView.jsp?ID=3663&la=1&powerMode=0)。

## 数据质量

发布前已验证两份词典：

- 简体词典 `purefount.dict.yaml` 共 496,114 条词条，繁体词典 `purefount_traditional.dict.yaml` 共 492,368 条词条；
- 每条均恰好包含词条、拼音和正整数权重三列，无重复 `(词条, 拼音)` 键；
- 不含空词条、空拼音或无法解析的权重；
- Rime 词典名称与文件名一致。

词库仍可能包含低频词或专业生僻词，建议按自己的使用场景调整权重或维护过滤表。

## 维护词库

词库从 [锁定的上游数据](sources.lock.json) 和构建脚本中的校对记录生成。维护时修改可复核的数据来源或校对记录，再在仓库根目录重新生成简繁两份词库。

```sh
python -m pip install opencc-python-reimplemented==0.1.7
python scripts/restore_inputs.py
python scripts/rebuild_dictionary.py
python scripts/rebuild_dictionary.py --check
```

输入文件按 SHA-256 校验，构建过程不读取旧版成品词库。生成的逐词来源与统计文件在本地 `.source-inputs/reports/`。简繁转换采用 OpenCC，同词同码合并时取最高权重，同权重记录按词条和拼音排序。

## 来源与许可

PureFount 自有部分采用 [MIT License](LICENSE)。第三方数据适用各自的许可条款，随词库再分发时请一并提供 [第三方来源与许可声明](THIRD_PARTY_NOTICES.md) 和文中列出的授权文件。声明同时记录了当前使用的上游和各来源的读取范围。第三方词条和权重经筛选、重排、注音校准和简繁转换。
