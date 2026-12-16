"""University math, popular math visualizations, and free multi-layer canvas plotting.

All expressions are parsed safely via ``MathPlotService._parse_expr`` (bounded
length, token/character allowlist, operation count and exponent caps) and
evaluated purely with NumPy/SymPy — never raw Python ``exec``.
"""

from __future__ import annotations

import math
import re
from typing import Any


def _trapezoid(y: Any, x: Any, np_mod: Any) -> float:
    fn = getattr(np_mod, "trapezoid", None) or getattr(np_mod, "trapz")
    return float(fn(y, x))


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        num = float(value)
        return num if math.isfinite(num) else default
    except (TypeError, ValueError):
        return default


def _safe_int(value: Any, default: int, lo: int, hi: int) -> int:
    try:
        num = int(value)
    except (TypeError, ValueError):
        num = default
    return max(lo, min(hi, num))


def _rk4_integrate_2d(
    fx: Any,
    fy: Any,
    x0: float,
    y0: float,
    *,
    dt: float,
    steps: int,
    bounds: tuple[float, float, float, float],
) -> tuple[list[float], list[float]]:
    xmin, xmax, ymin, ymax = bounds
    margin_x = (xmax - xmin) * 0.25
    margin_y = (ymax - ymin) * 0.25
    xs, ys = [x0], [y0]
    x, y = x0, y0
    for _ in range(steps):
        try:
            k1x, k1y = float(fx(x, y)), float(fy(x, y))
            k2x, k2y = float(fx(x + 0.5 * dt * k1x, y + 0.5 * dt * k1y)), float(
                fy(x + 0.5 * dt * k1x, y + 0.5 * dt * k1y)
            )
            k3x, k3y = float(fx(x + 0.5 * dt * k2x, y + 0.5 * dt * k2y)), float(
                fy(x + 0.5 * dt * k2x, y + 0.5 * dt * k2y)
            )
            k4x, k4y = float(fx(x + dt * k3x, y + dt * k3y)), float(fy(x + dt * k3x, y + dt * k3y))
        except Exception:
            break
        nx = x + (dt / 6.0) * (k1x + 2.0 * k2x + 2.0 * k3x + k4x)
        ny = y + (dt / 6.0) * (k1y + 2.0 * k2y + 2.0 * k3y + k4y)
        if not (math.isfinite(nx) and math.isfinite(ny)):
            break
        if nx < xmin - margin_x or nx > xmax + margin_x or ny < ymin - margin_y or ny > ymax + margin_y:
            break
        if abs(nx - x) + abs(ny - y) < 1e-12:
            break
        x, y = nx, ny
        xs.append(x)
        ys.append(y)
    return xs, ys


def _rk4_integrate_ode1(
    f: Any,
    x0: float,
    y0: float,
    *,
    dx: float,
    steps: int,
    bounds: tuple[float, float, float, float],
) -> tuple[list[float], list[float]]:
    xmin, xmax, ymin, ymax = bounds
    margin_y = (ymax - ymin) * 0.35
    xs, ys = [x0], [y0]
    x, y = x0, y0
    for _ in range(steps):
        if x + dx < xmin or x + dx > xmax:
            break
        try:
            k1 = float(f(x, y))
            k2 = float(f(x + 0.5 * dx, y + 0.5 * dx * k1))
            k3 = float(f(x + 0.5 * dx, y + 0.5 * dx * k2))
            k4 = float(f(x + dx, y + dx * k3))
        except Exception:
            break
        ny = y + (dx / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
        nx = x + dx
        if not math.isfinite(ny) or ny < ymin - margin_y or ny > ymax + margin_y:
            break
        x, y = nx, ny
        xs.append(x)
        ys.append(y)
    return xs, ys


def _rk4_integrate_3d(
    fx: Any,
    fy: Any,
    fz: Any,
    state0: tuple[float, float, float],
    *,
    t0: float,
    t1: float,
    steps: int,
) -> tuple[list[float], list[float], list[float], list[float]]:
    dt = (t1 - t0) / max(steps, 1)
    x, y, z = state0
    xs, ys, zs, ts = [x], [y], [z], [t0]
    t = t0
    for _ in range(steps):
        try:
            k1x, k1y, k1z = float(fx(x, y, z)), float(fy(x, y, z)), float(fz(x, y, z))
            k2x = float(fx(x + 0.5 * dt * k1x, y + 0.5 * dt * k1y, z + 0.5 * dt * k1z))
            k2y = float(fy(x + 0.5 * dt * k1x, y + 0.5 * dt * k1y, z + 0.5 * dt * k1z))
            k2z = float(fz(x + 0.5 * dt * k1x, y + 0.5 * dt * k1y, z + 0.5 * dt * k1z))
            k3x = float(fx(x + 0.5 * dt * k2x, y + 0.5 * dt * k2y, z + 0.5 * dt * k2z))
            k3y = float(fy(x + 0.5 * dt * k2x, y + 0.5 * dt * k2y, z + 0.5 * dt * k2z))
            k3z = float(fz(x + 0.5 * dt * k2x, y + 0.5 * dt * k2y, z + 0.5 * dt * k2z))
            k4x = float(fx(x + dt * k3x, y + dt * k3y, z + dt * k3z))
            k4y = float(fy(x + dt * k3x, y + dt * k3y, z + dt * k3z))
            k4z = float(fz(x + dt * k3x, y + dt * k3y, z + dt * k3z))
        except Exception:
            break
        nx = x + (dt / 6.0) * (k1x + 2.0 * k2x + 2.0 * k3x + k4x)
        ny = y + (dt / 6.0) * (k1y + 2.0 * k2y + 2.0 * k3y + k4y)
        nz = z + (dt / 6.0) * (k1z + 2.0 * k2z + 2.0 * k3z + k4z)
        if not (math.isfinite(nx) and math.isfinite(ny) and math.isfinite(nz)):
            break
        if max(abs(nx), abs(ny), abs(nz)) > 1e6:
            break
        x, y, z = nx, ny, nz
        t += dt
        xs.append(x)
        ys.append(y)
        zs.append(z)
        ts.append(t)
    return xs, ys, zs, ts


def _eval_distribution_pdf(family: str, params: dict[str, Any], x_vals: Any, np_mod: Any) -> tuple[Any, str, bool]:
    """Evaluate continuous PDF or discrete PMF using pure NumPy + math (no SciPy)."""

    fam = (family or "normal").strip().lower()
    if fam in {"normal", "gaussian", "norm"}:
        mu = _safe_float(params.get("mu", params.get("mean", 0.0)), 0.0)
        sigma = max(_safe_float(params.get("sigma", params.get("std", 1.0)), 1.0), 1e-6)
        y = (1.0 / (sigma * math.sqrt(2.0 * math.pi))) * np_mod.exp(-0.5 * ((x_vals - mu) / sigma) ** 2)
        return y, f"N({mu:g}, {sigma:g}^2)", False
    if fam in {"t", "student", "student_t"}:
        df = max(_safe_float(params.get("df", params.get("nu", 5.0)), 5.0), 0.5)
        coeff = math.exp(math.lgamma(0.5 * (df + 1.0)) - math.lgamma(0.5 * df)) / math.sqrt(df * math.pi)
        y = coeff * (1.0 + (x_vals ** 2) / df) ** (-0.5 * (df + 1.0))
        return y, f"t(df={df:g})", False
    if fam in {"chi2", "chisquare", "chi_square"}:
        df = max(_safe_float(params.get("df", params.get("k", 4.0)), 4.0), 1.0)
        y = np_mod.zeros_like(x_vals, dtype=float)
        mask = x_vals > 1e-12
        xm = x_vals[mask]
        log_c = -0.5 * df * math.log(2.0) - math.lgamma(0.5 * df)
        y[mask] = np_mod.exp(log_c + (0.5 * df - 1.0) * np_mod.log(xm) - 0.5 * xm)
        return y, f"chi2(df={df:g})", False
    if fam in {"f", "fisher"}:
        d1 = max(_safe_float(params.get("d1", params.get("dfn", 5.0)), 5.0), 1.0)
        d2 = max(_safe_float(params.get("d2", params.get("dfd", 10.0)), 10.0), 1.0)
        y = np_mod.zeros_like(x_vals, dtype=float)
        mask = x_vals > 1e-12
        xm = x_vals[mask]
        log_beta = math.lgamma(0.5 * d1) + math.lgamma(0.5 * d2) - math.lgamma(0.5 * (d1 + d2))
        log_pdf = (
            0.5 * d1 * math.log(d1)
            + 0.5 * d2 * math.log(d2)
            - log_beta
            + (0.5 * d1 - 1.0) * np_mod.log(xm)
            - 0.5 * (d1 + d2) * np_mod.log(d1 * xm + d2)
        )
        y[mask] = np_mod.exp(log_pdf)
        return y, f"F({d1:g}, {d2:g})", False
    if fam in {"exp", "exponential"}:
        lam = max(_safe_float(params.get("lambda", params.get("rate", 1.0)), 1.0), 1e-6)
        y = np_mod.where(x_vals >= 0, lam * np_mod.exp(-lam * np_mod.maximum(x_vals, 0.0)), 0.0)
        return y, f"Exp(lambda={lam:g})", False
    if fam in {"uniform", "unif"}:
        a = _safe_float(params.get("a", params.get("low", 0.0)), 0.0)
        b = _safe_float(params.get("b", params.get("high", 1.0)), 1.0)
        if b <= a:
            b = a + 1.0
        y = np_mod.where((x_vals >= a) & (x_vals <= b), 1.0 / (b - a), 0.0)
        return y, f"U({a:g}, {b:g})", False
    if fam == "gamma":
        alpha = max(_safe_float(params.get("alpha", params.get("shape", 2.0)), 2.0), 0.1)
        beta = max(_safe_float(params.get("beta", params.get("rate", 1.0)), 1.0), 1e-6)
        y = np_mod.zeros_like(x_vals, dtype=float)
        mask = x_vals > 1e-12
        xm = x_vals[mask]
        log_c = alpha * math.log(beta) - math.lgamma(alpha)
        y[mask] = np_mod.exp(log_c + (alpha - 1.0) * np_mod.log(xm) - beta * xm)
        return y, f"Gamma({alpha:g}, {beta:g})", False
    if fam == "beta":
        a = max(_safe_float(params.get("alpha", params.get("a", 2.0)), 2.0), 0.1)
        b = max(_safe_float(params.get("beta", params.get("b", 5.0)), 5.0), 0.1)
        y = np_mod.zeros_like(x_vals, dtype=float)
        mask = (x_vals > 1e-9) & (x_vals < 1.0 - 1e-9)
        xm = x_vals[mask]
        log_b = math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b)
        y[mask] = np_mod.exp((a - 1.0) * np_mod.log(xm) + (b - 1.0) * np_mod.log(1.0 - xm) - log_b)
        return y, f"Beta({a:g}, {b:g})", False
    if fam == "cauchy":
        x0 = _safe_float(params.get("x0", params.get("loc", 0.0)), 0.0)
        gamma = max(_safe_float(params.get("gamma", params.get("scale", 1.0)), 1.0), 1e-6)
        y = 1.0 / (math.pi * gamma * (1.0 + ((x_vals - x0) / gamma) ** 2))
        return y, f"Cauchy({x0:g}, {gamma:g})", False
    if fam in {"lognormal", "lognorm"}:
        mu = _safe_float(params.get("mu", 0.0), 0.0)
        sigma = max(_safe_float(params.get("sigma", 0.5), 0.5), 1e-6)
        y = np_mod.zeros_like(x_vals, dtype=float)
        mask = x_vals > 1e-12
        xm = x_vals[mask]
        y[mask] = np_mod.exp(-0.5 * ((np_mod.log(xm) - mu) / sigma) ** 2) / (xm * sigma * math.sqrt(2.0 * math.pi))
        return y, f"LogNormal({mu:g}, {sigma:g})", False
    if fam in {"binomial", "binom"}:
        n = _safe_int(params.get("n", 20), 20, 1, 200)
        p = min(max(_safe_float(params.get("p", 0.5), 0.5), 1e-6), 1.0 - 1e-6)
        ks = np_mod.arange(0, n + 1)
        probs = np_mod.array(
            [
                math.exp(
                    math.lgamma(n + 1)
                    - math.lgamma(k + 1)
                    - math.lgamma(n - k + 1)
                    + k * math.log(p)
                    + (n - k) * math.log(1.0 - p)
                )
                for k in ks
            ],
            dtype=float,
        )
        return (ks, probs), f"B({n}, {p:g})", True
    if fam == "poisson":
        lam = max(_safe_float(params.get("lambda", params.get("mu", 4.0)), 4.0), 0.05)
        k_max = min(max(int(lam + 4.0 * math.sqrt(lam) + 6), 12), 120)
        ks = np_mod.arange(0, k_max + 1)
        probs = np_mod.array(
            [math.exp(k * math.log(lam) - lam - math.lgamma(k + 1)) for k in ks],
            dtype=float,
        )
        return (ks, probs), f"Poisson(lambda={lam:g})", True
    if fam in {"geometric", "geom"}:
        p = min(max(_safe_float(params.get("p", 0.3), 0.3), 1e-4), 1.0)
        k_max = min(max(int(math.ceil(5.0 / p)), 10), 80)
        ks = np_mod.arange(1, k_max + 1)
        probs = p * ((1.0 - p) ** (ks - 1))
        return (ks, probs), f"Geom(p={p:g})", True
    raise ValueError(f"Unsupported distribution family: {family!r}")


