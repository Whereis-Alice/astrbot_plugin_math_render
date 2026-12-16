"""Quart Web API routes powering the Math Render AstrBot Plugin Page.

Routes are registered via ``context.register_web_api('/astrbot_plugin_math_render/<endpoint>', ...)``
so the Dashboard Page Bridge (``window.AstrBotPluginPage.apiGet / apiPost``)
can call them directly without hardcoding hosts or tokens.
"""

from __future__ import annotations

import asyncio
import base64
import json
import time
from pathlib import Path
from typing import Any

from .conversion import is_likely_latex, locally_convert_expression_to_latex, normalize_latex_output
from .rendering import DEFAULT_STYLE, PLUGIN_NAME, THEMES, SolutionCardContent


PLAYGROUND_PRESETS: list[dict[str, Any]] = [
    {
        "id": "integral_riemann",
        "category": "微积分",
        "name": "定积分与黎曼和",
        "mode": "plot",
        "spec": {
            "kind": "integral",
            "expression": "sin(x) + 0.5*cos(2*x) + 1.2",
            "a": 0,
            "b": 3.1415926,
            "riemann_n": 14,
            "method": "midpoint",
            "title": "定积分中点黎曼和 (n=14)",
        },
    },
    {
        "id": "taylor_sin",
        "category": "微积分",
        "name": "泰勒展开多阶逼近",
        "mode": "plot",
        "spec": {
            "kind": "taylor",
            "expression": "sin(x)",
            "center": 0,
            "orders": [1, 3, 5, 7],
            "x_range": "-6,6",
            "title": "sin(x) 在 x=0 处的泰勒多项式逼近",
        },
    },
    {
        "id": "fourier_square",
        "category": "微积分 / 信号",
        "name": "傅里叶级数与吉布斯现象",
        "mode": "plot",
        "spec": {
            "kind": "fourier",
            "preset": "square",
            "harmonics": [1, 3, 7, 19],
            "title": "方波傅里叶部分和逼近 (Gibbs 现象)",
        },
    },
    {
        "id": "ode_slope_field",
        "category": "微分方程",
        "name": "一阶 ODE 斜率场",
        "mode": "plot",
        "spec": {
            "kind": "slope_field",
            "expression": "x - y",
            "x_range": "-4,4",
            "y_range": "-4,4",
            "initial_conditions": [[-3, 2], [0, 1], [0, -1], [0, -3]],
            "title": "一阶常微分方程 y' = x - y 斜率场与积分曲线",
        },
    },
    {
        "id": "ode_phase_pendulum",
        "category": "微分方程",
        "name": "阻尼单摆相图",
        "mode": "plot",
        "spec": {
            "kind": "phase_portrait",
            "dx_expression": "y",
            "dy_expression": "-sin(x) - 0.25*y",
            "x_range": "-6.28,6.28",
            "y_range": "-3.2,3.2",
            "initial_conditions": [[-5.5, 2.2], [0.5, 2.4], [2.5, 0.2]],
            "equilibria": [[0, 0], [-3.1416, 0], [3.1416, 0]],
            "title": "阻尼单摆相图 (x' = y, y' = -sin(x) - 0.25y)",
            "xlabel": "角度 θ",
            "ylabel": "角速度 ω",
        },
    },
    {
        "id": "ode3d_lorenz",
        "category": "动力系统 / 热门",
        "name": "洛伦兹混沌吸引子",
        "mode": "plot",
        "spec": {
            "kind": "ode3d",
            "dx_expression": "10*(y - x)",
            "dy_expression": "x*(28 - z) - y",
            "dz_expression": "x*y - 8/3*z",
            "initial_state": [1, 1, 1],
            "t_span": [0, 32],
            "steps": 5000,
            "title": "洛伦兹吸引子 (σ=10, ρ=28, β=8/3)",
        },
    },
    {
        "id": "linalg_transform",
        "category": "线性代数",
        "name": "矩阵线性变换与特征向量",
        "mode": "plot",
        "spec": {
            "kind": "linear_transform",
            "matrix": [[2, 1], [1, 2]],
            "show_unit_circle": True,
            "show_eigenvectors": True,
            "title": "对称矩阵 A = [[2,1],[1,2]] 线性变换与特征方向",
        },
    },
    {
        "id": "prob_normal_ci",
        "category": "概率统计",
        "name": "正态分布与 95% 置信区间",
        "mode": "plot",
        "spec": {
            "kind": "distribution",
            "distributions": [
                {"family": "normal", "params": {"mu": 0, "sigma": 1}, "label": "N(0, 1)"},
                {"family": "t", "params": {"df": 3}, "label": "t(df=3)"},
            ],
            "shade_ranges": [{"min": -1.96, "max": 1.96, "label": "95% 置信区间"}],
            "x_range": "-4.5,4.5",
            "title": "标准正态分布 vs t 分布 (含 95% CI)",
        },
    },
    {
        "id": "complex_domain",
        "category": "复变函数",
        "name": "复变函数域着色",
        "mode": "plot",
        "spec": {
            "kind": "complex_domain",
            "expression": "(z^2 - 1)*(z - 2 - I)^2 / (z^2 + 2 + 2*I)",
            "re_range": "-3,3",
            "im_range": "-3,3",
            "title": "复变函数域着色 (零点与极点可视化)",
        },
    },
    {
        "id": "fractal_mandelbrot",
        "category": "热门数学",
        "name": "Mandelbrot 分形",
        "mode": "plot",
        "spec": {
            "kind": "fractal",
            "fractal_type": "mandelbrot",
            "x_range": "-2.1,0.7",
            "y_range": "-1.3,1.3",
            "max_iter": 140,
            "cmap": "magma",
            "title": "Mandelbrot 集",
        },
    },
    {
        "id": "canvas_lp",
        "category": "自由画布",
        "name": "线性规划可行域 + 最优解",
        "mode": "plot",
        "spec": {
            "kind": "canvas",
            "title": "线性规划可行域与目标函数等值线",
            "x_range": "-0.5,7.5",
            "y_range": "-0.5,7.5",
            "layers": [
                {
                    "type": "region",
                    "constraints": ["x + y <= 6", "2*x + y <= 8", "x >= 0", "y >= 0"],
                    "color": "#3b82f6",
                    "label": "可行域",
                },
                {"type": "function", "expression": "10 - 1.5*x", "color": "#dc2626", "linestyle": "--", "label": "目标函数等值线"},
                {
                    "type": "points",
                    "coords": [[0, 0], [4, 0], [2, 4], [0, 6]],
                    "labels": ["(0,0)", "(4,0)", "最优解 (2,4)", "(0,6)"],
                    "color": "#dc2626",
                },
            ],
        },
    },
    {
        "id": "ee_rc_circuit",
        "category": "模电 / 电路",
        "name": "RC 低通滤波电路原理图",
        "mode": "plot",
        "spec": {
            "kind": "circuit",
            "title": "一阶 RC 低通滤波电路 (fc ≈ 159 Hz)",
            "nodes": {"Vin": [0, 2.5], "Mid": [3.5, 2.5], "Vout": [5.5, 2.5], "G1": [0, 0], "G2": [3.5, 0]},
            "elements": [
                {"type": "ac_source", "from": "G1", "to": "Vin", "label": "Vin", "value": "5Vpp"},
                {"type": "resistor", "from": "Vin", "to": "Mid", "label": "R1", "value": "10kΩ"},
                {"type": "capacitor", "from": "Mid", "to": "G2", "label": "C1", "value": "100nF"},
                {"type": "wire", "from": "Mid", "to": "Vout"},
                {"type": "terminal", "at": "Vout", "label": "Vout"},
                {"type": "wire", "from": "G1", "to": "G2"},
                {"type": "gnd", "at": "G2"},
            ],
        },
    },
    {
        "id": "ee_bode_rc",
        "category": "模电 / 频响",
        "name": "一阶低通滤波器波特图",
        "mode": "plot",
        "spec": {
            "kind": "bode_plot",
            "title": "一阶 RC 低通滤波器波特图 (R=10kΩ, C=100nF)",
            "num": [1],
            "den": [0.001, 1],
            "freq_range": [1, 100000],
            "freq_unit": "hz",
        },
    },
    {
        "id": "de_half_adder",
        "category": "数电 / 逻辑门",
        "name": "半加器逻辑门电路",
        "mode": "plot",
        "spec": {
            "kind": "logic_circuit",
            "title": "半加器逻辑电路 (S = A ⊕ B, C = A · B)",
            "inputs": [{"name": "A", "pos": [0, 3.0]}, {"name": "B", "pos": [0, 1.0]}],
            "gates": [
                {"id": "G1", "type": "XOR", "pos": [3.8, 3.0]},
                {"id": "G2", "type": "AND", "pos": [3.8, 1.0]},
            ],
            "outputs": [{"name": "S", "pos": [7.5, 3.0]}, {"name": "C", "pos": [7.5, 1.0]}],
            "wires": [
                ["A", "G1.in1"],
                ["B", "G1.in2"],
                ["A", "G2.in1"],
                ["B", "G2.in2"],
                ["G1.out", "S"],
                ["G2.out", "C"],
            ],
        },
    },
    {
        "id": "de_timing_dff",
        "category": "数电 / 时序图",
        "name": "D 触发器与总线时序波形",
        "mode": "plot",
        "spec": {
            "kind": "timing_diagram",
            "title": "同步 D 触发器与数据总线时序图",
            "signals": [
                {"name": "CLK", "wave": "P.P.P.P."},
                {"name": "RST_n", "wave": "01......"},
                {"name": "D", "wave": "0.1..01."},
                {"name": "Q", "wave": "0..1..01"},
                {"name": "BUS", "wave": "x.=.=.=.", "data": ["0x1A", "0x2F", "0xFF"]},
            ],
        },
    },
    {
        "id": "phy_incline",
        "category": "物理 / 力学",
        "name": "斜面滑轮受力分析图",
        "mode": "plot",
        "spec": {
            "kind": "physics",
            "scene_type": "mechanics",
            "title": "30° 斜面物块受力分析与重力正交分解",
            "incline_angle": 30,
            "pulley": True,
            "decompose_gravity": True,
        },
    },
    {
        "id": "phy_optics",
        "category": "物理 / 光学",
        "name": "凸透镜成像光路图",
        "mode": "plot",
        "spec": {
            "kind": "physics",
            "scene_type": "optics",
            "title": "凸透镜成像光路图 (f=2, u=3.2)",
            "lens_type": "convex",
            "focal_length": 2.0,
            "object_distance": 3.2,
            "object_height": 1.3,
        },
    },
    {
        "id": "phy_dipole",
        "category": "物理 / 电磁学",
        "name": "电偶极子电力线与等势面",
        "mode": "plot",
        "spec": {
            "kind": "physics",
            "scene_type": "electromagnetism",
            "title": "等量异号点电荷电力线与等势面",
            "charges": [{"q": 1, "x": -1.6, "y": 0, "label": "+q"}, {"q": -1, "x": 1.6, "y": 0, "label": "-q"}],
            "show_equipotential": True,
        },
    },
    {
        "id": "formula_gaussian",
        "category": "公式图卡",
        "name": "高斯积分公式卡",
        "mode": "formula",
        "formula": r"\int_{-\infty}^{+\infty} e^{-x^2}\,dx = \sqrt{\pi}",
        "title": "高斯积分 (Gaussian Integral)",
        "note": "概率论与微积分中最经典的广义积分之一",
        "style_hint": "paper",
    },
    {
        "id": "solution_geometry",
        "category": "解题图卡",
        "name": "解题卡 + 内嵌绘图示例",
        "mode": "solution",
        "title": "二次函数顶点与定积分",
        "question": "求 $f(x) = 4 - x^2$ 与 $x$ 轴围成的封闭图形面积，并画出示意图。",
        "key_formula": r"S = \int_{-2}^{2} (4 - x^2)\,dx = \frac{32}{3}",
        "answer": "令 $4 - x^2 = 0$，得交点 $x = -2$ 与 $x = 2$。由对称性：\n\n$$S = 2\\int_0^2 (4 - x^2)\\,dx = 2\\left[4x - \\frac{x^3}{3}\\right]_0^2 = \\frac{32}{3}$$",
        "style_hint": "notebook",
        "plot_spec": {
            "kind": "integral",
            "expression": "4 - x^2",
            "a": -2,
            "b": 2,
            "title": "f(x) = 4 - x^2 在 [-2, 2] 上的定积分面积",
        },
    },
]


