# MosaicLeak

**中文** | [English](README.md)

**像素化马赛克到底还剩下多少中文信息？** 一个可复现的基准与工具包：量化“马赛克能挡住什么”，并展示为什么“拟合得分很高”不等于“还原出了原文”。

<p align="center">
  <img src="results/figures/safety_boundary_zh.png" alt="马赛克安全边界：块越大越安全，字越大越危险" width="820">
</p>

> 微软雅黑 14px，每行 6 个随机 GB2312 一级汉字，每档 30 行，精确 B×B 块平均马赛克。解码器已知精确笔位（最好情况）。原始数据见 [`results/benchmark.csv`](results/benchmark.csv)。

## 先说结论

- **块 ≤ 5px：像素化几乎什么都挡不住** —— 3px 块逐字 100%，5px 块 90%。
- **7px 块：五五开** —— 逐字约 52%，整句全对只有 10/30。
- **9px 块：逐字 6%，整句 0/30** —— 基本靠猜。
- **≥ 12px 块：什么都剩不下**。
- **而且拟合得分会说谎**：9px 块下，6 种不同字体/字号都能把同一张马赛克拟合到 **R² > 0.995**，却给出 6 个互不相同、全部错误的“答案”。见 [R² 陷阱](docs/how-it-works.md#the-r2-trap)。

<p align="center">
  <img src="results/figures/r2_trap.png" alt="高 R² 不等于还原成功" width="760">
</p>

## 为什么做这个项目

在一波“多模态大模型能扒掉微信马赛克”的刷屏之后，我们从零复现了这项能力背后的真实技术，并测量了它的边界。它不是魔法：像素化马赛克把每个 B×B 块替换成块内像素均值，而固定字体的聊天界面把“还原文字”变成了**对着字模库做模板匹配 + 语言先验**。新闻报道也分成两派：记者把文字全部打码、没有上下文的截图始终没能还原；后来给了一张保留部分明文、带有上下文的截图，AI 用约 22 分钟才猜出了大部分。

本仓库把这套实验打包成四部分：

| | |
|---|---|
| **基准** | [`benchmarks/run_benchmark.py`](benchmarks/run_benchmark.py) —— 合成文本、精确块平均马赛克，测量准确率随块大小 / 字号 / 对齐先验的变化 |
| **字体扫描** | [`benchmarks/font_sweep.py`](benchmarks/font_sweep.py) —— 9 种 Windows 可用中文字体（雅黑常规/粗/细、黑体、等线、宋体、华文细黑、Adobe 黑体、Arial Unicode）同条件对比；PingFang/Noto/文泉驿已列入候选，装了即可测 |
| **工具包** | [`mosaic_recover/`](mosaic_recover/) —— 自动找马赛克矩形、渲染字模、束搜索 + 物理对比度约束解码；只依赖 `numpy` + `Pillow` |
| **负结果 & 防护** | [`docs/negative-results.md`](docs/negative-results.md) 两张真实截图（浅色/深色）**未能还原**的完整记录；[`docs/defense.md`](docs/defense.md) 应该怎么正确打码 |

## 快速开始

```bash
pip install -e .            # 只依赖 numpy + Pillow；matplotlib 仅用于画图

# 自包含合成演示 —— 不需要任何截图
python -m mosaic_recover demo --block 9 --text "祝你明天面试顺利"
python -m mosaic_recover demo --block 3,5,7,9,12

# 复现基准 + 三张图（笔记本约 4 分钟）
python benchmarks/run_benchmark.py --trials 30 --sizes 12,14,16,18 --blocks 3,4,5,6,7,9,12,14
python benchmarks/make_r2_trap.py
python benchmarks/make_safety_boundary.py            # 英文图；加 --lang zh 生成中文版 safety_boundary_zh.png

# 字体扫描（约 2 分钟）
python benchmarks/font_sweep.py --trials 20 --blocks 3,4,5,6,7,9,12 --size 14

# 没有 pytest 也能跑的测试
python tests/run_tests.py
```

拿自己的截图检查“打码是否安全”（例如自查用）：

```bash
# 1) 找马赛克矩形（浅色模式默认；深色模式加 --ink-sign 1）
python -m mosaic_recover list my_chat.png --block 9

# 2) 尝试解码：--counts 的 y0 由 list 输出，等号右边是估计字数
python -m mosaic_recover decode my_chat.png --block 9 --counts 284=7,338=8 --out out.json

# 深色截图：深底浅字用 --ink-sign 1；绿气泡用 G 通道
python -m mosaic_recover list my_dark_chat.png --block 9 --ink-sign 1
python -m mosaic_recover decode my_dark_chat.png --block 9 --channel 1 --bg 210 --ink-sign 1 --counts 190=2
```

> 字体取自本机（`--fonts-dir` 可指定）。基准使用的是 Windows 的**微软雅黑**；Linux 上装一个度量相近的中文字体（如 Noto Sans CJK / 文泉驿）并传 `--fonts-dir` 即可。**边界曲线取决于字号与块大小的比例**，具体数值随字体会变化，但曲线形状不变（见下方字体扫描）。

## 原理

像素化马赛克把每个 B×B 块替换成均值。聊天文字以抗锯齿覆盖率 α∈[0,1] 画在背景 `BG`、墨色 `INK` 的气泡上：

```
原始像素 = BG + (INK − BG) · α
观测块值 = mean(原始像素)
对比度 D = (观测值 − BG) · sign = |INK − BG| · mean(块内 α)
```

所以对每个候选（字、字体、字号、笔位），我们渲染字形、把覆盖率按块做面积平均，再与观测块值比较。解码器在拟合单一标量对比度 `K = |INK − BG|` 后最大化解释方差 `R²`，并可拒绝物理上不可能的拟合（K 超出气泡颜色的合理范围）。

整套技术就是如此：**带语言先验的最大似然字模匹配**，不是逆变换。细节见 [`docs/how-it-works.md`](docs/how-it-works.md)。

### R² 陷阱

上面第二张图：隐藏真值是合成的 `祝你明天面试顺利`，9px 块马赛克后只有 26 个块均值。换不同字体/字号去解同一张马赛克，得到 8 个完全不同、且全部错误的字符串 —— 每一个的 **R² 都大于 0.995**。26 个观测、每字 3755 个候选，问题严重欠定；高分只代表“形状拟合上了”，不代表“就是原文”。脚本：[`benchmarks/make_r2_trap.py`](benchmarks/make_r2_trap.py)。

## 基准结果

随机 6 个 GB2312 一级汉字的精确块平均马赛克；微软雅黑 14px；每档 30 行；随机亚像素笔位。`known` = 解码器已知精确笔位（可达上界）；`searched` = 解码器同时搜索笔位偏移（8 行）。

| 块大小 | 逐字 top-1 | 逐字 top-5 | 整句全对 | 搜索对齐 top-1 |
|---:|---:|---:|---:|---:|
| 3 px | 100.0% | 100.0% | 30/30 | – |
| 4 px | 96.7% | 97.8% | 27/30 | – |
| 5 px | 90.0% | 93.3% | 23/30 | 85.4% |
| 6 px | 64.4% | 68.9% | 12/30 | – |
| 7 px | 51.7% | 63.3% | 10/30 | 47.9% |
| **9 px** | **6.1%** | **10.6%** | **0/30** | **6.2%** |
| 12 px | 0.6% | 1.7% | 0/30 | 0.0% |
| 14 px | 3.9% | 5.0% | 1/30 | – |

（3 / 12 / 14px 行的波动是每档仅 180 个字符的采样噪声。字号 12/14/16/18 的完整网格见 [`results/benchmark.csv`](results/benchmark.csv) 与 [`results/benchmark_summary.json`](results/benchmark_summary.json)。）

**经验公式：** 一个全角字（步进 `a`）身上的马赛克观测数约为 `(a / B)²`。14px 字 + 9px 块每字只剩 ≈2.4 个块值 —— 远少于从 3755 个候选里锁定一个字所需的约 20–30 个。字越大越危险：18px 字在 9px 块下仍有 52% 逐字 top-1，而 12px 字在 5px 块下掉到 64%。

<p align="center">
  <img src="results/figures/examples.png" alt="原图 vs 3/5/7/9/12px 马赛克" width="520">
</p>

### 字体扫描（字号固定 14px）

同一块大小下换不同字体（每档 20 行，基准同条件）。完整数据：[`results/font_sweep.csv`](results/font_sweep.csv)，图：[`results/figures/font_sweep.png`](results/figures/font_sweep.png)。

| 字体 | 类型/平台提示 | 3px | 5px | 7px | 9px | 12px |
|---|---|---:|---:|---:|---:|---:|
| Microsoft YaHei | Windows 微信 | 100% | 90.8% | 57.5% | 2.5% | 0% |
| Microsoft YaHei Bold | Windows | 100% | 96.7% | 62.5% | 8.3% | 0% |
| Microsoft YaHei Light | Windows | 100% | 83.3% | 52.5% | 2.5% | 0% |
| SimHei | Windows | 100% | 85.8% | 35.0% | 6.7% | 3.3% |
| DengXian | Windows Office | 100% | 83.3% | 60.8% | 16.7% | 0.8% |
| SimSun (宋体) | Windows | 100% | 81.7% | 43.3% | 18.3% | 2.5% |
| STXihei | 华文细黑（macOS 风格黑体替身） | 100% | 87.5% | 70.0% | 8.3% | 0% |
| Adobe Heiti Std | Adobe | 100% | 92.5% | 48.3% | 19.2% | 1.7% |
| Arial Unicode MS | 跨平台 | 100% | 82.5% | 63.3% | 8.3% | 0% |

**看点：** 不同字体的笔画粗细、字面大小会带来差异（9px 下从 2.5% 到 19.2% 不等，粗体、等线、宋体比细体略“抗马赛克”），但**没有任何一种字体能把 9px + 14px 从“基本不可还原”变成“可还原”**（最好的也 < 20%，整句全对都是 0/20）。真正的决定因素是块大小与字号的比例，而不是字体本身。

> 字体文件不在仓库里；用 `benchmarks/font_sweep.py` 在你的机器上即可补全你所在平台的字体（macOS 的苹方 PingFang、Android 的 Noto Sans CJK、Linux 的文泉驿等已写进候选列表，见 [`CONTRIBUTING.md`](CONTRIBUTING.md)）。

## 真实截图测试（均未能还原）

两张真实微信截图都测过，**都没能可靠还原**；详见 [`docs/negative-results.md`](docs/negative-results.md)。出于隐私，截图不在仓库里。

- **浅色截图** 568×713，5 个马赛克气泡，9×9px 块，约 14px 字。几何信息（块大小、矩形边界、列数）精确，字数估算约 1 / 2 / 7 / 8 / 6；用 5 种字体 × 4 种字号解码得到 R²≈0.99 但互相矛盾的字符串，**没有可靠文本**。
- **深色截图** 349×245，3 个气泡，9×9px 块 —— 深底浅字和绿底深字，圆角裁切还污染了边缘块。对两个短气泡（每字只剩 2×2 块 = 4 个观测）做了 3867² ≈ 1500 万对字符的穷举，得到满足物理约束、R²≈0.9999 的“答案”全是乱码（静史 / 屡茧 / 罩帘…）。

这与公开报道吻合：完全打码、没有上下文的截图失败；**带有部分明文/上下文**的截图才被破出来。上下文和残留明文提供的信息远多于马赛克本身。

## 什么情况下马赛克才可能被破？

| 条件 | 影响 |
|---|---|
| 块 B ≤ 5–7px 且是常见聊天字体 | 现实可被攻击的范围 |
| 每个字仍覆盖 ≳5×5–7×7 个块 | 逐字可靠匹配的必要条件 |
| 字体/字号/笔位未知 | 大幅惩罚；没有参照文本时通常致命 |
| 有部分明文或同字体的参照截图 | 巨大帮助 —— 给出字体、字号、字距、上下文 |
| 常见短语 / 聊天上下文 | 把候选缩小；把“top-50”变成貌似合理的文本 |
| 深色模式、绿气泡、圆角裁切、多行文本 | 更多未知量；边缘块必须剔除 |
| 9px 块 + 14px 中文 | 逐字准确率只有个位数百分比；没有额外先验则不可用 |

## 防护

如果你想隐藏截图中的文字，要知道**像素化马赛克是有损平均，不是脱敏**。请用：

1. **不透明纯色块**（例如 100% 不透明的黑/白矩形完全覆盖），或
2. **裁剪**掉敏感区域，或
3. 重新渲染导出 —— 绝不要在原图上叠一层半透明笔刷或模糊。

高斯模糊和半透明笔刷同样可以还原（反卷积 / 对比度拉伸），不在本仓库范围内。更多见 [`docs/defense.md`](docs/defense.md)。

## 仓库结构

```
mosaic_recover/      工具包：regions.py, engine.py, synthetic.py, cli.py
benchmarks/          run_benchmark.py（完整网格 + 图）, font_sweep.py（字体扫描）,
                     make_r2_trap.py, make_safety_boundary.py
results/             benchmark.csv / _summary.json / font_sweep.csv / figures/*.png
tests/               test_engine.py + run_tests.py（无 pytest 也能跑）
docs/                how-it-works.md, negative-results.md, defense.md
examples/            完全由合成文本生成的示例图
```

## 范围与伦理

这是一个**测量与教育**项目：量化像素化留下了多少信息，说明为什么“R² = 0.999”不是还原出的文字，并帮人们选择安全的脱敏方式。请只在自己拥有或明确获准测试的图片上使用；不要用它窥探他人私聊。欢迎贡献新字体、字号与平台实验 —— 请只用合成数据（见 [`CONTRIBUTING.md`](CONTRIBUTING.md)）。

## License

MIT，见 [`LICENSE`](LICENSE)。基于本工作请保留出处链接。