class AdvancedPlotEngine:
    """Advanced university-math and free multi-layer plotting engine."""

    def __init__(self, service: Any) -> None:
        self.service = service

    # ------------------------------------------------------------------
    # 1. Definite integral & Riemann sums
    # ------------------------------------------------------------------
    def plot_integral(
        self,
        expression: str,
        *,
        lower_expression: str = "",
        a: float = 0.0,
        b: float = 1.0,
        x_range: str = "",
        riemann_n: int = 0,
        method: str = "midpoint",
        tangent_at: list[float] | None = None,
        title: str = "",
        xlabel: str = "x",
        ylabel: str = "y",
    ) -> Any:
        from . import plotting as pl

        s = self.service
        s._ensure_ready()
        expr_top = s._parse_expr(s._strip_equation_lhs(expression, ("y", "f(x)")), variables=("x",))
        expr_bot = (
            s._parse_expr(s._strip_equation_lhs(lower_expression, ("y", "g(x)")), variables=("x",))
            if (lower_expression or "").strip()
            else None
        )
        a_val, b_val = float(a), float(b)
        if a_val > b_val:
            a_val, b_val = b_val, a_val
        if x_range:
            xmin, xmax = s._parse_range(x_range, f"{a_val - 1},{b_val + 1}")
        else:
            pad = max((b_val - a_val) * 0.35, 1.0)
            xmin, xmax = a_val - pad, b_val + pad

        cache_key = s._cache_key(
            "integral",
            expression,
            lower_expression,
            a_val,
            b_val,
            xmin,
            xmax,
            riemann_n,
            method,
            tangent_at or [],
            title,
        )
        cached = s._cached_result(cache_key, f"integral of {expression}")
        if cached is not None:
            return cached

        x_sym = pl.symbols("x")
        samples = s._bounded_int("plot_sample_points", 800, 128, 4000)
        xs = pl.np.linspace(xmin, xmax, samples)
        ys_top = s._evaluate_1d(expr_top, xs, variable=x_sym)
        ys_bot = s._evaluate_1d(expr_bot, xs, variable=x_sym) if expr_bot is not None else pl.np.zeros_like(xs)

        xs_int = pl.np.linspace(a_val, b_val, max(samples // 2, 200))
        yt_int = s._evaluate_1d(expr_top, xs_int, variable=x_sym)
        yb_int = s._evaluate_1d(expr_bot, xs_int, variable=x_sym) if expr_bot is not None else pl.np.zeros_like(xs_int)
        mask_int = pl.np.isfinite(yt_int) & pl.np.isfinite(yb_int)
        area_val = _trapezoid(yt_int[mask_int] - yb_int[mask_int], xs_int[mask_int], pl.np) if pl.np.count_nonzero(mask_int) >= 2 else float("nan")

        fig, ax = s._make_2d_figure()
        palette = s._palette()
        lw = s._bounded_float("plot_line_width", 2.2, 0.8, 6.0)
        ax.plot(xs, ys_top, color=palette[0], linewidth=lw, label=f"$f(x) = {pl.latex(expr_top)}$")
        if expr_bot is not None:
            ax.plot(xs, ys_bot, color=palette[1], linewidth=lw, label=f"$g(x) = {pl.latex(expr_bot)}$")

        riemann_n = _safe_int(riemann_n, 0, 0, 100)
        riemann_sum = None
        if riemann_n > 0:
            edges = pl.np.linspace(a_val, b_val, riemann_n + 1)
            dx = (b_val - a_val) / riemann_n
            m = (method or "midpoint").strip().lower()
            if m == "left":
                sample_x = edges[:-1]
            elif m == "right":
                sample_x = edges[1:]
            else:
                sample_x = 0.5 * (edges[:-1] + edges[1:])
            ht_top = s._evaluate_1d(expr_top, sample_x, variable=x_sym)
            ht_bot = s._evaluate_1d(expr_bot, sample_x, variable=x_sym) if expr_bot is not None else pl.np.zeros_like(sample_x)
            heights = ht_top - ht_bot
            finite_h = pl.np.where(pl.np.isfinite(heights), heights, 0.0)
            riemann_sum = float(pl.np.sum(finite_h) * dx)
            ax.bar(
                edges[:-1],
                finite_h,
                width=dx,
                bottom=pl.np.where(pl.np.isfinite(ht_bot), ht_bot, 0.0),
                align="edge",
                alpha=0.28,
                color=palette[2],
                edgecolor=palette[0],
                linewidth=0.9,
                label=f"Riemann ({m}, n={riemann_n}) ≈ {riemann_sum:.4f}",
            )
        else:
            ax.fill_between(
                xs_int,
                yb_int,
                yt_int,
                where=mask_int,
                alpha=0.26,
                color=palette[0],
                label=f"$\\int_{{{a_val:g}}}^{{{b_val:g}}} \\approx {area_val:.4f}$",
            )

        ax.axvline(a_val, color="#64748b", linestyle="--", linewidth=1.1, alpha=0.75)
        ax.axvline(b_val, color="#64748b", linestyle="--", linewidth=1.1, alpha=0.75)

        if tangent_at:
            deriv = pl.sp.diff(expr_top, x_sym)
            f_fn = pl.lambdify(x_sym, expr_top, "numpy")
            df_fn = pl.lambdify(x_sym, deriv, "numpy")
            span = (xmax - xmin) * 0.22
            for idx, tx in enumerate(list(tangent_at)[:6]):
                x0 = _safe_float(tx)
                try:
                    y0 = float(f_fn(x0))
                    slope = float(df_fn(x0))
                    if math.isfinite(y0) and math.isfinite(slope):
                        txs = pl.np.linspace(x0 - span, x0 + span, 50)
                        tys = y0 + slope * (txs - x0)
                        ax.plot(txs, tys, linestyle="--", linewidth=1.6, color=palette[(idx + 3) % len(palette)], label=f"切线 x={x0:g}, k={slope:.2f}")
                        ax.scatter([x0], [y0], color=palette[(idx + 3) % len(palette)], zorder=5, s=36)
                except Exception:
                    continue

        s._style_2d_axes(
            ax,
            title=title or f"定积分与面积  [{a_val:g}, {b_val:g}]  (≈ {area_val:.4f})",
            xlabel=xlabel,
            ylabel=ylabel,
        )
        ax.legend(loc="best", frameon=True)
        path = s._save_figure(fig, cache_key)
        return pl.PlotResult(path=path, description=f"定积分图像 [{a_val:g}, {b_val:g}]，数值积分约 {area_val:.4f}")

    # ------------------------------------------------------------------
    # 2. Taylor series approximation
    # ------------------------------------------------------------------
    def plot_taylor(
        self,
        expression: str,
        *,
        center: float = 0.0,
        orders: list[int] | None = None,
        x_range: str = "-4,4",
        title: str = "",
    ) -> Any:
        from . import plotting as pl

        s = self.service
        s._ensure_ready()
        expr = s._parse_expr(s._strip_equation_lhs(expression, ("y", "f(x)")), variables=("x",))
        x0 = _safe_float(center, 0.0)
        order_list = sorted({_safe_int(o, 1, 0, 15) for o in (orders or [1, 3, 5])})[:6]
        xmin, xmax = s._parse_range(x_range, "-4,4")

        cache_key = s._cache_key("taylor", expression, x0, order_list, xmin, xmax, title)
        cached = s._cached_result(cache_key, f"Taylor series of {expression}")
        if cached is not None:
            return cached

        x_sym = pl.symbols("x")
        xs = pl.np.linspace(xmin, xmax, s._bounded_int("plot_sample_points", 800, 128, 4000))
        y_true = s._evaluate_1d(expr, xs, variable=x_sym)

        fig, ax = s._make_2d_figure()
        palette = s._palette()
        ax.plot(xs, y_true, color="#0f172a", linewidth=2.6, label=f"$f(x) = {pl.latex(expr)}$")

        finite_true = y_true[pl.np.isfinite(y_true)]
        y_clip = float(pl.np.percentile(pl.np.abs(finite_true), 95)) * 2.5 + 2.0 if finite_true.size else 20.0

        for idx, order in enumerate(order_list):
            poly = pl.sp.series(expr, x_sym, x0, order + 1).removeO()
            y_poly = s._evaluate_1d(poly, xs, variable=x_sym)
            y_poly = pl.np.where(pl.np.abs(y_poly) <= y_clip * 2.0, y_poly, pl.np.nan)
            ax.plot(
                xs,
                y_poly,
                linestyle="--",
                linewidth=1.9,
                color=palette[idx % len(palette)],
                label=f"$T_{{{order}}}(x)$",
            )

        try:
            y0 = float(pl.sp.N(expr.subs(x_sym, x0)))
            if math.isfinite(y0):
                ax.scatter([x0], [y0], color="#dc2626", s=52, zorder=6, label=f"展开点 ({x0:g}, {y0:.2f})")
        except Exception:
            pass

        ax.set_ylim(-y_clip, y_clip)
        s._style_2d_axes(ax, title=title or f"泰勒展开逼近 (x0 = {x0:g})", xlabel="x", ylabel="y")
        ax.legend(loc="best", frameon=True)
        path = s._save_figure(fig, cache_key)
        return pl.PlotResult(path=path, description=f"{expression} 在 x0={x0:g} 处的泰勒展开对比图")

    # ------------------------------------------------------------------
    # 3. Fourier series partial sums
    # ------------------------------------------------------------------
    def plot_fourier(
        self,
        *,
        preset: str = "square",
        expression: str = "",
        harmonics: list[int] | None = None,
        period: float = 2.0 * math.pi,
        x_range: str = "",
        title: str = "",
    ) -> Any:
        from . import plotting as pl

        s = self.service
        s._ensure_ready()
        period_val = max(_safe_float(period, 2.0 * math.pi), 0.1)
        half_l = period_val / 2.0
        harm_list = sorted({_safe_int(n, 1, 1, 60) for n in (harmonics or [1, 3, 7, 15])})[:6]
        if x_range:
            xmin, xmax = s._parse_range(x_range, f"{-period_val},{period_val}")
        else:
            xmin, xmax = -period_val, period_val

        cache_key = s._cache_key("fourier", preset, expression, harm_list, period_val, xmin, xmax, title)
        cached = s._cached_result(cache_key, "Fourier series")
        if cached is not None:
            return cached

        xs = pl.np.linspace(xmin, xmax, 1200)
        xs_period = pl.np.linspace(-half_l, half_l, 1024, endpoint=False)

        if (expression or "").strip():
            x_sym = pl.symbols("x")
            expr = s._parse_expr(s._strip_equation_lhs(expression, ("y", "f(x)")), variables=("x",))
            y_period = s._evaluate_1d(expr, xs_period, variable=x_sym)
            x_wrapped = ((xs + half_l) % period_val) - half_l
            y_target = s._evaluate_1d(expr, x_wrapped, variable=x_sym)
            label_target = f"$f(x) = {pl.latex(expr)}$ (周期延拓)"
        else:
            p = (preset or "square").strip().lower()
            x_wrapped = ((xs + half_l) % period_val) - half_l
            if p == "sawtooth":
                y_period = xs_period / half_l
                y_target = x_wrapped / half_l
                label_target = "锯齿波"
            elif p == "triangle":
                y_period = 1.0 - 2.0 * pl.np.abs(xs_period) / half_l
                y_target = 1.0 - 2.0 * pl.np.abs(x_wrapped) / half_l
                label_target = "三角波"
            else:
                y_period = pl.np.where(xs_period >= 0, 1.0, -1.0)
                y_target = pl.np.where(x_wrapped >= 0, 1.0, -1.0)
                label_target = "方波"

        max_n = max(harm_list)
        a0 = _trapezoid(y_period, xs_period, pl.np) / half_l
        an = []
        bn = []
        for n in range(1, max_n + 1):
            w = n * math.pi / half_l
            an.append(_trapezoid(y_period * pl.np.cos(w * xs_period), xs_period, pl.np) / half_l)
            bn.append(_trapezoid(y_period * pl.np.sin(w * xs_period), xs_period, pl.np) / half_l)

        fig, ax = s._make_2d_figure()
        palette = s._palette()
        ax.plot(xs, y_target, color="#0f172a", linewidth=2.2, alpha=0.75, label=label_target)
        for idx, n_max in enumerate(harm_list):
            y_sum = pl.np.full_like(xs, a0 / 2.0, dtype=float)
            for n in range(1, n_max + 1):
                w = n * math.pi / half_l
                y_sum += an[n - 1] * pl.np.cos(w * xs) + bn[n - 1] * pl.np.sin(w * xs)
            ax.plot(xs, y_sum, linewidth=1.8, color=palette[idx % len(palette)], label=f"N = {n_max}")

        s._style_2d_axes(ax, title=title or f"傅里叶级数部分和逼近 ({label_target})", xlabel="x", ylabel="f(x)")
        ax.legend(loc="best", frameon=True)
        path = s._save_figure(fig, cache_key)
        return pl.PlotResult(path=path, description=f"傅里叶级数部分和逼近图 (N={harm_list})")

    # ------------------------------------------------------------------
    # 4. 1st-order ODE slope field + RK4 integral curves
    # ------------------------------------------------------------------
    def plot_slope_field(
        self,
        expression: str,
        *,
        x_range: str = "-5,5",
        y_range: str = "-5,5",
        initial_conditions: list[list[float]] | None = None,
        density: int = 20,
        title: str = "",
    ) -> Any:
        from . import plotting as pl

        s = self.service
        s._ensure_ready()
        cleaned = s._strip_equation_lhs(expression, ("y'", "dy/dx", "f(x,y)"))
        expr = s._parse_expr(cleaned, variables=("x", "y"))
        xmin, xmax = s._parse_range(x_range, "-5,5")
        ymin, ymax = s._parse_range(y_range, "-5,5")
        grid_n = _safe_int(density, 20, 8, 36)

        cache_key = s._cache_key("slope_field", cleaned, xmin, xmax, ymin, ymax, initial_conditions or [], grid_n, title)
        cached = s._cached_result(cache_key, f"slope field y'={cleaned}")
        if cached is not None:
            return cached

        x_sym, y_sym = pl.symbols("x y")
        f_np = pl.lambdify((x_sym, y_sym), expr, "numpy")

        gx = pl.np.linspace(xmin, xmax, grid_n)
        gy = pl.np.linspace(ymin, ymax, grid_n)
        X, Y = pl.np.meshgrid(gx, gy)
        S = s._as_grid(f_np(X, Y), X.shape)
        U = pl.np.ones_like(S)
        V = pl.np.where(pl.np.isfinite(S), S, 0.0)
        norm = pl.np.hypot(U, V)
        norm = pl.np.where(norm == 0, 1.0, norm)
        U /= norm
        V /= norm

        fig, ax = s._make_2d_figure()
        ax.quiver(X, Y, U, V, angles="xy", color="#94a3b8", alpha=0.8, headlength=3, headaxislength=2.8, width=0.0028)

        palette = s._palette()
        ics = initial_conditions if initial_conditions is not None else [[0.0, v] for v in (-2.0, -1.0, 0.0, 1.0, 2.0)]
        bounds = (xmin, xmax, ymin, ymax)
        dx = (xmax - xmin) / 300.0
        for idx, pt in enumerate(ics[:12]):
            if not isinstance(pt, (list, tuple)) or len(pt) < 2:
                continue
            x0, y0 = _safe_float(pt[0]), _safe_float(pt[1])
            xf, yf = _rk4_integrate_ode1(f_np, x0, y0, dx=dx, steps=350, bounds=bounds)
            xb, yb = _rk4_integrate_ode1(f_np, x0, y0, dx=-dx, steps=350, bounds=bounds)
            xs_curve = list(reversed(xb[1:])) + xf
            ys_curve = list(reversed(yb[1:])) + yf
            color = palette[idx % len(palette)]
            ax.plot(xs_curve, ys_curve, color=color, linewidth=2.0, label=f"({x0:g}, {y0:g})")
            ax.scatter([x0], [y0], color=color, s=30, zorder=5)

        ax.set_xlim(xmin, xmax)
        ax.set_ylim(ymin, ymax)
        s._style_2d_axes(ax, title=title or f"微分方程斜率场  $y' = {pl.latex(expr)}$", xlabel="x", ylabel="y")
        if ics:
            ax.legend(loc="best", frameon=True, fontsize=8.5)
        path = s._save_figure(fig, cache_key)
        return pl.PlotResult(path=path, description=f"一阶微分方程 y'={cleaned} 斜率场与积分曲线")

    # ------------------------------------------------------------------
    # 5. 2D autonomous ODE phase portrait
    # ------------------------------------------------------------------
    def plot_phase_portrait(
        self,
        dx_expression: str,
        dy_expression: str,
        *,
        x_range: str = "-4,4",
        y_range: str = "-4,4",
        initial_conditions: list[list[float]] | None = None,
        equilibria: list[list[float]] | None = None,
        title: str = "",
        xlabel: str = "x",
        ylabel: str = "y",
    ) -> Any:
        from . import plotting as pl

        s = self.service
        s._ensure_ready()
        dx_clean = s._strip_equation_lhs(dx_expression, ("x'", "dx/dt", "P(x,y)"))
        dy_clean = s._strip_equation_lhs(dy_expression, ("y'", "dy/dt", "Q(x,y)"))
        ex = s._parse_expr(dx_clean, variables=("x", "y"))
        ey = s._parse_expr(dy_clean, variables=("x", "y"))
        xmin, xmax = s._parse_range(x_range, "-4,4")
        ymin, ymax = s._parse_range(y_range, "-4,4")

        cache_key = s._cache_key("phase_portrait", dx_clean, dy_clean, xmin, xmax, ymin, ymax, initial_conditions or [], equilibria or [], title)
        cached = s._cached_result(cache_key, f"phase portrait ({dx_clean}, {dy_clean})")
        if cached is not None:
            return cached

        x_sym, y_sym = pl.symbols("x y")
        fx = pl.lambdify((x_sym, y_sym), ex, "numpy")
        fy = pl.lambdify((x_sym, y_sym), ey, "numpy")
        gx = pl.np.linspace(xmin, xmax, 40)
        gy = pl.np.linspace(ymin, ymax, 40)
        X, Y = pl.np.meshgrid(gx, gy)
        U = s._as_grid(fx(X, Y), X.shape)
        V = s._as_grid(fy(X, Y), X.shape)
        speed = pl.np.hypot(U, V)
        speed = pl.np.where(pl.np.isfinite(speed), speed, 0.0)

        fig, ax = s._make_2d_figure()
        strm = ax.streamplot(X, Y, pl.np.nan_to_num(U), pl.np.nan_to_num(V), color=speed, cmap="viridis", density=1.35, linewidth=1.2)
        fig.colorbar(strm.lines, ax=ax, shrink=0.82, label="速度大小 ||F||")

        palette = s._palette()
        bounds = (xmin, xmax, ymin, ymax)
        for idx, pt in enumerate((initial_conditions or [])[:10]):
            if not isinstance(pt, (list, tuple)) or len(pt) < 2:
                continue
            x0, y0 = _safe_float(pt[0]), _safe_float(pt[1])
            xf, yf = _rk4_integrate_2d(fx, fy, x0, y0, dt=0.02, steps=600, bounds=bounds)
            ax.plot(xf, yf, color=palette[idx % len(palette)], linewidth=2.2, label=f"({x0:g}, {y0:g})")
            ax.scatter([x0], [y0], color=palette[idx % len(palette)], s=36, zorder=6)

        for eq in (equilibria or [])[:12]:
            if isinstance(eq, (list, tuple)) and len(eq) >= 2:
                ax.scatter([_safe_float(eq[0])], [_safe_float(eq[1])], color="#dc2626", marker="o", s=64, edgecolors="white", linewidth=1.5, zorder=7)

        ax.set_xlim(xmin, xmax)
        ax.set_ylim(ymin, ymax)
        s._style_2d_axes(ax, title=title or f"相图  $x'={pl.latex(ex)},\\ y'={pl.latex(ey)}$", xlabel=xlabel, ylabel=ylabel)
        if initial_conditions:
            ax.legend(loc="best", frameon=True, fontsize=8.5)
        path = s._save_figure(fig, cache_key)
        return pl.PlotResult(path=path, description=f"二维动力系统相图 x'={dx_clean}, y'={dy_clean}")

    # ------------------------------------------------------------------
    # 6. 3D ODE trajectory (Lorenz / Rossler / etc.)
    # ------------------------------------------------------------------
    def plot_ode3d(
        self,
        dx_expression: str,
        dy_expression: str,
        dz_expression: str,
        *,
        initial_state: list[float] | None = None,
        t_span: list[float] | None = None,
        steps: int = 4000,
        title: str = "",
        xlabel: str = "x",
        ylabel: str = "y",
        zlabel: str = "z",
    ) -> Any:
        from . import plotting as pl

        s = self.service
        s._ensure_ready()
        ex = s._parse_expr(s._strip_equation_lhs(dx_expression, ("x'", "dx/dt")), variables=("x", "y", "z"))
        ey = s._parse_expr(s._strip_equation_lhs(dy_expression, ("y'", "dy/dt")), variables=("x", "y", "z"))
        ez = s._parse_expr(s._strip_equation_lhs(dz_expression, ("z'", "dz/dt")), variables=("x", "y", "z"))
        init = tuple(_safe_float(v, 1.0) for v in (initial_state or [1.0, 1.0, 1.0])[:3])
        if len(init) != 3:
            init = (1.0, 1.0, 1.0)
        t0 = _safe_float((t_span or [0.0, 30.0])[0], 0.0)
        t1 = _safe_float((t_span or [0.0, 30.0])[1] if t_span and len(t_span) > 1 else 30.0, 30.0)
        if t1 <= t0:
            t1 = t0 + 20.0
        n_steps = _safe_int(steps, 4000, 200, 12000)

        cache_key = s._cache_key("ode3d", dx_expression, dy_expression, dz_expression, init, t0, t1, n_steps, title)
        cached = s._cached_result(cache_key, "3D ODE trajectory")
        if cached is not None:
            return cached

        x_sym, y_sym, z_sym = pl.symbols("x y z")
        fx = pl.lambdify((x_sym, y_sym, z_sym), ex, "numpy")
        fy = pl.lambdify((x_sym, y_sym, z_sym), ey, "numpy")
        fz = pl.lambdify((x_sym, y_sym, z_sym), ez, "numpy")
        xs, ys, zs, ts = _rk4_integrate_3d(fx, fy, fz, init, t0=t0, t1=t1, steps=n_steps)
        if len(xs) < 2:
            raise ValueError("3D ODE integration failed to produce a valid trajectory.")

        fig, ax = s._make_3d_figure()
        pts = pl.np.column_stack([xs, ys, zs]).reshape(-1, 1, 3)
        segs = pl.np.concatenate([pts[:-1], pts[1:]], axis=1)
        t_arr = pl.np.asarray(ts[:-1], dtype=float)
        cmap = s._text("plot_3d_parametric_cmap", "plasma")
        norm = pl.Normalize(vmin=float(t_arr.min()), vmax=float(t_arr.max()))
        lc = pl.Line3DCollection(segs, cmap=cmap, norm=norm, linewidth=1.4)
        lc.set_array(t_arr)
        ax.add_collection3d(lc)
        ax.set_xlim(min(xs), max(xs))
        ax.set_ylim(min(ys), max(ys))
        ax.set_zlim(min(zs), max(zs))
        fig.colorbar(lc, ax=ax, shrink=0.65, pad=0.1, label="t")
        s._style_3d_axes(ax, title=title or "三维微分方程轨线", xlabel=xlabel, ylabel=ylabel, zlabel=zlabel)
        path = s._save_figure(fig, cache_key)
        return pl.PlotResult(path=path, description=f"三维微分方程轨线 (t ∈ [{t0:g}, {t1:g}])")

    # ------------------------------------------------------------------
    # 7. Linear Algebra: 2D Linear Transformation
    # ------------------------------------------------------------------
    def plot_linear_transform(
        self,
        matrix: list[list[float]],
        *,
        vectors: list[Any] | None = None,
        show_unit_circle: bool = True,
        show_eigenvectors: bool = True,
        title: str = "",
    ) -> Any:
        from . import plotting as pl

        s = self.service
        s._ensure_ready()
        if not isinstance(matrix, (list, tuple)) or len(matrix) != 2 or len(matrix[0]) != 2 or len(matrix[1]) != 2:
            raise ValueError("linear_transform requires a 2x2 numeric matrix [[a, b], [c, d]].")
        A = pl.np.array([[_safe_float(matrix[0][0]), _safe_float(matrix[0][1])], [_safe_float(matrix[1][0]), _safe_float(matrix[1][1])]], dtype=float)
        det = float(pl.np.linalg.det(A))
        trace = float(pl.np.trace(A))

        cache_key = s._cache_key("linear_transform", A.tolist(), vectors or [], show_unit_circle, show_eigenvectors, title)
        cached = s._cached_result(cache_key, f"linear transform det={det:.2f}")
        if cached is not None:
            return cached

        dpi = s._bounded_int("plot_dpi", 140, 72, 320)
        fig, (ax_l, ax_r) = pl.plt.subplots(1, 2, figsize=(11.5, 5.4), dpi=dpi)

        grid_vals = range(-3, 4)
        t_line = pl.np.linspace(-3.5, 3.5, 80)
        for g in grid_vals:
            # Original grid
            ax_l.plot([g, g], [-3.5, 3.5], color="#cbd5e1", linewidth=0.8)
            ax_l.plot([-3.5, 3.5], [g, g], color="#cbd5e1", linewidth=0.8)
            # Transformed grid
            v_line = A @ pl.np.vstack([pl.np.full_like(t_line, g), t_line])
            h_line = A @ pl.np.vstack([t_line, pl.np.full_like(t_line, g)])
            ax_r.plot(v_line[0], v_line[1], color="#93c5fd", linewidth=0.9, alpha=0.8)
            ax_r.plot(h_line[0], h_line[1], color="#93c5fd", linewidth=0.9, alpha=0.8)

        # Unit square -> transformed parallelogram
        sq = pl.np.array([[0, 1, 1, 0, 0], [0, 0, 1, 1, 0]], dtype=float)
        sq_t = A @ sq
        ax_l.fill(sq[0], sq[1], color="#3b82f6", alpha=0.18, label="单位正方形 (面积=1)")
        ax_r.fill(sq_t[0], sq_t[1], color="#f59e0b", alpha=0.24, label=f"像平行四边形 (|det|={abs(det):.2f})")

        if show_unit_circle:
            th = pl.np.linspace(0, 2 * math.pi, 160)
            circ = pl.np.vstack([pl.np.cos(th), pl.np.sin(th)])
            circ_t = A @ circ
            ax_l.plot(circ[0], circ[1], color="#6366f1", linewidth=1.6, linestyle="--")
            ax_r.plot(circ_t[0], circ_t[1], color="#6366f1", linewidth=1.8, linestyle="--")

        # Basis vectors
        e1, e2 = pl.np.array([1.0, 0.0]), pl.np.array([0.0, 1.0])
        ae1, ae2 = A @ e1, A @ e2
        for ax_cur, v1, v2, l1, l2 in [
            (ax_l, e1, e2, r"$\mathbf{e}_1$", r"$\mathbf{e}_2$"),
            (ax_r, ae1, ae2, r"$A\mathbf{e}_1$", r"$A\mathbf{e}_2$"),
        ]:
            ax_cur.quiver(0, 0, v1[0], v1[1], angles="xy", scale_units="xy", scale=1, color="#dc2626", width=0.012, label=l1)
            ax_cur.quiver(0, 0, v2[0], v2[1], angles="xy", scale_units="xy", scale=1, color="#16a34a", width=0.012, label=l2)

        if show_eigenvectors:
            eigvals, eigvecs = pl.np.linalg.eig(A)
            for idx in range(2):
                val = eigvals[idx]
                if abs(val.imag) < 1e-8:
                    vec = eigvecs[:, idx].real
                    ax_r.quiver(
                        0, 0, vec[0] * val.real, vec[1] * val.real,
                        angles="xy", scale_units="xy", scale=1,
                        color="#9333ea", width=0.01, alpha=0.85,
                        label=f"特征向量 λ={val.real:.2f}",
                    )

        for v_item in (vectors or [])[:6]:
            if isinstance(v_item, (list, tuple)) and len(v_item) >= 2:
                vx, vy = _safe_float(v_item[0]), _safe_float(v_item[1])
                vlabel = str(v_item[2]) if len(v_item) >= 3 else f"({vx:g},{vy:g})"
                vcolor = str(v_item[3]) if len(v_item) >= 4 else "#0ea5e9"
                av = A @ pl.np.array([vx, vy])
                ax_l.quiver(0, 0, vx, vy, angles="xy", scale_units="xy", scale=1, color=vcolor, width=0.01, label=vlabel)
                ax_r.quiver(0, 0, av[0], av[1], angles="xy", scale_units="xy", scale=1, color=vcolor, width=0.01, label=f"A·{vlabel}")

        max_coord = max(3.5, float(pl.np.max(pl.np.abs(sq_t))) * 1.35 + 0.8)
        for ax_cur, sub_title in [(ax_l, "变换前 (原空间)"), (ax_r, f"变换后  det(A)={det:.2f}, tr(A)={trace:.2f}")]:
            ax_cur.set_xlim(-max_coord, max_coord)
            ax_cur.set_ylim(-max_coord, max_coord)
            ax_cur.set_aspect("equal", adjustable="box")
            s._style_2d_axes(ax_cur, title=sub_title, xlabel="x", ylabel="y")
            ax_cur.legend(loc="upper right", frameon=True, fontsize=8)

        fig.suptitle(
            title or f"二维线性变换  A = [[{A[0,0]:g}, {A[0,1]:g}], [{A[1,0]:g}, {A[1,1]:g}]]",
            fontsize=13,
            fontweight="bold",
        )
        fig.tight_layout()
        path = s._save_figure(fig, cache_key)
        return pl.PlotResult(path=path, description=f"线性变换可视化 det(A)={det:.2f}")

    # ------------------------------------------------------------------
    # 8. Matrix Heatmap
    # ------------------------------------------------------------------
    def plot_matrix_heatmap(
        self,
        matrix: list[list[float]],
        *,
        row_labels: list[str] | None = None,
        col_labels: list[str] | None = None,
        cmap: str = "YlGnBu",
        annotate: bool = True,
        title: str = "",
    ) -> Any:
        from . import plotting as pl

        s = self.service
        s._ensure_ready()
        if not isinstance(matrix, (list, tuple)) or not matrix or len(matrix) > 32:
            raise ValueError("matrix_heatmap requires a non-empty 2D numeric matrix (at most 32x32).")
        arr = pl.np.array([[_safe_float(cell) for cell in row] for row in matrix], dtype=float)
        if arr.ndim != 2 or arr.shape[1] > 32:
            raise ValueError("matrix_heatmap requires a valid 2D matrix (at most 32 columns).")

        cache_key = s._cache_key("matrix_heatmap", arr.tolist(), row_labels or [], col_labels or [], cmap, annotate, title)
        cached = s._cached_result(cache_key, "matrix heatmap")
        if cached is not None:
            return cached

        fig, ax = s._make_2d_figure()
        im = ax.imshow(arr, cmap=cmap or "YlGnBu", aspect="auto")
        fig.colorbar(im, ax=ax, shrink=0.85)
        rows, cols = arr.shape
        ax.set_xticks(range(cols))
        ax.set_yticks(range(rows))
        ax.set_xticklabels(col_labels[:cols] if col_labels and len(col_labels) >= cols else [str(i + 1) for i in range(cols)])
        ax.set_yticklabels(row_labels[:rows] if row_labels and len(row_labels) >= rows else [str(i + 1) for i in range(rows)])
        if annotate and rows * cols <= 144:
            vmin, vmax = float(arr.min()), float(arr.max())
            mid = 0.5 * (vmin + vmax)
            for i in range(rows):
                for j in range(cols):
                    txt_color = "white" if arr[i, j] > mid else "#0f172a"
                    ax.text(j, i, f"{arr[i, j]:.2g}", ha="center", va="center", color=txt_color, fontsize=9)
        ax.set_title(title or f"矩阵热力图 ({rows}×{cols})", fontsize=13, fontweight="bold", pad=10)
        path = s._save_figure(fig, cache_key)
        return pl.PlotResult(path=path, description=f"{rows}×{cols} 矩阵热力图")

    # ------------------------------------------------------------------
    # 9. Probability Distributions (PDF / PMF / CDF + shaded intervals)
    # ------------------------------------------------------------------
    def plot_distribution(
        self,
        distributions: list[dict[str, Any]],
        *,
        mode: str = "pdf",
        x_range: str = "",
        shade_ranges: list[dict[str, Any]] | None = None,
        title: str = "",
    ) -> Any:
        from . import plotting as pl

        s = self.service
        s._ensure_ready()
        if not distributions:
            raise ValueError("distribution plot requires at least one distribution spec.")
        mode_norm = (mode or "pdf").strip().lower()
        if mode_norm not in {"pdf", "cdf"}:
            mode_norm = "pdf"

        if x_range:
            xmin, xmax = s._parse_range(x_range, "-4,4")
        else:
            first_fam = str(distributions[0].get("family", "normal")).lower()
            if first_fam in {"chi2", "chisquare", "f", "fisher", "exp", "exponential", "gamma", "lognormal"}:
                xmin, xmax = 0.0, 14.0
            elif first_fam == "beta":
                xmin, xmax = 0.0, 1.0
            else:
                xmin, xmax = -4.5, 4.5

        cache_key = s._cache_key("distribution", distributions, mode_norm, xmin, xmax, shade_ranges or [], title)
        cached = s._cached_result(cache_key, "probability distribution")
        if cached is not None:
            return cached

        fig, ax = s._make_2d_figure()
        palette = s._palette()
        xs = pl.np.linspace(xmin, xmax, 800)
        first_curve: tuple[Any, Any] | None = None

        for idx, dist in enumerate(distributions[:6]):
            fam = str(dist.get("family", "normal"))
            params = dist.get("params") if isinstance(dist.get("params"), dict) else dist
            custom_label = str(dist.get("label", "")).strip()
            color = str(dist.get("color", "")).strip() or palette[idx % len(palette)]
            data, auto_label, is_discrete = _eval_distribution_pdf(fam, params, xs, pl.np)
            label = custom_label or auto_label
            if is_discrete:
                ks, probs = data
                if mode_norm == "cdf":
                    probs = pl.np.cumsum(probs)
                    ax.step(ks, probs, where="post", color=color, linewidth=2.2, label=label)
                else:
                    ax.bar(ks + idx * 0.18, probs, width=0.55, alpha=0.72, color=color, edgecolor="white", label=label)
            else:
                ys = data
                if mode_norm == "cdf":
                    dx = xs[1] - xs[0]
                    ys = pl.np.cumsum(ys) * dx
                    ys = pl.np.clip(ys, 0.0, 1.0)
                ax.plot(xs, ys, color=color, linewidth=2.3, label=label)
                if first_curve is None:
                    first_curve = (xs, ys)

        if first_curve is not None and shade_ranges:
            fx, fy = first_curve
            for s_idx, sr in enumerate(shade_ranges[:5]):
                s_min = _safe_float(sr.get("min", xmin), xmin)
                s_max = _safe_float(sr.get("max", xmax), xmax)
                s_color = str(sr.get("color", "")).strip() or palette[(s_idx + 2) % len(palette)]
                mask = (fx >= s_min) & (fx <= s_max)
                area = _trapezoid(fy[mask], fx[mask], pl.np) if pl.np.count_nonzero(mask) >= 2 else 0.0
                s_label = str(sr.get("label", "")).strip() or f"[{s_min:g}, {s_max:g}] (P≈{area:.4f})"
                ax.fill_between(fx, 0.0, fy, where=mask, color=s_color, alpha=0.30, label=s_label)

        ylabel = "CDF  F(x)" if mode_norm == "cdf" else "概率密度 / 概率"
        s._style_2d_axes(ax, title=title or f"概率分布 ({mode_norm.upper()})", xlabel="x", ylabel=ylabel)
        ax.legend(loc="best", frameon=True)
        path = s._save_figure(fig, cache_key)
        return pl.PlotResult(path=path, description=f"概率分布图 ({mode_norm.upper()})")

    # ------------------------------------------------------------------
    # 10. Data Plot & Polynomial Regression
    # ------------------------------------------------------------------
    def plot_data(
        self,
        *,
        x: list[float] | None = None,
        y: list[float] | None = None,
        points: list[list[float]] | None = None,
        values: list[float] | None = None,
        chart_type: str = "scatter",
        fit_degree: int = 0,
        bins: int = 15,
        title: str = "",
        xlabel: str = "x",
        ylabel: str = "y",
    ) -> Any:
        from . import plotting as pl

        s = self.service
        s._ensure_ready()
        ctype = (chart_type or "scatter").strip().lower()
        cache_key = s._cache_key("data_plot", x or [], y or [], points or [], values or [], ctype, fit_degree, bins, title)
        cached = s._cached_result(cache_key, f"data plot ({ctype})")
        if cached is not None:
            return cached

        fig, ax = s._make_2d_figure()
        palette = s._palette()

        if ctype == "hist" or (values and not x and not points):
            arr = pl.np.array([_safe_float(v) for v in (values or y or [])], dtype=float)
            if arr.size == 0:
                raise ValueError("Histogram requires non-empty numeric values.")
            ax.hist(arr, bins=_safe_int(bins, 15, 3, 80), color=palette[0], alpha=0.78, edgecolor="white")
            s._style_2d_axes(ax, title=title or f"数据直方图 (n={arr.size}, mean={arr.mean():.3g})", xlabel=xlabel, ylabel="频数")
        else:
            if points:
                xs = pl.np.array([_safe_float(p[0]) for p in points if len(p) >= 2], dtype=float)
                ys = pl.np.array([_safe_float(p[1]) for p in points if len(p) >= 2], dtype=float)
            else:
                xs = pl.np.array([_safe_float(v) for v in (x or [])], dtype=float)
                ys = pl.np.array([_safe_float(v) for v in (y or [])], dtype=float)
            if xs.size == 0 or xs.size != ys.size:
                raise ValueError("data_plot requires matching non-empty x and y arrays (or points).")
            if ctype == "bar":
                ax.bar(xs, ys, color=palette[0], alpha=0.82, edgecolor="white")
            elif ctype == "line":
                ax.plot(xs, ys, color=palette[0], linewidth=2.2, marker="o", markersize=5, label="数据")
            else:
                ax.scatter(xs, ys, color=palette[0], s=48, zorder=5, label="样本点")

            deg = _safe_int(fit_degree, 0, 0, min(6, max(xs.size - 1, 0)))
            if deg > 0 and xs.size > deg:
                coeffs = pl.np.polyfit(xs, ys, deg)
                poly = pl.np.poly1d(coeffs)
                x_fit = pl.np.linspace(float(xs.min()), float(xs.max()), 300)
                y_pred = poly(xs)
                ss_res = float(pl.np.sum((ys - y_pred) ** 2))
                ss_tot = float(pl.np.sum((ys - ys.mean()) ** 2))
                r2 = 1.0 - ss_res / ss_tot if ss_tot > 1e-12 else 1.0
                ax.plot(x_fit, poly(x_fit), color=palette[1], linewidth=2.2, linestyle="--", label=f"{deg}次拟合 (R^2={r2:.4f})")

            s._style_2d_axes(ax, title=title or "数据可视化与拟合", xlabel=xlabel, ylabel=ylabel)
            ax.legend(loc="best", frameon=True)

        path = s._save_figure(fig, cache_key)
        return pl.PlotResult(path=path, description="数据可视化与回归拟合图")

    # ------------------------------------------------------------------
    # 11. Complex Analysis: Domain Coloring w = f(z)
    # ------------------------------------------------------------------
    def plot_complex_domain(
        self,
        expression: str,
        *,
        re_range: str = "-3,3",
        im_range: str = "-3,3",
        resolution: int = 360,
        title: str = "",
    ) -> Any:
        from matplotlib.colors import hsv_to_rgb
        from . import plotting as pl

        s = self.service
        s._ensure_ready()
        cleaned = s._strip_equation_lhs(expression, ("w", "f(z)"))
        expr = s._parse_expr(cleaned, variables=("z",))
        rmin, rmax = s._parse_range(re_range, "-3,3")
        imin, imax = s._parse_range(im_range, "-3,3")
        res = _safe_int(resolution, 360, 120, 640)

        cache_key = s._cache_key("complex_domain", cleaned, rmin, rmax, imin, imax, res, title)
        cached = s._cached_result(cache_key, f"complex domain {cleaned}")
        if cached is not None:
            return cached

        z_sym = pl.symbols("z")
        f_z = pl.lambdify(z_sym, expr, "numpy")
        re_vals = pl.np.linspace(rmin, rmax, res)
        im_vals = pl.np.linspace(imin, imax, res)
        RE, IM = pl.np.meshgrid(re_vals, im_vals)
        Z = RE + 1j * IM
        with pl.np.errstate(all="ignore"):
            W = pl.np.asarray(f_z(Z), dtype=complex)
        if W.shape == ():
            W = pl.np.full(Z.shape, W, dtype=complex)

        arg = pl.np.angle(W)
        mag = pl.np.abs(W)
        hue = (arg + math.pi) / (2.0 * math.pi)
        log_mag = pl.np.log2(pl.np.where(pl.np.isfinite(mag) & (mag > 0), mag, 1e-12))
        contour = 0.72 + 0.28 * (log_mag - pl.np.floor(log_mag))
        sat = pl.np.where(pl.np.isfinite(mag), 0.85, 0.0)
        val = pl.np.where(pl.np.isfinite(mag), pl.np.clip(contour * (2.0 / math.pi) * pl.np.arctan(mag + 0.35), 0.08, 1.0), 1.0)
        rgb = hsv_to_rgb(pl.np.stack([hue % 1.0, sat, val], axis=-1))

        fig, ax = s._make_2d_figure()
        ax.imshow(rgb, origin="lower", extent=(rmin, rmax, imin, imax), aspect="equal")
        ax.axhline(0, color="white", linewidth=0.7, alpha=0.5)
        ax.axvline(0, color="white", linewidth=0.7, alpha=0.5)
        ax.set_title(title or f"复变函数域着色  $w = {pl.latex(expr)}$", fontsize=13, fontweight="bold", pad=10)
        ax.set_xlabel("Re(z)")
        ax.set_ylabel("Im(z)")
        path = s._save_figure(fig, cache_key)
        return pl.PlotResult(path=path, description=f"复变函数 w={cleaned} 域着色图")

    # ------------------------------------------------------------------
    # 12. Fractals: Mandelbrot & Julia Sets
    # ------------------------------------------------------------------
    def plot_fractal(
        self,
        *,
        fractal_type: str = "mandelbrot",
        c_real: float = -0.7,
        c_imag: float = 0.27015,
        x_range: str = "",
        y_range: str = "",
        max_iter: int = 120,
        resolution: int = 480,
        cmap: str = "magma",
        title: str = "",
    ) -> Any:
        from . import plotting as pl

        s = self.service
        s._ensure_ready()
        ftype = (fractal_type or "mandelbrot").strip().lower()
        default_x = "-2.2,0.8" if ftype == "mandelbrot" else "-1.6,1.6"
        default_y = "-1.4,1.4" if ftype == "mandelbrot" else "-1.6,1.6"
        xmin, xmax = s._parse_range(x_range, default_x)
        ymin, ymax = s._parse_range(y_range, default_y)
        iters = _safe_int(max_iter, 120, 20, 300)
        res = _safe_int(resolution, 480, 160, 720)

        cache_key = s._cache_key("fractal", ftype, c_real, c_imag, xmin, xmax, ymin, ymax, iters, res, cmap, title)
        cached = s._cached_result(cache_key, f"{ftype} fractal")
        if cached is not None:
            return cached

        xs = pl.np.linspace(xmin, xmax, res)
        ys = pl.np.linspace(ymin, ymax, res)
        X, Y = pl.np.meshgrid(xs, ys)
        if ftype == "julia":
            Z = X + 1j * Y
            C = pl.np.full_like(Z, complex(_safe_float(c_real, -0.7), _safe_float(c_imag, 0.27015)))
            default_title = f"Julia 集  c = {c_real:g} + {c_imag:g}i"
        else:
            C = X + 1j * Y
            Z = pl.np.zeros_like(C)
            default_title = "Mandelbrot 集"

        smooth = pl.np.zeros(Z.shape, dtype=float)
        mask = pl.np.ones(Z.shape, dtype=bool)
        for i in range(iters):
            Z[mask] = Z[mask] * Z[mask] + C[mask]
            escaped = mask & (pl.np.abs(Z) > 2.0)
            if pl.np.any(escaped):
                mag = pl.np.abs(Z[escaped])
                smooth[escaped] = i + 1.0 - pl.np.log2(pl.np.log2(pl.np.maximum(mag, 2.0001)))
                mask[escaped] = False
            if not pl.np.any(mask):
                break

        fig, ax = s._make_2d_figure()
        ax.imshow(smooth, origin="lower", extent=(xmin, xmax, ymin, ymax), cmap=cmap or "magma", aspect="equal")
        ax.set_title(title or default_title, fontsize=13, fontweight="bold", pad=10)
        ax.set_xlabel("Re")
        ax.set_ylabel("Im")
        path = s._save_figure(fig, cache_key)
        return pl.PlotResult(path=path, description=title or default_title)

    # ------------------------------------------------------------------
    # 13. Free Multi-Layer Canvas (with optional Subplots)
    # ------------------------------------------------------------------
    def plot_canvas(self, spec: dict[str, Any]) -> Any:
        from . import plotting as pl

        s = self.service
        s._ensure_ready()
        if not isinstance(spec, dict):
            raise ValueError("canvas spec must be a JSON object.")

        cache_key = s._cache_key("canvas", spec)
        cached = s._cached_result(cache_key, str(spec.get("title") or "custom math canvas"))
        if cached is not None:
            return cached

        subplots_cfg = spec.get("subplots")
        dpi = s._bounded_int("plot_dpi", 140, 72, 320)
        if isinstance(subplots_cfg, dict) and isinstance(subplots_cfg.get("panels"), list) and subplots_cfg["panels"]:
            panels = subplots_cfg["panels"][:6]
            rows = _safe_int(subplots_cfg.get("rows", 1), 1, 1, 3)
            cols = _safe_int(subplots_cfg.get("cols", len(panels)), len(panels), 1, 3)
            fig, axes = pl.plt.subplots(rows, cols, figsize=(5.8 * cols, 4.8 * rows), dpi=dpi)
            axes_list = list(pl.np.ravel(axes)) if hasattr(axes, "__iter__") else [axes]
            for idx, panel in enumerate(panels):
                if idx >= len(axes_list):
                    break
                self._render_canvas_panel(axes_list[idx], panel if isinstance(panel, dict) else {})
            for idx in range(len(panels), len(axes_list)):
                axes_list[idx].axis("off")
            if spec.get("title"):
                fig.suptitle(str(spec["title"]), fontsize=14, fontweight="bold")
            fig.tight_layout()
        else:
            fig, ax = s._make_2d_figure()
            self._render_canvas_panel(ax, spec)

        path = s._save_figure(fig, cache_key)
        return pl.PlotResult(path=path, description=str(spec.get("title") or "自定义多图层数学画布"))

    def _render_canvas_panel(self, ax: Any, panel: dict[str, Any]) -> None:
        from matplotlib.patches import Circle, Ellipse, Polygon
        from . import plotting as pl

        s = self.service
        palette = s._palette()
        xmin, xmax = s._parse_range(str(panel.get("x_range", "")), "-6,6")
        ymin, ymax = s._parse_range(str(panel.get("y_range", "")), "-6,6")
        layers = panel.get("layers") if isinstance(panel.get("layers"), list) else []
        x_sym, y_sym, t_sym = pl.symbols("x y t")
        has_legend = False

        for idx, layer in enumerate(layers[:30]):
            if not isinstance(layer, dict):
                continue
            ltype = str(layer.get("type", layer.get("kind", ""))).strip().lower()
            color = str(layer.get("color", layer.get("edge_color", layer.get("edgecolor", "")))).strip() or palette[idx % len(palette)]
            fill_color = str(layer.get("fill_color", layer.get("facecolor", color))).strip() or color
            edge_color = str(layer.get("edge_color", layer.get("edgecolor", color))).strip() or color
            label = str(layer.get("label", "")).strip() or None
            if label:
                has_legend = True
            lw = _safe_float(layer.get("linewidth", layer.get("line_width", layer.get("lw", 2.0))), 2.0)
            ls = str(layer.get("linestyle", layer.get("line_style", layer.get("ls", "-")))).strip() or "-"
            alpha = min(max(_safe_float(layer.get("alpha", 0.9), 0.9), 0.05), 1.0)

            if ltype == "function":
                expr = s._parse_expr(s._strip_equation_lhs(str(layer.get("expression", layer.get("expr", ""))), ("y", "f(x)")), variables=("x",))
                raw_xr = layer.get("x_range", "")
                if isinstance(raw_xr, (list, tuple)) and len(raw_xr) >= 2:
                    raw_xr = f"{raw_xr[0]},{raw_xr[1]}"
                lx0, lx1 = s._parse_range(str(raw_xr), f"{xmin},{xmax}")
                xs = pl.np.linspace(lx0, lx1, 600)
                ys = s._evaluate_1d(expr, xs, variable=x_sym)
                ax.plot(xs, ys, color=color, linewidth=lw, linestyle=ls, alpha=alpha, label=label)

            elif ltype == "parametric":
                ex = s._parse_expr(str(layer.get("x_expression", "")), variables=("t",))
                ey = s._parse_expr(str(layer.get("y_expression", "")), variables=("t",))
                t0, t1 = s._parse_range(str(layer.get("t_range", "")), "0,2*pi")
                ts = pl.np.linspace(t0, t1, 600)
                xs = s._evaluate_1d(ex, ts, variable=t_sym)
                ys = s._evaluate_1d(ey, ts, variable=t_sym)
                ax.plot(xs, ys, color=color, linewidth=lw, linestyle=ls, alpha=alpha, label=label)

            elif ltype == "implicit":
                expr = s._parse_equation_as_zero(str(layer.get("expression", "")), variables=("x", "y"))
                fn = pl.lambdify((x_sym, y_sym), expr, "numpy")
                gx = pl.np.linspace(xmin, xmax, 220)
                gy = pl.np.linspace(ymin, ymax, 220)
                X, Y = pl.np.meshgrid(gx, gy)
                Z = s._as_grid(fn(X, Y), X.shape)
                ax.contour(X, Y, Z, levels=[0.0], colors=[color], linewidths=lw, linestyles=ls)
                if label:
                    ax.plot([], [], color=color, linewidth=lw, linestyle=ls, label=label)

            elif ltype == "fill_between":
                raw_xr = layer.get("x_range", "")
                if isinstance(raw_xr, (list, tuple)) and len(raw_xr) >= 2:
                    raw_xr = f"{raw_xr[0]},{raw_xr[1]}"
                lx0, lx1 = s._parse_range(str(raw_xr), f"{xmin},{xmax}")
                xs = pl.np.linspace(lx0, lx1, 400)
                upper_raw = str(layer.get("upper", layer.get("expr1", layer.get("expression", "0"))))
                lower_raw = str(layer.get("lower", layer.get("expr2", "0")))
                y_u = s._evaluate_1d(s._parse_expr(upper_raw, variables=("x",)), xs, variable=x_sym)
                y_l = s._evaluate_1d(s._parse_expr(lower_raw, variables=("x",)), xs, variable=x_sym)
                ax.fill_between(xs, y_l, y_u, color=color, alpha=min(alpha, 0.45), label=label)

            elif ltype == "region":
                constraints = layer.get("constraints") or []
                if isinstance(constraints, str):
                    constraints = [c.strip() for c in constraints.split(";") if c.strip()]
                gx = pl.np.linspace(xmin, xmax, 240)
                gy = pl.np.linspace(ymin, ymax, 240)
                X, Y = pl.np.meshgrid(gx, gy)
                feasible = pl.np.ones(X.shape, dtype=bool)
                for cond in constraints[:12]:
                    m = re.match(r"^(.*?)(<=|>=|<|>)(.*)$", str(cond).strip())
                    if not m:
                        continue
                    lhs_s, op, rhs_s = m.group(1).strip(), m.group(2), m.group(3).strip()
                    diff_expr = s._parse_expr(f"({lhs_s})-({rhs_s})", variables=("x", "y"))
                    fn = pl.lambdify((x_sym, y_sym), diff_expr, "numpy")
                    Z = s._as_grid(fn(X, Y), X.shape)
                    if op == "<=":
                        feasible &= Z <= 1e-9
                    elif op == "<":
                        feasible &= Z < 0
                    elif op == ">=":
                        feasible &= Z >= -1e-9
                    elif op == ">":
                        feasible &= Z > 0
                    ax.contour(X, Y, Z, levels=[0.0], colors=[color], linewidths=1.3, linestyles="--", alpha=0.85)
                ax.contourf(X, Y, feasible.astype(float), levels=[0.5, 1.5], colors=[color], alpha=min(alpha, 0.30))
                if label:
                    ax.fill([], [], color=color, alpha=0.3, label=label)

            elif ltype == "points":
                coords = layer.get("coords") or layer.get("points") or []
                px = [_safe_float(p[0]) for p in coords if isinstance(p, (list, tuple)) and len(p) >= 2]
                py = [_safe_float(p[1]) for p in coords if isinstance(p, (list, tuple)) and len(p) >= 2]
                if px:
                    ax.scatter(px, py, color=color, s=_safe_float(layer.get("size", 46), 46), marker=str(layer.get("marker", "o")), zorder=6, label=label)
                    plabels = layer.get("labels") or []
                    for i, lbl in enumerate(plabels[: len(px)]):
                        if lbl:
                            ax.annotate(str(lbl), (px[i], py[i]), xytext=(6, 6), textcoords="offset points", fontsize=9.5, color=color, fontweight="bold")

            elif ltype == "segments":
                pairs = layer.get("pairs")
                if not pairs and layer.get("from") and layer.get("to"):
                    pairs = [[layer["from"], layer["to"]]]
                for p_idx, pair in enumerate((pairs or [])[:30]):
                    if isinstance(pair, (list, tuple)) and len(pair) == 2:
                        p1, p2 = pair
                        ax.plot(
                            [_safe_float(p1[0]), _safe_float(p2[0])],
                            [_safe_float(p1[1]), _safe_float(p2[1])],
                            color=color,
                            linewidth=lw,
                            linestyle=ls,
                            alpha=alpha,
                            label=label if p_idx == 0 else None,
                        )

            elif ltype == "vectors":
                vecs = layer.get("items")
                if not vecs and (layer.get("vec") or layer.get("to")):
                    vecs = [layer]
                for v_idx, v in enumerate((vecs or [])[:20]):
                    ox, oy = (_safe_float(v.get("origin", [0, 0])[0]), _safe_float(v.get("origin", [0, 0])[1]))
                    if v.get("to"):
                        dx = _safe_float(v["to"][0]) - ox
                        dy = _safe_float(v["to"][1]) - oy
                    else:
                        dx = _safe_float(v.get("vec", [1, 0])[0])
                        dy = _safe_float(v.get("vec", [1, 0])[1])
                    ax.quiver(ox, oy, dx, dy, angles="xy", scale_units="xy", scale=1, color=str(v.get("color", color)), width=0.008, label=str(v.get("label", "")) or (label if v_idx == 0 else None))

            elif ltype == "hline":
                ax.axhline(_safe_float(layer.get("y", 0.0)), color=color, linewidth=lw, linestyle=ls, alpha=alpha, label=label)
            elif ltype == "vline":
                ax.axvline(_safe_float(layer.get("x", 0.0)), color=color, linewidth=lw, linestyle=ls, alpha=alpha, label=label)

            elif ltype == "circle":
                cx, cy = (_safe_float(layer.get("center", [0, 0])[0]), _safe_float(layer.get("center", [0, 0])[1]))
                r = max(_safe_float(layer.get("radius", 1.0), 1.0), 1e-6)
                ax.add_patch(Circle((cx, cy), r, edgecolor=color, facecolor=color if layer.get("fill") else "none", alpha=alpha, linewidth=lw, linestyle=ls, label=label))

            elif ltype == "ellipse":
                cx, cy = (_safe_float(layer.get("center", [0, 0])[0]), _safe_float(layer.get("center", [0, 0])[1]))
                w = max(_safe_float(layer.get("width", 2.0), 2.0), 1e-6)
                h = max(_safe_float(layer.get("height", 1.0), 1.0), 1e-6)
                ang = _safe_float(layer.get("angle", 0.0), 0.0)
                ax.add_patch(Ellipse((cx, cy), w, h, angle=ang, edgecolor=color, facecolor=color if layer.get("fill") else "none", alpha=alpha, linewidth=lw, linestyle=ls, label=label))

            elif ltype == "polygon":
                raw_verts = layer.get("vertices") or layer.get("points") or layer.get("coords") or []
                verts = [[_safe_float(p[0]), _safe_float(p[1])] for p in raw_verts if isinstance(p, (list, tuple)) and len(p) >= 2]
                if len(verts) >= 3:
                    should_fill = bool(layer.get("fill", True))
                    ax.add_patch(
                        Polygon(
                            verts,
                            closed=True,
                            edgecolor=edge_color,
                            facecolor=fill_color if should_fill else "none",
                            alpha=min(alpha, 0.35) if should_fill else alpha,
                            linewidth=lw,
                            linestyle=ls,
                            label=label,
                        )
                    )

            elif ltype == "slope_field":
                expr = s._parse_expr(str(layer.get("expression", "0")), variables=("x", "y"))
                fn = pl.lambdify((x_sym, y_sym), expr, "numpy")
                dn = _safe_int(layer.get("density", 16), 16, 6, 30)
                X, Y = pl.np.meshgrid(pl.np.linspace(xmin, xmax, dn), pl.np.linspace(ymin, ymax, dn))
                S = s._as_grid(fn(X, Y), X.shape)
                U = pl.np.ones_like(S)
                V = pl.np.where(pl.np.isfinite(S), S, 0.0)
                norm = pl.np.maximum(pl.np.hypot(U, V), 1e-9)
                ax.quiver(X, Y, U / norm, V / norm, angles="xy", color=color, alpha=0.65, width=0.0025)

            elif ltype == "vector_field":
                ex = s._parse_expr(str(layer.get("x_expression", "0")), variables=("x", "y"))
                ey = s._parse_expr(str(layer.get("y_expression", "0")), variables=("x", "y"))
                fx, fy = pl.lambdify((x_sym, y_sym), ex, "numpy"), pl.lambdify((x_sym, y_sym), ey, "numpy")
                dn = _safe_int(layer.get("density", 14), 14, 6, 26)
                X, Y = pl.np.meshgrid(pl.np.linspace(xmin, xmax, dn), pl.np.linspace(ymin, ymax, dn))
                U, V = s._as_grid(fx(X, Y), X.shape), s._as_grid(fy(X, Y), X.shape)
                ax.quiver(X, Y, U, V, color=color, alpha=0.75)

            elif ltype == "text":
                tx, ty = _safe_float(layer.get("x", 0.0)), _safe_float(layer.get("y", 0.0))
                txt = str(layer.get("text", "")).strip()
                if txt:
                    arrow_to = layer.get("arrow_to")
                    if isinstance(arrow_to, (list, tuple)) and len(arrow_to) >= 2:
                        ax.annotate(
                            txt,
                            xy=(_safe_float(arrow_to[0]), _safe_float(arrow_to[1])),
                            xytext=(tx, ty),
                            arrowprops={"arrowstyle": "->", "color": color, "lw": 1.3},
                            fontsize=_safe_float(layer.get("fontsize", 10.0), 10.0),
                            color=color,
                            fontweight="bold",
                        )
                    else:
                        ax.text(tx, ty, txt, fontsize=_safe_float(layer.get("fontsize", 10.0), 10.0), color=color, fontweight="bold")

        ax.set_xlim(xmin, xmax)
        ax.set_ylim(ymin, ymax)
        if panel.get("equal_aspect"):
            ax.set_aspect("equal", adjustable="box")
        s._style_2d_axes(
            ax,
            title=str(panel.get("title", "")),
            xlabel=str(panel.get("xlabel", "x")),
            ylabel=str(panel.get("ylabel", "y")),
        )
        if has_legend:
            ax.legend(loc="best", frameon=True, fontsize=8.5)
