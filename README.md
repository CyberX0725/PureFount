# 璞源词库（PureFount）

> 汇字成泉，返璞成章。

当前市面上绝大多数中文拼音词库受限于 GPL、LGPL、CC BY-SA 等传染性协议，或存在上游版权来源不明的问题，难以直接用于 MIT 等宽松开源协议或商业友好的输入法项目。

**PureFount（璞源词库）** 是作者为自研开源输入法 **[泰璞输入法（Typure）](https://github.com/CyberX0725/Typure)** 打造的原生词库。项目从来源清晰且协议宽松的上游词表与注音数据出发，经清洗去重、多音字注音校准、简繁转换与**重新权重编排**构建而成，并以宽松的 **MIT License** 开源。

PureFount 与具体输入法皮肤、按键和候选栏配置解耦，仓库只提供可直接复用的简体/繁体 Rime 词典及授权说明文件；每条数据均包含词条、完整拼音和权重。

## 配套项目：Typure

如果你希望直接获得完整、简洁的中文输入体验，推荐使用 **[泰璞输入法（Typure）](https://github.com/CyberX0725/Typure)**。

Typure 是 PureFount 的原生应用与孵化项目，两者采用统一、宽松的 MIT 开源定位并保持职责解耦：

- **Typure** 提供完整的输入法程序、输入流程和交互体验，适合希望开箱使用的用户；
- **PureFount** 专注于通用词条、拼音与词频权重编排，适合作为 Typure、Rime 方案或其他自研输入法及中文 NLP 项目的底层词库。

欢迎访问 [CyberX0725/Typure](https://github.com/CyberX0725/Typure) 了解项目、试用输入法或参与开发。

## 内容

| 文件 | 词条数 | 格式 | 用途 |
| --- | ---: | --- | --- |
| `purefount.dict.yaml` | 293,429 | `词条<Tab>拼音<Tab>权重` | 简体中文词库 |
| `purefount_traditional.dict.yaml` | 290,484 | `词条<Tab>拼音<Tab>权重` | 繁体中文词库 |

仓库不包含输入方案、键位、标点、候选栏、主题、用户配置、OpenCC 运行文件或特定输入法安装包。你可以把 PureFount 接入自己的 Rime 方案，而不会覆盖原有输入法配置。

## 获取

### 方式一：从 Releases 直接下载（推荐）

前往 [GitHub Releases](https://github.com/CyberX0725/PureFount/releases) 下载对应版本的简体或繁体 `.dict.yaml` 文件（或打包好的 `.zip` 压缩包），直接放入 Rime 用户目录即可使用。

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

## 数据质量

发布前已验证两份词典：

- 简体词典 `purefount.dict.yaml` 共 293,429 条词条，繁体词典 `purefount_traditional.dict.yaml` 共 290,484 条词条；
- 每条均恰好包含词条、拼音和正整数权重三列，无重复 `(词条, 拼音)` 键；
- 不含空词条、空拼音或无法解析的权重；
- Rime 词典名称与文件名一致。

词库仍可能包含低频词或专业生僻词，建议按自己的使用场景调整权重或维护过滤表。

## 来源与许可

PureFount 项目本身采用 [MIT License](LICENSE)。词典数据已从来源清晰且与 MIT 协议兼容的宽松开源项目（MIT / CC BY 4.0 / WTFPL / Unicode / Apache-2.0）重新构建，已移除原先包含的不明授权及 LGPL 来源，可直接用于 MIT 开源输入法及衍生项目。

完整上游来源、排除范围与署名见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
