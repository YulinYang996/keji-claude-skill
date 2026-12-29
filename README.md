# 科技claude · AI 科技视频剪辑包装 Skill

默认制作 16:9 横屏，支持竖屏、真人和不出镜视频。基于方木 9 条、FredTalk 41 条和 NanXi 10 条样片的拆解，按口播决定什么时候给真实证据、带观众操作、用动画解释或回到真人。三种方法可以在同一条片里使用。

## 安装与调用

把包含 SKILL.md、references 和 scripts 的整个目录安装到所用 Agent 的技能目录，例如 `~/.claude/skills/科技claude/`。保留原有目录结构。使用项目自己的素材和品牌，默认暗底沿用 Juer ORIGINAL。

- 「用科技claude，按这篇口播拆 16:9 分镜，逐句标清素材来源、缩放理由、省略条件和验收方法。」
- 「剪这段 AI 安装教程，连续操作保留原页，小按钮再放大，最后给出实际调用结果。」
- 「审这条工具测评，指出哪些镜头缺少证据、遮挡按钮或来不及读，按时间码给修改方法。」

## 使用顺序

1. 先读 [主 Skill](./SKILL.md) 选择画面和节奏。录屏能看清就保留，推近、回真人和换底色都由内容触发。
2. 使用 [15 项分镜模板与三轮验收](./references/shot-plan-and-qa.md)，按实际需要查以下参考。
3. 操作和实测优先用自有录屏，抽象句或黑底需要画面时按句意检索外部素材。素材脚本支持环境检查、搜索和下载，剪辑 Agent 负责筛选、标注和整理清单。

| 需求 | 参考 |
| --- | --- |
| 方木操作引导 | [9 条样片与转场](./references/decision-matrix-and-transitions.md) · [10 种录屏手法](./references/screen-demo-playbook.md) |
| FredTalk 视觉设计 | [12 个动画组件与 7 种文字背景](./references/fred-keynote-and-3d-playbook.md) |
| NanXi 情境叙事 | [横屏剪辑手册](./references/nanxi-playbook.md) · [236 段时间轴](./references/nanxi-timeline.md) |
| 视觉节奏与音画核对 | [三级事件、实测基准与操作说明](./references/visual-rhythm.md) · [自动检测脚本](./scripts/analyze_visual_rhythm.py) |
| Juer 出镜与改稿 | [审片规则、人像形态菜单、改稿流程](./references/juer-review-rules.md) · [项目协作记录](./CLAUDE.md) |
| 统一包装 | [色板、字幕、安全区与 12 种信息卡](./references/visual-and-card-spec.md) · [品牌底板脚本](./scripts/render_juer_bg.py) |
| 按需补充素材 | [三路 B-roll 工作流](./references/auto-broll-workflow.md) · [检索脚本](./scripts/broll_fetcher.py) · [可选配置](./.env.example) |

## 本地检测成片节奏

在 Skill 根目录运行以下命令。需要 Python、NumPy、SciPy、OpenCV、FFmpeg 与 ffprobe，详见[安装和使用说明](./references/visual-rhythm.md)。

```bash
python3 scripts/analyze_visual_rhythm.py "成片.mp4" --out "检查/成片第一版"
```

输出新目录中的 `rhythm.md` 和 `frames.csv`，可按时间码回看主区长停留、密集变化与底区活动。附加 `--events checked.csv` 可统计已核对的有效动作、主要换景和关键词偏移。
