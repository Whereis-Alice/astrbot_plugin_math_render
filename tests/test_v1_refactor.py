"""Tests for v1.0.0 security hardening, university math plotting, free canvas, and WebUI API."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from astrbot_plugin_math_render.conversion import _parse_sympy_expr, locally_convert_expression_to_latex
from astrbot_plugin_math_render.main import MathRenderPlugin
from astrbot_plugin_math_render.plotting import MathPlotService
from astrbot_plugin_math_render.rendering import FORMULA_CARD_TEMPLATE, MathRenderService
from astrbot_plugin_math_render.web_api import PLAYGROUND_PRESETS, register_math_render_web_api


class SecurityHardeningTests(unittest.TestCase):
    def test_conversion_blocks_code_injection(self) -> None:
        for payload in (
            "__import__('os').system('echo pwned')",
            "eval('1+1')",
            "(1).__class__.__base__",
            "x" * 600,
        ):
            with self.assertRaises(ValueError):
                _parse_sympy_expr(payload)

    def test_conversion_allows_normal_expressions(self) -> None:
        result = locally_convert_expression_to_latex("sqrt(x^2 + 1) + sin(pi*x)")
        self.assertIsNotNone(result)
        assert result is not None
        self.assertIn("\\sqrt", result.latex)

    def test_rendering_escapes_html_and_script_tags(self) -> None:
        service = MathRenderService(plugin=None, config={})
        md_html = service._markdown_to_html(
            "正常公式 $a < b$ 与 <script>alert(1)</script> <img src=x onerror=alert(1)>"
        )
        self.assertNotIn("<script>", md_html)
        self.assertNotIn("<img", md_html)
        self.assertIn("&lt;", md_html)
        self.assertIn("$a &lt; b$", md_html)

        rendered = service._render_html_template(
            FORMULA_CARD_TEMPLATE,
            {
                "page_padding": 24,
                "card_radius": 20,
                "section_radius": 14,
                "body_font_size": 16,
                "body_line_height": 1.6,
                "title_font_size": 24,
                "subtitle_font_size": 14,
                "formula_font_scale": 1.1,
                "content_max_width": 960,
                "font_stack": "sans-serif",
                "background": "#fff",
                "halo": "none",
                "border": "#ccc",
                "card_background": "#fff",
                "shadow": "none",
                "text": "#000",
                "muted": "#666",
                "accent": "#2563eb",
                "accent_soft": "#dbeafe",
                "badge_background": "#dbeafe",
                "formula_background": "#f8fafc",
                "title": "<script>alert(1)</script>",
                "subtitle_html": "",
                "formula": "x < y <script>bad()</script>",
                "formula_is_markdown": False,
                "formula_markdown_html": "",
                "note_html": "",
                "mathjax_cdn_url": "https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-chtml-full.js",
            },
        )
        self.assertNotIn("<script>alert(1)</script>", rendered)
        self.assertNotIn("<script>bad()</script>", rendered)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", rendered)


class UniversityMathAndCanvasTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.plotter = MathPlotService({"enable_cache": False, "plot_dpi": 80}, self.root)

    def tearDown(self) -> None:
        self.plotter.release()
        self._tmp.cleanup()

    def test_university_math_modes_render_pngs(self) -> None:
        plugin = MathRenderPlugin.__new__(MathRenderPlugin)
        plugin.plotter = self.plotter

        specs = [
            {"kind": "integral", "expression": "sin(x)+1", "a": 0, "b": 3.14, "riemann_n": 6},
            {"kind": "taylor", "expression": "cos(x)", "center": 0, "orders": [2, 4]},
            {"kind": "fourier", "preset": "square", "harmonics": [1, 3]},
            {"kind": "slope_field", "expression": "x - y", "initial_conditions": [[0, 1]], "density": 10},
            {"kind": "phase_portrait", "dx_expression": "y", "dy_expression": "-x", "initial_conditions": [[1, 0]]},
            {
                "kind": "ode3d",
                "dx_expression": "10*(y-x)",
                "dy_expression": "x*(28-z)-y",
                "dz_expression": "x*y - 8/3*z",
                "t_span": [0, 5],
                "steps": 300,
            },
            {"kind": "linear_transform", "matrix": [[2, 1], [0, 1]]},
            {"kind": "matrix_heatmap", "matrix": [[1, 0.5], [0.5, 1]], "row_labels": ["X", "Y"], "col_labels": ["X", "Y"]},
            {
                "kind": "distribution",
                "distributions": [{"family": "normal", "params": {"mu": 0, "sigma": 1}}, {"family": "binomial", "params": {"n": 10, "p": 0.4}}],
                "shade_ranges": [{"min": -1.96, "max": 1.96}],
            },
            {"kind": "data_plot", "x": [1, 2, 3, 4], "y": [2.1, 3.9, 6.2, 8.1], "fit_degree": 1},
            {"kind": "complex_domain", "expression": "z^2 - 1", "resolution": 120},
            {"kind": "fractal", "fractal_type": "julia", "max_iter": 30, "resolution": 160},
            {
                "kind": "canvas",
                "title": "LP & Geometry",
                "x_range": "-1,7",
                "y_range": "-1,7",
                "layers": [
                    {"type": "region", "constraints": ["x + y <= 6", "x >= 0", "y >= 0"], "label": "可行域"},
                    {"type": "function", "expression": "6 - x", "label": "边界"},
                    {"type": "points", "coords": [[2, 4]], "labels": ["P"]},
                    {"type": "polygon", "points": [[0, 0], [4, 0], [2, 4], [0, 6]], "fill_color": "#3b82f6"},
                    {"type": "circle", "center": [2, 2], "radius": 1.0},
                    {"type": "text", "x": 4, "y": 5, "text": "最优", "arrow_to": [2, 4]},
                ],
            },
            {
                "kind": "circuit",
                "title": "RC + OpAmp",
                "nodes": {"A": [0, 2], "B": [3, 2], "G1": [0, 0], "G2": [3, 0]},
                "elements": [
                    {"type": "voltage_source", "from": "G1", "to": "A", "label": "Vin", "value": "5V"},
                    {"type": "resistor", "from": "A", "to": "B", "label": "R1", "value": "10kΩ"},
                    {"type": "capacitor", "from": "B", "to": "G2", "label": "C1", "value": "100nF"},
                    {"type": "opamp", "at": [5.5, 2], "label": "U1"},
                    {"type": "gnd", "at": "G2"},
                ],
            },
            {
                "kind": "circuit",
                "title": "RC Low-Pass Filter (pos + pin refs)",
                "nodes": [{"id": "vout", "label": "Vout", "pos": [6.5, 3]}],
                "elements": [
                    {"id": "vin", "label": "Vin", "pos": [1, 3], "type": "V"},
                    {"from": "vin.pos", "to": "r.left", "type": "wire"},
                    {"id": "r", "label": "R = 10kΩ", "pos": [3, 3], "type": "R"},
                    {"from": "r.right", "to": "c.top", "type": "wire"},
                    {"from": "r.right", "to": "vout", "type": "wire"},
                    {"id": "c", "label": "C = 100nF", "pos": [5, 1.8], "type": "C"},
                    {"from": "c.bottom", "to": "gnd.top", "type": "wire"},
                    {"from": "vin.neg", "to": "gnd.top", "type": "wire"},
                    {"id": "gnd", "pos": [5, 0.5], "type": "GND"},
                ],
            },
            {"kind": "bode_plot", "num": [1], "den": [0.001, 1], "freq_range": [1, 100000]},
            {
                "kind": "logic_circuit",
                "inputs": [{"name": "A", "pos": [0, 2]}, {"name": "B", "pos": [0, 0]}],
                "gates": [{"id": "G1", "type": "XOR", "pos": [3, 2]}, {"id": "G2", "type": "DFF", "pos": [6, 1]}],
                "outputs": [{"name": "Y", "pos": [9, 1]}],
                "wires": [["A", "G1.in1"], ["B", "G1.in2"], ["G1.out", "G2.D"], ["G2.Q", "Y"]],
            },
            {
                "kind": "logic_circuit",
                "title": "Half Adder (ports + inline gate wiring)",
                "ports": [
                    {"id": "in_a", "label": "A", "pos": [1.5, 3.2], "type": "input"},
                    {"id": "in_b", "label": "B", "pos": [1.5, 2.2], "type": "input"},
                    {"id": "out_s", "label": "S", "pos": [7.5, 3.8], "type": "output"},
                    {"id": "out_c", "label": "C", "pos": [7.5, 1.6], "type": "output"},
                ],
                "gates": [
                    {"id": "xor_gate", "type": "XOR", "pos": [4.5, 3.8], "inputs": ["in_a", "in_b"], "outputs": ["out_s"]},
                    {"id": "and_gate", "type": "AND", "pos": [4.5, 1.6], "inputs": ["in_a", "in_b"], "outputs": ["out_c"]},
                ],
            },
            {
                "kind": "timing_diagram",
                "signals": [
                    {"name": "CLK", "wave": "P.P.P."},
                    {"name": "D", "wave": "01..0."},
                    {"name": "BUS", "wave": "x.=.=.", "data": ["A", "B"]},
                ],
            },
            {"kind": "physics", "scene_type": "mechanics", "incline_angle": 30, "pulley": True},
            {"kind": "physics", "scene_type": "optics", "lens_type": "convex", "focal_length": 2.0, "object_distance": 3.5},
            {
                "kind": "physics",
                "scene_type": "electromagnetism",
                "charges": [{"q": 1, "x": -1.5, "y": 0}, {"q": -1, "x": 1.5, "y": 0}],
                "magnetic_field": {"direction": "in", "region": [-2, 2, -2, 2]},
            },
        ]

        for spec in specs:
            with self.subTest(kind=spec["kind"]):
                result = plugin._render_plot_spec(spec)
                self.assertTrue(result.path.is_file())
                self.assertGreater(result.path.stat().st_size, 500)

    def test_web_api_presets_and_registration(self) -> None:
        self.assertGreaterEqual(len(PLAYGROUND_PRESETS), 10)
        registered_routes: list[str] = []

        class FakeContext:
            def register_web_api(self, route: str, handler, methods, desc) -> None:
                registered_routes.append(route)

        ok = register_math_render_web_api(FakeContext(), MathRenderPlugin.__new__(MathRenderPlugin))
        self.assertTrue(ok)
        self.assertIn("/astrbot_plugin_math_render/status", registered_routes)
        self.assertIn("/astrbot_plugin_math_render/render/plot", registered_routes)
        self.assertIn("/astrbot_plugin_math_render/render/formula", registered_routes)
        self.assertIn("/astrbot_plugin_math_render/render/solution", registered_routes)


if __name__ == "__main__":
    unittest.main()
