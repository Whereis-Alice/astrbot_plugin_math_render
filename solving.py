from __future__ import annotations

import json
import re
from typing import Any

from .rendering import DEFAULT_STYLE, SolutionCardContent


SOLVER_SYSTEM_PROMPT = """你是一名专门把数学解答整理成高质量图片卡片数据的助手。
你的唯一任务是返回一个合法 JSON，不要输出 JSON 以外的任何文字。

返回结构必须符合下面的对象格式：
{
  "title": "短标题",
  "summary": "1-3 句概述，可含 $...$ 行内公式",
  "answer": "完整正文，可含 Markdown 和 $...$ / $$...$$ 数学公式",
  "steps": ["步骤 1", "步骤 2"],
  "final_answer": "最终答案，可含 $...$ 行内公式",
  "key_formula": "最值得高亮展示的一条公式，不要带 $$",
  "style_hint": "paper | notebook | blackboard | aurora",
  "accent_color": "#RRGGBB 或空字符串",
  "layout_mode": "structured | free",
  "markdown_content": "当你希望整张图自由排版时填写，可写 Markdown，并允许夹带 $...$ 或 $$...$$",
  "geometry_caption": "可选，几何图说明文字",
  "geometry_position": "before_content | after_question | after_key_formula | before_answer | after_answer | after_steps | after_final_answer | after_content",
  "geometry_scene": { }
}

额外规则：
1. 只返回合法 JSON。
2. 如果题目不需要复杂步骤，`steps` 可以为空数组。
3. `key_formula` 可以为空字符串。
4. `style_hint` 只能从 `paper`、`notebook`、`blackboard`、`aurora` 中选择。
5. 如果不是几何题，直接省略 `geometry_scene`，不要硬画图。
6. 如果正文里出现公式，优先使用 `$...$` 或 `$$...$$` 包起来，避免裸写 LaTeX 命令。
7. 如果需要自由排版，请把主要内容写进 `markdown_content`，并把 `layout_mode` 设为 `free`。
8. 默认使用简体中文。"""


