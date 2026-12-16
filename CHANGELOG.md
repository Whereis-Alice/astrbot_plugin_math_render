# Changelog

## [v1.2.3] - 2026-12-17

### Fixed

- **彻底修复无本地浏览器（回退远程 `html_render`）时图卡被截断成 800×720 的问题**：
  - 将远程渲染 `options["full_page"]` 由 `False` 改为 `True` 并移除远程端不识别的 `selector` 选项，防止远程渲染服务按默认 800×720 视口腰斩长解答图卡。
  - 将模板 `body` 的 `min-height: 100vh` 改为 `min-height: auto`，避免短公式图卡底部出现大块留白；升级 `RENDER_CACHE_VERSION` 至 `v3` 自动失效旧截断缓存。

## [v1.2.2] - 2026-12-17

### Fixed

- **增强 Linux 中文字体自动发现**：当 Matplotlib 字体缓存未包含新安装的中文字体（如自定义安装的 `yahei.ttf` / 微软雅黑）时，通过 `fc-list :lang=zh` 动态发现并注册系统已安装的中文字体，彻底解决部分服务器内嵌图中文变成 `[字]` 方框的问题（与官 Bot 无关）。

## [v1.2.1] - 2026-12-16

### Improved

- **数电逻辑图视觉打磨**：
  - 按源端口自动错开正交布线的垂直干线位置并在分叉处绘制分支节点圆点，彻底消除多路输入线（如 A/B）竖线重叠。
  - 修正 `AND` 门右侧圆弧三次贝塞尔控制点与输出引脚连接，消除亚像素缝隙。
- **解答图卡区块标题智能适配**：当内嵌图卡为电路、波特图、逻辑电路、时序图、物理图、线性变换、概率分布等类型时，区块标签自动切换为对应的专业名称（如「逻辑电路图」「电路原理图」「物理示意图」），不再统一显示「函数图像」。

## [v1.2.0] - 2026-12-16

### Added

- **随插件内置 AstrBot 运行时 Skill（`skills/math-render-diagramming/SKILL.md`）**：安装插件后由 AstrBot Skill Manager 自动发现并注册，按需为 Agent 提供全套 30 种绘图模式（高数/线代/概率/复变/分形/模电电路/波特图/数电逻辑门/时序图/大学物理/自由画布）与平面几何/图卡的标准 JSON 范例和选型规则，显著提升首次出图命中率同时不增加平时对话 Token 负担。
- 更新 `build_math_render_upload_zip.py` 自动打包 `skills/` 目录。

## [v1.1.5] - 2026-12-16

### Fixed & Improved

- **`logic_circuit` 自动补全未声明的输入/输出端口**：当 LLM 只写了 `gates` 与 `wires`（如 `"from": "A", "to": "xor1.in1"`）而省略了顶层 `inputs`/`outputs` 时，自动在逻辑门左右两侧生成对齐的输入输出端子并完成正交连线。

## [v1.1.4] - 2026-12-16

### Improved

- 在 `AUTO_RENDER_PROMPT` 与 `PLOT_TOOL_AWARENESS_PROMPT` 中明确约束模型禁止绕过本插件改用 Python/代码沙箱手写 Matplotlib 画图（避免沙箱缺少中文字体出乱码且缺少标准电路/逻辑门符号），统一优先使用 `render_math_solution_card` 与 `plot_math_graph`。

## [v1.1.3] - 2026-12-16

### Fixed & Improved

- **增强 `logic_circuit` 数电逻辑图 LLM 写法兼容**：原生支持 `ports` 统一端口数组（`type: input|output`）以及在门对象内直接写 `inputs: ["in_a", "in_b"]` / `outputs: ["out_s"]` 自动连线，无需强制手写独立 `wires` 数组。
- **修复解题图卡 Markdown 表格紧跟标题行时未渲染为表格的问题**：自动在 `| ... |\n|---|` 前补齐空行，真值表等表格现在可稳定渲染为带边框的规范 HTML 表格。

## [v1.1.2] - 2026-12-16

### Fixed

- **修复自然预回复始终回退到固定兜底文案的问题**：适配 AstrBot 新版 `PersonaManager.resolve_selected_persona(umo=..., platform_name=...)` 签名与 3 元组返回值（同时兼容旧版 4 参数签名），不再因 `TypeError` 导致跳过 LLM 人设自然预回复。

