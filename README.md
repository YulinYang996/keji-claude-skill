# 科技claude · 发布会级科技 AI 视频统一剪辑包装 Skill

一套专为 **AI 工具实操、深度评测盘点与硬核科技教程** 打造的统一全链路剪辑包装 Skill（主力 16:9 横屏，兼容 9:16 竖屏转译，**出镜与不出镜视频完全通用**）。

整合方木 AI 实操 9 条、FredTalk 横屏 41 条与 NanXi 横屏 10 条的剪辑经验，内置三路自动找 B-roll 引擎。

## NanXi 横屏剪辑

- [16:9 剪辑手册](./references/nanxi-playbook.md) 收录选材、缩放、字幕、配色、版式、验收和 60 秒示例分镜。
- [10 条样片时间轴](./references/nanxi-timeline.md) 按 236 个讲解段索引口播与画面动作。
- 调用示例「按 NanXi 风格拆这条 16:9 AI 教程，逐句标出真人、录屏、示意动画和推拉镜头，写明什么时候省略。」

## 目录结构

```text
科技claude/
├── SKILL.md                                     # 主 Skill 指令（三大高反差画布、出镜4态挂载、双层频率、6大高级感密码、统一决策矩阵、自动B-roll、QA）
├── README.md                                    # 仓库说明文档
├── .env.example                                 # 可选 Pexels/Pixabay 免费 API Key 配置模板（不填也能免 Key 兜底运行）
├── scripts/
│   ├── broll_fetcher.py                         # 内置三路自动找 B-roll CLI（零第三方依赖：stock / clip / science）
│   └── render_juer_bg.py                        # 内置「Juer ORIGINAL」交替漂浮暗舞台底板一键渲染脚本（16:9 / 9:16 通用）
└── references/
    ├── fred-keynote-and-3d-playbook.md          # 12 大招牌动画组件库、1.2–1.5s 视觉变化频率实测、6 大高级感密码、7 大文字背景与 4 大素材审美
    ├── screen-demo-playbook.md                  # 屏幕演示 10 大高阶巧思完全手册
    ├── decision-matrix-and-transitions.md       # 五维载体路由规则、帧级转场参数与实证样本表
    ├── visual-and-card-spec.md                  # 全局色彩/字体/安全区令牌 + 12 大结构化信息卡组件库
    ├── nanxi-playbook.md                       # 横屏剪辑手册与验收方法
    ├── nanxi-timeline.md                       # 10 条样片的 236 段索引
    └── auto-broll-workflow.md                   # 自动 B-roll 检索、精准切片下载与合规入轨工作流
```

## 核心亮点

- **出镜与不出镜彻底打通**：无论是否真人出镜，统一共用「Apple Keynote 纯白画布 ↔ 深炭黑聚光/水印暗舞台 ↔ 全屏真人/电影大片」三大高反差画布；出镜人物通过全屏双翼/人后景深、`0.4s` 缩窗收圆 PiP、左方框分屏无痕挂载在任意动画组件之上。
- **双层视觉变化频率 + 6 大高级感密码**：巅峰节奏每 `1.2–1.5s` 一次组件级视觉微刷新（前 15 秒 `10–13` 变），严守 60% 留白降噪、90% 无彩色 + 10% 唯一强调色、100% vs 15% 不透明度聚焦、物理材质高阻尼零 Q 弹、纯白↔深黑交替洗眼。
- **12 大招牌动画组件 + 10 大屏幕演示巧思 + 12 大信息卡 + 7 大文字背景**：覆盖 3D 斜视小票/天平/暗柜/金属排行榜/老虎机/聚光切换、底窗压暗局部抽离、极速打字机红下划线、左词右图逐句预览、3D 微倾侧让位、字符串拆解等全套组件。
- **锁定专属品牌暗舞台底板**：内置 `scripts/render_juer_bg.py`，一键渲染深炭黑径向微光 + 实心粗体 `Juer` 与空心描边 `ORIGINAL` 奇数行向左/偶数行向右无缝漂浮底板（16:9 & 9:16 通用）。
- **内置三路自动找 B-roll 引擎**：集成 `scripts/broll_fetcher.py`（纯 Python 标准库 + `yt-dlp` + `ffmpeg`），按分镜自动检索并切片下载实拍空镜（`stock`）、官方发布/Demo（`clip`）与科普资料（`science`），同步输出带版权与来源微标的 `broll_manifest.md`。

## 安装与使用

将本目录放入你的 Agent Skills 目录（例如 `~/.gemini/config/skills/科技claude` 或 `~/.claude/skills/科技claude`），在对话中提及 `科技claude` 或要求策划/剪辑科技 AI 视频时即可自动触发。
