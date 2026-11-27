# quiz-app-builder

把课程资料 / 题库文件（docx、pdf、txt）变成**双击即用的刷题软件**：离线、纯静态、
带错题本与收藏。也可以用来给已有的刷题应用**替换题库**。

这套流程来自一个真实任务：把一份 Word 题库和一份 PDF 题库合并成一个
360 题的双科刷题本。过程中踩到的坑都固化成了脚本和检查项，尤其是
「PDF 复制出来是乱码」这类问题。

## 它能做什么

- 解析 Word 题库（段落 + 表格）
- 解析 PDF 题库，**包括用嵌入字体绘字、直接复制会乱码的 PDF**
- 把写法各异的题目归一成统一结构：`单选题 / 多选题 / 判断题`
- 合并多门课，生成前端直接可用的 `data.js`
- 用无头浏览器渲染、点击、窄屏截图做验收
- 打包成带启动脚本和说明文件的文件夹

## 环境要求

- Python 3.8+（`docx_text.py` 需要 `python-docx`，其余脚本只用标准库）
- Node.js（仅用于 `node --check` 与前端验证，可选）

```bash
pip install python-docx
```

## 安装为技能

这个仓库本身就是一个 skill（`SKILL.md` + 脚本 + 参考资料）。把它放进
DSH / Claude 类工具的 skills 目录即可被自动加载：

```
<workspace>/.dsh/skills/quiz-app-builder/     # 仅当前工作区
~/.dsh/skills/quiz-app-builder/               # 所有会话
```

不装成技能也能用，直接调 `scripts/` 里的脚本。

## 快速开始

```bash
# 1. 抽文本
python scripts/docx_text.py 题库.docx work/big.txt
python scripts/pdf_text.py  题库.pdf  work/soc.txt

# 2. 归一化（会打印诊断：缺答案、选项不足、答案不在选项里）
python scripts/parse_bank.py work/big.txt --id bigdata --name 大数据 --icon 数 -o work/big.json
python scripts/parse_bank.py work/soc.txt --id social  --name 社科   --icon 社 -o work/soc.json

# 3. 合并成 data.js
python scripts/build_data_js.py \
  --bank "bigdata=大数据=数=work/big.json" \
  --bank "social=社科=社=work/soc.json" \
  --title "大数据 · 社科 · 刷题本" \
  --sources "题库.docx,题库.pdf" \
  -o 刷题软件/data.js

# 4. 校验
node --check 刷题软件/data.js
```

仓库里的 `examples/demo.txt` 是一份最小题库，可以先跑通再上真实资料：

```bash
python scripts/parse_bank.py examples/demo.txt --id demo --name 示例 -o work/demo.json
```

## 产物结构

生成器产出的是纯静态应用，不需要构建：

```
刷题软件/
├─ index.html
├─ app.js
├─ styles.css
├─ data.js          ← 只有这一层是题库内容
├─ serve.js         ← 手机访问用
├─ 启动刷题.bat
├─ 手机打开.bat
└─ 使用说明.txt
```

`data.js` 的形状：

```js
window.QUIZ_DATA = {
  meta: { title, sources, total, banks: [...], sections: [...] },
  questions: [{ id, bank, section, type, stem, options, answer, ... }]
}
```

前端完全由 `meta.banks` / `meta.sections` 驱动，所以加一门课只是多一个
`--bank` 参数，不需要改 `app.js`。

## 为什么有 pdf_text.py

很多课程 PDF 由 Word / WPS 导出，正文用「简单 TrueType 字体 + WinAnsi 编码
+ 中文子集字形」绘制：页面看着正常，复制出来却是 `H?HÒ*g`。这类 PDF 用常规
库要么装不上、要么照样乱码。

`pdf_text.py` 直接解析 PDF 对象，按字体的 `ToUnicode` 映射还原文字，并处理了：

- `stream\r` / `stream\r\n` 三种流分隔符
- `[` `]` 被当成操作符导致 `TJ` 文本丢失
- `/Resources` 嵌套字典导致字体表为空
- Type0（2 字节字形）与简单字体（1 字节）的双解码路径

细节见 [references/pdf-embedded-fonts.md](references/pdf-embedded-fonts.md)。

## 目录

```
SKILL.md                              工作流、决策规则、质量门禁
scripts/docx_text.py                  docx → 文本
scripts/pdf_text.py                   pdf → 文本（含嵌入字体还原）
scripts/parse_bank.py                 文本 → 规范 JSON（带诊断）
scripts/build_data_js.py              多科目 → data.js
references/question-bank-formats.md   题型/选项/答案的各种写法
references/pdf-embedded-fonts.md      乱码成因与修复
references/frontend-adaptation.md     数据驱动改造与坑
references/verification.md            无头渲染、iframe 窄屏、点击验证
examples/demo.txt                     最小示例题库
```

## 已知限制

- **扫描版 PDF** 没有文字层，脚本会警告而没有文本；需要 OCR，或找文字版。
- 原始资料没有解析时，产物只保留标准答案，**不会编造解析**。
- 解析器按常见中文题库格式编写；遇到新格式请扩展
  `references/question-bank-formats.md` 里列出的正则，并用诊断输出回归。

## 许可

本仓库未附带开源许可证，默认保留所有权利。如需公开复用，请自行添加
（例如 MIT）。