## [v1.1.1] - 2026-12-16

### Fixed & Improved

- **增强 `circuit` 电路图 LLM 写法兼容性**：支持元件按中心坐标 `pos` + `id` 声明（自动推导垂直/水平朝向并注册 `.top`/`.bottom`/`.left`/`.right`/`.pos`/`.neg` 引脚别名）、支持 `nodes` 列表按 `id`+`pos` 声明，以及两阶段智能正交布线（自动避让跨元件连线）。
- **增强 `canvas` 图层别名兼容**：`function` 支持 `expr`、`fill_between` 支持 `expr1`/`expr2` 以及数组形式 `x_range`。

## [v1.1.0] - 2026-12-16

### Added

- **模电 / 数电 / 大学物理专业绘图引擎 (`science_plotting.py`，零新增外部依赖、按需懒加载)**：
  - `circuit`（模电/电路原理图）：支持电阻、电容、电感、直流/交流电压源、电流源、接地（GND）、电源轨（VCC）、开关、二极管/LED、三极管（NPN/PNP）、MOSFET（NMOS/PMOS）、运算放大器（Op-Amp）、电流/电压表、电流方向箭头与节点连线。
  - `bode_plot`（模电频响波特图）：支持传递函数多项式（`num`/`den`）或 `s`/`w` 符号表达式，绘制对数频率幅频（dB）+ 相频（°）双子图并自动标注 `-3 dB` 截止频率。
  - `logic_circuit`（数电逻辑门电路）：支持标准 `AND`/`OR`/`NOT`/`NAND`/`NOR`/`XOR`/`XNOR`/`BUF` 逻辑门、触发器（`DFF`/`JKFF`/`SRFF`）、`MUX` 与正交布线。
  - `timing_diagram`（数电时序波形图）：WaveDrom 风格多通道数字波形，支持 `0`/`1`/`X`/`Z`、数据总线块（`=` + `data`）、时钟上升/下降沿（`P`/`N`）与周期网格对齐。
  - `physics`（大学物理示意图）：覆盖力学受力分析（斜面、滑块、滑轮、力矢量与重力正交分解）、几何光学（凸/凹透镜按薄透镜公式自动光路追踪与实/虚像绘制）、电磁学（多点电荷电力线 + 等势面、匀强磁场 `×`/`⊙` 与粒子偏转轨迹）。
- **Math Render Studio WebUI 扩充至 20 套一键预设**：新增 RC 低通电路、波特图、半加器逻辑门、D 触发器与总线时序图、斜面滑轮受力分析、凸透镜成像光路图、电偶极子电力线 7 套理工科精选预设。
- 全部 5 种新引擎无缝支持 `plot_math_graph`、`/mathcanvas` 以及 `render_math_solution_card` 图卡内嵌。

## [v1.0.2] - 2026-12-16

### Fixed & Improved

- **修复 Linux 下 Matplotlib 绘图中文方框问题**：每次绘图前主动锁定 `font.family = ["sans-serif"]` 与完整 CJK 字体回退链（优先 `Noto Sans CJK SC` / `WenQuanYi` / `DejaVu Sans` / `Droid Sans Fallback`，并自动尝试注册系统常见 CJK 字体文件），防止被同进程其他插件覆盖字体配置；同步升级 `PLOT_CACHE_VERSION` 避免命中旧缓存。
- **增强 LLM 绘图参数别名兼容**：
  - `ode3d` 新增兼容 `dxdt`/`dydt`/`dzdt`、`x0`/`y0`/`z0` 与 `num_points`/`n_steps`。
  - `canvas` 的 `polygon` 图层新增兼容 `points`/`coords` 以及 `fill_color`/`edge_color`/`line_width`/`line_style`。
  - `integral` 新增兼容 `n_rects`/`num_rects`/`subintervals`、`lower_bound`/`upper_bound`。

## [v1.0.1] - 2026-12-16

### Improved