def _encode_png_data_uri(path: Path) -> tuple[str, int]:
    data = path.read_bytes()
    mime = "image/jpeg" if path.suffix.lower() in {".jpg", ".jpeg"} else "image/png"
    return f"data:{mime};base64," + base64.b64encode(data).decode("ascii"), len(data)


def _encode_thumbnail_data_uri(path: Path, max_size: tuple[int, int] = (320, 220)) -> str:
    try:
        import io
        from PIL import Image as PILImage

        with PILImage.open(path) as img:
            rgb = img.convert("RGB")
            rgb.thumbnail(max_size)
            buf = io.BytesIO()
            rgb.save(buf, format="JPEG", quality=75, optimize=True)
            return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        data_uri, _ = _encode_png_data_uri(path)
        return data_uri


def _resolve_safe_temp_image(temp_dir: Path, name: str) -> Path | None:
    clean = (name or "").strip()
    if not clean or "/" in clean or "\\" in clean or ".." in clean:
        return None
    if not clean.lower().endswith((".png", ".jpg", ".jpeg")):
        return None
    temp_root = temp_dir.resolve()
    candidate = (temp_root / clean).resolve()
    if candidate.parent != temp_root or not candidate.is_file():
        return None
    return candidate


def _classify_file(name: str) -> str:
    lower = name.lower()
    if lower.startswith("formula_"):
        return "formula"
    if lower.startswith("solution_"):
        return "solution"
    if lower.startswith("plot_"):
        return "plot"
    if lower.startswith("geometry_"):
        return "geometry"
    return "other"


