# MosaicLeak

**中文** | [English](README.md)

[![CI](https://github.com/Deng-Yao/mosaic-recover-bench/actions/workflows/ci.yml/badge.svg)](https://github.com/Deng-Yao/mosaic-recover-bench/actions/workflows/ci.yml)
[![Release v1.0](https://img.shields.io/badge/release-v1.0-blue.svg)](https://github.com/Deng-Yao/mosaic-recover-bench/releases/tag/v1.0)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776ab.svg)](pyproject.toml)
[![GitHub stars](https://img.shields.io/github/stars/Deng-Yao/mosaic-recover-bench?style=social)](https://github.com/Deng-Yao/mosaic-recover-bench/stargazers)

**像素化马赛克到底还剩下多少中文信息？** 一个可复现的基准与工具包：量化“马赛克能挡住什么”，并展示为什么“拟合得分很高”不等于“还原出了原文”。

<p align="center">
  <img src="examples/demo.gif" alt="合成演示动图：同一行文字在 3、5、7px 块下被逐字还原；9px 与 12px 块下解码器给出错误文字，但 R² 仍高于 0.99" width="820">
</p>

> **演示动图**（[`examples/demo.gif`](examples/demo.gif)，8 帧，循环 18 秒，194 KB）：一行合成文字 `这份方案周五提交`，微软雅黑 14px，3755 个汉字的候选库，解码器已知精确笔位。图中的每个预测、命中数和 R² 都是 [`examples/make_demo_gif.py`](examples/make_demo_gif.py) 调用真实解码器的输出，没有手写结果。3 / 5 / 7px 块：逐字全对。9px：`氛轮频庞蘸耻疆司`（0/8 字正确，R² = 0.9988）。12px：`傅浴予蛾服温躇学`（0/8，R² = 0.9998）。全程不涉及任何真实截图。

<p align="center">
  <img src="results/figures/safety_boundary_zh.png" alt="马赛克安全边界：块越大越安全，字越大越危险" width="820">
</p>

> 微软雅黑 14px，每行 6 个随机 GB2312 一级汉字，每档 30 行，精确 B×B 块平均马赛克。解码器已知精确笔位（最好情况）。右图是完整的字号 × 块大小热力图。原始数据见 [`results/benchmark.csv`](results/benchmark.csv)。

## 先说结论

- **块 ≤ 5px：像素化几乎什么都挡不住** —— 3px 块逐字 100%，5px 块 90%。
- **7px 块：五五开** —— 逐字约 52%，整句全对只有 10/30。
- **9px 块：逐字 6%，整句 0/30** —— 基本靠猜。
- **≥ 12px 块：什么都剩不下** —— 对 12–14px 的字成立。字越大，能“扛住”的块也越大（18px 字配 9px 块仍有 52%）。
- **真正的杠杆是上下文/候选集，而不是更好的像素反演。** 9px 块下，如果把行文换成非常常见的词，但解码器仍要在全部 3755 个汉字里选，纯像素准确率几乎没有变化（5.8% 对 5.2% top-1，差异不显著）。可一旦告诉解码器“答案就是最常用的 N 个双字词之一”（N = 30–800），它在每个 N 的 60 次试验里都排对了词（100%；这是已知精确对齐、封闭候选集下的上界）。见[上下文与词频先验实验](#上下文或词频先验会改变边界吗)。
- **高斯模糊和半透明笔刷也不安全。** 同一行合成文字上，σ = 1–2px 的高斯模糊、90–99% 不透明的黑色笔刷都能被相应解码器 8/8 还原；只有 100% 不透明纯色填充或裁剪什么都不剩。见[其他打码方式](#其他打码方式模糊半透明笔刷与纯色填充)。
- **拟合得分会说谎**：9px 块下，6 种不同字体/字号都能把同一张马赛克拟合到 **R² > 0.995**，却给出 6 个互不相同、全部错误的“答案”。见 [R² 陷阱](docs/how-it-works.md#the-r2-trap)。
- **公开的“AI 扒马赛克”案例与我们的结果并不矛盾。** 据报道成功的案例用了多得多的“每字块数”、极小的候选集（一个英文单词、数字）、猜中的精确字体、多张截图或部分明文；而记者把文字全部打码、没有上下文的截图失败了。我们没有复现这些案例——请看[与公开报道的对比及注意事项](docs/public-reports.md)。

## 为什么做这个项目

在一波“多模态大模型能扒掉微信马赛克”的刷屏之后，我们从零复现了这项能力背后的真实技术，并测量了它的边界。它不是魔法：像素化马赛克把每个 B×B 块替换成块内像素均值，而固定字体的聊天界面把“还原文字”变成了**对着字模库做模板匹配 + 语言先验**。新闻报道也分成两派：记者把文字全部打码、没有上下文的截图始终没能还原；后来给了一张保留部分明文、带有上下文的截图，AI 用约 22 分钟才猜出了大部分。

本仓库把这套实验打包成以下几部分：

| | |
|---|---|
| **基准** | [`benchmarks/run_benchmark.py`](benchmarks/run_benchmark.py) —— 合成文本、精确块平均马赛克，测量准确率随块大小 / 字号 / 对齐先验的变化；主图由 [`make_safety_boundary.py`](benchmarks/make_safety_boundary.py) 生成 |
| **字体扫描** | [`benchmarks/font_sweep.py`](benchmarks/font_sweep.py) —— 9 种 Windows 可用中文字体（雅黑常规/粗/细、黑体、等线、宋体、华文细黑、Adobe 黑体、Arial Unicode）同条件对比；PingFang/Noto/文泉驿已列入候选，装了即可测 |
| **上下文 / 词频先验** | [`benchmarks/context_prior.py`](benchmarks/context_prior.py) —— 9px 块下：随机汉字 vs 常用词行 vs 封闭常用词候选集 |
| **其他打码方式** | [`benchmarks/other_masks.py`](benchmarks/other_masks.py) —— 同一行文字上的高斯模糊、半透明黑笔刷、100% 纯黑与裁剪 |
| **工具包** | [`mosaic_recover/`](mosaic_recover/) —— 自动找马赛克矩形、渲染字模、束搜索 + 物理对比度约束解码；只依赖 `numpy` + `Pillow` |
| **负结果** | [`docs/negative-results.md`](docs/negative-results.md) 两张真实截图（浅色/深色）**未能还原**的完整记录 |
| **公开报道对比** | [`docs/public-reports.md`](docs/public-reports.md) —— 刷屏报道说了什么、和我们的数字如何对应、该怎么读这些说法 |
| **防护** | [`docs/defense.md`](docs/defense.md) 应该怎么正确打码 |

## 快速开始

```bash
pip install -e .            # 只依赖 numpy + Pillow；matplotlib 仅用于画图

# 自包含合成演示 —— 不需要任何截图
python -m mosaic_recover demo --block 9 --text "祝你明天面试顺利"
python -m mosaic_recover demo --block 3,5,7,9,12

# 重新生成演示动图 examples/demo.gif（约 5 秒，只用 Pillow）
python examples/make_demo_gif.py

# 复现基准 + 图（笔记本约 4 分钟）
python benchmarks/run_benchmark.py --trials 30 --sizes 12,14,16,18 --blocks 3,4,5,6,7,9,12,14
python benchmarks/make_r2_trap.py
python benchmarks/make_safety_boundary.py            # 英文图；加 --lang zh 生成中文版 safety_boundary_zh.png

# 字体扫描（约 2 分钟）
python benchmarks/font_sweep.py --trials 20 --blocks 3,4,5,6,7,9,12 --size 14

# 上下文/词频先验（约 2 分钟）与其他打码方式（约 15 秒）
python benchmarks/context_prior.py --trials 100 --prior-trials 60
python benchmarks/other_masks.py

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

> 字体取自本机（`--fonts-dir` 可指定；环境变量 `MOSAIC_FONTS_DIR` 可把搜索限定在单个目录）。基准使用的是 Windows 的**微软雅黑**；Linux 上装一个度量相近的中文字体（如 Noto Sans CJK / 文泉驿）并传 `--fonts-dir` 即可。**边界曲线取决于字号与块大小的比例**，具体数值随字体会变化，但曲线形状不变（见下方字体扫描）。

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

<p align="center">
  <img src="results/figures/r2_trap.png" alt="高 R² 不等于还原成功" width="760">
</p>

上面这张图：隐藏真值是合成的 `祝你明天面试顺利`，9px 块马赛克后只有 26 个块均值。换不同字体/字号去解同一张马赛克，得到 8 个完全不同、且全部错误的字符串 —— 每一个的 **R² 都大于 0.995**。26 个观测、每字 3755 个候选，问题严重欠定；高分只代表“形状拟合上了”，不代表“就是原文”。脚本：[`benchmarks/make_r2_trap.py`](benchmarks/make_r2_trap.py)。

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

## 上下文或词频先验会改变边界吗？

主基准用的是**随机** GB2312 汉字 —— 对攻击者来说最难的情况：没有常用词、没有语法、没有上下文。真实消息里全是高频词，人（或大模型）会用上下文缩小候选。我们在 **9px 块**下测了这能带来什么（微软雅黑 14px，每行 6 字，已知精确对齐，同样的合成协议）。数据：[`results/context_prior.json`](results/context_prior.json)、[`results/context_prior.csv`](results/context_prior.csv)；脚本：[`benchmarks/context_prior.py`](benchmarks/context_prior.py)。

<p align="center">
  <img src="results/figures/context_prior.png" alt="上下文先验实验：只靠像素时随机汉字与常用词行的准确率都在 5% 左右；若答案被限定在 N 个常用词里，排序 100% 正确" width="820">
</p>

| 实验 | 解码器拿到什么信息 | 逐字 top-1 | 逐字 top-5 | 整句全对 |
|---|---|---:|---:|---:|
| **A. 随机汉字**，全字表 | 100 行 / 600 字；在全部 3755 个汉字里选 | 5.2% | 8.3% | 0/100 |
| **B. 常用词行**，全字表 | 每行 3 个随机词（取自 top-800 双字词），100 行 / 600 字；**同样**的 3755 字候选库，解码时不给任何先验 | 5.8% | 12.2% | 0/100 |
| **C. 先验受限**，N = 30 / 100 / 300 / 800 | **告诉**解码器答案是 N 个最常用双字词之一；对这 N 个词逐个做模板匹配打分（每个 N 做 60 次试验） | 每个 N 都是 **100% 词准确率** | — | — |

怎么读这组结果：

- **只把文字换成常用词，纯像素匹配并不会变好。** B 相对 A 只高 0.7 个百分点，600 字里对了 35 个对 31 个 —— 两比例 z = 0.51，p ≈ 0.61，是噪声。9px 下像素本身就没有区分度；用常用词既不改变候选库，也不改变证据。
- **缩小候选集才是决定性的。** 当解码器知道答案是 N 个常用词之一（最多到 N = 800），每个 N 的 60 次试验都把真词排在第一。从 ~5% 到 100% 的差距，是**来自像素之外的信息**：语义/上下文先验，这里模拟成一份封闭词表。
- **这是乐观的上界，不是对真实聊天的断言。** C 假设笔位精确、真词确实在表里；而且靠前的候选分数非常接近（例如 `应该` 与 `业务` 的 R² 约为 1.00 对 0.995），仅凭像素分数并不能有把握地区分。真实的大模型读着对话，能带来远比词频表丰富的先验 —— 也可能猜错。词表取自 jieba 词典中最高频的 800 个双字词（[`benchmarks/data/common_words_zh.txt`](benchmarks/data/common_words_zh.txt)）。

## 其他打码方式：模糊、半透明笔刷与纯色填充

主基准只讨论像素化。截图编辑器里其他工具呢？在同一行合成文字 `本月团队发了奖金`（微软雅黑 14px，8 个字）上逐个测试，使用像素级解码器，已知精确字体、字号、笔位，候选库为 653 个字符（常用词表里出现过的 651 个不同汉字，加上这句自己的字）。数据：[`results/other_masks.json`](results/other_masks.json)、[`results/other_masks.csv`](results/other_masks.csv)；脚本：[`benchmarks/other_masks.py`](benchmarks/other_masks.py)。

<p align="center">
  <img src="results/figures/other_masks.png" alt="同一行文字在高斯模糊、对比度拉伸后的半透明黑笔刷、9px 像素化与纯黑填充下的样子" width="860">
</p>

| 施加的打码方式 | 解码器看到的东西 | 逐字正确（top-1） | R² |
|---|---|---:|---:|
| 高斯模糊 σ = 1.0px | 模糊后的图像；字模用同样的 σ 模糊 | 8/8 | 0.7629 |
| 高斯模糊 σ = 2.0px | 同上 | 8/8 | 0.5048 |
| 高斯模糊 σ = 3.0px | 同上 | 1/8 | 0.3544 |
| 黑色笔刷，90% 不透明 | 线性对比度拉伸回 [墨色, 背景] | 8/8 | 0.9995 |
| 黑色笔刷，95% 不透明 | 同上 | 8/8 | 0.9984 |
| 黑色笔刷，99% 不透明 | 同上 | 8/8 | 0.9315 |
| 像素化 9px（参照） | 块均值，同一字符集上的块级解码器 | 1/8 | 0.9970 |
| **100% 不透明纯黑** | 什么都没有（单一常量） | **0/8 —— 不可还原** | — |
| **裁剪 / 移除区域** | 什么都没有 | **0/8 —— 不可还原** | — |

**请诚实地读这张表：**

- 这是**理想的合成条件**：精确整数位置渲染，没有 JPEG、没有缩放、没有截图噪声、没有圆角裁切，字体/字号/笔位全部已知，也没有抗锯齿失配。真实编辑器用的模糊半径未知，事后还可能重采样。
- 模糊的情况下，解码器被告知了真实的 σ，并把每个字模按同样的 σ 模糊；真实攻击者需要自己估计 σ，模糊更大或未知时会更难。但即便如此，σ 到 2px 仍被完整还原，σ = 3px 也还猜对了 1 个字。模糊是有损滤波，不是单向门。
- 笔刷的“对比度拉伸”用到了观测到的最小值和最大值（也就是已知的气泡背景与墨色）。90–99% 不透明的黑笔刷在 8 位图里留下的暗部数值仍然彼此不同，重新拉伸就能看出字形。100% 不透明时所有像素变成同一个值，什么都不剩。
- **安全的选择是那些不留下任何原始像素信息的做法：用 100% 不透明纯色填满整个气泡、裁剪掉，或重新渲染。** 详见 [`docs/defense.md`](docs/defense.md)。

## 真实截图测试（均未能还原）

两张真实微信截图都测过，**都没能可靠还原**；详见 [`docs/negative-results.md`](docs/negative-results.md)。出于隐私，截图不在仓库里。

- **浅色截图** 568×713，5 个马赛克气泡，9×9px 块，约 14px 字。几何信息（块大小、矩形边界、列数）精确，字数估算约 1 / 2 / 7 / 8 / 6；用 5 种字体 × 4 种字号解码得到 R²≈0.99 但互相矛盾的字符串，**没有可靠文本**。
- **深色截图** 349×245，3 个气泡，9×9px 块 —— 深底浅字和绿底深字，圆角裁切还污染了边缘块。对两个短气泡（每字只剩 2×2 块 = 4 个观测）做了 3867² ≈ 1500 万对字符的穷举，得到满足物理约束、R²≈0.9999 的“答案”全是乱码（静史 / 屡茧 / 罩帘…）。

这与公开报道吻合：完全打码、没有上下文的截图失败；**带有部分明文/上下文**的截图才被破出来。上下文和残留明文提供的信息远多于马赛克本身。

## 与公开报道的对比

有几篇“AI 扒掉马赛克”的报道刷了屏，读者常问：为什么我们的 9px 结果这么悲观，而报道里几乎能完美还原？简短的回答是：**条件不同**。我们的合成基准故意把候选集设成对攻击者最坏的情况（3755 个随机常用汉字里的生字），同时在笔位和字体上给了最好的条件；而刷屏案例通常每字有更多块、候选集极小（一个英文单词、数字）、猜中了精确字体、用了多张截图或部分明文 —— 再加上一个能跑几十条命令、每个气泡花几分钟的交互式智能体。

| 公开案例（我们未复现） | 报道中的设置 | 对照我们的边界 |
|---|---|---|
| [新智元 / 智源](https://hub.baai.ac.cn/view/60773)（英文版：[36Kr EU](https://eu.36kr.com/en/p/4115508681836293)）—— “GPT-6.3 Astra” 去重度马赛克 | 约 14×14px 的重马赛克，但**一个字只占约 4×4 个块**；对比 PingFang 字体；9 分 06 秒，约 40 个字“几乎完全正确”；另一段随机句子用了 27 条命令 / 9 分 22 秒认出 `Anthropic` | 一个字占 4×4 个块属于我们表里的**容易**区间：14px 字配 4px 块是 96.7% top-1、27/30 整句全对；3px 块是 100%。英文单词是极小的候选集。“几乎全对”不等于全对。我们没有测试所宣称的模型或厂商。 |
| [第一财经 / 南方+](https://www.nfnews.com/content/5yppNQvEyp.html) —— 记者实测 | 对**完全打码、没有上下文**的截图试了 3 次都失败（只能从气泡宽度估字数）；换一张**保留了部分明文/上下文**的截图后，约 22 分钟猜出大部分，个别标点有误 | 与我们的[负结果](docs/negative-results.md)和上下文先验实验一致：完全打码、无上下文是困难情形；部分明文提供了候选集。文中专家也建议用不透明纯色块。 |
| [阿里云开发者社区](https://developer.aliyun.com/article/1801024) —— 五种打码“玩法” | 像素马赛克配合**自建 27000+ 字形库**还原了带数字的句子；约 7.5px 半径的高斯模糊还原；**约 96.47% 不透明**的 iPhone 标记笔拉伸后还原；**100% 纯黑失败** | 方向与我们的[其他打码方式](#其他打码方式模糊半透明笔刷与纯色填充)实验一致（模糊和半透明笔刷泄露；100% 不透明不泄露）。27000+ 字形库加已知字体，是比我们 653–3755 字更强的攻击者。 |
| [IT之家](https://www.ithome.com/1/043/767.htm) / [泡泡网](https://www.pcpop.com/article/6965771.shtml) —— 博主笪屹超人 | **3 张截图、残留笔画、6763 字**匹配集；1 分 51 秒；并称单个马赛克块 ≥ 20×20px 就无法识别 | “残留笔画”和多张截图说明输入不是干净的全遮盖马赛克；大块不可识别的说法与我们的边界一致（块/字比例越大，还原越崩溃）。 |

带来源、注意事项和解读要点的完整表格见 [`docs/public-reports.md`](docs/public-reports.md)（英文）。所有外部说法均按原文转述，本项目**没有**独立验证；仓库中不含任何真实截图。

## 什么情况下马赛克才可能被破？

| 条件 | 影响 |
|---|---|
| 块 B ≤ 5–7px 且是常见聊天字体 | 现实可被攻击的范围 |
| 每个字仍覆盖 ≳5×5–7×7 个块 | 逐字可靠匹配的必要条件 |
| 字体/字号/笔位未知 | 大幅惩罚；没有参照文本时通常致命 |
| 有部分明文或同字体的参照截图 | 巨大帮助 —— 给出字体、字号、字距、上下文 |
| 常见短语 / 聊天上下文 | 把候选缩小；把“top-50”变成貌似合理的文本。我们的实验里，只换成常用词（全字表）在 9px 下没有帮助；把答案限定在 N ≤ 800 的封闭词表里则 100% 排对 |
| 深色模式、绿气泡、圆角裁切、多行文本 | 更多未知量；边缘块必须剔除 |
| 9px 块 + 14px 中文 | 逐字准确率只有个位数百分比；没有额外先验则不可用 |

## 防护

如果你想隐藏截图中的文字，要知道**像素化马赛克是有损平均，不是脱敏**。请用：

1. **不透明纯色块**（例如 100% 不透明的黑/白矩形完全覆盖），或
2. **裁剪**掉敏感区域，或
3. 重新渲染导出 —— 绝不要在原图上叠一层半透明笔刷或模糊。

我们的[其他打码方式实验](#其他打码方式模糊半透明笔刷与纯色填充)在合成数据上证实了这一点：σ 到 2px 的高斯模糊、90–99% 不透明的黑色笔刷都被完整还原；100% 纯黑和裁剪什么都不剩。更多见 [`docs/defense.md`](docs/defense.md)。

## 局限

- **合成且理想化。** 文字以整数位置、微软雅黑干净渲染；马赛克是精确块均值，没有 JPEG、缩放、截图噪声或色彩管理。真实截图多了未知的字体、字号、亚像素相位、圆角和压缩 —— 通常更难，但我们没有量化每个因素。
- **已知对齐、已知字体、已知字数。** 主基准把精确笔位、字体、字号和字数都交给了解码器；`searched` 行只探测小范围偏移；`demo` 命令行和动图沿用同样的最好情况设定。真实攻击者必须搜索或猜。
- **单一字表、单一语言。** 主表是随机的 GB2312 一级汉字（3755 个）。数字、英文字母、标点、emoji、繁体中文和混合文本的候选集不同（往往小得多），不在主表的覆盖范围内。我们的[其他打码方式](#其他打码方式模糊半透明笔刷与纯色填充)和[上下文先验](#上下文或词频先验会改变边界吗)实验用的是更窄的 653 字候选库，不能与主表直接比较。
- **上下文先验的 100% 是上界。** 它假设真词在封闭词表内、对齐精确，而且靠前候选的分数非常接近。它衡量的是缩小候选集的价值，不是任何真实大模型的准确率。
- **其他打码方式是一项独立的小实验。** 一行文字、一种字体、8 个字、8 位合成、无重采样；模糊解码器知道 σ，笔刷解码器知道极值。结论说明的是方向（模糊/半透明会泄露，不透明填充不会），不是普适成功率。
- **样本量小。** 主基准每档 30 行（180 字），字体扫描每档 20 行，上下文先验每档 100 行、每个 N 60 次试验，其他打码每种一行。几个百分点的差异是采样噪声。
- **真实截图的负结果只有两张**，不是普查；见 [`docs/negative-results.md`](docs/negative-results.md)。
- **公开报道对比不是复现。** 见 [`docs/public-reports.md`](docs/public-reports.md)。

## 仓库结构

```
mosaic_recover/      工具包：regions.py, engine.py, synthetic.py, cli.py
benchmarks/          run_benchmark.py（完整网格 + examples 图）, font_sweep.py（字体扫描）,
                     make_r2_trap.py, make_safety_boundary.py, context_prior.py, other_masks.py,
                     data/common_words_zh.txt（按词频排序的 800 个双字词）
results/             benchmark.csv / _summary.json, font_sweep.csv/.json, context_prior.csv/.json,
                     other_masks.csv/.json, figures/*.png
tests/               test_engine.py + run_tests.py（无 pytest 也能跑）
docs/                how-it-works.md, negative-results.md, defense.md, public-reports.md
examples/            make_example.py, make_demo_gif.py, demo.gif, demo_pair_*.png（全部合成）
CHANGELOG.md         发布说明与版本记录
```

## 范围与伦理

这是一个**测量与教育**项目：量化像素化留下了多少信息，说明为什么“R² = 0.999”不是还原出的文字，并帮人们选择安全的脱敏方式。请只在自己拥有或明确获准测试的图片上使用；不要用它窥探他人私聊。欢迎贡献新字体、字号与平台实验 —— 请只用合成数据（见 [`CONTRIBUTING.md`](CONTRIBUTING.md)）。

## License

MIT，见 [`LICENSE`](LICENSE)。基于本工作请保留出处链接。