- **Math Render Studio 画廊直接看图**：画廊卡片直接展示高清缩略图，点击缩略图或「查看」按钮可在页面内弹出大图灯箱预览并同步更新右侧预览区（支持 ESC 关闭），同时保留独立的「下载」按钮；右侧预览图也支持点击放大查看。

## [v1.0.0] - 2026-12-16

### Added

- **大学数学可视化与自由多图层画布 (`advanced_plotting.py`)**：新增 13 种高级数学绘图模式，全面覆盖微积分（`integral` / `taylor` / `fourier`）、常微分方程与动力系统（`slope_field` / `phase_portrait` / `ode3d`）、线性代数（`linear_transform` / `matrix_heatmap`）、概率统计（`distribution` / `data_plot`）、复变函数（`complex_domain`）、分形（`fractal`）以及支持自由图层与多子图的 `canvas`（含线性规划不等式可行域 `region`）。
- 新增 `/mathcanvas`（别名 `/freeplot`、`/自由绘图`、`/高等数学绘图`）指令，支持直接通过 JSON 规格调用所有大学数学与自由画布绘图能力。
- **插件 WebUI：`Math Render Studio` (`pages/studio/` + `web_api.py` + `.astrbot-plugin/i18n/`)**：基于 AstrBot Plugin Pages + Bridge SDK，提供实时引擎监控、13 套大学数学与图卡一键预设、公式/解题卡/绘图实时工坊预览下载、渲染历史画廊与一键缓存清理。
- 新增 `LICENSE`（MIT）和 `tests/conftest.py`（支持仓库根目录直接 `pytest` 运行全部测试），补充 `tests/test_v1_refactor.py` 覆盖安全加固、全部 13 种大学数学绘图与 WebUI API。
- 重新设计现代霓虹玻璃质感 512×512 插件图标 `logo.png` 与 `logo.svg`。

### Changed

- **模块重构与工具收敛**：拆出独立的 `prompts.py`、`advanced_plotting.py`、`web_api.py`；将 12 个分散的绘图 LLM 工具收敛为单一全能工具 `plot_math_graph`（总工具数从 14 个精简至 3 个），大幅节省常规对话的 Tool Schema Token；非数学图片消息仅注入一句话轻提示。
- **性能与稳定性提升**：本地 Playwright 浏览器改为长驻实例复用（每次渲染隔离 `BrowserContext`，`terminate()` 优雅关闭）；发送前 PIL 图片压缩移至后台线程（`asyncio.to_thread`）。
- **打包升级**：`build_math_render_upload_zip.py` 支持自动打包 `pages/`、`.astrbot-plugin/` 与 `LICENSE`。

### Security & Fixed

- 加固 `conversion.py` 的 SymPy `parse_expr`，显式禁用 `__builtins__` 并增加字符白名单、黑名单与长度校验，消除表达式注入风险。
- 修复 `rendering.py` 的 Jinja2 模板转义（启用 `autoescape=True`）、Markdown 原始 HTML 标签清洗，并在 Playwright 渲染时增加请求白名单拦截，阻断 XSS 与 SSRF 风险。
- 为 `/mathimgcleanup` 与 `/plotclearcache` 增加管理员权限校验（`PermissionType.ADMIN`）。
- 修复 `/mathsolveimg` 出图失败时丢失文字答案的问题，现在会在渲染异常时自动降级返回已生成的文字解答。

## [v0.5.0] - 2026-09-01

### Added

- 新增根目录 `logo.png`（512×512）及可编辑的 `logo.svg`，AstrBot Dashboard 可直接识别插件图标。
- 新增 `/plotclearcache`（别名 `/plotcacheclear`、`/绘图缓存清理`），只清理绘图 PNG，不影响公式和解题图卡。
- 新增绘图缓存文件数/字节数上限、表达式长度/运算量/幂指数/坐标跨度限制，并在配置中开放调节。

### Changed