PLOT_SPEC_GUIDE = """If the problem benefits from a function graph, curve, surface, polar plot, parametric plot, implicit curve/surface, or vector diagram, include a `plot_spec` object in the same JSON response so the final solution card can embed the generated plot.

Supported `plot_spec` forms:
{
  "kind": "function",
  "expression": "sin(x)",
  "x_range": "-10,10",
  "title": "y = sin(x)"
}
{
  "kind": "multiple",
  "expressions": ["sin(x)", "cos(x)"],
  "x_range": "-10,10"
}
{
  "kind": "implicit",
  "expression": "x^2 + y^2 = 1",
  "x_range": "-2,2",
  "y_range": "-2,2"
}
{
  "kind": "polar",
  "expression": "sin(3*theta)",
  "theta_range": "0,2*pi"
}
{
  "kind": "parametric",
  "x_expression": "cos(t)",
  "y_expression": "sin(t)",
  "t_range": "0,2*pi"
}
{
  "kind": "surface",
  "expression": "sin(sqrt(x^2+y^2))",
  "x_range": "-6,6",
  "y_range": "-6,6"
}
{
  "kind": "multiple_surfaces",
  "expressions": ["x^2+y^2", "sqrt(x^2+y^2)"],
  "x_range": "-3,3",
  "y_range": "-3,3"
}
{
  "kind": "spherical",
  "expression": "1+0.35*sin(4*theta)*cos(3*phi)",
  "theta_range": "0,pi",
  "phi_range": "0,2*pi"
}
{
  "kind": "implicit3d",
  "expression": "x^2+y^2+z^2=1",
  "x_range": "-1.5,1.5",
  "y_range": "-1.5,1.5",
  "z_range": "-1.5,1.5"
}
{
  "kind": "parametric3d",
  "x_expression": "cos(t)",
  "y_expression": "sin(t)",
  "z_expression": "t/5",
  "t_range": "0,4*pi"
}
{
  "kind": "vector_field_2d",
  "x_expression": "-y",
  "y_expression": "x",
  "x_range": "-5,5",
  "y_range": "-5,5"
}
{
  "kind": "vector3d",
  "vectors": "1,2,3:red:v1; 0,0,0->3,4,1:blue:v2"
}
{
  "kind": "integral",
  "expression": "sin(x)",
  "a": 0,
  "b": 3.14159,
  "riemann_n": 0
}
{
  "kind": "taylor",
  "expression": "sin(x)",
  "center": 0,
  "orders": [1, 3, 5],
  "x_range": "-4,4"
}
{
  "kind": "fourier",
  "preset": "square",
  "harmonics": [1, 3, 7, 15]
}
{
  "kind": "slope_field",
  "expression": "x - y",
  "x_range": "-4,4",
  "y_range": "-4,4",
  "initial_conditions": [[0, 1], [0, -1]]
}
{
  "kind": "phase_portrait",
  "dx_expression": "y",
  "dy_expression": "-sin(x) - 0.2*y",
  "x_range": "-6,6",
  "y_range": "-3,3"
}
{
  "kind": "ode3d",
  "dx_expression": "10*(y-x)",
  "dy_expression": "x*(28-z)-y",
  "dz_expression": "x*y - 8/3*z",
  "initial_state": [1, 1, 1],
  "t_span": [0, 30]
}
{
  "kind": "linear_transform",
  "matrix": [[2, 1], [1, 2]]
}
{
  "kind": "distribution",
  "distributions": [{"family": "normal", "params": {"mu": 0, "sigma": 1}}],
  "shade_ranges": [{"min": -1.96, "max": 1.96, "label": "95% CI"}]
}
{
  "kind": "complex_domain",
  "expression": "(z^2 - 1)/(z + 1)",
  "re_range": "-3,3",
  "im_range": "-3,3"
}
{
  "kind": "circuit",
  "title": "RC 低通滤波电路",
  "nodes": {"Vin": [0, 2], "Mid": [3, 2], "Vout": [5, 2], "G1": [0, 0], "G2": [3, 0]},
  "elements": [
    {"type": "voltage_source", "from": "G1", "to": "Vin", "label": "Vin", "value": "5V"},
    {"type": "resistor", "from": "Vin", "to": "Mid", "label": "R", "value": "10kΩ"},
    {"type": "capacitor", "from": "Mid", "to": "G2", "label": "C", "value": "100nF"},
    {"type": "wire", "from": "Mid", "to": "Vout"},
    {"type": "wire", "from": "G1", "to": "G2"},
    {"type": "gnd", "at": "G2"}
  ]
}
{
  "kind": "bode_plot",
  "title": "一阶 RC 低通滤波器波特图",
  "num": [1],
  "den": [0.001, 1],
  "freq_range": [1, 100000]
}
{
  "kind": "logic_circuit",
  "title": "半加器逻辑电路",
  "inputs": [{"name": "A", "pos": [0, 2.5]}, {"name": "B", "pos": [0, 0.5]}],
  "gates": [{"id": "G1", "type": "XOR", "pos": [3.5, 2.5]}, {"id": "G2", "type": "AND", "pos": [3.5, 0.5]}],
  "outputs": [{"name": "S", "pos": [7, 2.5]}, {"name": "C", "pos": [7, 0.5]}],
  "wires": [["A", "G1.in1"], ["B", "G1.in2"], ["A", "G2.in1"], ["B", "G2.in2"], ["G1.out", "S"], ["G2.out", "C"]]
}
{
  "kind": "timing_diagram",
  "title": "D 触发器时序波形",
  "signals": [
    {"name": "CLK", "wave": "P.P.P.P."},
    {"name": "D", "wave": "01..0.1."},
    {"name": "Q", "wave": "0.1...0."}
  ]
}
{
  "kind": "physics",
  "scene_type": "mechanics",
  "title": "斜面物块受力分析",
  "incline_angle": 30,
  "decompose_gravity": true
}
{
  "kind": "canvas",
  "title": "自由多图层画布示例",
  "x_range": "-2,8",
  "y_range": "-2,8",
  "layers": [
    {"type": "region", "constraints": ["x + y <= 6", "2*x + y <= 8", "x >= 0", "y >= 0"], "label": "可行域"},
    {"type": "points", "coords": [[2, 4]], "labels": ["最优解 (2,4)"]}
  ]
}

Optional plot fields: `xlabel`, `ylabel`, `zlabel`, `plot_caption`, and `plot_position`.
If the source gives three equations x=..., y=..., and z=... as functions of t, use kind `parametric3d`; do not convert it into a surface kind.
If the source gives one equation involving x, y, and z, use kind `implicit3d`. If the source is r=f(theta,phi) or 球坐标, use kind `spherical`. If the source asks to compare several z=f(x,y) surfaces, use kind `multiple_surfaces`.
Use plot specs only when the graph materially helps the solution. Do not put prose or code in `plot_spec`; it must be plain JSON data."""


