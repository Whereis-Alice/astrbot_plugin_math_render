from __future__ import annotations

import asyncio
import base64
import importlib
import json
import re
from pathlib import Path
from typing import TYPE_CHECKING, Any

from astrbot.api import AstrBotConfig, logger
from astrbot.api.event import AstrMessageEvent, MessageChain, filter
from astrbot.api.message_components import Image
from astrbot.api.provider import ProviderRequest
from astrbot.api.star import Context, Star

from .config_utils import get_config_value
from .conversion import (
    LATEXIFY_SYSTEM_PROMPT,
    LatexConversionResult,
    build_latexify_prompt,
    is_likely_latex,
    locally_convert_expression_to_latex,
    normalize_latex_output,
)
from .prompts import (
    AUTO_RENDER_PROMPT,
    CANVAS_COMMANDS,
    CLEANUP_COMMANDS,
    DEFAULT_FREE_LAYOUT_MARKDOWN_PROMPT,
    DEFAULT_GEOMETRY_KEYWORDS,
    DEFAULT_MATH_KEYWORDS,
    DEFAULT_PLOT_KEYWORDS,
    FORMULA_COMMANDS,
    GEOMETRY_SCHEMA_REMINDER_PROMPT,
    GEOMETRY_TOOL_AWARENESS_PROMPT,
    IMAGE_GEOMETRY_AUTO_RENDER_PROMPT,
    IMAGE_MATH_AUTO_RENDER_PROMPT,
    IMAGE_MATH_BRIEF_AWARENESS_PROMPT,
    IMAGE_MATH_INTENT_KEYWORDS,
    IMAGE_MATH_TOOL_AWARENESS_PROMPT,
    IMPLICIT3D_COMMANDS,
    MATH_SIGNAL_PATTERNS,
    PARAMETRIC3D_COMMANDS,
    PARAMETRIC_COMMANDS,
    PLOT3D_COMMANDS,
    PLOT3D_MULTIPLE_COMMANDS,
    PLOT_CLEAR_CACHE_COMMANDS,
    PLOT_COMMANDS,
    PLOT_IN_SOLUTION_CARD_PROMPT,
    PLOT_TOOL_AWARENESS_PROMPT,
    POLAR_COMMANDS,
    PRE_REPLY_SYSTEM_PROMPT,
    SOLVE_COMMANDS,
    SPHERICAL3D_COMMANDS,
    VECTOR3D_COMMANDS,
    VECTOR_FIELD_COMMANDS,
)
from .rendering import DEFAULT_STYLE, MathRenderService, PLUGIN_NAME, SolutionCardContent
from .solving import SOLVER_SYSTEM_PROMPT, build_solver_prompt, parse_solver_response
from .web_api import register_math_render_web_api

if TYPE_CHECKING:
    from .plotting import PlotResult


class _LazyPlotter:
    """Load the plotting stack only when a plot is actually requested.

    Matplotlib, NumPy and SymPy are intentionally not imported from the plugin
    entrypoint.  This keeps ordinary AstrBot conversations lightweight while
    preserving the existing ``plugin.plotter`` API for commands and tests.
    """

    def __init__(self, config: Any, temp_dir: Path, debug: Any) -> None:
        self._config = config
        self._temp_dir = Path(temp_dir)
        self._debug = debug
        self._service: Any | None = None

    @property
    def loaded(self) -> bool:
        return self._service is not None

    def _load(self) -> Any:
        if self._service is None:
            module_name = f"{__package__}.plotting" if __package__ else "plotting"
            module = importlib.import_module(module_name)
            self._service = module.MathPlotService(
                self._config,
                self._temp_dir,
                debug=self._debug,
            )
        return self._service

    def __getattr__(self, name: str) -> Any:
        return getattr(self._load(), name)

    def release(self) -> None:
        if self._service is not None:
            self._service.release()


