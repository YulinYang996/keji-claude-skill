# 自动 B-roll 素材检索与入轨工作流（内置 `broll_fetcher.py`）

先在分镜中写明缺少哪一段画面、想让观众看懂什么。操作和实测句已有录屏或真实结果时跳过。抽象句、情绪句或黑底需要画面时，按这句话的意思检索相近画面，不拿无关的本片录屏凑数。需要本人实测的镜头缺失时标待补录。

在 Skill 根目录运行下列命令。脚本负责检查环境、检索和下载，剪辑 Agent 负责筛选、核对来源和填写清单。视频检索与切片按需使用 yt-dlp 和 ffmpeg。

---

## 一、科技claude 专属 B-roll 选材红线（什么镜头该找 B-roll，什么镜头禁止找）

| 镜头需求 | 是否调自动 B-roll | 推荐路由 `--type` | 入轨包装方式（可按内容全屏） |
| :--- | :---: | :---: | :--- |
| **痛点/场景铺垫**（熬夜改表、堆满文件、团队开会、写代码） | ✅ | `stock` | 放入舞台 B 左侧 3D 微倾圆角白窗，或舞台 A 左右双翼小卡片 |
| **产品官方发布片 / 热点事件 / 开源工具实机 Demo / 科技大佬演讲** | ✅ | `clip` | 精准切片 `6–15s` 放入暗舞台圆角窗口，右上角标 `官方发布片` / `实机演示` |
| **AI 论文架构图 / 历史科技影像 / 芯片·数据中心·太空科普资料** | ✅ | `science` | 放入暗舞台配合 3D 侧让位或局部红圈放大，右上角标 `资料画面` / `论文局部` |
| **软件菜单点击、输入长提示词、模型倍率对比、测试核验** | ❌ 禁止用 B-roll | — | 优先真实录屏，目标过小时再放大。示意明确标注，实测需原始结果 |

---

## 二、按需查找 B-roll 执行流程

### Step 1：环境自检（首次运行）
```bash
python3 scripts/broll_fetcher.py check
```
- 默认画幅与 `科技claude` 保持一致：`--orientation landscape`（16:9 横屏）；若当前在做竖屏转译则改传 `--orientation portrait`。
- 输出目录：默认在当前视频工程目录下新建 `broll/`。

### Step 2：按分镜表自动拆解三路检索词
通读分镜表中标记为「需补 B-roll」的镜头，仅在对比或回扣同一对象时复用，归入三类路由并准备 **主检索词 + 备选词**：

| 路由 `--type` | 数据源（自动路由） | 检索词改写铁律 |
| :--- | :--- | :--- |
| **`stock`**（实拍空镜） | 已配 Key 用 **Pexels + Pixabay**；免 Key 自动回退 **YouTube 无水印空镜 + Wikimedia** | **必须翻译为具体英文视觉画面词**（主语 + 动作 + 场景/光线），禁用抽象词。出镜片优先选与实景同色系的素材，逐项核对授权和是否 AI 生成。例：“加班做周报” → `"tired office worker laptop desk night"` |
| **`clip`**（发布会/热点/Demo） | **YouTube (`yt-dlp` 检索 + 精准时间段切片)** | 用**英文原名 + 官方/场景词**。例：`"OpenAI keynote live demo"`、`"Three.js 3D animation showcase"` |
| **`science`**（科普/历史/论文资料） | **Wikimedia Commons + NASA + Internet Archive**（逐项核对授权） | 用**标准英文学科词/专有名词**。例：`"neural network data center server"`、`"silicon wafer microchip cleanroom"` |

### Step 3：并发/分批检索候选
```bash
python3 scripts/broll_fetcher.py search \
  --type stock \
  --query "developer coding laptop dark room" \
  --orientation landscape \
  --limit 5
```

### Step 4：择优筛选与精准切片下载
1. **画质与干净度**：优先 `1080p+`，避开带大号中文字幕、平台水印或解说画中画的二次剪辑视频；
2. **强制切片下载**：下载 `clip`（YouTube/发布会/演讲）时**严禁整段下载长视频**，务必带 `--start` 和 `--end` 仅截取需要的 `8–20s` 精华段；
3. **统一序号命名**（与分镜表一一对应）：`<序号>_<类型>_<简短中文描述>.<扩展名>`（如 `01_stock_深夜加班写周报.mp4`、`02_clip_GitHub开源动画演示.mp4`）。

```bash
python3 scripts/broll_fetcher.py download \
  --url "<download_url>" \
  --out "<输出目录>/02_clip_GitHub开源动画演示.mp4" \
  --start 00:00:12 \
  --end 00:00:24
```

### Step 5：生成 `broll_manifest.md` 并回填合规微标
由执行剪辑的 Agent 在素材目录创建 `broll_manifest.md`，包含：
- 总览（主题、画幅、素材数、本地路径）
- 映射表：`| 序号 | 对应分镜/台词 | 类型 | 本地文件名 | 来源与原链接 | 建议顶栏合规微标 | 授权/版权提示 |`
- 逐项记录授权依据、署名要求和不确定项。未核实的素材标为待确认，来源角标不能替代授权。
- 若需解锁 Pexels/Pixabay 高速无水印空镜，可将免费 Key 填入 `<SKILL_DIR>/.env`（参考 `.env.example`）。

---

## 三、异常处理
- 某渠道返回 `count: 0` 时，自动放宽英文关键词重试一次，或切换备用 `--sources`（`science` 无视频时可下载高清静态图并在暗舞台中做 `1.00 → 1.06` 缓推）。
- 单条链接下载失败或受地区限制时，自动顺延候选列表下一条，不中断整条视频的素材准备流程。