- `plotting` 与 `geometry` 的 Matplotlib/SymPy 依赖改为按需加载；普通公式渲染不会在插件启动时初始化绘图栈。
- 绘图操作移到后台线程并串行化 Matplotlib 全局状态，避免阻塞 AstrBot 事件循环；渲染失败时会主动回收 figure 和残留文件。
- 绘图缓存键加入渲染配置与采样密度指纹，修改 DPI、配色、视角或网格密度后会自动生成新图。
- 解答卡命中缓存时跳过几何图解析与绘制；默认关闭 HTML renderer 预热以降低启动内存峰值。
- 手动命令和 LLM 绘图工具兼容 `y=...`、`z=...`、`r=...` 及带标签的参数方程写法，并支持逗号、分号和换行分隔表达式。
- HTML 渲染的 Chromium 截图改为进程内串行执行，多人同时触发渲染时不再互相抢占浏览器上下文。
- 临时文件清理加入最小间隔节流，高频消息场景下不再每次渲染都全量扫描缓存目录。

### Fixed

- 修复绘图表达式可以携带未知变量/函数、过大采样配置或极端尺寸导致资源失控的问题。
- 修复绘图缓存中的空文件可能被误判为有效图片的问题。
- 修复形如 `sqrt(-1)`、含虚数单位的表达式导致 `ComplexInfinity` 内部报错的问题，现在会返回明确的“表达式取值非实数”提示。
- 公式图卡与几何图解缓存键补上渲染配置指纹，改字号、主题或图卡宽度后不会再复用旧图。

## [v0.4.13] - 2026-07-05

### Fixed

- 修复 LLM 工具直发图片在 aiocqhttp 返回 `retcode=1200` 超时时可能重复发送的问题：这类超时通常发生在平台已经发起发送后，插件现在会记录 warning 并停止 `event.send` 二次兜底，避免同一张解题图卡发两遍。
- 修复 `Context.send_message` 正常返回 `None` 时被误判为失败的问题；现在只有明确返回 `False` 才会进入下一条发送兜底链路。

## [v0.4.12] - 2026-07-05

### Added

- 融合参考插件的专项绘图能力，新增 `plot_3d_multiple`、`plot_3d_spherical`、`plot_implicit_3d`、`plot_vector_3d` 四个 LLM 工具，并新增手动命令 `/plot3dm`、`/spherical`、`/implicit3d`、`/vector3d`。
- `render_math_solution_card` 的 `plot_spec_json` 支持 `multiple_surfaces`、`spherical`、`implicit3d`、`vector3d`，可把多曲面、球坐标曲面、三维隐式曲面和三维向量图嵌入同一张解题图卡。
- README 详细补充绘图命令、LLM 工具选择规则、三维向量格式和新增 `plot_spec_json` 示例。

### Changed

- 扩展绘图工具提示、解题绘图提示和配置 schema 默认文案，让 bot 能区分 `z=f(x,y)` 曲面、多曲面对比、球坐标曲面、三维隐式曲面和三维参数曲线。

## [v0.4.11] - 2026-07-05

### Changed

- 强化 `plot_3d_parametric` 的渲染效果：三维参数曲线现在会按参数 `t` 渐变上色，并显示 `t` 色条，避免正确选中工具后仍只得到单色蓝线图。
- 为三维参数曲线缓存 key 加入渲染版本标记，升级后同一表达式会重新生成新样式图片，不会继续复用旧缓存。

## [v0.4.10] - 2026-07-05

### Fixed

- 强化三维绘图工具选择规则：`plot_3d_function` 只用于 `z=f(x,y)` 曲面，`x=...`、`y=...`、`z=...` 这类关于 `t` 的三维参数方程会被识别为 `plot_3d_parametric`。同时为 `plot_3d_function` 增加兜底转发，避免模型把三维参数曲线误当三维曲面时直接画错图。

## [v0.4.9] - 2026-07-05

### Changed

- README 新增参考项目说明，标注函数绘图能力的模式覆盖和交互设计参考了 `D1ff1culTT/astrbot_plugin_math_plotter`，并说明本插件已将绘图整合进解题图卡与 LLM 工具调用流程。

## [v0.4.8] - 2026-07-05

### Changed

- 清理 README 中偏内部讨论口吻的配置取舍说明，让 README 更适合作为面向普通使用者的插件说明文档；图片发送压缩参数继续作为 `图片发送` 模块的高级配置项保留。

## [v0.4.7] - 2026-07-05

### Fixed

- 修复 `free` 布局同时插入几何图或函数图时，LLM 容易在 `markdown_content` 末尾留下“几何示意图：”“如下图所示：”等空占位，导致图卡看起来像正文没写完的问题。现在渲染前会清理尾部空占位，并强化默认提示，要求正文包含完整证明或解题步骤。

