"""Prompt templates, command tuples, and math/plot/geometry signal constants.

Kept strictly dependency-free so importing this module from `main.py` never
pulls in Matplotlib, NumPy, SymPy, or Playwright.
"""

from __future__ import annotations


FORMULA_COMMANDS = (
    "lateximg",
    "latex2img",
    "exprimg",
    "expr2img",
    "公式渲染",
    "latex渲染",
    "表达式渲染",
    "公式转图",
)
SOLVE_COMMANDS = ("mathsolveimg", "解答渲染", "数学出图", "题目出图")
CLEANUP_COMMANDS = ("mathimgcleanup", "渲染清理", "公式清理")
PLOT_COMMANDS = ("plot", "mathplot", "functionplot", "函数绘图", "绘图")
PLOT3D_COMMANDS = ("plot3d", "surfaceplot", "三维绘图", "曲面绘图")
PLOT3D_MULTIPLE_COMMANDS = ("plot3dm", "plot3dmultiple", "多曲面绘图", "三维多曲面")
SPHERICAL3D_COMMANDS = ("spherical", "spherical3d", "球坐标绘图", "球坐标曲面")
IMPLICIT3D_COMMANDS = ("implicit3d", "implicit3D", "三维隐式", "隐式曲面")
POLAR_COMMANDS = ("polar", "polarplot", "极坐标绘图")
PARAMETRIC_COMMANDS = ("parametric", "paramplot", "参数绘图")
VECTOR_FIELD_COMMANDS = ("vector2d", "vectorfield", "向量场")
VECTOR3D_COMMANDS = ("vector3d", "三维向量", "空间向量")
PARAMETRIC3D_COMMANDS = ("parametric3d", "param3d", "三维参数曲线")
CANVAS_COMMANDS = ("mathcanvas", "freeplot", "自由绘图", "高等数学绘图")
PLOT_CLEAR_CACHE_COMMANDS = ("plotclearcache", "plotcacheclear", "绘图缓存清理")

MATH_SIGNAL_PATTERNS = (
    r"\\(?:frac|sqrt|sum|int|lim|begin|alpha|beta|gamma|theta|pi)\b",
    r"\$\$.*\$\$",
    r"\$[^$]+\$",
    r"[A-Za-z0-9\)\]]\s*=\s*[A-Za-z0-9\(\[]",
    r"\d+\s*[\+\-\*/×÷]\s*\d+",
    r"[A-Za-z]\^[A-Za-z0-9]",
)

DEFAULT_MATH_KEYWORDS = (
    "数学",
    "高数",
    "微积分",
    "线代",
    "线性代数",
    "概率论",
    "数理统计",
    "微分方程",
    "复变函数",
    "傅里叶",
    "泰勒",
    "拉普拉斯",
    "公式",
    "方程",
    "函数",
    "导数",
    "积分",
    "极限",
    "级数",
    "矩阵",
    "特征值",
    "特征向量",
    "向量",
    "概率",
    "分布",
    "置信区间",
    "统计",
    "证明",
    "几何",
    "代数",
    "物理",
    "力学",
    "受力",
    "斜面",
    "透镜",
    "光路",
    "电场",
    "磁场",
    "电路",
    "模电",
    "数电",
    "电阻",
    "电容",
    "电感",
    "运放",
    "三极管",
    "波特图",
    "传递函数",
    "逻辑门",
    "触发器",
    "时序图",
    "真值表",
    "circuit",
    "bode",
    "logic",
    "timing",
    "physics",
    "optics",
    "mechanics",
    "opamp",
    "solve",
    "equation",
    "derivative",
    "integral",
    "matrix",
    "eigenvalue",
    "ode",
    "taylor",
    "fourier",
    "distribution",
    "complex",
    "proof",
    "latex",
)

IMAGE_MATH_INTENT_KEYWORDS = (
    "这题",
    "这道题",
    "这个题",
    "题目",
    "题干",
    "截图里的题",
    "图里的题",
    "图中这题",
    "帮我做",
    "帮我解",
    "帮我讲",
    "怎么做",
    "怎么解",
    "如何解",
    "求解",
    "解答",
    "讲解",
    "思路",
    "过程",
    "答案",
    "证明",
    "求证",
    "算一下",
    "会做吗",
    "solve this",
    "how to solve",
    "show steps",
    "math problem",
)

