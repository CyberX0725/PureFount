# 璞源词库（PureFount）

> 汇字成泉，返璞成章。

PureFount 是一套与具体输入法皮肤、按键和候选栏配置无关的中文拼音词库。仓库只提供可复用的简体/繁体 Rime 词典，以及使用和授权所需的说明文件；每条数据均包含词条、完整拼音和权重。

## 配套项目推荐：Typure

如果你希望直接获得完整、简洁的中文输入体验，推荐使用 [泰璞输入法（Typure）](https://github.com/CyberX0725/Typure)。

Typure 是一款专注简洁体验的输入法项目，也是 PureFount 最初的应用与孵化项目。两者现在彼此解耦：

- **Typure** 提供完整的输入法程序、输入流程和交互体验，适合希望开箱使用的用户；
- **PureFount** 只维护通用词条、拼音和权重，适合 Rime 用户、输入法开发者和需要中文词频数据的项目。

PureFount 保持纯净、无方案绑定，Typure 则提供一套完整实现。欢迎访问 [CyberX0725/Typure](https://github.com/CyberX0725/Typure) 了解项目、试用输入法或参与开发。

## 内容

| 文件 | 词条数 | 格式 | 用途 |
| --- | ---: | --- | --- |
| `purefount.dict.yaml` | 534,550 | `词条<Tab>拼音<Tab>权重` | 简体中文词库 |
| `purefount_traditional.dict.yaml` | 531,258 | `词条<Tab>拼音<Tab>权重` | 繁体中文词库 |

仓库不包含输入方案、键位、标点、候选栏、主题、用户配置、OpenCC 运行文件或特定输入法安装包。你可以把 PureFount 接入自己的 Rime 方案，而不会覆盖原有输入法配置。

## 获取

```bash
git clone https://github.com/CyberX0725/PureFount.git
```

也可以只下载需要的 `.dict.yaml` 文件。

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

- 简体词典 `purefount.dict.yaml` 共 534,550 条词条，繁体词典 `purefount_traditional.dict.yaml` 共 531,258 条词条；
- 每条均恰好包含词条、拼音和正整数权重三列，无重复 `(词条, 拼音)` 键；
- 不含空词条、空拼音或无法解析的权重；
- Rime 词典名称与文件名一致。

词库仍可能包含低频词或专业生僻词，建议按自己的使用场景调整权重或维护过滤表。

## 来源与许可

PureFount 项目本身采用 [MIT License](LICENSE)。词典数据已从来源清晰且与 MIT 协议兼容的宽松开源项目（MIT / WTFPL / Unicode / Apache-2.0）重新构建，已移除原先包含的不明授权及 LGPL 来源，可直接用于 MIT 开源输入法及衍生项目。

完整上游来源、排除范围与署名见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