## [v0.4.6] - 2026-07-05

### Fixed

- 修复 `v0.4.5` 中 LLM 工具成功直发图片后返回 `None`，导致 Agent Loop 直接结束、bot 不再追加自然收尾回复的问题。现在直发图片成功后会返回简短工具结果，让模型继续给一句简短确认。

## [v0.4.5] - 2026-07-05

### Fixed

- 修复 LLM 工具场景下图片结果被 tool loop 当作工具返回消费、但没有稳定发送到聊天窗口的问题：工具出图成功后会优先通过 `Context.send_message` 直接发送图片，失败时再尝试 `event.send`。
- 如果两条直接发送链路都失败，工具返回会明确带上生成图片路径和 `send_message_to_user` 调用提示，同时日志记录具体失败原因，方便继续排查。

## [v0.4.4] - 2026-07-05

### Changed

- 重组 `_conf_schema.json`：配置项按基础开关、LLM 提示、预回复、渲染引擎、图片发送、图卡样式、几何图、几何样式、函数绘图拆成模块；旧版扁平 key 作为隐藏兼容项保留，避免升级后丢失旧配置。
- 将函数绘图相关配置项的英文标题、说明和默认提示翻译为中文，并把图片发送压缩参数标注为高级项。
- 重写 README，按使用方式、几何图、内嵌绘图、配置模块和排障流程重新组织内容。

## [v0.4.3] - 2026-07-05

### Fixed

- 修复部分 aiocqhttp/OneBot 环境下 base64 图片组件不落地发送的问题：插件发送渲染结果时默认改回 AstrBot 本地文件图片组件（`file_image` / `Image.fromFileSystem` 同一路径），保留发送前压缩检查；如确需 base64，可将 `send_image_transport` 配置为 `base64`。

## [v0.4.2] - 2026-07-05

### Fixed

- 修复 LLM 把 `geometry_scene_json.points` 写成对象映射（如 `{"A": [-5, 0]}`）时几何图被跳过的问题；现在会自动归一化为点数组，并兼容 `angle_marks[].size` 与 `annotations[].position` 等常见写法。

## [v0.4.1] - 2026-07-05

### Fixed

- 修复部分 OneBot/QQ 环境下解题图卡渲染成功但图片消息不可见的问题：发送前会检查图片大小和分辨率，必要时压缩，并统一使用 base64 图片组件发送；同时补充发送前图片大小、分辨率和压缩结果的调试日志。

## [v0.4.0] - 2026-07-05

### Added

- 新增解题图卡内嵌绘图链路：`render_math_solution_card` 支持 `plot_spec_json`、`plot_caption`、`plot_position`，`/mathsolveimg` 也会在题目需要函数图像或曲线时尝试生成 `plot_spec` 并把绘图融合进同一张解题卡；绘图失败会写入异常日志并继续输出解题卡。

- 集成函数绘图能力，新增本地 Matplotlib 绘图服务，支持一元函数、多函数对比、隐式方程、极坐标、二维参数曲线、三维曲面、三维参数曲线和二维向量场。
- 新增手动命令：`/plot`、`/plot3d`、`/polar`、`/parametric`、`/vector2d`、`/parametric3d`、`/plotstatus`。
- 新增 LLM 绘图工具：`plot_function`、`plot_multiple`、`plot_implicit`、`plot_polar`、`plot_parametric`、`plot_3d_function`、`plot_3d_parametric`、`plot_vector_field_2d`。
- 新增绘图相关配置项，可调整 DPI、默认范围、采样密度、线宽、网格透明度、3D 视角、配色和字体。

### Changed

- 绘图输出统一使用 Math Render 的临时目录和缓存策略，避免额外维护独立 `plots` 目录。

## [v0.3.10] - 2026-05-18

### Fixed

- 修复几何标注里 `annotations[].at` 写成字符串坐标（如 `"(25, 35)"`、`"(-15, -8)"`）时，被误当作点名引用、导致整条标注跳过的问题。
- 这类字符串坐标现在会自动识别为内联坐标；像 `C`、`O` 这种点名重定位标注也会重新合并回点标签偏移，不再丢字。