DEFAULT_GEOMETRY_KEYWORDS = (
    "几何",
    "平面几何",
    "解析几何",
    "三角形",
    "四边形",
    "圆",
    "半圆",
    "弧",
    "切线",
    "弦",
    "半径",
    "直径",
    "垂直",
    "平行",
    "中点",
    "角平分线",
    "相似",
    "全等",
    "坐标系",
    "geometry",
    "triangle",
    "circle",
    "angle",
    "polygon",
    "perpendicular",
    "parallel",
)

DEFAULT_PLOT_KEYWORDS = (
    "画图",
    "绘图",
    "作图",
    "图像",
    "函数图像",
    "函数作图",
    "曲线",
    "曲面",
    "多曲面",
    "隐式曲面",
    "球坐标",
    "极坐标",
    "参数方程",
    "参数曲线",
    "向量场",
    "三维向量",
    "斜率场",
    "方向场",
    "相图",
    "微分方程",
    "线性变换",
    "特征向量",
    "矩阵热力图",
    "概率分布",
    "正态分布",
    "置信区间",
    "黎曼和",
    "定积分面积",
    "泰勒展开",
    "傅里叶",
    "复变",
    "域着色",
    "分形",
    "曼德布罗特",
    "线性规划",
    "可行域",
    "洛伦兹",
    "拟合",
    "回归",
    "电路图",
    "原理图",
    "波特图",
    "逻辑电路",
    "逻辑门",
    "时序图",
    "波形图",
    "受力分析",
    "受力图",
    "光路图",
    "电场线",
    "电力线",
    "磁场",
    "circuit",
    "schematic",
    "bode",
    "logic gate",
    "timing diagram",
    "physics",
    "ray diagram",
    "force diagram",
    "plot",
    "graph",
    "curve",
    "surface",
    "spherical",
    "implicit3d",
    "polar",
    "parametric",
    "vector field",
    "vector3d",
    "slope field",
    "phase portrait",
    "linear transform",
    "distribution",
    "domain coloring",
    "fractal",
    "mandelbrot",
    "julia",
    "taylor",
    "fourier",
    "riemann",
    "canvas",
)