def build_solver_prompt(
    question: str,
    *,
    default_style: str = DEFAULT_STYLE,
    max_steps: int = 5,
    layout_mode: str = "auto",
    geometry_enabled: bool = False,
    geometry_prompt: str = "",
    plot_enabled: bool = False,
    plot_prompt: str = "",
) -> str:
    parts = [
        "请解答下面的数学题，并按要求整理成 JSON。",
        f"默认视觉风格优先使用 {default_style}。",
        f"步骤数量尽量不超过 {max_steps} 条。",
        f"默认布局模式偏好：{layout_mode}。",
        "正文中的数学公式请尽量使用 `$...$` 或 `$$...$$` 明确包裹。",
    ]
    if geometry_enabled:
        if geometry_prompt:
            geometry_guide = geometry_prompt
        else:
            from .geometry_schema import SCENE_JSON_GUIDE

            geometry_guide = SCENE_JSON_GUIDE
        parts.append(geometry_guide.strip())
        parts.append(
            "如果你返回 `geometry_scene`，请确保其中至少包含一个可见的点、线、圆、角标或注释，不要返回只有 caption 或 viewport 的空场景。"
            "需要时可以额外返回 `geometry_position`，可选值为 before_content、after_question、after_key_formula、before_answer、after_answer、after_steps、after_final_answer、after_content。"
            "如果是自由排版，优先使用 before_content 或 after_content。"
        )
        parts.append(
            "Canonical geometry schema reminder: prefer point `name`, segment/angle `from` + `to`, circle `orientation`, and numeric `offset` for label placement. Avoid ad-hoc field names when a standard field already exists."
        )
        parts.append(
            "Use `segments` for finite edges such as AD, BD, OD, and reserve `lines` for infinite straight lines with `through`. If the figure is a semicircle, declare it explicitly with `semicircle` + `orientation` or a `semicircle_*` type instead of a full circle."
        )
    parts.append(f"题目：{question.strip()}")
    if plot_enabled:
        parts.append((plot_prompt or PLOT_SPEC_GUIDE).strip())
    return "\n\n".join(part for part in parts if part.strip())