## [v0.3.9] - 2026-05-18

### Changed

- 优化几何点标注的落位与层级，`C`、`O` 这类点名会离拥挤的底边文字更远一些，描边也更轻，减少遮挡感。
- 新增 `render_wait_until` 配置项；本地浏览器截图现在会在 `networkidle` 超时时自动回退到 `load` / `domcontentloaded`，预览和长内容渲染更稳。

### Fixed

- 去掉几何标注原先那层半透明白色圆角背景，改成更自然的描边文字。
- 修复本地浏览器在 `page.set_content(...)` 阶段没有正确吃到 `render_timeout_ms`、容易卡在 Playwright 默认 30 秒超时的问题。

本文件记录 `astrbot_plugin_math_render` 的重要更新。

版本号与 `metadata.yaml` 保持一致，后续发版可继续在顶部追加。

## [v0.3.8] - 2026-05-18

### Changed

- 几何 scene 提示进一步明确：有限边如 `AD`、`BD`、`OD` 应放进 `segments`，无限直线才使用 `lines.through`；半圆则应显式使用 `semicircle_*` 或 `semicircle + orientation`。

### Fixed

- 修复部分 LLM 把有限线段错误塞进 `lines` 集合时，被当成无效直线并在日志里报 `line through must contain exactly two point names` 的问题。
- 这类误放进 `lines` 的 `from/to` 图元现在会自动转入 `segments`，避免 `AD`、`BD`、`OD` 一类关键边直接丢失。

## [v0.3.7] - 2026-05-18

### Changed

- 几何场景兼容层进一步放宽，新增对 `angle_marks.start/end`、`circles[].semicircleDirection`、`labelPosition`、`showLabel`、`showPoint`、`labelPos` 等常见 LLM 变体字段的识别。
- 自动渲染提示与手动求解提示都补充了 canonical schema reminder，继续鼓励 LLM 优先使用稳定字段名：`name`、`from`/`to`、`orientation`、`offset`。

### Fixed

- 修复 `angle_marks` 使用 `start/end` 时触发 `angle from point reference is empty`，导致几何图整块跳过的问题。
- 修复部分半圆场景使用 `semicircleDirection` 时方向信息未正确归一化的问题。
- 修复点标签和线段标签采用 `labelPosition` 时无法正确落位的兼容性问题。
- 渲染阶段现在会尽量跳过坏掉的单个图元并继续出图，避免某个角标、圆或注释字段异常时把整张几何图一起带崩。

## [v0.3.6] - 2026-05-18

### Added

- 新增半圆几何关系重建：当 scene 明显表达“AB 为直径、D 在半圆上、C 为垂足”但坐标画得不准时，会自动按几何关系把关键点投回合理位置。

### Changed

- 半圆关系修正现在会优先根据直径端点与圆心关系重建半径，而不是盲信上游传来的不一致 `radius` 数值。
- 对仅用于半径辅助线的无标签辅助点，会在关系重建后自动隐藏，减少图中多余的辅助点圆点。

### Fixed

- 修复某些“语义正确但坐标不严格”的几何 scene 虽然能出图、但半圆与顶点位置明显不对应的问题。
- 修复这类场景下 `D` 点、顶端辅助点与半圆弧线脱节，导致图形视觉上不可信的问题。

## [v0.3.5] - 2026-05-18

### Changed

- 几何点位兼容层新增对 `highlight: true` 的识别，可自动映射为高亮点样式。
- 显式写成 `label: ""` 的点现在会默认隐藏标签，不再回退成点名文本。
- 对带有 `orientation: up/down/top/bottom` 的半圆场景，新增轻量屏幕坐标兼容：当 LLM 按“屏幕 Y 轴向下”习惯给点位时，会自动翻转到渲染器坐标系。

### Fixed

- 修复 `circles[].center` 直接写成坐标对象时，渲染阶段报 `circle center references unknown point` 导致几何图失败的问题。
- 修复 `semicircle: true` 配合 `orientation: up/down` 一类写法时，半圆方向无法正确识别的问题。

## [v0.3.4] - 2026-05-18

### Changed