PLOT_TOOL_AWARENESS_PROMPT = """When the user asks to draw, visualize, or compare math functions, curves, surfaces, university math concepts (calculus, ODEs, linear algebra, probability/statistics, complex analysis, fractals, linear programming), or custom multi-layer diagrams, call `plot_math_graph` with a `spec_json` JSON string.

Supported `kind` values in `spec_json`:
- Classic 2D/3D: `function`, `multiple`, `implicit`, `polar`, `parametric`, `surface`, `multiple_surfaces`, `spherical`, `implicit3d`, `parametric3d`, `vector_field_2d`, `vector3d`
- University math & popular topics:
  - `integral` / `riemann`: definite integral shaded area between curve(s) or Riemann sum rectangles (`expression`, optional `lower_expression`, `a`, `b`, `riemann_n`, `method`: `left|right|midpoint`)
  - `taylor` / `fourier`: compare target function with Taylor polynomial orders (`expression`, `center`, `orders`: `[1,3,5]`) or Fourier partial sums (`preset`: `square|sawtooth|triangle` or `expression`, `harmonics`: `[1,3,7]`)
  - `slope_field`: 1st-order ODE `y' = f(x,y)` slope field + RK4 integral curves (`expression`, `initial_conditions`: `[[x0,y0], ...]`)
  - `phase_portrait`: 2D autonomous ODE system `x'=P(x,y), y'=Q(x,y)` streamplot + trajectories (`dx_expression`, `dy_expression`, `initial_conditions`, `equilibria`)
  - `ode3d`: 3D ODE trajectory such as Lorenz/Rössler attractor (`dx_expression`, `dy_expression`, `dz_expression`, `initial_state`: `[1,1,1]`, `t_span`: `[0,30]`, `steps`: `4000`)
  - `linear_transform`: 2D matrix linear transformation grid + basis vectors + unit circle→ellipse + eigenvectors (`matrix`: `[[a,b],[c,d]]`)
  - `matrix_heatmap`: matrix / correlation / transition matrix heatmap with values (`matrix`: `[[...]]`, `row_labels`, `col_labels`)
  - `distribution`: probability PDF/PMF/CDF + shaded CI / p-value intervals (`distributions`: `[{"family":"normal|t|chi2|f|exp|uniform|binomial|poisson|gamma|beta","params":{...},"label":"..."}]`, `shade_ranges`: `[{"min":...,"max":...,"label":"..."}]`, `mode`: `pdf|cdf`)
  - `data_plot` / `regression`: scatter/line/bar/histogram + polynomial least-squares fit (`points` or `x`/`y`, `fit_degree`, `chart_type`)
  - `complex_domain`: complex function `w=f(z)` domain coloring (`expression` in `z`, `re_range`, `im_range`)
  - `fractal`: Mandelbrot / Julia set (`fractal_type`: `mandelbrot|julia`, `c_real`, `c_imag`, `x_range`, `y_range`)
  - Analog/Digital Electronics & Physics:
    - `circuit`: schematic (`nodes`: `{"A":[0,2],...}`, `elements`: `[{"type":"resistor|capacitor|inductor|voltage_source|ac_source|current_source|diode|led|switch|opamp|npn|pnp|nmos|pmos|gnd|vcc|ammeter|voltmeter|current_arrow|node","from":"A","to":"B","label":"R1","value":"10kΩ"}]`, `wires`)
    - `bode_plot`: log-frequency Bode magnitude (dB) + phase (deg) with auto -3dB cutoff (`num`/`den` or `expression` in `s`/`w`, `freq_range`, `freq_unit`: `hz|rad`)
    - `logic_circuit`: digital gates (`inputs`, `outputs`, `gates`: `[{"id":"G1","type":"AND|OR|NOT|NAND|NOR|XOR|XNOR|DFF|JKFF|SRFF|MUX","pos":[3,2]}]`, `wires`: `[["A","G1.in1"], ...]`)
    - `timing_diagram`: WaveDrom-style digital timing (`signals`: `[{"name":"CLK","wave":"P.P.P.P."},{"name":"D","wave":"01..0.1."},{"name":"DATA","wave":"=.=.","data":["0x1A","0xFF"]}]`)
    - `physics`: mechanics (`scene_type:"mechanics"`, `incline_angle`, `pulley`, `forces`, `decompose_gravity`), optics (`scene_type:"optics"`, `lens_type:"convex|concave"`, `focal_length`, `object_distance`), electromagnetism (`scene_type:"electromagnetism"`, `charges`, `magnetic_field`, `trajectories`)
  - `canvas`: **Free multi-layer canvas** (optionally with `subplots`: `{"rows":1,"cols":2,"panels":[...]}`) combining any layers: `function`, `parametric`, `implicit`, `fill_between`, `region` (inequality feasible region like linear programming!), `points`, `segments`, `vectors`, `hline`, `vline`, `circle`, `ellipse`, `polygon`, `slope_field`, `vector_field`, `text`.

Tool selection rules:
- NEVER use Python, Bash, or code-execution sandbox scripts to draw math, circuit, logic-gate, timing, Bode, or physics diagrams when `plot_math_graph` or `render_math_solution_card` can draw them (sandbox Matplotlib lacks CJK fonts and standard IEEE/IEC symbols, while this plugin has built-in CJK fonts, MathJax, and dedicated engines).
- If the user asks a math/EE/physics question that needs BOTH text/formula/table explanation AND a figure, prefer ONE call to `render_math_solution_card` with `plot_spec_json` (or `geometry_scene_json`) instead of sending separate images.
- If the user asks specifically for a graph/visualization only, call `plot_math_graph` directly.
- For 3 equations `x=..., y=..., z=...` in `t`, use `kind: "parametric3d"`. For `F(x,y,z)=0`, use `implicit3d`. For `r=f(theta,phi)`, use `spherical`."""