class MathRenderPlugin(Star):
    def __init__(self, context: Context, config: AstrBotConfig | None = None) -> None:
        super().__init__(context)
        self.config = config or AstrBotConfig()
        self.renderer = MathRenderService(self, self.config, plugin_name=PLUGIN_NAME)
        self.plotter = _LazyPlotter(self.config, self.renderer.temp_dir, debug=self._debug)
        self._plot_lock: asyncio.Lock | None = None
        self._web_api_registered = register_math_render_web_api(context, self)

    async def initialize(self) -> None:
        await self.renderer.prepare()
        logger.info(
            "math_render plugin initialized. temp_dir=%s web_api=%s",
            self.renderer.temp_dir,
            self._web_api_registered,
        )
        self._debug("initialized with temp_dir=%s web_api=%s", self.renderer.temp_dir, self._web_api_registered)

    async def terminate(self) -> None:
        """Release plotting figures and close persistent local browser."""

        release = getattr(getattr(self, "plotter", None), "release", None)
        if callable(release):
            release()
        renderer_close = getattr(getattr(self, "renderer", None), "close", None)
        if callable(renderer_close):
            await renderer_close()
        self._plot_lock = None
        debug = getattr(self, "_debug", None)
        if callable(debug):
            debug("math_render plugin terminated")

    def _get_plot_lock(self) -> asyncio.Lock:
        # AstrBot runs a plugin on one event loop.  Creating this lazily keeps
        # unit tests and plugin construction outside an active loop harmless.
        if self._plot_lock is None:
            self._plot_lock = asyncio.Lock()
        return self._plot_lock

    async def _run_plotter(self, method: str, *args: Any, **kwargs: Any) -> Any:
        """Run a synchronous Matplotlib operation off the event loop.

        Matplotlib's pyplot state is process-global and is not reliably
        thread-safe, so plotting is serialized while still allowing AstrBot
        to process unrelated messages during a render.
        """

        async with self._get_plot_lock():
            plotter = self.plotter
            operation = getattr(plotter, method)
            return await asyncio.to_thread(operation, *args, **kwargs)

    async def _run_plot_spec(self, spec: dict[str, Any]) -> Any:
        async with self._get_plot_lock():
            return await asyncio.to_thread(self._render_plot_spec, spec)

    @filter.on_llm_request()
    async def inject_auto_render_prompt(self, event: AstrMessageEvent, req: ProviderRequest) -> None:
        if not self._bool("auto_render_enabled", True):
            return
        if not self._bool("auto_render_prompt_enabled", True):
            return

        prompt_text = "\n".join(part for part in [req.prompt or "", event.message_str or ""] if part)
        has_image = self._request_has_image(event, req)
        image_tool_prompt_enabled = self._bool("image_math_tool_prompt_enabled", True)
        geometry_tool_prompt_enabled = self._bool("geometry_tool_prompt_enabled", True)
        plot_tool_prompt_enabled = self._bool("plot_tool_prompt_enabled", True)
        is_math_text = self._looks_like_math(prompt_text)
        is_geometry_text = self._looks_like_geometry(prompt_text)
        is_plot_text = self._looks_like_plot(prompt_text)
        is_image_math_request = has_image and self._looks_like_math_image_request(prompt_text)
        if (
            not is_math_text
            and not is_geometry_text
            and not is_plot_text
            and not is_image_math_request
            and not (has_image and image_tool_prompt_enabled)
        ):
            return

        existing = req.system_prompt.strip()
        prompt_parts = [existing]

        # Casual non-math images only get a lightweight 1-sentence hint to save ~1,000 tokens.
        if has_image and not (is_math_text or is_geometry_text or is_plot_text or is_image_math_request):
            prompt_parts.append(IMAGE_MATH_BRIEF_AWARENESS_PROMPT)
        else:
            if is_math_text or is_image_math_request:
                prompt_parts.append(AUTO_RENDER_PROMPT)
            if plot_tool_prompt_enabled and is_plot_text:
                prompt_parts.append(self._text("plot_tool_awareness_prompt", PLOT_TOOL_AWARENESS_PROMPT))
            if self._bool("plot_in_solution_card_enabled", True) and (
                is_math_text or is_plot_text or is_image_math_request
            ):
                prompt_parts.append(self._text("plot_solution_card_prompt", PLOT_IN_SOLUTION_CARD_PROMPT))
            if has_image and image_tool_prompt_enabled:
                prompt_parts.append(self._text("image_math_tool_awareness_prompt", IMAGE_MATH_TOOL_AWARENESS_PROMPT))
            if is_image_math_request:
                prompt_parts.append(self._text("image_math_auto_render_prompt", IMAGE_MATH_AUTO_RENDER_PROMPT))
            if geometry_tool_prompt_enabled and (is_geometry_text or is_image_math_request):
                prompt_parts.append(self._text("geometry_tool_awareness_prompt", GEOMETRY_TOOL_AWARENESS_PROMPT))
                prompt_parts.append(GEOMETRY_SCHEMA_REMINDER_PROMPT)
            if geometry_tool_prompt_enabled and is_image_math_request and self._bool("image_geometry_auto_render_prompt_enabled", True):
                prompt_parts.append(self._text("image_geometry_auto_render_prompt", IMAGE_GEOMETRY_AUTO_RENDER_PROMPT))
            if self._bool("llm_render_layout_prompt_enabled", True):
                prompt_parts.append(self._text("llm_render_layout_prompt", DEFAULT_FREE_LAYOUT_MARKDOWN_PROMPT))
        req.system_prompt = "\n\n".join(part for part in prompt_parts if part).strip()
        self._debug(
            "auto render prompt injected has_image=%s image_tool_prompt_enabled=%s geometry_tool_prompt_enabled=%s plot_tool_prompt_enabled=%s is_math_text=%s is_geometry_text=%s is_plot_text=%s is_image_math_request=%s message=%r",
            has_image,
            image_tool_prompt_enabled,
            geometry_tool_prompt_enabled,
            plot_tool_prompt_enabled,
            is_math_text,
            is_geometry_text,
            is_plot_text,
            is_image_math_request,
            event.message_str,
        )

    @filter.command(
        "lateximg",
        alias=["latex2img", "exprimg", "expr2img", "公式渲染", "latex渲染", "表达式渲染", "公式转图"],
    )
    async def lateximg(self, event: AstrMessageEvent):
        formula = self._extract_payload(event.message_str, FORMULA_COMMANDS)
        if not formula:
            yield event.plain_result(
                "用法: /lateximg <LaTeX 公式或普通数学表达式>\n"
                "示例1: /lateximg \\int_0^1 x^2\\,dx = \\frac{1}{3}\n"
                "示例2: /lateximg 1/2"
            )
            return

        try:
            await self._maybe_send_pre_reply(event, scene="formula", trigger="manual", original_text=formula)
            converted = await self._prepare_formula_for_render(event, formula)
            note = f"由 AstrBot Math Render 生成 · 转换方式: {converted.method}"
            image_path = await self.renderer.render_formula_card(
                formula=converted.latex,
                title="数学公式渲染",
                note=note,
                style_hint=self._text("default_style", DEFAULT_STYLE),
                accent_color=self._text("default_accent_color", ""),
            )
        except Exception as exc:
            logger.exception("lateximg render failed")
            yield event.plain_result(f"公式渲染失败: {exc}")
            return

        yield self._image_result_for_send(event, image_path)

    @filter.command(SOLVE_COMMANDS[0], alias=list(SOLVE_COMMANDS[1:]))
    async def mathsolveimg(self, event: AstrMessageEvent):
        question = self._extract_payload(event.message_str, SOLVE_COMMANDS)
        if not question:
            yield event.plain_result(
                "用法: /mathsolveimg <数学问题>\n"
                "示例: /mathsolveimg 求解二次方程 x^2 - 5x + 6 = 0"
            )
            return

        try:
            await self._maybe_send_pre_reply(event, scene="solution", trigger="manual", original_text=question)
            content = await self._solve_question(event, question)
        except Exception as exc:
            logger.exception("mathsolveimg solve failed")
            yield event.plain_result(f"解题失败: {exc}")
            return

        try:
            content = await self._materialize_plot_for_card(content)
            image_path = await self.renderer.render_solution_card(content)
        except Exception as exc:
            logger.exception("mathsolveimg render failed; falling back to text answer")
            fallback_parts = [p for p in [content.markdown_content, content.summary, content.answer, content.final_answer] if p and p.strip()]
            fallback_body = "\n\n".join(fallback_parts).strip()
            if fallback_body:
                yield event.plain_result(f"出图失败（{exc}），已保留文字解答：\n\n{fallback_body}")
            else:
                yield event.plain_result(f"解答出图失败: {exc}")
            return

        yield self._image_result_for_send(event, image_path)

    @filter.command(PLOT_COMMANDS[0], alias=list(PLOT_COMMANDS[1:]))
    async def plot(self, event: AstrMessageEvent):
        payload = self._extract_payload(event.message_str, PLOT_COMMANDS)
        if not payload:
            yield event.plain_result(
                "用法: /plot <表达式>\n"
                "示例: /plot sin(x)\n"
                "示例: /plot sin(x), cos(x)\n"
                "示例: /plot x^2 + y^2 = 1"
            )
            return
        try:
            parts = self._split_expressions(payload)
            if len(parts) >= 2:
                payload = self._normalize_expression_list(payload, allowed_lhs=("y", "f(x)"))
                result = await self._run_plotter("plot_multiple", payload)
            elif self._looks_like_implicit_plot(payload):
                result = await self._run_plotter("plot_implicit", payload)
            else:
                result = await self._run_plotter(
                    "plot_function",
                    self._strip_equation_lhs(payload, allowed_lhs=("y", "f(x)")),
                )
        except Exception as exc:
            logger.exception("plot command failed")
            yield event.plain_result(f"绘图失败: {exc}")
            return
        yield self._image_result_for_send(event, result.path)

    @filter.command(PLOT3D_COMMANDS[0], alias=list(PLOT3D_COMMANDS[1:]))
    async def plot3d(self, event: AstrMessageEvent):
        payload = self._extract_payload(event.message_str, PLOT3D_COMMANDS)
        if not payload:
            yield event.plain_result("用法: /plot3d <z=f(x,y)>，例如: /plot3d sin(sqrt(x^2+y^2))")
            return
        try:
            expression = self._strip_equation_lhs(payload, allowed_lhs=("z", "z(x,y)", "f(x,y)"))
            result = await self._run_plotter("plot_surface", expression)
        except Exception as exc:
            logger.exception("plot3d command failed")
            yield event.plain_result(f"三维绘图失败: {exc}")
            return
        yield self._image_result_for_send(event, result.path)

    @filter.command(PLOT3D_MULTIPLE_COMMANDS[0], alias=list(PLOT3D_MULTIPLE_COMMANDS[1:]))
    async def plot3dm(self, event: AstrMessageEvent):
        payload = self._extract_payload(event.message_str, PLOT3D_MULTIPLE_COMMANDS)
        parts = self._split_expressions(payload)
        if len(parts) < 2:
            yield event.plain_result("用法: /plot3dm <表达式1>, <表达式2>，例如: /plot3dm x^2+y^2, sqrt(x^2+y^2)")
            return
        try:
            payload = self._normalize_expression_list(payload, allowed_lhs=("z", "z(x,y)", "f(x,y)"))
            result = await self._run_plotter("plot_multiple_surfaces", payload)
        except Exception as exc:
            logger.exception("plot3dm command failed")
            yield event.plain_result(f"多曲面绘图失败: {exc}")
            return
        yield self._image_result_for_send(event, result.path)

    @filter.command(SPHERICAL3D_COMMANDS[0], alias=list(SPHERICAL3D_COMMANDS[1:]))
    async def spherical3d(self, event: AstrMessageEvent):
        payload = self._extract_payload(event.message_str, SPHERICAL3D_COMMANDS)
        if not payload:
            yield event.plain_result("用法: /spherical <r=f(theta,phi)>，例如: /spherical 1+0.3*sin(4*theta)*cos(3*phi)")
            return
        try:
            expression = self._strip_equation_lhs(payload, allowed_lhs=("r", "r(theta,phi)", "r(θ,φ)"))
            result = await self._run_plotter("plot_spherical_3d", expression)
        except Exception as exc:
            logger.exception("spherical command failed")
            yield event.plain_result(f"球坐标曲面绘图失败: {exc}")
            return
        yield self._image_result_for_send(event, result.path)

    @filter.command(IMPLICIT3D_COMMANDS[0], alias=list(IMPLICIT3D_COMMANDS[1:]))
    async def implicit3d(self, event: AstrMessageEvent):
        payload = self._extract_payload(event.message_str, IMPLICIT3D_COMMANDS)
        if not payload:
            yield event.plain_result("用法: /implicit3d <F(x,y,z)=0>，例如: /implicit3d x^2+y^2+z^2=1")
            return
        try:
            result = await self._run_plotter("plot_implicit_3d", payload)
        except Exception as exc:
            logger.exception("implicit3d command failed")
            yield event.plain_result(f"隐式三维曲面绘图失败: {exc}")
            return
        yield self._image_result_for_send(event, result.path)

    @filter.command(POLAR_COMMANDS[0], alias=list(POLAR_COMMANDS[1:]))
    async def polar(self, event: AstrMessageEvent):
        payload = self._extract_payload(event.message_str, POLAR_COMMANDS)
        if not payload:
            yield event.plain_result("用法: /polar <r=f(theta)>，例如: /polar sin(3*theta)")
            return
        try:
            result = await self._run_plotter(
                "plot_polar",
                self._strip_equation_lhs(payload, allowed_lhs=("r", "r(theta)", "r(θ)")),
            )
        except Exception as exc:
            logger.exception("polar command failed")
            yield event.plain_result(f"极坐标绘图失败: {exc}")
            return
        yield self._image_result_for_send(event, result.path)

    @filter.command(PARAMETRIC_COMMANDS[0], alias=list(PARAMETRIC_COMMANDS[1:]))
    async def parametric(self, event: AstrMessageEvent):
        payload = self._extract_payload(event.message_str, PARAMETRIC_COMMANDS)
        parts = self._split_expressions(payload)
        if len(parts) != 2:
            yield event.plain_result("用法: /parametric <x(t)>, <y(t)>，例如: /parametric cos(t), sin(t)")
            return
        try:
            x_expression = self._strip_equation_lhs(parts[0], allowed_lhs=("x", "x(t)"))
            y_expression = self._strip_equation_lhs(parts[1], allowed_lhs=("y", "y(t)"))
            result = await self._run_plotter("plot_parametric", x_expression, y_expression)
        except Exception as exc:
            logger.exception("parametric command failed")
            yield event.plain_result(f"参数曲线绘图失败: {exc}")
            return
        yield self._image_result_for_send(event, result.path)

    @filter.command(VECTOR_FIELD_COMMANDS[0], alias=list(VECTOR_FIELD_COMMANDS[1:]))
    async def vector2d(self, event: AstrMessageEvent):
        payload = self._extract_payload(event.message_str, VECTOR_FIELD_COMMANDS)
        parts = self._split_expressions(payload)
        if len(parts) != 2:
            yield event.plain_result("用法: /vector2d <Fx(x,y)>, <Fy(x,y)>，例如: /vector2d -y, x")
            return
        try:
            result = await self._run_plotter("plot_vector_field_2d", parts[0], parts[1])
        except Exception as exc:
            logger.exception("vector2d command failed")
            yield event.plain_result(f"向量场绘图失败: {exc}")
            return
        yield self._image_result_for_send(event, result.path)

    @filter.command(VECTOR3D_COMMANDS[0], alias=list(VECTOR3D_COMMANDS[1:]))
    async def vector3d(self, event: AstrMessageEvent):
        payload = self._extract_payload(event.message_str, VECTOR3D_COMMANDS)
        if not payload:
            yield event.plain_result(
                "用法: /vector3d <向量定义>[; <向量定义>]\n"
                "示例: /vector3d 1,2,3:red:v1 ; 0,0,0->3,4,1:blue:v2"
            )
            return
        try:
            result = await self._run_plotter("plot_vectors_3d", payload)
        except Exception as exc:
            logger.exception("vector3d command failed")
            yield event.plain_result(f"三维向量绘图失败: {exc}")
            return
        yield self._image_result_for_send(event, result.path)

    @filter.command(PARAMETRIC3D_COMMANDS[0], alias=list(PARAMETRIC3D_COMMANDS[1:]))
    async def parametric3d(self, event: AstrMessageEvent):
        payload = self._extract_payload(event.message_str, PARAMETRIC3D_COMMANDS)
        parts = self._split_expressions(payload)
        if len(parts) != 3:
            yield event.plain_result(
                "用法: /parametric3d <x(t)>, <y(t)>, <z(t)>，例如: /parametric3d cos(t), sin(t), t/5"
            )
            return
        try:
            result = await self._run_plotter(
                "plot_parametric_3d",
                self._strip_equation_lhs(parts[0], allowed_lhs=("x", "x(t)")),
                self._strip_equation_lhs(parts[1], allowed_lhs=("y", "y(t)")),
                self._strip_equation_lhs(parts[2], allowed_lhs=("z", "z(t)")),
            )
        except Exception as exc:
            logger.exception("parametric3d command failed")
            yield event.plain_result(f"三维参数曲线绘图失败: {exc}")
            return
        yield self._image_result_for_send(event, result.path)

    @filter.command(CANVAS_COMMANDS[0], alias=list(CANVAS_COMMANDS[1:]))
    async def mathcanvas(self, event: AstrMessageEvent):
        payload = self._extract_payload(event.message_str, CANVAS_COMMANDS)
        if not payload:
            yield event.plain_result(
                "用法: /mathcanvas <plot_spec JSON>\n"
                "支持微积分(integral/taylor/fourier)、微分方程(slope_field/phase_portrait/ode3d)、"
                "线代(linear_transform/matrix_heatmap)、概率统计(distribution/data_plot)、"
                "复变(complex_domain)、分形(fractal)以及自由多图层画布(canvas)。\n"
                '示例: /mathcanvas {"kind":"taylor","expression":"sin(x)","orders":[1,3,5]}'
            )
            return
        try:
            spec = self._parse_plot_spec_json(payload)
            if not spec:
                raise ValueError("请提供合法的 JSON 对象。")
            result = await self._run_plot_spec(spec)
        except Exception as exc:
            logger.exception("mathcanvas command failed")
            yield event.plain_result(f"高级绘图失败: {exc}")
            return
        yield self._image_result_for_send(event, result.path)

    @filter.command("plotstatus")
    async def plotstatus(self, event: AstrMessageEvent):
        yield event.plain_result(self._plot_status_text())

    @filter.permission_type(filter.PermissionType.ADMIN)
    @filter.command(CLEANUP_COMMANDS[0], alias=list(CLEANUP_COMMANDS[1:]))
    async def mathimgcleanup(self, event: AstrMessageEvent):
        removed = await self.renderer.cleanup_temp_files(purge_all=True)
        self._debug("manual cleanup removed=%s", removed)
        yield event.plain_result(f"已清理 {removed} 个渲染临时文件。")

    @filter.permission_type(filter.PermissionType.ADMIN)
    @filter.command(PLOT_CLEAR_CACHE_COMMANDS[0], alias=list(PLOT_CLEAR_CACHE_COMMANDS[1:]))
    async def plotclearcache(self, event: AstrMessageEvent):
        """Clear only plot cache files, leaving formula and solution cards intact."""

        removed = await asyncio.to_thread(self._clear_plot_cache)
        self._debug("plot cache cleared removed=%s", removed)
        yield event.plain_result(f"已清理 {removed} 个绘图缓存文件。")

    @filter.llm_tool(name="render_latex_formula")
    async def render_latex_formula_tool(
        self,
        event: AstrMessageEvent,
        latex: str,
        title: str = "",
        note: str = "",
        style_hint: str = "",
        accent_color: str = "",
    ):
        """Render a math formula into a high-quality image and send it to the user.

        Args:
            latex(string): Raw LaTeX formula content, or a plain math expression such as 1/2. Do not wrap it in code fences.
            title(string): Optional short title shown on the card.
            note(string): Optional short note or context shown below the formula.
            style_hint(string): Optional style hint such as paper, notebook, blackboard, aurora, elegant, exam, or vivid.
            accent_color(string): Optional accent color in hex form such as #2563EB.
        """
        await self._maybe_send_pre_reply(event, scene="formula", trigger="tool", original_text=latex)
        converted = await self._prepare_formula_for_render(event, latex)
        final_note = note.strip()
        if not final_note:
            final_note = f"由 AstrBot Math Render 生成 · 转换方式: {converted.method}"
        image_path = await self.renderer.render_formula_card(
            formula=converted.latex,
            title=title.strip() or "数学公式渲染",
            note=final_note,
            style_hint=style_hint or self._text("default_style", DEFAULT_STYLE),
            accent_color=accent_color or self._text("default_accent_color", ""),
        )
        self._debug("llm tool render_latex_formula sent image=%s", image_path)
        fallback = await self._send_image_from_tool(event, image_path)
        if fallback:
            yield fallback
            return
        yield self._tool_direct_send_result()

    @filter.llm_tool(name="render_math_solution_card")
    async def render_math_solution_card_tool(
        self,
        event: AstrMessageEvent,
        question: str = "",
        answer: str = "",
        key_formula: str = "",
        title: str = "",
        style_hint: str = "",
        accent_color: str = "",
        layout_mode: str = "",
        markdown_content: str = "",
        geometry_scene_json: str = "",
        geometry_caption: str = "",
        geometry_position: str = "",
        plot_spec_json: str = "",
        plot_caption: str = "",
        plot_position: str = "",
    ):
        """Render a math answer into a high-quality image card and send it to the user.

        Args:
            question(string): Optional original math problem or prompt. Recommended for structured cards.
            answer(string): Optional answer body, supporting normal text plus inline LaTeX like $x^2$. When using free layout, this can be omitted if markdown_content already contains the full answer.
            key_formula(string): Optional main formula to highlight. Do not include surrounding $$.
            title(string): Optional short card title.
            style_hint(string): Optional style hint such as paper, notebook, blackboard, aurora, minimal, or classroom.
            accent_color(string): Optional accent color in hex form such as #16A34A.
            layout_mode(string): Optional layout mode. Use `structured` for fixed sections, or `free` for Markdown-driven free layout.
            markdown_content(string): Optional Markdown body used when free layout is desired. Supports headings, lists, emphasis, tables, and LaTeX math. When geometry_scene_json or plot_spec_json is provided, do not leave dangling placeholders such as "几何示意图:" or "see the graph below"; include the complete solution or proof text.
            geometry_scene_json(string): Optional geometry scene JSON string for triangles, circles, auxiliary lines, angle marks, and point-relation diagrams. `points` may be the canonical array or a compact object map like {"A":[0,0]}.
            geometry_caption(string): Optional caption shown below the geometry diagram.
            geometry_position(string): Optional geometry placement hint such as `before_content`, `after_question`, `after_key_formula`, `before_answer`, `after_answer`, `after_steps`, `after_final_answer`, or `after_content`.
            plot_spec_json(string): Optional plot spec JSON string. Use it to embed a generated function graph, curve, surface, or vector field into the same solution card.
            plot_caption(string): Optional caption shown below the embedded plot.
            plot_position(string): Optional plot placement hint, using the same values as geometry_position.
        """
        question = question.strip()
        answer = answer.strip()
        key_formula = key_formula.strip()
        layout_mode = layout_mode.strip()
        markdown_content = markdown_content.strip()
        geometry_scene_json = geometry_scene_json.strip()
        geometry_caption = geometry_caption.strip()
        geometry_position = geometry_position.strip()
        plot_spec_json = plot_spec_json.strip()
        plot_caption = plot_caption.strip()
        plot_position = plot_position.strip()

        if not any([question, answer, key_formula, markdown_content, geometry_scene_json, plot_spec_json]):
            raise ValueError(
                "At least one of question, answer, key_formula, markdown_content, geometry_scene_json, or plot_spec_json must be provided."
            )

        preview_text = question or answer or markdown_content or key_formula or geometry_caption or plot_caption or geometry_scene_json or plot_spec_json
        await self._maybe_send_pre_reply(event, scene="solution", trigger="tool", original_text=preview_text)
        content = SolutionCardContent(
            question=question,
            answer=answer,
            title=title.strip() or "数学解答",
            key_formula=key_formula,
            style_hint=style_hint or self._text("default_style", DEFAULT_STYLE),
            accent_color=accent_color or self._text("default_accent_color", ""),
            layout_mode=layout_mode,
            markdown_content=markdown_content,
            geometry_scene=self._parse_geometry_scene_json(geometry_scene_json),
            geometry_caption=geometry_caption,
            geometry_position=geometry_position,
            plot_spec=self._parse_plot_spec_json(plot_spec_json),
            plot_caption=plot_caption,
            plot_position=plot_position,
        )
        content = await self._materialize_plot_for_card(content)
        image_path = await self.renderer.render_solution_card(content)
        self._debug("llm tool render_math_solution_card sent image=%s", image_path)
        fallback = await self._send_image_from_tool(event, image_path)
        if fallback:
            yield fallback
            return
        yield self._tool_direct_send_result()

    @filter.llm_tool(name="plot_math_graph")
    async def plot_math_graph_tool(
        self,
        event: AstrMessageEvent,
        spec_json: str,
    ):
        """Draw any 2D/3D math graph, university math visualization, or custom multi-layer canvas and send the image to the user.

        Args:
            spec_json(string): JSON object describing the plot. Set `kind` to one of:
                - Classic 2D/3D: `function`, `multiple`, `implicit`, `polar`, `parametric`, `surface`, `multiple_surfaces`, `spherical`, `implicit3d`, `parametric3d`, `vector_field_2d`, `vector3d`.
                - Calculus: `integral` (definite integral area / Riemann sum / tangents), `taylor` (Taylor polynomial approximations), `fourier` (Fourier partial sums).
                - ODE and Dynamics: `slope_field` (1st-order ODE y'=f(x,y) + RK4 curves), `phase_portrait` (2D autonomous system streamplot), `ode3d` (3D ODE trajectory like Lorenz attractor).
                - Linear Algebra: `linear_transform` (2x2 matrix grid + unit circle + eigenvectors), `matrix_heatmap` (annotated matrix heatmap).
                - Probability and Stats: `distribution` (normal/t/chi2/f/exp/uniform/gamma/beta/binomial/poisson PDF/CDF + shaded CI), `data_plot` (scatter/line/bar/hist + polynomial regression fit).
                - Complex and Fractals: `complex_domain` (domain coloring of w=f(z)), `fractal` (Mandelbrot/Julia set).
                - Analog & Digital Electronics: `circuit` (R/C/L/V/I sources/GND/diodes/LED/switches/Op-Amp/BJT/MOSFET schematic), `bode_plot` (log-frequency magnitude dB + phase deg with -3dB cutoff), `logic_circuit` (AND/OR/NOT/NAND/NOR/XOR/XNOR/DFF/JKFF/MUX gates + wires), `timing_diagram` (WaveDrom-style multi-channel 0/1/X/Z/bus digital waveforms).
                - Physics: `physics` (mechanics incline/block/pulley/force vectors, geometric optics convex/concave lens auto ray-tracing, electromagnetism point-charge E-field + equipotentials / uniform B-field).
                - Free Canvas: `canvas` (arbitrary multi-layer composition with `layers` and optional `subplots`: function, parametric, implicit, fill_between, region/linear-programming inequalities, points, segments, vectors, hline, vline, circle, ellipse, polygon, slope_field, vector_field, text).
        """
        try:
            spec = self._parse_plot_spec_json(spec_json)
            if not spec:
                raise ValueError("spec_json must be a non-empty JSON object.")
            result = await self._run_plot_spec(spec)
        except Exception as exc:
            logger.exception("plot_math_graph tool failed")
            yield f"Plot failed: {exc}"
            return
        fallback = await self._send_image_from_tool(event, result.path, result.description)
        if fallback:
            yield fallback
            return
        yield self._tool_direct_send_result(result.description)

    async def _solve_question(self, event: AstrMessageEvent, question: str) -> SolutionCardContent:
        provider_id = await self._get_current_provider_id(event)
        if not provider_id:
            raise RuntimeError("当前会话没有可用的 Chat Provider。")

        self._debug("solving question with provider=%s", provider_id)
        response = await self.context.llm_generate(
            chat_provider_id=provider_id,
            prompt=build_solver_prompt(
                question,
                default_style=self._text("default_style", DEFAULT_STYLE),
                max_steps=self._int("manual_solver_step_limit", 5),
                layout_mode=self._text("llm_render_layout_mode", "auto"),
                geometry_enabled=self._bool("geometry_render_enabled", True)
                and self._bool("geometry_solver_prompt_enabled", True),
                geometry_prompt=self._text("geometry_solver_prompt", ""),
                plot_enabled=self._bool("plot_in_solution_card_enabled", True),
                plot_prompt=self._text("plot_solver_prompt", ""),
            ),
            system_prompt=SOLVER_SYSTEM_PROMPT,
        )
        return parse_solver_response(
            response.completion_text or "",
            question=question,
            default_style=self._text("default_style", DEFAULT_STYLE),
        )

    async def _prepare_formula_for_render(
        self,
        event: AstrMessageEvent,
        raw_formula: str,
    ) -> LatexConversionResult:
        normalized = normalize_latex_output(raw_formula)
        if not normalized:
            raise RuntimeError("公式内容为空。")
        if is_likely_latex(normalized):
            self._debug("formula treated as latex directly")
            return LatexConversionResult(normalized, "already_latex")
        return await self._convert_expression_to_latex(event, normalized)

    async def _convert_expression_to_latex(
        self,
        event: AstrMessageEvent,
        expression: str,
    ) -> LatexConversionResult:
        backend = self._text("expression_latexify_backend", "auto").lower()
        if backend not in {"auto", "local", "llm"}:
            backend = "auto"

        errors: list[str] = []
        self._debug("latexify start backend=%s expression=%r", backend, expression)

        if backend in {"auto", "local"}:
            try:
                local_result = locally_convert_expression_to_latex(expression)
                if local_result and local_result.latex.strip():
                    self._debug("latexify local success method=%s", local_result.method)
                    return local_result
                errors.append("local conversion returned empty result")
            except Exception as exc:
                errors.append(f"local conversion failed: {exc}")
                self._debug("latexify local failed: %s", exc)
                if backend == "local":
                    raise RuntimeError(f"本地表达式转 LaTeX 失败: {exc}") from exc

        llm_fallback_enabled = self._bool("allow_llm_latexify_fallback", True)
        if backend == "llm" or (backend == "auto" and llm_fallback_enabled):
            try:
                llm_result = await self._llm_convert_expression_to_latex(event, expression)
                self._debug("latexify llm success")
                return llm_result
            except Exception as exc:
                errors.append(f"llm conversion failed: {exc}")
                self._debug("latexify llm failed: %s", exc)
                if backend == "llm":
                    raise RuntimeError(f"LLM 表达式转 LaTeX 失败: {exc}") from exc

        joined = "；".join(errors) if errors else "没有可用的表达式转 LaTeX 后端"
        raise RuntimeError(f"表达式转 LaTeX 失败：{joined}")

    async def _llm_convert_expression_to_latex(
        self,
        event: AstrMessageEvent,
        expression: str,
    ) -> LatexConversionResult:
        provider_id = await self._get_current_provider_id(event)
        if not provider_id:
            raise RuntimeError("当前会话没有可用的 Chat Provider。")

        response = await self.context.llm_generate(
            chat_provider_id=provider_id,
            prompt=build_latexify_prompt(expression),
            system_prompt=LATEXIFY_SYSTEM_PROMPT,
        )
        latex = normalize_latex_output(response.completion_text or "")
        if not latex:
            raise RuntimeError("LLM 没有返回可用的 LaTeX 结果。")
        return LatexConversionResult(latex=latex, method="llm")

    async def _maybe_send_pre_reply(
        self,
        event: AstrMessageEvent,
        *,
        scene: str,
        trigger: str,
        original_text: str,
    ) -> None:
        if trigger == "manual" and not self._bool("send_pre_reply_before_manual_render", True):
            return
        if trigger == "tool" and not self._bool("send_pre_reply_before_tool_render", True):
            return

        extra_key = f"_math_render_pre_reply::{trigger}::{scene}"
        if event.get_extra(extra_key, False):
            return

        fallback = self._fallback_pre_reply(scene)
        reply_text = fallback
        if self._bool("pre_reply_use_llm", True):
            try:
                reply_text = await self._generate_pre_reply_with_llm(event, scene=scene, original_text=original_text)
            except Exception as exc:
                logger.warning("math_render pre-reply llm failed, using fallback text: %s", exc)
                self._debug("pre-reply llm failed: %s", exc)
                reply_text = fallback

        cleaned = self._clean_pre_reply(reply_text, fallback)
        await event.send(MessageChain().message(cleaned))
        event.set_extra(extra_key, True)
        self._debug("pre-reply sent trigger=%s scene=%s text=%r", trigger, scene, cleaned)

    async def _generate_pre_reply_with_llm(
        self,
        event: AstrMessageEvent,
        *,
        scene: str,
        original_text: str,
    ) -> str:
        provider_id = await self._get_current_provider_id(event)
        if not provider_id:
            raise RuntimeError("当前会话没有可用的 Chat Provider。")

        persona_prompt = await self._resolve_persona_prompt(event)
        system_prompt = self._text("pre_reply_system_prompt", PRE_REPLY_SYSTEM_PROMPT)
        if persona_prompt:
            system_prompt = f"{persona_prompt}\n\n{system_prompt}"

        scene_name = "公式渲染" if scene == "formula" else "解答出图"
        prompt = self._apply_prompt_template(
            self._text(
                "pre_reply_user_prompt",
                "场景：{{scene_name}}\n用户原始内容：{{original_text}}\n请按当前人设风格，回复一句自然的话，表示你已经开始处理并稍后发图。",
            ),
            scene_name=scene_name,
            original_text=(original_text or "").strip(),
        )
        response = await self.context.llm_generate(
            chat_provider_id=provider_id,
            prompt=prompt,
            system_prompt=system_prompt,
        )
        text = (response.completion_text or "").strip()
        if not text:
            raise RuntimeError("LLM 预回复为空。")
        return text

    async def _resolve_persona_prompt(self, event: AstrMessageEvent) -> str:
        persona_mgr = getattr(self.context, "persona_manager", None)
        if persona_mgr is None:
            return ""

        def _extract_prompt(obj: Any) -> str:
            if not obj:
                return ""
            if isinstance(obj, dict):
                return str(obj.get("prompt") or obj.get("system_prompt") or "").strip()
            return str(getattr(obj, "prompt", "") or getattr(obj, "system_prompt", "") or "").strip()

        conversation_persona_id = None
        try:
            cid = await self.context.conversation_manager.get_curr_conversation_id(event.unified_msg_origin)
            if cid:
                conversation = await self.context.conversation_manager.get_conversation(event.unified_msg_origin, cid)
                if conversation:
                    conversation_persona_id = getattr(conversation, "persona_id", None)
        except Exception as exc:
            self._debug("failed to load conversation persona: %s", exc)

        # 1) Try conversation's explicit persona first if available
        if conversation_persona_id and hasattr(persona_mgr, "get_persona_v3_by_id"):
            try:
                p = await persona_mgr.get_persona_v3_by_id(conversation_persona_id)
                prompt = _extract_prompt(p)
                if prompt:
                    return prompt
            except Exception as exc:
                self._debug("get_persona_v3_by_id failed: %s", exc)

        # 2) Try resolve_selected_persona (supports both newer 2-kwarg/3-tuple and legacy 4-kwarg/4-tuple AstrBot APIs)
        if hasattr(persona_mgr, "resolve_selected_persona"):
            for kwargs in (
                {"umo": event.unified_msg_origin, "platform_name": event.get_platform_name()},
                {
                    "umo": event.unified_msg_origin,
                    "conversation_persona_id": conversation_persona_id,
                    "platform_name": event.get_platform_name(),
                    "provider_settings": self.context.get_config(event.unified_msg_origin).get("provider_settings", {}),
                },
            ):
                try:
                    resolved = await persona_mgr.resolve_selected_persona(**kwargs)
                    if isinstance(resolved, tuple) and len(resolved) >= 2:
                        prompt = _extract_prompt(resolved[1])
                        if prompt:
                            self._debug("resolved persona=%s", resolved[0])
                            return prompt
                    break
                except TypeError:
                    continue
                except Exception as exc:
                    self._debug("resolve_selected_persona failed: %s", exc)
                    break

        # 3) Fallback to default persona
        if hasattr(persona_mgr, "get_default_persona_v3"):
            try:
                default_persona = await persona_mgr.get_default_persona_v3(event.unified_msg_origin)
                prompt = _extract_prompt(default_persona)
                if prompt:
                    return prompt
            except Exception as exc:
                self._debug("failed to load default persona: %s", exc)
        return ""

    async def _get_current_provider_id(self, event: AstrMessageEvent) -> str | None:
        try:
            return await self.context.get_current_chat_provider_id(event.unified_msg_origin)
        except Exception as exc:
            self._debug("failed to resolve current provider: %s", exc)
            return None

    def _image_chain_for_send(self, image_path: str | Path) -> tuple[MessageChain | None, Path | None]:
        prepared_path = self._prepare_image_for_send(Path(image_path))
        if prepared_path is None:
            return None, None

        transport = self._text("send_image_transport", "file").lower()
        if transport == "base64":
            data = prepared_path.read_bytes()
            encoded = base64.b64encode(data).decode("ascii")
            self._debug(
                "image send payload prepared transport=base64 path=%s bytes=%s base64_chars=%s",
                prepared_path,
                len(data),
                len(encoded),
            )
            return MessageChain().base64_image(encoded), prepared_path

        size = prepared_path.stat().st_size
        self._debug("image send payload prepared transport=file path=%s bytes=%s", prepared_path, size)
        return MessageChain().file_image(str(prepared_path)), prepared_path

    def _image_result_for_send(self, event: AstrMessageEvent, image_path: str | Path):
        chain, _ = self._image_chain_for_send(image_path)
        if chain is None:
            return event.plain_result("图片已经生成，但发送前找不到图片文件；请查看 AstrBot 日志。")
        return event.chain_result(chain.chain)

    async def _send_image_from_tool(
        self,
        event: AstrMessageEvent,
        image_path: str | Path,
        description: str = "",
    ) -> str | None:
        chain, prepared_path = await asyncio.to_thread(self._image_chain_for_send, image_path)
        if chain is None or prepared_path is None:
            logger.error("math_render tool image send failed: prepared image is missing for %s", image_path)
            return "图片已经生成，但发送前找不到图片文件；请查看 AstrBot 日志。"

        session = str(getattr(event, "unified_msg_origin", "") or "")
        errors: list[str] = []
        send_message = getattr(getattr(self, "context", None), "send_message", None)
        if callable(send_message) and session:
            try:
                self._debug(
                    "image direct send attempt method=context session=%s path=%s",
                    session,
                    prepared_path,
                )
                sent = await send_message(session, chain)
                self._debug(
                    "image direct send complete method=context sent=%s session=%s path=%s",
                    sent,
                    session,
                    prepared_path,
                )
                if sent is not False:
                    return None
                errors.append("context.send_message returned False")
            except Exception as exc:
                if self._is_ambiguous_image_send_timeout(exc):
                    logger.warning(
                        "math_render tool image context send timed out after platform dispatch; "
                        "skip event fallback to avoid duplicate image: path=%s error=%s",
                        prepared_path,
                        exc,
                    )
                    return None
                errors.append(f"context.send_message failed: {exc}")
                logger.exception("math_render tool image context send failed: path=%s", prepared_path)

        try:
            self._debug("image direct send attempt method=event path=%s", prepared_path)
            await event.send(chain)
            self._debug("image direct send complete method=event path=%s", prepared_path)
            return None
        except Exception as exc:
            errors.append(f"event.send failed: {exc}")
            logger.exception("math_render tool image event send failed: path=%s", prepared_path)

        fallback_text = (
            "The image was rendered successfully, but the plugin could not send it directly. "
            "You MUST call `send_message_to_user` now with "
            f"`messages=[{{\"type\":\"image\",\"path\":\"{prepared_path}\"}}]` to deliver it to the user. "
            f"Rendered image path: {prepared_path}"
        )
        if errors:
            fallback_text += "\n\nDirect send errors: " + "; ".join(errors)
        if description:
            fallback_text += f"\n\nImage description: {description}"
        return fallback_text

    def _is_ambiguous_image_send_timeout(self, exc: Exception) -> bool:
        result = getattr(exc, "result", None)
        if isinstance(result, dict):
            retcode = result.get("retcode")
            message = " ".join(str(result.get(key, "")) for key in ("message", "wording"))
            if str(retcode) == "1200" and "timeout" in message.lower():
                return True

        text = f"{type(exc).__name__}: {exc}".lower()
        return "retcode=1200" in text and "timeout" in text

    def _tool_direct_send_result(self, description: str = "") -> str:
        message = (
            "The rendered image has already been sent directly to the user. "
            "Reply with one short natural follow-up only. Do not repeat the full solution or claim another send is needed."
        )
        if description:
            message += f"\n\nImage description: {description}"
        return message

    def _prepare_image_for_send(self, image_path: Path) -> Path | None:
        if not image_path.exists():
            logger.error("math_render image send failed: file does not exist: %s", image_path)
            return None

        try:
            from PIL import Image as PILImage
        except ImportError:
            size = image_path.stat().st_size
            self._debug("image send without PIL path=%s bytes=%s", image_path, size)
            return image_path

        max_bytes = max(self._int("send_image_max_bytes", 7_500_000), 200_000)
        max_side = max(self._int("send_image_max_side", 4096), 512)
        jpeg_quality = min(max(self._int("send_image_jpeg_quality", 92), 50), 98)

        try:
            with PILImage.open(image_path) as image:
                width, height = image.size
                size = image_path.stat().st_size
                self._debug(
                    "image send inspect path=%s bytes=%s width=%s height=%s",
                    image_path,
                    size,
                    width,
                    height,
                )
                if size <= max_bytes and max(width, height) <= max_side:
                    return image_path

                scale = min(max_side / max(width, height), 1.0)
                next_width = max(int(width * scale), 1)
                next_height = max(int(height * scale), 1)
                resized = image
                if scale < 1.0:
                    resized = image.resize((next_width, next_height), PILImage.Resampling.LANCZOS)

                png_path = image_path.with_name(f"{image_path.stem}_send.png")
                resized.save(png_path, format="PNG", optimize=True)
                png_size = png_path.stat().st_size
                if png_size <= max_bytes:
                    self._debug(
                        "image send compressed png path=%s bytes=%s width=%s height=%s",
                        png_path,
                        png_size,
                        next_width,
                        next_height,
                    )
                    return png_path

                jpg_path = image_path.with_name(f"{image_path.stem}_send.jpg")
                rgb = PILImage.new("RGB", resized.size, "white")
                if resized.mode == "RGBA":
                    rgb.paste(resized, mask=resized.getchannel("A"))
                else:
                    rgb.paste(resized.convert("RGB"))
                rgb.save(jpg_path, format="JPEG", quality=jpeg_quality, optimize=True)
                self._debug(
                    "image send compressed jpeg path=%s bytes=%s width=%s height=%s quality=%s",
                    jpg_path,
                    jpg_path.stat().st_size,
                    next_width,
                    next_height,
                    jpeg_quality,
                )
                return jpg_path
        except Exception as exc:
            logger.exception("math_render image send preparation failed: %s", image_path)
            self._debug("image send preparation failed: %s", exc)
            return image_path

    def _apply_prompt_template(self, template: str, **values: str) -> str:
        rendered = template or ""
        for key, value in values.items():
            rendered = rendered.replace(f"{{{{{key}}}}}", value or "")
        return rendered.strip()

    def _fallback_pre_reply(self, scene: str) -> str:
        if scene == "formula":
            return self._text("pre_reply_fallback_text_formula", "我来把这个公式整理成清晰的图片，稍等一下。")
        return self._text("pre_reply_fallback_text_solution", "我先整理思路并生成解答图，马上发你。")

    def _clean_pre_reply(self, text: str, fallback: str) -> str:
        cleaned = re.sub(r"\s+", " ", (text or "").strip())
        cleaned = cleaned.strip("`")
        if not cleaned:
            return fallback
        if cleaned.startswith(("```", "-", "*", "1.")):
            return fallback
        return cleaned

    def _looks_like_math(self, text: str) -> bool:
        candidate = (text or "").strip()
        if not candidate:
            return False

        lowered = candidate.lower()
        custom_keywords = [
            item.strip().lower()
            for item in self._text("math_keywords", "\n".join(DEFAULT_MATH_KEYWORDS)).splitlines()
            if item.strip()
        ]
        if any(keyword in lowered for keyword in custom_keywords):
            return True

        return any(re.search(pattern, candidate, re.IGNORECASE | re.DOTALL) for pattern in MATH_SIGNAL_PATTERNS)

    def _looks_like_geometry(self, text: str) -> bool:
        candidate = (text or "").strip()
        if not candidate:
            return False

        lowered = candidate.lower()
        custom_keywords = [
            item.strip().lower()
            for item in self._text("geometry_keywords", "\n".join(DEFAULT_GEOMETRY_KEYWORDS)).splitlines()
            if item.strip()
        ]
        if any(keyword in lowered for keyword in custom_keywords):
            return True

        return any(
            re.search(pattern, candidate, re.IGNORECASE)
            for pattern in (
                r"[△∠⊥∥]",
                r"(圆|半圆|弧|切线|弦|半径|直径|三角形|四边形|平行|垂直|中点|角平分线)",
                r"(triangle|circle|angle|perpendicular|parallel|geometry)",
            )
        )

    def _looks_like_plot(self, text: str) -> bool:
        candidate = (text or "").strip()
        if not candidate:
            return False

        lowered = candidate.lower()
        custom_keywords = [
            item.strip().lower()
            for item in self._text("plot_keywords", "\n".join(DEFAULT_PLOT_KEYWORDS)).splitlines()
            if item.strip()
        ]
        if any(keyword in lowered for keyword in custom_keywords):
            return True

        return any(
            re.search(pattern, candidate, re.IGNORECASE)
            for pattern in (
                r"(plot|graph|draw).{0,24}(function|curve|surface|vector)",
                r"(function|curve|surface|polar|parametric|vector field).{0,24}(plot|graph)",
                r"\by\s*=\s*[A-Za-z0-9_\\+\-*/^().]+",
                r"\bz\s*=\s*[A-Za-z0-9_\\+\-*/^().]+",
            )
        )

    def _looks_like_implicit_plot(self, text: str) -> bool:
        candidate = (text or "").strip()
        if not candidate:
            return False
        if "=" in candidate:
            lhs, rhs = candidate.split("=", 1)
            normalized_lhs = re.sub(r"\s+", "", lhs).lower()
            if normalized_lhs in {"y", "f(x)"} and not re.search(
                r"(?<![A-Za-z])y(?![A-Za-z])",
                rhs,
                re.IGNORECASE,
            ):
                return False
            return True
        return bool(re.search(r"(?<![A-Za-z])y(?![A-Za-z])", candidate))

    def _looks_like_math_image_request(self, text: str) -> bool:
        candidate = (text or "").strip()
        if not candidate:
            return False
        if self._looks_like_math(candidate) or self._looks_like_geometry(candidate):
            return True

        lowered = candidate.lower()
        if any(keyword in lowered for keyword in IMAGE_MATH_INTENT_KEYWORDS):
            return True

        return any(
            re.search(pattern, candidate, re.IGNORECASE)
            for pattern in (
                r"(这|这个|这道).{0,4}题",
                r"(怎么|如何).{0,4}(做|解|求|证)",
                r"(帮我|麻烦).{0,4}(做|解|算|讲|分析)",
                r"(求解|解答|讲解|思路|过程|答案|证明|求证)",
            )
        )

    def _request_has_image(self, event: AstrMessageEvent, req: ProviderRequest) -> bool:
        if getattr(req, "image_urls", None):
            return True

        try:
            return any(isinstance(component, Image) for component in event.get_messages())
        except Exception as exc:
            self._debug("failed to inspect message images: %s", exc)
            return False

    def _parse_geometry_scene_json(self, raw: str) -> dict[str, Any] | None:
        text = (raw or "").strip()
        if not text:
            return None
        if text.startswith("```"):
            text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
            text = re.sub(r"\s*```$", "", text)
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid geometry_scene_json: {exc}") from exc
        if not isinstance(parsed, dict):
            raise ValueError("geometry_scene_json must decode to a JSON object.")
        return parsed

    def _parse_plot_spec_json(self, raw: str) -> dict[str, Any] | None:
        text = (raw or "").strip()
        if not text:
            return None
        if text.startswith("```"):
            text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
            text = re.sub(r"\s*```$", "", text)
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid plot_spec_json: {exc}") from exc
        if not isinstance(parsed, dict):
            raise ValueError("plot_spec_json must decode to a JSON object.")
        return parsed

    async def _materialize_plot_for_card(self, content: SolutionCardContent) -> SolutionCardContent:
        if not self._bool("plot_in_solution_card_enabled", True):
            return content
        if not content.plot_spec or content.plot_image_path:
            return content

        try:
            result = await self._run_plot_spec(content.plot_spec)
        except Exception as exc:
            logger.exception("math_render solution-card plot render failed spec=%s", content.plot_spec)
            self._debug("solution-card plot render failed: %s", exc)
            return content

        content.plot_image_path = str(result.path)
        if not (content.plot_caption or "").strip() and self._bool("plot_auto_caption_enabled", True):
            content.plot_caption = result.description
        self._debug("solution-card plot materialized path=%s description=%s", result.path, result.description)
        return content

    def _render_plot_spec(self, spec: dict[str, Any]) -> PlotResult:
        kind = self._plot_spec_text(spec, "kind", "type", "plot_type").lower().replace("-", "_")
        kind_aliases = {
            "single": "function",
            "functions": "multiple",
            "comparison": "multiple",
            "implicit_equation": "implicit",
            "polar_curve": "polar",
            "parametric_curve": "parametric",
            "surface3d": "surface",
            "3d_surface": "surface",
            "3d_function": "surface",
            "function3d": "surface",
            "surfaces": "multiple_surfaces",
            "multiple_surface": "multiple_surfaces",
            "surface_multiple": "multiple_surfaces",
            "multiple_3d": "multiple_surfaces",
            "3d_multiple": "multiple_surfaces",
            "plot_3d_multiple": "multiple_surfaces",
            "spherical3d": "spherical",
            "spherical_surface": "spherical",
            "3d_spherical": "spherical",
            "plot_3d_spherical": "spherical",
            "implicit_3d": "implicit3d",
            "3d_implicit": "implicit3d",
            "implicit_surface": "implicit3d",
            "plot_implicit_3d": "implicit3d",
            "parametric_3d": "parametric3d",
            "3d_parametric": "parametric3d",
            "vector_field": "vector_field_2d",
            "vector2d": "vector_field_2d",
            "vector_3d": "vector3d",
            "3d_vector": "vector3d",
            "plot_vector_3d": "vector3d",
            "riemann": "integral",
            "riemann_sum": "integral",
            "definite_integral": "integral",
            "area": "integral",
            "taylor_series": "taylor",
            "maclaurin": "taylor",
            "fourier_series": "fourier",
            "direction_field": "slope_field",
            "ode": "slope_field",
            "ode_2d": "phase_portrait",
            "phase_plane": "phase_portrait",
            "lorenz": "ode3d",
            "attractor": "ode3d",
            "ode_3d": "ode3d",
            "matrix_transform": "linear_transform",
            "eigenvectors": "linear_transform",
            "heatmap": "matrix_heatmap",
            "matrix": "matrix_heatmap",
            "probability": "distribution",
            "pdf": "distribution",
            "cdf": "distribution",
            "normal": "distribution",
            "regression": "data_plot",
            "scatter": "data_plot",
            "histogram": "data_plot",
            "hist": "data_plot",
            "domain_coloring": "complex_domain",
            "complex": "complex_domain",
            "mandelbrot": "fractal",
            "julia": "fractal",
            "free_canvas": "canvas",
            "custom": "canvas",
            "multi_layer": "canvas",
            "linear_programming": "canvas",
            "subplots": "canvas",
            "schematic": "circuit",
            "analog_circuit": "circuit",
            "rc_circuit": "circuit",
            "rlc_circuit": "circuit",
            "opamp": "circuit",
            "bode": "bode_plot",
            "frequency_response": "bode_plot",
            "logic": "logic_circuit",
            "digital_circuit": "logic_circuit",
            "gates": "logic_circuit",
            "timing": "timing_diagram",
            "waveform": "timing_diagram",
            "wavedrom": "timing_diagram",
            "mechanics": "physics",
            "force_diagram": "physics",
            "optics": "physics",
            "lens": "physics",
            "electromagnetism": "physics",
            "electric_field": "physics",
            "magnetic_field": "physics",
        }
        kind = kind_aliases.get(kind, kind)
        if not kind:
            kind = self._infer_plot_kind(spec)

        expression = self._plot_spec_text(spec, "expression", "equation", "expr", "formula", "radius_expression", "r_expression", "r")
        title = self._plot_spec_text(spec, "title")
        xlabel = self._plot_spec_text(spec, "xlabel", "x_label")
        ylabel = self._plot_spec_text(spec, "ylabel", "y_label")
        zlabel = self._plot_spec_text(spec, "zlabel", "z_label")
        x_range = self._plot_spec_text(spec, "x_range", "xrange")
        y_range = self._plot_spec_text(spec, "y_range", "yrange")
        z_range = self._plot_spec_text(spec, "z_range", "zrange")
        t_range = self._plot_spec_text(spec, "t_range", "trange")
        theta_range = self._plot_spec_text(spec, "theta_range", "thetarange")
        phi_range = self._plot_spec_text(spec, "phi_range", "phirange")
        parametric_3d_parts = self._parse_3d_parametric_equations(expression)

        if kind == "function":
            expression = self._strip_equation_lhs(expression, allowed_lhs=("y", "f(x)"))
            return self.plotter.plot_function(
                expression,
                x_range=x_range,
                title=title,
                xlabel=xlabel,
                ylabel=ylabel,
            )
        if kind == "multiple":
            expressions = self._plot_spec_expressions(spec)
            return self.plotter.plot_multiple(
                expressions,
                x_range=x_range,
                title=title,
                xlabel=xlabel,
                ylabel=ylabel,
            )
        if kind == "implicit":
            return self.plotter.plot_implicit(
                expression,
                x_range=x_range,
                y_range=y_range,
                title=title,
                xlabel=xlabel,
                ylabel=ylabel,
            )
        if kind == "polar":
            return self.plotter.plot_polar(
                expression,
                theta_range=theta_range,
                title=title,
            )
        if kind == "parametric":
            return self.plotter.plot_parametric(
                self._strip_equation_lhs(self._plot_spec_text(spec, "x_expression", "x_expr", "x"), allowed_lhs=("x", "x(t)")),
                self._strip_equation_lhs(self._plot_spec_text(spec, "y_expression", "y_expr", "y"), allowed_lhs=("y", "y(t)")),
                t_range=t_range,
                title=title,
                xlabel=xlabel,
                ylabel=ylabel,
            )
        if kind == "surface":
            expression = self._strip_equation_lhs(expression, allowed_lhs=("z", "z(x,y)", "f(x,y)"))
            return self.plotter.plot_surface(
                expression,
                x_range=x_range,
                y_range=y_range,
                title=title,
                xlabel=xlabel,
                ylabel=ylabel,
                zlabel=zlabel,
            )
        if kind == "multiple_surfaces":
            return self.plotter.plot_multiple_surfaces(
                self._plot_spec_expressions(spec),
                x_range=x_range,
                y_range=y_range,
                title=title,
                xlabel=xlabel,
                ylabel=ylabel,
                zlabel=zlabel,
            )
        if kind == "spherical":
            return self.plotter.plot_spherical_3d(
                self._strip_equation_lhs(expression, allowed_lhs=("r", "r(theta,phi)", "r(θ,φ)")),
                theta_range=theta_range,
                phi_range=phi_range,
                title=title,
                xlabel=xlabel,
                ylabel=ylabel,
                zlabel=zlabel,
            )
        if kind == "implicit3d":
            return self.plotter.plot_implicit_3d(
                expression,
                x_range=x_range,
                y_range=y_range,
                z_range=z_range,
                title=title,
                xlabel=xlabel,
                ylabel=ylabel,
                zlabel=zlabel,
            )
        if kind == "parametric3d":
            x_expression = self._strip_equation_lhs(self._plot_spec_text(spec, "x_expression", "x_expr", "x"), allowed_lhs=("x", "x(t)"))
            y_expression = self._strip_equation_lhs(self._plot_spec_text(spec, "y_expression", "y_expr", "y"), allowed_lhs=("y", "y(t)"))
            z_expression = self._strip_equation_lhs(self._plot_spec_text(spec, "z_expression", "z_expr", "z"), allowed_lhs=("z", "z(t)"))
            if parametric_3d_parts:
                x_expression = x_expression or parametric_3d_parts["x"]
                y_expression = y_expression or parametric_3d_parts["y"]
                z_expression = z_expression or parametric_3d_parts["z"]
            return self.plotter.plot_parametric_3d(
                x_expression,
                y_expression,
                z_expression,
                t_range=t_range,
                title=title,
                xlabel=xlabel,
                ylabel=ylabel,
                zlabel=zlabel,
            )
        if kind == "vector_field_2d":
            return self.plotter.plot_vector_field_2d(
                self._plot_spec_text(spec, "x_expression", "fx", "u", "dx"),
                self._plot_spec_text(spec, "y_expression", "fy", "v", "dy"),
                x_range=x_range,
                y_range=y_range,
                title=title,
                xlabel=xlabel,
                ylabel=ylabel,
            )
        if kind == "vector3d":
            return self.plotter.plot_vectors_3d(
                self._plot_spec_vectors(spec),
                title=title,
                xlabel=xlabel,
                ylabel=ylabel,
                zlabel=zlabel,
            )
        if kind == "integral":
            return self.plotter.plot_integral(
                expression,
                lower_expression=self._plot_spec_text(spec, "lower_expression", "lower", "g_expression"),
                a=float(spec.get("a", spec.get("start", spec.get("lower_bound", 0.0)))),
                b=float(spec.get("b", spec.get("end", spec.get("upper_bound", 1.0)))),
                x_range=x_range,
                riemann_n=int(
                    spec.get(
                        "riemann_n",
                        spec.get("n", spec.get("n_rects", spec.get("num_rects", spec.get("subintervals", 0)))),
                    )
                    or 0
                ),
                method=self._plot_spec_text(spec, "method", "riemann_method") or "midpoint",
                tangent_at=spec.get("tangent_at"),
                title=title,
                xlabel=xlabel or "x",
                ylabel=ylabel or "y",
            )
        if kind == "taylor":
            return self.plotter.plot_taylor(
                expression,
                center=float(spec.get("center", spec.get("x0", 0.0))),
                orders=spec.get("orders"),
                x_range=x_range or "-4,4",
                title=title,
            )
        if kind == "fourier":
            return self.plotter.plot_fourier(
                preset=self._plot_spec_text(spec, "preset") or "square",
                expression=expression,
                harmonics=spec.get("harmonics") or spec.get("orders"),
                period=float(spec.get("period", 2.0 * 3.141592653589793)),
                x_range=x_range,
                title=title,
            )
        if kind == "slope_field":
            return self.plotter.plot_slope_field(
                expression,
                x_range=x_range or "-5,5",
                y_range=y_range or "-5,5",
                initial_conditions=spec.get("initial_conditions"),
                density=int(spec.get("density", 20) or 20),
                title=title,
            )
        if kind == "phase_portrait":
            return self.plotter.plot_phase_portrait(
                self._plot_spec_text(spec, "dx_expression", "dx", "x_expression", "P"),
                self._plot_spec_text(spec, "dy_expression", "dy", "y_expression", "Q"),
                x_range=x_range or "-4,4",
                y_range=y_range or "-4,4",
                initial_conditions=spec.get("initial_conditions"),
                equilibria=spec.get("equilibria"),
                title=title,
                xlabel=xlabel or "x",
                ylabel=ylabel or "y",
            )
        if kind == "ode3d":
            init_state = spec.get("initial_state")
            if not init_state and any(k in spec for k in ("x0", "y0", "z0")):
                init_state = [spec.get("x0", 1.0), spec.get("y0", 1.0), spec.get("z0", 1.0)]
            return self.plotter.plot_ode3d(
                self._plot_spec_text(spec, "dx_expression", "dxdt", "dx", "x_expression"),
                self._plot_spec_text(spec, "dy_expression", "dydt", "dy", "y_expression"),
                self._plot_spec_text(spec, "dz_expression", "dzdt", "dz", "z_expression"),
                initial_state=init_state,
                t_span=spec.get("t_span"),
                steps=int(spec.get("steps", spec.get("num_points", spec.get("n_steps", 4000))) or 4000),
                title=title,
                xlabel=xlabel or "x",
                ylabel=ylabel or "y",
                zlabel=zlabel or "z",
            )
        if kind == "linear_transform":
            return self.plotter.plot_linear_transform(
                spec.get("matrix", [[1, 0], [0, 1]]),
                vectors=spec.get("vectors"),
                show_unit_circle=bool(spec.get("show_unit_circle", True)),
                show_eigenvectors=bool(spec.get("show_eigenvectors", True)),
                title=title,
            )
        if kind == "matrix_heatmap":
            return self.plotter.plot_matrix_heatmap(
                spec.get("matrix", [[1, 0], [0, 1]]),
                row_labels=spec.get("row_labels"),
                col_labels=spec.get("col_labels"),
                cmap=self._plot_spec_text(spec, "cmap") or "YlGnBu",
                annotate=bool(spec.get("annotate", True)),
                title=title,
            )
        if kind == "distribution":
            dists = spec.get("distributions")
            if not dists and spec.get("family"):
                dists = [spec]
            return self.plotter.plot_distribution(
                dists or [{"family": "normal", "params": {"mu": 0, "sigma": 1}}],
                mode=self._plot_spec_text(spec, "mode") or "pdf",
                x_range=x_range,
                shade_ranges=spec.get("shade_ranges"),
                title=title,
            )
        if kind == "data_plot":
            return self.plotter.plot_data(
                x=spec.get("x"),
                y=spec.get("y"),
                points=spec.get("points"),
                values=spec.get("values"),
                chart_type=self._plot_spec_text(spec, "chart_type") or "scatter",
                fit_degree=int(spec.get("fit_degree", 0) or 0),
                bins=int(spec.get("bins", 15) or 15),
                title=title,
                xlabel=xlabel or "x",
                ylabel=ylabel or "y",
            )
        if kind == "complex_domain":
            return self.plotter.plot_complex_domain(
                expression,
                re_range=self._plot_spec_text(spec, "re_range", "x_range") or "-3,3",
                im_range=self._plot_spec_text(spec, "im_range", "y_range") or "-3,3",
                resolution=int(spec.get("resolution", 360) or 360),
                title=title,
            )
        if kind == "fractal":
            return self.plotter.plot_fractal(
                fractal_type=self._plot_spec_text(spec, "fractal_type") or "mandelbrot",
                c_real=float(spec.get("c_real", -0.7)),
                c_imag=float(spec.get("c_imag", 0.27015)),
                x_range=x_range,
                y_range=y_range,
                max_iter=int(spec.get("max_iter", 120) or 120),
                resolution=int(spec.get("resolution", 480) or 480),
                cmap=self._plot_spec_text(spec, "cmap") or "magma",
                title=title,
            )
        if kind == "canvas":
            return self.plotter.plot_canvas(spec)
        if kind == "circuit":
            return self.plotter.plot_circuit(spec)
        if kind == "bode_plot":
            return self.plotter.plot_bode(spec)
        if kind == "logic_circuit":
            return self.plotter.plot_logic_circuit(spec)
        if kind == "timing_diagram":
            return self.plotter.plot_timing_diagram(spec)
        if kind == "physics":
            return self.plotter.plot_physics(spec)

        raise ValueError(f"Unsupported plot_spec kind: {kind or '<empty>'}")

    def _infer_plot_kind(self, spec: dict[str, Any]) -> str:
        if spec.get("elements") or spec.get("components"):
            return "circuit"
        if spec.get("gates"):
            return "logic_circuit"
        if spec.get("signals"):
            return "timing_diagram"
        if spec.get("num") and spec.get("den"):
            return "bode_plot"
        if spec.get("incline_angle") is not None or spec.get("forces") or spec.get("focal_length") is not None or spec.get("charges") or spec.get("magnetic_field"):
            return "physics"
        if spec.get("layers") or spec.get("subplots"):
            return "canvas"
        if spec.get("distributions") or spec.get("family"):
            return "distribution"
        if spec.get("matrix"):
            mat = spec["matrix"]
            if isinstance(mat, list) and len(mat) == 2 and all(isinstance(r, list) and len(r) == 2 for r in mat) and not spec.get("row_labels"):
                return "linear_transform"
            return "matrix_heatmap"
        if spec.get("dx_expression") and spec.get("dy_expression") and spec.get("dz_expression"):
            return "ode3d"
        if spec.get("dx_expression") and spec.get("dy_expression"):
            return "phase_portrait"
        if spec.get("fractal_type"):
            return "fractal"
        if spec.get("vectors"):
            return "vector3d"
        if spec.get("expressions"):
            return "multiple"
        if spec.get("phi_range") or spec.get("phirange"):
            return "spherical"
        if spec.get("z_expression") or spec.get("z_expr"):
            return "parametric3d"
        if (spec.get("x_expression") or spec.get("x_expr")) and (spec.get("y_expression") or spec.get("y_expr")):
            return "parametric"
        expression = self._plot_spec_text(spec, "expression", "equation", "expr", "formula", "radius_expression", "r_expression", "r")
        if self._parse_3d_parametric_equations(expression):
            return "parametric3d"
        if re.search(r"(?<![A-Za-z])z(?![A-Za-z])", expression) and "=" in expression:
            return "implicit3d"
        if "theta" in expression and "phi" in expression:
            return "spherical"
        if "theta" in expression or spec.get("theta_range"):
            return "polar"
        if "=" in expression and not re.match(r"^\s*y\s*=", expression, re.IGNORECASE):
            return "implicit"
        return "function"

    def _plot_spec_text(self, spec: dict[str, Any], *keys: str) -> str:
        for key in keys:
            value = spec.get(key)
            if value is None:
                continue
            if isinstance(value, (list, tuple)):
                return ", ".join(str(item).strip() for item in value if str(item).strip())
            text = str(value).strip()
            if text:
                return text
        return ""

    def _plot_spec_expressions(self, spec: dict[str, Any]) -> str:
        expressions = spec.get("expressions")
        if isinstance(expressions, (list, tuple)):
            return ", ".join(str(item).strip() for item in expressions if str(item).strip())
        if expressions is not None:
            return str(expressions).strip()
        return self._plot_spec_text(spec, "expression", "equation", "expr", "formula")

    def _plot_spec_vectors(self, spec: dict[str, Any]) -> str:
        vectors = spec.get("vectors")
        if isinstance(vectors, (list, tuple)):
            return "; ".join(str(item).strip() for item in vectors if str(item).strip())
        if vectors is not None:
            return str(vectors).strip()
        return self._plot_spec_text(spec, "expression", "equation", "expr", "formula")

    def _parse_3d_parametric_equations(self, text: str) -> dict[str, str] | None:
        candidate = (text or "").strip()
        if not candidate:
            return None

        parts: dict[str, str] = {}
        for piece in self._split_expressions(candidate, separators=(",", ";", "，", "；", "\n")):
            match = re.match(r"^\s*([xyz])\s*(?:\([^)]*\))?\s*=\s*(.+?)\s*$", piece, re.IGNORECASE)
            if not match:
                continue
            axis = match.group(1).lower()
            expression = match.group(2).strip()
            if expression:
                parts[axis] = expression

        if {"x", "y", "z"} <= parts.keys() and any(
            re.search(r"(?<![A-Za-z])t(?![A-Za-z])", value, re.IGNORECASE) for value in parts.values()
        ):
            return parts
        return None

    def _split_expressions(
        self,
        text: str,
        *,
        separators: tuple[str, ...] = (",", ";", "；", "\n"),
    ) -> list[str]:
        """Split expression lists without breaking nested function arguments."""

        items: list[str] = []
        current: list[str] = []
        depth = 0
        separator_set = set(separators)
        for char in (text or "").replace("，", ","):
            if char in "([{":
                depth += 1
            elif char in ")]}":
                depth = max(depth - 1, 0)
            if char in separator_set and depth == 0:
                item = "".join(current).strip()
                if item:
                    items.append(item)
                current = []
                continue
            current.append(char)
        item = "".join(current).strip()
        if item:
            items.append(item)
        return items

    def _normalize_expression_list(self, text: str, *, allowed_lhs: tuple[str, ...]) -> str:
        """Normalize comma/semicolon-separated labelled expressions."""

        parts = self._split_expressions(text)
        normalized = [self._strip_equation_lhs(part, allowed_lhs=allowed_lhs) for part in parts]
        return ", ".join(part for part in normalized if part.strip())

    def _plot_status_text(self) -> str:
        files = sorted(self.renderer.temp_dir.glob("plot_*.png"))
        total_size = sum(path.stat().st_size for path in files if path.is_file())
        return (
            "Math Render plotting status\n"
            f"- plot images: {len(files)}\n"
            f"- plot cache size: {total_size / 1024:.1f} KiB\n"
            f"- cache limit: {self._int('plot_cache_max_files', 40)} files / "
            f"{self._int('plot_cache_max_bytes', 67_108_864) / 1024 / 1024:.1f} MiB\n"
            f"- dpi: {self._int('plot_dpi', 140)}\n"
            f"- default x range: {self._text('plot_default_x_range', '-10,10')}"
        )

    def _clear_plot_cache(self) -> int:
        removed = 0
        for path in self.renderer.temp_dir.glob("plot_*.png"):
            if not path.is_file():
                continue
            try:
                path.unlink(missing_ok=True)
                removed += 1
            except OSError as exc:
                self._debug("plot cache clear failed path=%s error=%s", path, exc)
        return removed

    def _strip_equation_lhs(self, expression: str, *, allowed_lhs: tuple[str, ...]) -> str:
        text = (expression or "").strip()
        if "=" not in text:
            return text
        lhs, rhs = text.split("=", 1)
        lhs = lhs.strip().replace(" ", "").lower()
        normalized_allowed = {item.replace(" ", "").lower() for item in allowed_lhs}
        if lhs in normalized_allowed:
            return rhs.strip()
        return text

    def _extract_payload(self, message: str, commands: tuple[str, ...]) -> str:
        raw = (message or "").strip()
        if not raw:
            return ""

        normalized_commands = sorted(commands, key=len, reverse=True)
        for command_name in normalized_commands:
            for prefix in ("", "/", "!", "#"):
                token = f"{prefix}{command_name}"
                if raw == token:
                    return ""
                if raw.startswith(token + " "):
                    return raw[len(token) :].strip()
                if raw.startswith(token + "\n"):
                    return raw[len(token) :].strip()
        return raw

    def _debug(self, message: str, *args: Any) -> None:
        if self._bool("debug_logging_enabled", False):
            logger.debug("[math_render] " + message, *args)

    def _text(self, key: str, default: str) -> str:
        value = get_config_value(self.config, key, default)
        return str(value).strip() if value is not None else default

    def _int(self, key: str, default: int) -> int:
        value = get_config_value(self.config, key, default)
        try:
            return int(value)
        except (TypeError, ValueError):
            return default

    def _bool(self, key: str, default: bool) -> bool:
        value = get_config_value(self.config, key, default)
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.strip().lower() in {"1", "true", "yes", "on"}
        return bool(value)