- 几何场景兼容层新增对“数组式紧凑 scene JSON”的支持，可直接解析 `["A", 0, 0]`、`["A", "B"]`、`["O", 5]`、`["a", 2, -0.5]` 这类短写法。
- 对紧凑圆写法增加轻量半圆推断：当几何关系明显是在画直径对应的半圆时，会优先推断为上/下/左/右半圆，而不是默认整圆。
- 坐标式几何标注如果本质上是在给已有点位重新摆放标签，会自动合并为点标签覆写，减少数组式 scene 里的重复字母。

### Fixed

- 修复数组式 `points/segments/circles/annotations` 在渲染阶段触发 `each point must be an object` 导致几何图完全失败的问题。
- 修复部分旧 prompt 或自由输出使用紧凑数组格式时，几何图被直接跳过的兼容性问题。
- 修复几何标注里的 `√ab`、`≥`、`≤` 等常见 Unicode 数学符号在部分环境下显示不稳定的问题。

## [v0.3.3] - 2026-05-18

### Changed

- 几何圆弧兼容层新增对 `circles[].style = "semicircle"` 这一常见 LLM 输出写法的识别，默认按上半圆渲染。
- `annotations` 新增兼容 `label + point` 结构，支持点名定位和 `[x, y]` 坐标定位两种写法。
- 当 `annotations` 用于给已有点位重新摆放标签时，会自动合并为点标签覆写，避免同一字母重复显示两次。

### Fixed

- 修复几何题中“应为半圆却显示成整圆”的问题。
- 修复部分几何场景里文字标注使用 `label` 字段时无法显示的问题。

## [v0.3.2] - 2026-05-18

### Added

- 新增 `geometry_font_family` 配置项，用于为几何图文字指定字体回退链，方便兼容 Windows 和 Linux 环境。

### Changed

- 几何场景解析新增对更宽松 JSON 结构的兼容，支持 `point.id`、`angle_marks.arms`、`angle_marks.mark`、`style: dashed/thick` 以及 `semicircle_upper` 一类半圆类型。
- 线段标注支持 `label_pos`，可让边长或公式标签按比例落在更合适的位置。
- 半圆改为按真实弧线渲染，并参与正确的边界计算，避免把半圆当整圆处理。

### Fixed

- 修复 LLM 输出新几何 JSON 变体时，`render_math_solution_card` 触发 `name is required` 导致几何图渲染失败的问题。
- 优化字体回退逻辑，仅在当前系统已安装字体中选择候选项，减少 Matplotlib 的 `findfont` 警告。

## [v0.3.1] - 2026-05-18

### Added

- 新增对旧式 `GeometryScene/setup/measurements/rightAngle/labels` 几何 DSL 的兼容，可自动翻译为当前 scene 渲染结构。
- 几何提示词加入 scene schema reminder，帮助 LLM 更稳定地输出插件可识别的场景 JSON。

### Changed

- 旧几何 DSL 中的点、线、半圆、垂线、交点、测量标注、直角标记、结论文字等元素会在内部统一转换为当前渲染链路。

### Fixed

- 提升历史 prompt、旧示例和旧格式几何题的兼容性，减少“结构能看懂但无法绘图”的情况。

## [v0.3.0] - 2026-05-18

### Added

- 新增空几何场景自动跳过逻辑，避免在无可绘制内容时塞出一张大白图。
- 新增几何图位置控制，允许按 `geometry_position` 把几何图放到内容前后、公式后、答案后或整卡片末尾。
- 新增 viewport 失效兜底策略，疑似被裁空时会去掉 viewport 自动重试一次。

### Changed

- 几何图嵌入解答卡片的布局能力增强，LLM 或手动工具调用都可以更灵活地安排图文顺序。

### Fixed

- 修复部分几何图因错误 viewport 或空场景而出现“渲染成功但实际空白”的问题。

## [v0.2.0] - 2026-05-18

### Added

- 插件首次导入仓库，提供 LaTeX 公式渲染、数学解答出图、Markdown 数学卡片与基础几何示意图能力。
- 支持手动命令触发公式渲染、解答出图、文本转公式渲染和 LLM 工具调用渲染。
- 提供临时文件目录管理、自动清理、调试日志输出和多项渲染样式配置能力。