PLOT_IN_SOLUTION_CARD_PROMPT = """`render_math_solution_card` can embed ANY generated plot (`plot_spec_json`) directly inside the solution card.
Prefer ONE call to `render_math_solution_card` with `plot_spec_json` whenever a graph materially helps explain a math/calculus/ODE/linear-algebra/probability/complex-analysis problem.
`plot_spec_json` supports all `plot_math_graph` kinds, including classic 2D/3D (`function`, `multiple`, `implicit`, `polar`, `parametric`, `surface`, `multiple_surfaces`, `spherical`, `implicit3d`, `parametric3d`, `vector_field_2d`, `vector3d`), university math (`integral`, `taylor`, `fourier`, `slope_field`, `phase_portrait`, `ode3d`, `linear_transform`, `matrix_heatmap`, `distribution`, `data_plot`, `complex_domain`, `fractal`), EE & physics (`circuit`, `bode_plot`, `logic_circuit`, `timing_diagram`, `physics`), and free multi-layer `canvas` (with `layers` or `subplots`).
Pass `plot_caption` when helpful; use `plot_position` only when needed (`after_key_formula`, `before_answer`, `after_answer`)."""

AUTO_RENDER_PROMPT = """你拥有三个核心数学渲染与绘图工具：
1. `render_math_solution_card`：把完整数学解答（含公式、几何图或任意大学数学/函数图像）渲染成高质量图片卡片并直接发送。
2. `render_latex_formula`：把单条 LaTeX 公式或普通数学表达式渲染成高质量图片并直接发送。
3. `plot_math_graph`：绘制经典 2D/3D 函数、微积分/微分方程/线性代数/概率统计/复变/分形，或用 `canvas` 自由组合多图层数学图。

优先在这些场景主动调用：
- 多步推导、证明、微积分、微分方程、线性代数、概率统计、复变函数、几何题、方程求解
- 用户希望更清晰、适合转发保存的解答或数学可视化图像

使用规则：
- **禁止**改用 Python/代码沙箱自己写 matplotlib 脚本画数学、电路、逻辑门、时序图、波特图或物理图——沙箱缺少中文字体且符号不规范，请一律优先使用本插件的 `render_math_solution_card`（内嵌 `plot_spec_json` / `geometry_scene_json`）或 `plot_math_graph`。
- `style_hint` 可选 `paper`、`notebook`、`blackboard`、`aurora`。
- 图片已发送后，后续文字只补一句简短收尾，不要重复整段答案。
- 如果用户明确只要纯文本，不要调用渲染工具。"""

# Concise prompt for general image messages without explicit math text (saves ~1000 tokens per non-math image).
IMAGE_MATH_BRIEF_AWARENESS_PROMPT = """当前消息包含图片。如果图片内容是数学题、公式、几何题或函数图像，请优先调用 `render_math_solution_card`（支持内嵌 `geometry_scene_json` 或 `plot_spec_json`）或 `render_latex_formula` 直接出图交付；如果与数学无关，请忽略本提示。"""

IMAGE_MATH_TOOL_AWARENESS_PROMPT = """当前对话包含用户上传的图片。
如果你识别到图片里是数学题、公式、手写推导、试卷、课本例题，或其他明显的数学内容，请记住你可以调用以下工具：
- `render_math_solution_card`：把完整解答整理成高质量数学图卡并直接发送给用户（可同时附带几何图或函数图）。
- `render_latex_formula`：把单个公式或普通数学表达式整理成清晰图片并直接发送给用户。
- `plot_math_graph`：直接绘制函数、曲线、曲面、几何/大学数学可视化图像。
如果图片内容不是数学相关，就忽略这条提醒，按正常识图对话处理。"""

IMAGE_MATH_AUTO_RENDER_PROMPT = """当前用户很可能上传了数学题图片或截图，并希望你直接讲解或解答。
处理这类请求时：
- 先理解图片中的题目内容，再组织答案。
- 如果属于数学题讲解、步骤推导、证明、求解、公式整理，优先使用 `render_math_solution_card` 输出高质量解答图。
- 如果只是单个公式或表达式需要更清晰展示，优先使用 `render_latex_formula`。
- 不要因为可以使用 Python 或代码工具就默认走代码式回复；除非用户明确要求代码或纯计算验证，否则优先使用数学渲染工具交付结果。"""