def register_math_render_web_api(context: Any, plugin: Any) -> bool:
    """Register plugin WebUI API routes on AstrBot's Quart server if supported."""

    register = getattr(context, "register_web_api", None)
    if not callable(register):
        return False

    try:
        from quart import jsonify, request, send_file
    except ImportError:  # pragma: no cover
        return False

    prefix = f"/{PLUGIN_NAME}"

    async def api_status() -> Any:
        renderer_stats = plugin.renderer.get_runtime_stats()
        plot_files = [p for p in plugin.renderer.temp_dir.glob("plot_*.png") if p.is_file()]
        plot_bytes = sum(p.stat().st_size for p in plot_files if p.exists())
        return jsonify(
            {
                "ok": True,
                "plugin": PLUGIN_NAME,
                "version": "v1.1.3",
                "themes": list(THEMES.keys()),
                "default_style": plugin._text("default_style", DEFAULT_STYLE),
                "plotter_loaded": bool(getattr(plugin.plotter, "loaded", False)),
                "plot_cache_files": len(plot_files),
                "plot_cache_bytes": plot_bytes,
                "renderer": renderer_stats,
            }
        )

    async def api_presets() -> Any:
        return jsonify({"ok": True, "presets": PLAYGROUND_PRESETS})

    async def api_render_formula() -> Any:
        started = time.perf_counter()
        try:
            body = await request.get_json(silent=True) or {}
            raw_formula = str(body.get("formula", "")).strip()
            if not raw_formula:
                return jsonify({"ok": False, "error": "formula 不能为空"}), 400
            normalized = normalize_latex_output(raw_formula)
            if is_likely_latex(normalized):
                latex_str, method = normalized, "already_latex"
            else:
                local_res = locally_convert_expression_to_latex(normalized)
                if local_res and local_res.latex.strip():
                    latex_str, method = local_res.latex, local_res.method
                else:
                    latex_str, method = normalized, "raw"

            path = await plugin.renderer.render_formula_card(
                formula=latex_str,
                title=str(body.get("title") or "数学公式渲染").strip(),
                note=str(body.get("note") or f"Math Render Studio · {method}").strip(),
                style_hint=str(body.get("style_hint") or plugin._text("default_style", DEFAULT_STYLE)).strip(),
                accent_color=str(body.get("accent_color") or "").strip(),
            )
            data_uri, size_bytes = await asyncio.to_thread(_encode_png_data_uri, path)
            return jsonify(
                {
                    "ok": True,
                    "filename": path.name,
                    "size_bytes": size_bytes,
                    "method": method,
                    "elapsed_ms": round((time.perf_counter() - started) * 1000.0, 1),
                    "image_data_uri": data_uri,
                }
            )
        except Exception as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400

    async def api_render_solution() -> Any:
        started = time.perf_counter()
        try:
            body = await request.get_json(silent=True) or {}
            geometry_scene = body.get("geometry_scene")
            if isinstance(geometry_scene, str) and geometry_scene.strip():
                geometry_scene = json.loads(geometry_scene)
            elif not isinstance(geometry_scene, dict):
                geometry_scene = None

            plot_spec = body.get("plot_spec")
            if isinstance(plot_spec, str) and plot_spec.strip():
                plot_spec = json.loads(plot_spec)
            elif not isinstance(plot_spec, dict):
                plot_spec = None

            content = SolutionCardContent(
                question=str(body.get("question") or "").strip(),
                answer=str(body.get("answer") or "").strip(),
                title=str(body.get("title") or "数学解答").strip(),
                key_formula=str(body.get("key_formula") or "").strip(),
                style_hint=str(body.get("style_hint") or plugin._text("default_style", DEFAULT_STYLE)).strip(),
                accent_color=str(body.get("accent_color") or "").strip(),
                layout_mode=str(body.get("layout_mode") or "").strip(),
                markdown_content=str(body.get("markdown_content") or "").strip(),
                geometry_scene=geometry_scene,
                geometry_caption=str(body.get("geometry_caption") or "").strip(),
                plot_spec=plot_spec,
                plot_caption=str(body.get("plot_caption") or "").strip(),
            )
            content = await plugin._materialize_plot_for_card(content)
            path = await plugin.renderer.render_solution_card(content)
            data_uri, size_bytes = await asyncio.to_thread(_encode_png_data_uri, path)
            return jsonify(
                {
                    "ok": True,
                    "filename": path.name,
                    "size_bytes": size_bytes,
                    "elapsed_ms": round((time.perf_counter() - started) * 1000.0, 1),
                    "image_data_uri": data_uri,
                }
            )
        except Exception as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400

    async def api_render_plot() -> Any:
        started = time.perf_counter()
        try:
            body = await request.get_json(silent=True) or {}
            spec = body.get("spec") if "spec" in body else body
            if isinstance(spec, str):
                spec = json.loads(spec)
            if not isinstance(spec, dict):
                return jsonify({"ok": False, "error": "spec 必须是 JSON 对象"}), 400
            result = await plugin._run_plot_spec(spec)
            data_uri, size_bytes = await asyncio.to_thread(_encode_png_data_uri, result.path)
            return jsonify(
                {
                    "ok": True,
                    "filename": result.path.name,
                    "description": result.description,
                    "size_bytes": size_bytes,
                    "elapsed_ms": round((time.perf_counter() - started) * 1000.0, 1),
                    "image_data_uri": data_uri,
                }
            )
        except Exception as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400

    async def api_gallery() -> Any:
        def _collect() -> list[dict[str, Any]]:
            temp_dir = plugin.renderer.temp_dir
            files = [
                p
                for p in temp_dir.glob("*.png")
                if p.is_file() and not p.name.endswith("_send.png")
            ]
            files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
            result = []
            for path in files[:24]:
                stat = path.stat()
                result.append(
                    {
                        "filename": path.name,
                        "kind": _classify_file(path.name),
                        "size_bytes": stat.st_size,
                        "mtime": int(stat.st_mtime),
                        "thumb_data_uri": _encode_thumbnail_data_uri(path),
                    }
                )
            return result

        items = await asyncio.to_thread(_collect)
        return jsonify({"ok": True, "items": items})

    async def api_image_preview() -> Any:
        name = str(request.args.get("name", "")).strip()
        candidate = _resolve_safe_temp_image(plugin.renderer.temp_dir, name)
        if candidate is None:
            return jsonify({"ok": False, "error": "file not found"}), 404
        data_uri, size_bytes = await asyncio.to_thread(_encode_png_data_uri, candidate)
        stat = candidate.stat()
        return jsonify(
            {
                "ok": True,
                "filename": candidate.name,
                "kind": _classify_file(candidate.name),
                "size_bytes": size_bytes,
                "mtime": int(stat.st_mtime),
                "image_data_uri": data_uri,
            }
        )

    async def api_image() -> Any:
        name = str(request.args.get("name", "")).strip()
        candidate = _resolve_safe_temp_image(plugin.renderer.temp_dir, name)
        if candidate is None:
            return jsonify({"ok": False, "error": "file not found"}), 404
        return await send_file(
            candidate,
            mimetype="image/png" if candidate.suffix.lower() == ".png" else "image/jpeg",
        )

    async def api_cache_clear() -> Any:
        body = await request.get_json(silent=True) or {}
        scope = str(body.get("scope", "plot")).strip().lower()
        if scope == "all":
            removed = await plugin.renderer.cleanup_temp_files(purge_all=True)
        else:
            removed = await asyncio.to_thread(plugin._clear_plot_cache)
        return jsonify({"ok": True, "scope": scope, "removed": removed})

    routes = [
        (f"{prefix}/status", api_status, ["GET"], "Math Render runtime & cache status"),
        (f"{prefix}/presets", api_presets, ["GET"], "Math Render playground presets"),
        (f"{prefix}/render/formula", api_render_formula, ["POST"], "Render formula card preview"),
        (f"{prefix}/render/solution", api_render_solution, ["POST"], "Render solution card preview"),
        (f"{prefix}/render/plot", api_render_plot, ["POST"], "Render math/university/canvas plot preview"),
        (f"{prefix}/gallery", api_gallery, ["GET"], "List recently rendered images with thumbnails"),
        (f"{prefix}/image_preview", api_image_preview, ["GET"], "Return full image data URI for in-page preview"),
        (f"{prefix}/image", api_image, ["GET"], "Serve rendered image from plugin temp dir"),
        (f"{prefix}/cache/clear", api_cache_clear, ["POST"], "Clear plot or all render caches"),
    ]
    for route, handler, methods, desc in routes:
        register(route, handler, methods, desc)
    return True