def parse_solver_response(raw_text: str, question: str, *, default_style: str = DEFAULT_STYLE) -> SolutionCardContent:
    data = _extract_json_object(raw_text)
    if not data:
        return SolutionCardContent(
            question=question,
            answer=(raw_text or "").strip(),
            title="数学解答",
            style_hint=default_style,
        )

    steps = _normalize_steps(data.get("steps"))
    summary = _clean_text(data.get("summary"))
    final_answer = _clean_text(data.get("final_answer"))
    answer = _clean_text(data.get("answer"))
    if not answer:
        answer = "\n\n".join(part for part in [summary, final_answer] if part)

    geometry_scene = _normalize_geometry_scene(data.get("geometry_scene") or data.get("geometry_scene_json"))
    geometry_caption = _clean_text(data.get("geometry_caption"))
    geometry_position = _clean_geometry_position(data.get("geometry_position"))
    plot_spec = _normalize_plot_spec(data.get("plot_spec") or data.get("plot_spec_json"))
    plot_caption = _clean_text(data.get("plot_caption"))
    plot_position = _clean_geometry_position(data.get("plot_position"))

    return SolutionCardContent(
        question=question,
        answer=answer,
        title=_clean_text(data.get("title")) or "数学解答",
        summary=summary,
        steps=steps,
        final_answer=final_answer,
        key_formula=_clean_formula(data.get("key_formula")),
        style_hint=_clean_style_hint(data.get("style_hint")) or default_style,
        accent_color=_clean_text(data.get("accent_color")),
        layout_mode=_clean_layout_mode(data.get("layout_mode")),
        markdown_content=_clean_text(data.get("markdown_content")),
        geometry_scene=geometry_scene,
        geometry_caption=geometry_caption,
        geometry_position=geometry_position,
        plot_spec=plot_spec,
        plot_caption=plot_caption,
        plot_position=plot_position,
    )


def _extract_json_object(raw_text: str) -> dict[str, Any] | None:
    text = (raw_text or "").strip()
    if not text:
        return None

    candidates: list[str] = []
    fenced = re.findall(r"```json\s*(\{.*?\})\s*```", text, re.DOTALL | re.IGNORECASE)
    candidates.extend(fenced)

    if "{" in text and "}" in text:
        start = text.find("{")
        end = text.rfind("}")
        if start < end:
            candidates.append(text[start : end + 1])

    for candidate in candidates:
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            continue
    return None


def _normalize_steps(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    steps: list[str] = []
    for item in value:
        text = _clean_text(item)
        if text:
            steps.append(text)
    return steps


def _normalize_geometry_scene(value: Any) -> dict[str, Any] | None:
    if not value:
        return None
    if isinstance(value, dict):
        return json.loads(json.dumps(value, ensure_ascii=False))
    text = _clean_text(value)
    if not text:
        return None
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _normalize_plot_spec(value: Any) -> dict[str, Any] | None:
    if not value:
        return None
    if isinstance(value, dict):
        return json.loads(json.dumps(value, ensure_ascii=False))
    text = _clean_text(value)
    if not text:
        return None
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _clean_formula(value: Any) -> str:
    text = _clean_text(value)
    if not text:
        return ""
    patterns = [
        r"^\$\$(?P<body>.*)\$\$$",
        r"^\\\[(?P<body>.*)\\\]$",
    ]
    for pattern in patterns:
        match = re.match(pattern, text, re.DOTALL)
        if match:
            return match.group("body").strip()
    return text


def _clean_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _clean_layout_mode(value: Any) -> str:
    text = _clean_text(value).lower()
    if text in {"structured", "free"}:
        return text
    return ""


def _clean_geometry_position(value: Any) -> str:
    text = _clean_text(value).lower()
    aliases = {
        "top": "before_content",
        "bottom": "after_content",
        "after_problem": "after_question",
        "after_formula": "after_key_formula",
        "before_solution": "before_answer",
        "after_solution": "after_answer",
        "after_final": "after_final_answer",
    }
    normalized = aliases.get(text, text)
    if normalized in {
        "before_content",
        "after_question",
        "after_key_formula",
        "before_answer",
        "after_answer",
        "after_steps",
        "after_final_answer",
        "after_content",
    }:
        return normalized
    return ""


def _clean_style_hint(value: Any) -> str:
    text = _clean_text(value).lower()
    if text in {"paper", "notebook", "blackboard", "aurora"}:
        return text
    return ""