PRE_REPLY_SYSTEM_PROMPT = """你是 AstrBot 的回复助手。请根据当前人设风格，用自然、简短、像正常聊天一样的一句话告诉用户：请求已经开始处理。
要求：
1. 只输出一句自然回复，不要解释流程。
2. 不要使用 Markdown、列表、代码块。
3. 不要提到“系统提示词”“工具调用”“插件配置”等内部术语。
4. 语气贴近当前人设，但内容要明确表达“已经开始整理并准备发图”。"""

DEFAULT_FREE_LAYOUT_MARKDOWN_PROMPT = """当你希望把整张图卡排得更自然、更像讲义或笔记，而不是固定分成“题目 / 关键公式 / 解答 / 最终答案”几个区块时，请这样做：
- 把 `layout_mode` 设为 `free`
- 把主要内容写入 `markdown_content`
- `markdown_content` 允许使用 Markdown 标题、列表、强调、引用、表格，也允许混合 `$...$` 和 `$$...$$` 数学公式
- 如果同时传入 `geometry_scene_json` 或 `plot_spec_json`，图会由插件单独插入；不要在 `markdown_content` 末尾留下“几何示意图：”“函数图像：”“如下图所示：”这类空占位，正文必须包含完整证明或解题步骤
- 适合证明题、讲解题、长推导、图文混合说明、希望更自由排版的场景
- 如果只是标准问答、短解题、结构清晰的题目，也可以继续使用 `structured` 布局"""

GEOMETRY_TOOL_AWARENESS_PROMPT = """当题目涉及几何、解析几何、三角形、圆、角度关系、辅助线或图形证明时，请记住：
- `render_math_solution_card` 除了普通数学解答，还支持 `geometry_scene_json`
- `geometry_scene_json` 应该是一个 JSON 字符串，用来描述几何示意图
- 你可以在同一张解答图里同时给出文字解答和几何关系图
- 几何图的坐标可以是“示意图坐标”，重点是关系清晰，不要求严格按真实比例
- 适合画：三角形、圆、半圆、辅助线、角标、点位关系图、简单坐标几何示意图"""

IMAGE_GEOMETRY_AUTO_RENDER_PROMPT = """如果用户上传的是几何题图片、手写辅助图、试卷里的几何证明题，或任何明显需要画图辅助理解的数学图片，请优先考虑：
- 先理解图中题意，再组织解答
- 若几何示意图能明显帮助用户理解，请调用 `render_math_solution_card`
- 在该工具里补充 `geometry_scene_json`，把关键点、线段、圆、辅助线、角标和关系图一起画出来
- 图形可以是清晰的示意图，不必追求严格比例，但关系必须正确
- 除非用户明确只要纯文本，否则不要只是冷冰冰给代码或算式，尽量把最终结果整理成图卡交付"""

GEOMETRY_SCHEMA_REMINDER_PROMPT = """When you provide `geometry_scene_json` or `geometry_scene`, return a plain JSON object using supported keys such as `points`, `segments`, `lines`, `rays`, `circles`, `polygons`, `angle_marks`, and `annotations`.
Do not invent a custom DSL like `{ "type": "GeometryScene", "setup": [...] }`.
Prefer the canonical field names: point `name`, segment/angle `from` + `to`, circle `orientation`, and numeric `offset` for label placement.
Prefer `points` as an array, but compact point maps like `"points": {"A": [0, 0], "B": {"x": 1, "y": 0}}` are also accepted.
Use `segments` for finite edges like `AD`, `BD`, or `OD`; use `lines` only for infinite straight lines defined by `through: ["A", "B"]`.
If the figure is a semicircle, express it explicitly with `type: "semicircle_upper"` / `semicircle_lower` / `semicircle_left` / `semicircle_right`, or with `semicircle: true` plus `orientation`.
If you need a semicircle or an auxiliary construction, express it with normal points, segments, labels, and other supported geometry fields."""
