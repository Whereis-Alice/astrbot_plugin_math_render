"""Textbook-grade EE & Physics diagram engine (zero extra dependencies).

Supports 5 specialized STEM visualization modes on top of Matplotlib/NumPy:
- ``circuit``: Analog/DC/AC circuit schematics (R, C, L, V/I sources, GND,
  diodes/LED/Zener, switches, Op-Amp, BJT/MOSFET, meters, current arrows).
- ``bode_plot``: Log-frequency Bode magnitude (dB) and phase (deg) plots with
  automatic -3 dB cutoff detection.
- ``logic_circuit``: Digital logic gate schematics (AND, OR, NOT, NAND, NOR,
  XOR, XNOR, BUF, D/JK/SR flip-flops, MUX, IC blocks) with orthogonal wiring.
- ``timing_diagram``: WaveDrom-style multi-channel digital timing waveforms
  (0, 1, X, Z, bus data blocks, clock edges, period grid).
- ``physics``: University physics diagrams — mechanics (inclines, blocks,
  springs, pulleys, force vectors + decomposition), geometric optics (convex/
  concave lens auto ray-tracing via thin-lens equation), and electromagnetism
  (electric field lines + equipotentials, uniform B-field x/dot + trajectories).
"""

from __future__ import annotations

import math
from typing import Any


def _f(value: Any, default: float = 0.0) -> float:
    try:
        num = float(value)
        return num if math.isfinite(num) else default
    except (TypeError, ValueError):
        return default


def _pt(value: Any, nodes: dict[str, tuple[float, float]] | None = None) -> tuple[float, float]:
    if isinstance(value, str) and nodes and value in nodes:
        return nodes[value]
    if isinstance(value, (list, tuple)) and len(value) >= 2:
        return _f(value[0]), _f(value[1])
    if isinstance(value, dict) and "x" in value and "y" in value:
        return _f(value["x"]), _f(value["y"])
    raise ValueError(f"Invalid coordinate or unknown node: {value!r}")


class SciencePlotEngine:
    """Physics, Analog Electronics, and Digital Electronics diagram renderer."""

    def __init__(self, service: Any) -> None:
        self.service = service

    # ==================================================================
    # 1. Analog / DC / AC Circuit Schematic
    # ==================================================================
    def plot_circuit(self, spec: dict[str, Any]) -> Any:
        from matplotlib.patches import Arc, Circle, Polygon, Rectangle
        from . import plotting as pl

        s = self.service
        s._ensure_ready()
        if not isinstance(spec, dict):
            raise ValueError("circuit spec must be a JSON object.")

        cache_key = s._cache_key("circuit", spec)
        cached = s._cached_result(cache_key, str(spec.get("title") or "电路原理图"))
        if cached is not None:
            return cached

        raw_nodes = spec.get("nodes") or {}
        nodes: dict[str, tuple[float, float]] = {}
        explicit_node_labels: dict[str, str] = {}
        if isinstance(raw_nodes, dict):
            for name, coord in raw_nodes.items():
                if isinstance(coord, (list, tuple)) and len(coord) >= 2:
                    nodes[str(name)] = (_f(coord[0]), _f(coord[1]))
                    explicit_node_labels[str(name)] = str(name)
                elif isinstance(coord, dict) and ("x" in coord and "y" in coord):
                    nodes[str(name)] = (_f(coord["x"]), _f(coord["y"]))
                    explicit_node_labels[str(name)] = str(coord.get("label", name))
                elif isinstance(coord, dict) and isinstance(coord.get("pos"), (list, tuple)) and len(coord["pos"]) >= 2:
                    nodes[str(name)] = (_f(coord["pos"][0]), _f(coord["pos"][1]))
                    explicit_node_labels[str(name)] = str(coord.get("label", name))
        elif isinstance(raw_nodes, list):
            for item in raw_nodes:
                if not isinstance(item, dict):
                    continue
                nid = str(item.get("id", item.get("name", ""))).strip()
                if not nid:
                    continue
                if isinstance(item.get("pos"), (list, tuple)) and len(item["pos"]) >= 2:
                    nodes[nid] = (_f(item["pos"][0]), _f(item["pos"][1]))
                else:
                    nodes[nid] = (_f(item.get("x", 0)), _f(item.get("y", 0)))
                explicit_node_labels[nid] = str(item.get("label", nid))

        elements = list(spec.get("elements") or spec.get("components") or [])
        wires = list(spec.get("wires") or [])

        # Collect pin references from wires to infer vertical vs horizontal orientation for pos-placed parts.
        pin_refs: dict[str, set[str]] = {}
        for item in wires + [e for e in elements if isinstance(e, dict) and str(e.get("type", "")).lower() in {"wire", "line"}]:
            ends = item if isinstance(item, (list, tuple)) else [item.get("from", item.get("start")), item.get("to", item.get("end"))]
            for ref in ends:
                if isinstance(ref, str) and "." in ref:
                    cid, pname = ref.split(".", 1)
                    pin_refs.setdefault(cid, set()).add(pname.lower())

        # Pass 1: resolve pos-based components into (from, to) endpoints and register pin coordinates.
        resolved_elements: list[dict[str, Any]] = []
        wire_elements: list[dict[str, Any]] = []
        for raw_elem in elements[:80]:
            if not isinstance(raw_elem, dict):
                continue
            elem = dict(raw_elem)
            etype = str(elem.get("type", elem.get("kind", "wire"))).strip().lower()
            eid = str(elem.get("id", elem.get("name", ""))).strip()

            if etype in {"wire", "line"}:
                wire_elements.append(elem)
                continue

            if etype in {"gnd", "ground", "vcc", "vdd", "rail", "node", "dot", "junction", "terminal"}:
                pos_val = elem.get("at", elem.get("pos", elem.get("node")))
                if pos_val is not None:
                    px, py = _pt(pos_val, nodes)
                    if eid:
                        nodes[eid] = (px, py)
                        nodes[f"{eid}.top"] = (px, py)
                        nodes[f"{eid}.bottom"] = (px, py)
                        nodes[f"{eid}.in"] = (px, py)
                resolved_elements.append(elem)
                continue

            if etype in {"opamp", "op_amp", "amplifier"}:
                pos_val = elem.get("at", elem.get("pos", [0, 0]))
                px, py = _pt(pos_val, nodes)
                sc = max(_f(elem.get("scale", 1.0), 1.0), 0.5)
                flip = bool(elem.get("flip", False))
                y_plus = py - 0.35 * sc if not flip else py + 0.35 * sc
                y_minus = py + 0.35 * sc if not flip else py - 0.35 * sc
                if eid:
                    nodes[eid] = (px, py)
                    nodes[f"{eid}.plus"] = (px - 1.15 * sc, y_plus)
                    nodes[f"{eid}.pos"] = (px - 1.15 * sc, y_plus)
                    nodes[f"{eid}.minus"] = (px - 1.15 * sc, y_minus)
                    nodes[f"{eid}.neg"] = (px - 1.15 * sc, y_minus)
                    nodes[f"{eid}.out"] = (px + 1.25 * sc, py)
                resolved_elements.append(elem)
                continue

            if etype in {"npn", "pnp", "bjt", "nmos", "pmos", "mosfet"}:
                pos_val = elem.get("at", elem.get("pos", [0, 0]))
                px, py = _pt(pos_val, nodes)
                sc = max(_f(elem.get("scale", 1.0), 1.0), 0.5)
                if eid:
                    nodes[eid] = (px, py)
                    nodes[f"{eid}.b"] = (px - 0.85 * sc, py)
                    nodes[f"{eid}.g"] = (px - 0.85 * sc, py)
                    nodes[f"{eid}.c"] = (px + 0.32 * sc, py + 0.85 * sc)
                    nodes[f"{eid}.d"] = (px + 0.35 * sc, py + 0.85 * sc)
                    nodes[f"{eid}.e"] = (px + 0.32 * sc, py - 0.85 * sc)
                    nodes[f"{eid}.s"] = (px + 0.35 * sc, py - 0.85 * sc)
                resolved_elements.append(elem)
                continue

            # Two-terminal component: support center `pos` placement when `from`/`to` are absent.
            if elem.get("from") is None and elem.get("start") is None and (elem.get("pos") is not None or elem.get("at") is not None):
                cx, cy = _pt(elem.get("pos", elem.get("at")), nodes)
                orient = str(elem.get("orientation", elem.get("orient", ""))).strip().lower()
                refs = pin_refs.get(eid, set())
                if not orient:
                    if refs & {"top", "bottom", "pos", "neg"}:
                        orient = "vertical"
                    elif refs & {"left", "right"}:
                        orient = "horizontal"
                    elif etype in {"voltage_source", "dc_source", "v", "battery", "ac_source", "current_source", "i", "capacitor", "c"}:
                        orient = "vertical"
                    else:
                        orient = "horizontal"
                half_span = _f(elem.get("length", 1.4), 1.4) / 2.0
                if orient.startswith("v"):
                    p1 = (cx, cy - half_span)
                    p2 = (cx, cy + half_span)
                    elem["from"] = list(p1)
                    elem["to"] = list(p2)
                    if eid:
                        nodes[eid] = (cx, cy)
                        nodes[f"{eid}.bottom"] = p1
                        nodes[f"{eid}.neg"] = p1
                        nodes[f"{eid}.top"] = p2
                        nodes[f"{eid}.pos"] = p2
                        nodes[f"{eid}.in"] = p2
                        nodes[f"{eid}.out"] = p1
                else:
                    p1 = (cx - half_span, cy)
                    p2 = (cx + half_span, cy)
                    elem["from"] = list(p1)
                    elem["to"] = list(p2)
                    if eid:
                        nodes[eid] = (cx, cy)
                        nodes[f"{eid}.left"] = p1
                        nodes[f"{eid}.in"] = p1
                        nodes[f"{eid}.pos"] = p1
                        nodes[f"{eid}.right"] = p2
                        nodes[f"{eid}.out"] = p2
                        nodes[f"{eid}.neg"] = p2
            resolved_elements.append(elem)

        fig, ax = s._make_2d_figure()
        ax.set_aspect("equal", adjustable="box")
        ax.axis("off")

        xs_all: list[float] = [p[0] for p in nodes.values()]
        ys_all: list[float] = [p[1] for p in nodes.values()]

        def track(x: float, y: float) -> None:
            xs_all.append(x)
            ys_all.append(y)

        # Pass 2: Draw wires (both top-level `wires` and `type: "wire"` elements) with clean orthogonal routing.
        for w in wires[:80] + wire_elements[:80]:
            if isinstance(w, (list, tuple)) and len(w) == 2:
                src_ref, dst_ref = w[0], w[1]
                p1, p2 = _pt(src_ref, nodes), _pt(dst_ref, nodes)
                color = "#1e293b"
            elif isinstance(w, dict):
                src_ref, dst_ref = w.get("from", w.get("start")), w.get("to", w.get("end"))
                p1, p2 = _pt(src_ref, nodes), _pt(dst_ref, nodes)
                color = str(w.get("color", "#1e293b"))
            else:
                continue
            if abs(p1[0] - p2[0]) > 1e-4 and abs(p1[1] - p2[1]) > 1e-4:
                # Choose vertical-first when leaving a vertical pin (.top/.bottom/.pos/.neg),
                # otherwise horizontal-first, avoiding crossing through adjacent parts.
                src_s = str(src_ref).lower() if isinstance(src_ref, str) else ""
                if src_s.endswith((".bottom", ".neg", ".top")):
                    ax.plot([p1[0], p1[0], p2[0]], [p1[1], p2[1], p2[1]], color=color, linewidth=2.0, solid_capstyle="round", solid_joinstyle="round", zorder=2)
                else:
                    ax.plot([p1[0], p2[0], p2[0]], [p1[1], p1[1], p2[1]], color=color, linewidth=2.0, solid_capstyle="round", solid_joinstyle="round", zorder=2)
            else:
                ax.plot([p1[0], p2[0]], [p1[1], p2[1]], color=color, linewidth=2.0, solid_capstyle="round", zorder=2)
            track(p1[0], p1[1])
            track(p2[0], p2[1])

        elements = resolved_elements

        def draw_label_offset(
            mx: float,
            my: float,
            ux: float,
            uy: float,
            label: str,
            value: str,
            side: float = 1.0,
            dist: float = 0.42,
        ) -> None:
            text = f"{label}\n{value}".strip() if (label and value) else (label or value)
            if not text:
                return
            nx, ny = -uy * side, ux * side
            lx, ly = mx + nx * dist, my + ny * dist
            ax.text(
                lx,
                ly,
                text,
                ha="center",
                va="center",
                fontsize=9.5,
                fontweight="bold",
                color="#0f172a",
                bbox={"boxstyle": "round,pad=0.15", "facecolor": "white", "edgecolor": "none", "alpha": 0.75},
                zorder=8,
            )
            track(lx, ly)

        for elem in elements[:80]:
            if not isinstance(elem, dict):
                continue
            etype = str(elem.get("type", elem.get("kind", "wire"))).strip().lower()
            label = str(elem.get("label", elem.get("name", ""))).strip()
            value = str(elem.get("value", "")).strip()
            color = str(elem.get("color", "#1e293b")).strip() or "#1e293b"
            side = _f(elem.get("label_side", 1.0), 1.0)

            # Single-point elements
            if etype in {"gnd", "ground"}:
                x, y = _pt(elem.get("at", elem.get("pos", elem.get("node", [0, 0]))), nodes)
                ax.plot([x, x], [y, y - 0.35], color=color, linewidth=2.0, zorder=3)
                ax.plot([x - 0.32, x + 0.32], [y - 0.35, y - 0.35], color=color, linewidth=2.2, zorder=3)
                ax.plot([x - 0.21, x + 0.21], [y - 0.48, y - 0.48], color=color, linewidth=1.9, zorder=3)
                ax.plot([x - 0.10, x + 0.10], [y - 0.60, y - 0.60], color=color, linewidth=1.6, zorder=3)
                track(x - 0.35, y - 0.65)
                track(x + 0.35, y)
                continue

            if etype in {"vcc", "vdd", "rail"}:
                x, y = _pt(elem.get("at", elem.get("pos", elem.get("node", [0, 0]))), nodes)
                ax.plot([x, x], [y, y + 0.35], color=color, linewidth=2.0, zorder=3)
                ax.plot([x - 0.28, x + 0.28], [y + 0.35, y + 0.35], color=color, linewidth=2.4, zorder=3)
                ax.text(x, y + 0.56, label or value or "VCC", ha="center", va="bottom", fontsize=9.5, fontweight="bold", color="#dc2626")
                track(x, y + 0.75)
                continue

            if etype in {"node", "dot", "junction", "terminal"}:
                x, y = _pt(elem.get("at", elem.get("pos", elem.get("node", [0, 0]))), nodes)
                is_open = etype == "terminal"
                ax.scatter([x], [y], s=44, facecolor="white" if is_open else color, edgecolor=color, linewidth=1.8, zorder=6)
                if label or value:
                    ax.text(x, y + 0.25, label or value, ha="center", va="bottom", fontsize=9.5, fontweight="bold", color="#2563eb")
                track(x, y)
                continue

            if etype in {"opamp", "op_amp", "amplifier"}:
                x, y = _pt(elem.get("at", elem.get("pos", [0, 0])), nodes)
                sc = max(_f(elem.get("scale", 1.0), 1.0), 0.5)
                flip = bool(elem.get("flip", False))
                poly = Polygon(
                    [[x - 0.75 * sc, y - 0.75 * sc], [x - 0.75 * sc, y + 0.75 * sc], [x + 0.85 * sc, y]],
                    closed=True,
                    facecolor="#eff6ff",
                    edgecolor="#1d4ed8",
                    linewidth=2.2,
                    zorder=4,
                )
                ax.add_patch(poly)
                y_plus = y - 0.35 * sc if not flip else y + 0.35 * sc
                y_minus = y + 0.35 * sc if not flip else y - 0.35 * sc
                ax.text(x - 0.52 * sc, y_plus, "+", ha="center", va="center", fontsize=12, fontweight="bold", color="#dc2626", zorder=5)
                ax.text(x - 0.52 * sc, y_minus, "−", ha="center", va="center", fontsize=12, fontweight="bold", color="#2563eb", zorder=5)
                # Leads
                ax.plot([x - 1.15 * sc, x - 0.75 * sc], [y_plus, y_plus], color=color, linewidth=2.0)
                ax.plot([x - 1.15 * sc, x - 0.75 * sc], [y_minus, y_minus], color=color, linewidth=2.0)
                ax.plot([x + 0.85 * sc, x + 1.25 * sc], [y, y], color=color, linewidth=2.0)
                if label or value:
                    ax.text(x - 0.05 * sc, y, label or value, ha="center", va="center", fontsize=9, fontweight="bold", color="#1e3a8a", zorder=5)
                track(x - 1.2 * sc, y - 0.85 * sc)
                track(x + 1.3 * sc, y + 0.85 * sc)
                continue

            if etype in {"npn", "pnp", "bjt", "nmos", "pmos", "mosfet"}:
                x, y = _pt(elem.get("at", elem.get("pos", [0, 0])), nodes)
                sc = max(_f(elem.get("scale", 1.0), 1.0), 0.5)
                circ = Circle((x, y), 0.55 * sc, facecolor="#f8fafc", edgecolor="#334155", linewidth=1.6, zorder=3)
                ax.add_patch(circ)
                if etype in {"nmos", "pmos", "mosfet"}:
                    ax.plot([x - 0.85 * sc, x - 0.25 * sc], [y, y], color=color, linewidth=2.0, zorder=4)
                    ax.plot([x - 0.25 * sc, x - 0.25 * sc], [y - 0.32 * sc, y + 0.32 * sc], color=color, linewidth=2.2, zorder=4)
                    ax.plot([x - 0.12 * sc, x - 0.12 * sc], [y - 0.35 * sc, y + 0.35 * sc], color=color, linewidth=2.2, linestyle="--", zorder=4)
                    ax.plot([x - 0.12 * sc, x + 0.35 * sc, x + 0.35 * sc], [y + 0.25 * sc, y + 0.25 * sc, y + 0.85 * sc], color=color, linewidth=2.0, zorder=4)
                    ax.plot([x - 0.12 * sc, x + 0.35 * sc, x + 0.35 * sc], [y - 0.25 * sc, y - 0.25 * sc, y - 0.85 * sc], color=color, linewidth=2.0, zorder=4)
                else:
                    ax.plot([x - 0.85 * sc, x - 0.20 * sc], [y, y], color=color, linewidth=2.0, zorder=4)
                    ax.plot([x - 0.20 * sc, x - 0.20 * sc], [y - 0.34 * sc, y + 0.34 * sc], color=color, linewidth=2.6, zorder=4)
                    ax.plot([x - 0.20 * sc, x + 0.32 * sc, x + 0.32 * sc], [y + 0.14 * sc, y + 0.42 * sc, y + 0.85 * sc], color=color, linewidth=2.0, zorder=4)
                    ax.plot([x - 0.20 * sc, x + 0.32 * sc, x + 0.32 * sc], [y - 0.14 * sc, y - 0.42 * sc, y - 0.85 * sc], color=color, linewidth=2.0, zorder=4)
                    # Emitter arrow
                    if etype == "pnp":
                        ax.annotate("", xy=(x - 0.18 * sc, y - 0.15 * sc), xytext=(x + 0.26 * sc, y - 0.38 * sc), arrowprops={"arrowstyle": "->", "color": "#dc2626", "lw": 1.8}, zorder=5)
                    else:
                        ax.annotate("", xy=(x + 0.30 * sc, y - 0.40 * sc), xytext=(x - 0.14 * sc, y - 0.17 * sc), arrowprops={"arrowstyle": "->", "color": "#dc2626", "lw": 1.8}, zorder=5)
                if label or value:
                    ax.text(x + 0.72 * sc, y, f"{label} {value}".strip(), ha="left", va="center", fontsize=9.5, fontweight="bold", color="#0f172a")
                track(x - 0.9 * sc, y - 0.9 * sc)
                track(x + 1.1 * sc, y + 0.9 * sc)
                continue

            # Two-terminal elements
            p1 = _pt(elem.get("from", elem.get("start")), nodes)
            p2 = _pt(elem.get("to", elem.get("end")), nodes)
            x1, y1 = p1
            x2, y2 = p2
            track(x1, y1)
            track(x2, y2)
            dx, dy = x2 - x1, y2 - y1
            length = math.hypot(dx, dy)
            if length < 1e-6:
                continue
            ux, uy = dx / length, dy / length
            nx, ny = -uy, ux
            mx, my = 0.5 * (x1 + x2), 0.5 * (y1 + y2)

            if etype in {"wire", "line"}:
                ax.plot([x1, x2], [y1, y2], color=color, linewidth=2.0, solid_capstyle="round", zorder=2)
                if label or value:
                    draw_label_offset(mx, my, ux, uy, label, value, side=side, dist=0.28)
                continue

            if etype in {"current_arrow", "arrow"}:
                ax.annotate(
                    "",
                    xy=(mx + ux * 0.32, my + uy * 0.32),
                    xytext=(mx - ux * 0.32, my - uy * 0.32),
                    arrowprops={"arrowstyle": "->", "color": "#dc2626", "lw": 2.0},
                    zorder=6,
                )
                draw_label_offset(mx, my, ux, uy, label, value, side=side, dist=0.32)
                continue

            body_len = min(length * 0.55, 1.15)
            half_b = body_len / 2.0
            s_x, s_y = mx - ux * half_b, my - uy * half_b
            e_x, e_y = mx + ux * half_b, my + uy * half_b

            # Leads from terminals to component body
            ax.plot([x1, s_x], [y1, s_y], color=color, linewidth=2.0, zorder=2)
            ax.plot([e_x, x2], [e_y, y2], color=color, linewidth=2.0, zorder=2)

            if etype in {"resistor", "r"}:
                n_peaks = 6
                amp = 0.18
                pts_x = [s_x]
                pts_y = [s_y]
                for i in range(n_peaks):
                    frac = (i + 0.5) / n_peaks
                    sign = 1.0 if i % 2 == 0 else -1.0
                    px = s_x + ux * (body_len * frac) + nx * (amp * sign)
                    py = s_y + uy * (body_len * frac) + ny * (amp * sign)
                    pts_x.append(px)
                    pts_y.append(py)
                pts_x.append(e_x)
                pts_y.append(e_y)
                ax.plot(pts_x, pts_y, color="#2563eb", linewidth=2.2, solid_joinstyle="round", zorder=4)
                draw_label_offset(mx, my, ux, uy, label, value, side=side, dist=0.42)

            elif etype in {"capacitor", "c"}:
                gap = 0.14
                plate = 0.30
                c1x, c1y = mx - ux * (gap / 2), my - uy * (gap / 2)
                c2x, c2y = mx + ux * (gap / 2), my + uy * (gap / 2)
                ax.plot([s_x, c1x], [s_y, c1y], color=color, linewidth=2.0, zorder=2)
                ax.plot([c2x, e_x], [c2y, e_y], color=color, linewidth=2.0, zorder=2)
                ax.plot([c1x - nx * plate, c1x + nx * plate], [c1y - ny * plate, c1y + ny * plate], color="#0891b2", linewidth=2.6, zorder=4)
                ax.plot([c2x - nx * plate, c2x + nx * plate], [c2y - ny * plate, c2y + ny * plate], color="#0891b2", linewidth=2.6, zorder=4)
                draw_label_offset(mx, my, ux, uy, label, value, side=side, dist=0.48)

            elif etype in {"inductor", "l"}:
                n_loops = 4
                r_loop = body_len / (2.0 * n_loops)
                angle_deg = math.degrees(math.atan2(uy, ux))
                for i in range(n_loops):
                    cx = s_x + ux * (r_loop * (2 * i + 1))
                    cy = s_y + uy * (r_loop * (2 * i + 1))
                    arc = Arc((cx, cy), 2 * r_loop, 2 * r_loop, angle=angle_deg, theta1=0, theta2=180, color="#7c3aed", linewidth=2.2, zorder=4)
                    ax.add_patch(arc)
                draw_label_offset(mx, my, ux, uy, label, value, side=side, dist=0.45)

            elif etype in {"voltage_source", "dc_source", "v", "battery", "ac_source", "current_source", "i", "ammeter", "voltmeter"}:
                rad = min(half_b, 0.36)
                ax.plot([s_x, mx - ux * rad], [s_y, my - uy * rad], color=color, linewidth=2.0, zorder=2)
                ax.plot([mx + ux * rad, e_x], [my + uy * rad, e_y], color=color, linewidth=2.0, zorder=2)
                circ = Circle((mx, my), rad, facecolor="#fffbeb" if etype in {"voltage_source", "dc_source", "v", "battery", "ac_source"} else "#f0fdf4", edgecolor="#d97706" if "source" in etype or etype in {"v", "battery", "i"} else "#15803d", linewidth=2.2, zorder=4)
                ax.add_patch(circ)
                if etype in {"voltage_source", "dc_source", "v", "battery"}:
                    ax.text(mx + ux * rad * 0.45, my + uy * rad * 0.45, "+", ha="center", va="center", fontsize=11, fontweight="bold", color="#dc2626", zorder=5)
                    ax.text(mx - ux * rad * 0.45, my - uy * rad * 0.45, "−", ha="center", va="center", fontsize=11, fontweight="bold", color="#2563eb", zorder=5)
                elif etype == "ac_source":
                    ts = pl.np.linspace(-rad * 0.55, rad * 0.55, 40)
                    ws = 0.12 * pl.np.sin(ts * math.pi / (rad * 0.55))
                    ax.plot(mx + ux * ts + nx * ws, my + uy * ts + ny * ws, color="#d97706", linewidth=1.8, zorder=5)
                elif etype in {"current_source", "i"}:
                    ax.annotate("", xy=(mx + ux * rad * 0.6, my + uy * rad * 0.6), xytext=(mx - ux * rad * 0.6, my - uy * rad * 0.6), arrowprops={"arrowstyle": "->", "color": "#15803d", "lw": 2.0}, zorder=5)
                elif etype == "ammeter":
                    ax.text(mx, my, "A", ha="center", va="center", fontsize=11, fontweight="bold", color="#15803d", zorder=5)
                elif etype == "voltmeter":
                    ax.text(mx, my, "V", ha="center", va="center", fontsize=11, fontweight="bold", color="#15803d", zorder=5)
                draw_label_offset(mx, my, ux, uy, label, value, side=side, dist=rad + 0.34)

            elif etype in {"diode", "d", "led", "zener"}:
                sz = 0.24
                ax.plot([s_x, mx - ux * sz], [s_y, my - uy * sz], color=color, linewidth=2.0, zorder=2)
                ax.plot([mx + ux * sz, e_x], [my + uy * sz, e_y], color=color, linewidth=2.0, zorder=2)
                tri = Polygon(
                    [
                        [mx - ux * sz + nx * sz, my - uy * sz + ny * sz],
                        [mx - ux * sz - nx * sz, my - uy * sz - ny * sz],
                        [mx + ux * sz, my + uy * sz],
                    ],
                    closed=True,
                    facecolor="#fee2e2",
                    edgecolor="#dc2626",
                    linewidth=2.0,
                    zorder=4,
                )
                ax.add_patch(tri)
                ax.plot(
                    [mx + ux * sz - nx * sz, mx + ux * sz + nx * sz],
                    [my + uy * sz - ny * sz, my + uy * sz + ny * sz],
                    color="#dc2626",
                    linewidth=2.4,
                    zorder=5,
                )
                if etype == "led":
                    for shift in (-0.08, 0.10):
                        bx = mx + ux * shift + nx * 0.26
                        by = my + uy * shift + ny * 0.26
                        ax.annotate("", xy=(bx + nx * 0.28 + ux * 0.12, by + ny * 0.28 + uy * 0.12), xytext=(bx, by), arrowprops={"arrowstyle": "->", "color": "#f59e0b", "lw": 1.5}, zorder=6)
                draw_label_offset(mx, my, ux, uy, label, value, side=side, dist=0.45)

            elif etype in {"switch", "sw"}:
                ax.scatter([s_x, e_x], [s_y, e_y], s=28, facecolor="white", edgecolor=color, linewidth=1.8, zorder=5)
                closed = bool(elem.get("closed", False))
                tip_x = e_x if closed else (e_x + nx * 0.32)
                tip_y = e_y if closed else (e_y + ny * 0.32)
                ax.plot([s_x, tip_x], [s_y, tip_y], color="#dc2626", linewidth=2.2, zorder=4)
                draw_label_offset(mx, my, ux, uy, label, value, side=side, dist=0.45)

            else:
                # Generic labeled 2-terminal block
                rect_pts = [
                    [s_x + nx * 0.22, s_y + ny * 0.22],
                    [e_x + nx * 0.22, e_y + ny * 0.22],
                    [e_x - nx * 0.22, e_y - ny * 0.22],
                    [s_x - nx * 0.22, s_y - ny * 0.22],
                ]
                ax.add_patch(Polygon(rect_pts, closed=True, facecolor="#f1f5f9", edgecolor=color, linewidth=2.0, zorder=4))
                draw_label_offset(mx, my, ux, uy, label or etype, value, side=side, dist=0.44)

        # Draw junction dots for explicitly declared nodes only (not auto-generated pin aliases)
        if spec.get("show_node_labels", True):
            for nname, display_lbl in explicit_node_labels.items():
                if not nname.startswith("_") and nname in nodes:
                    nx0, ny0 = nodes[nname]
                    ax.scatter([nx0], [ny0], s=30, color="#334155", zorder=5)
                    ax.text(nx0 + 0.14, ny0 + 0.14, display_lbl, fontsize=9.0, fontweight="bold", color="#334155", zorder=7)

        if xs_all and ys_all:
            pad = 1.0
            ax.set_xlim(min(xs_all) - pad, max(xs_all) + pad)
            ax.set_ylim(min(ys_all) - pad, max(ys_all) + pad)
        ax.set_title(str(spec.get("title") or "电路原理图"), fontsize=13, fontweight="bold", pad=12)
        path = s._save_figure(fig, cache_key)
        return pl.PlotResult(path=path, description=str(spec.get("title") or "电路原理图"))

    # ==================================================================
    # 2. Analog Electronics Bode Plot (Magnitude dB + Phase deg)
    # ==================================================================
    def plot_bode(self, spec: dict[str, Any]) -> Any:
        from . import plotting as pl

        s = self.service
        s._ensure_ready()
        cache_key = s._cache_key("bode_plot", spec)
        cached = s._cached_result(cache_key, str(spec.get("title") or "波特图 (Bode Plot)"))
        if cached is not None:
            return cached

        freq_unit = str(spec.get("freq_unit", "hz")).strip().lower()
        fr = spec.get("freq_range") or [1.0, 1e6]
        if isinstance(fr, str):
            f_min, f_max = s._parse_range(fr, "1,1000000")
        else:
            f_min, f_max = max(_f(fr[0], 1.0), 1e-4), max(_f(fr[1], 1e6), 1.0)
        if f_max <= f_min:
            f_max = f_min * 1e4

        freqs = pl.np.logspace(math.log10(f_min), math.log10(f_max), 800)
        omegas = 2.0 * math.pi * freqs if freq_unit == "hz" else freqs
        jw = 1j * omegas

        expr_raw = str(spec.get("expression", spec.get("transfer_function", ""))).strip()
        if expr_raw:
            cleaned = s._strip_equation_lhs(expr_raw, ("H(s)", "H(jw)", "H(w)", "H"))
            if "s" in cleaned and "w" not in cleaned:
                sym = pl.symbols("s")
                h_expr = s._parse_expr(cleaned, variables=("s",))
                h_fn = pl.lambdify(sym, h_expr, "numpy")
                H = pl.np.asarray(h_fn(jw), dtype=complex)
            else:
                sym = pl.symbols("w")
                h_expr = s._parse_expr(cleaned, variables=("w",))
                h_fn = pl.lambdify(sym, h_expr, "numpy")
                H = pl.np.asarray(h_fn(omegas), dtype=complex)
            if H.shape == ():
                H = pl.np.full_like(jw, H, dtype=complex)
        else:
            num = [_f(c) for c in (spec.get("num") or [1.0])]
            den = [_f(c) for c in (spec.get("den") or [1e-3, 1.0])]
            H = pl.np.polyval(num, jw) / pl.np.polyval(den, jw)

        mag_db = 20.0 * pl.np.log10(pl.np.maximum(pl.np.abs(H), 1e-15))
        phase_deg = pl.np.degrees(pl.np.unwrap(pl.np.angle(H)))

        dpi = s._bounded_int("plot_dpi", 140, 72, 320)
        fig, (ax_m, ax_p) = pl.plt.subplots(2, 1, sharex=True, figsize=(10.0, 6.8), dpi=dpi, constrained_layout=True)

        ax_m.semilogx(freqs, mag_db, color="#2563eb", linewidth=2.2, label="幅频特性 |H(jω)|")
        ax_m.grid(True, which="both", linestyle="--", alpha=0.35)
        ax_m.set_ylabel("幅值 (dB)", fontsize=11)

        # Auto-detect -3 dB cutoff relative to peak passband gain
        peak_db = float(pl.np.max(mag_db))
        target_db = peak_db - 3.0
        cross_idx = pl.np.where(pl.np.diff(pl.np.sign(mag_db - target_db)))[0]
        ax_m.axhline(target_db, color="#ef4444", linestyle=":", linewidth=1.2, alpha=0.8, label=f"-3 dB 线 ({target_db:.1f} dB)")
        for ci in cross_idx[:3]:
            fc = float(freqs[ci])
            ax_m.axvline(fc, color="#ef4444", linestyle="--", linewidth=1.1, alpha=0.7)
            ax_p.axvline(fc, color="#ef4444", linestyle="--", linewidth=1.1, alpha=0.7)
            unit_lbl = "Hz" if freq_unit == "hz" else "rad/s"
            ax_m.annotate(
                f"fc ≈ {fc:.3g} {unit_lbl}",
                xy=(fc, target_db),
                xytext=(8, -18),
                textcoords="offset points",
                fontsize=9,
                fontweight="bold",
                color="#dc2626",
            )
        ax_m.legend(loc="best", frameon=True)

        ax_p.semilogx(freqs, phase_deg, color="#7c3aed", linewidth=2.2, label="相频特性 ∠H(jω)")
        ax_p.grid(True, which="both", linestyle="--", alpha=0.35)
        ax_p.set_ylabel("相位 (°)", fontsize=11)
        ax_p.set_xlabel("频率 f (Hz)" if freq_unit == "hz" else "角频率 ω (rad/s)", fontsize=11)
        ax_p.legend(loc="best", frameon=True)

        fig.suptitle(str(spec.get("title") or "波特图 (Bode Plot)"), fontsize=13, fontweight="bold")
        path = s._save_figure(fig, cache_key)
        return pl.PlotResult(path=path, description=str(spec.get("title") or "波特图"))

    # ==================================================================
    # 3. Digital Electronics Logic Gate Circuit
    # ==================================================================
    def plot_logic_circuit(self, spec: dict[str, Any]) -> Any:
        from matplotlib.patches import Circle, FancyBboxPatch, PathPatch
        from matplotlib.path import Path as MplPath
        from . import plotting as pl

        s = self.service
        s._ensure_ready()
        cache_key = s._cache_key("logic_circuit", spec)
        cached = s._cached_result(cache_key, str(spec.get("title") or "数字逻辑电路图"))
        if cached is not None:
            return cached

        fig, ax = s._make_2d_figure()
        ax.set_aspect("equal", adjustable="box")
        ax.axis("off")

        pins: dict[str, tuple[float, float]] = {}
        xs_all: list[float] = []
        ys_all: list[float] = []

        def track(x: float, y: float) -> None:
            xs_all.append(x)
            ys_all.append(y)

        # Merge top-level `ports` (with type: input|output) into inputs/outputs
        input_items = list(spec.get("inputs") or [])
        output_items = list(spec.get("outputs") or [])
        for port in spec.get("ports") or []:
            if not isinstance(port, dict):
                continue
            ptype = str(port.get("type", port.get("dir", "input"))).strip().lower()
            if ptype in {"out", "output"}:
                output_items.append(port)
            else:
                input_items.append(port)

        # Auto-infer undeclared input/output terminals referenced in `wires`
        gates_list = [g for g in (spec.get("gates") or []) if isinstance(g, dict)]
        gate_ids = {str(g.get("id", g.get("name", f"G{i + 1}"))) for i, g in enumerate(gates_list)}
        gate_ys = {
            str(g.get("id", g.get("name", f"G{i + 1}"))): _f((g.get("pos") or [0, g.get("y", i * 2.0)])[1])
            for i, g in enumerate(gates_list)
        }
        gate_xs = [_f((g.get("pos") or [g.get("x", 3.5), 0])[0]) for g in gates_list]
        min_gx = min(gate_xs) if gate_xs else 3.5
        max_gx = max(gate_xs) if gate_xs else 3.5

        declared_names: set[str] = set()
        for item in input_items + output_items:
            if isinstance(item, str):
                declared_names.add(item)
            elif isinstance(item, dict):
                for key in ("id", "name", "label"):
                    if item.get(key):
                        declared_names.add(str(item[key]))

        inferred_in: dict[str, list[float]] = {}
        inferred_out: dict[str, list[float]] = {}
        for w in spec.get("wires") or []:
            if isinstance(w, (list, tuple)) and len(w) == 2:
                src, dst = w[0], w[1]
            elif isinstance(w, dict):
                src, dst = w.get("from", w.get("start")), w.get("to", w.get("end"))
            else:
                continue
            if isinstance(src, str) and "." not in src and src not in gate_ids and src not in declared_names:
                dst_gid = dst.split(".", 1)[0] if isinstance(dst, str) else ""
                inferred_in.setdefault(src, []).append(gate_ys.get(dst_gid, 0.0))
            if isinstance(dst, str) and "." not in dst and dst not in gate_ids and dst not in declared_names:
                src_gid = src.split(".", 1)[0] if isinstance(src, str) else ""
                inferred_out.setdefault(dst, []).append(gate_ys.get(src_gid, 0.0))

        if inferred_in:
            in_names = list(inferred_in.keys())
            avg_y = sum(gate_ys.values()) / max(len(gate_ys), 1) if gate_ys else 1.0
            span = max(1.4 * (len(in_names) - 1), 0.0)
            for idx, nm in enumerate(in_names):
                iy = avg_y + span / 2.0 - idx * 1.4
                input_items.append({"name": nm, "pos": [min_gx - 3.0, iy]})
                declared_names.add(nm)

        if inferred_out:
            for nm, ys_ref in inferred_out.items():
                oy = sum(ys_ref) / len(ys_ref) if ys_ref else 0.0
                output_items.append({"name": nm, "pos": [max_gx + 3.0, oy]})
                declared_names.add(nm)

        # Inputs
        for idx, inp in enumerate(input_items):
            if isinstance(inp, str):
                pid, name, x, y = inp, inp, 0.0, float(len(input_items) - idx) * 1.4
            else:
                pid = str(inp.get("id", inp.get("name", f"IN{idx}")))
                name = str(inp.get("label", inp.get("name", pid)))
                pos = inp.get("pos") or [inp.get("x", 0.0), inp.get("y", idx * 1.4)]
                x, y = _f(pos[0]), _f(pos[1])
            pins[pid] = (x + 0.35, y)
            pins[name] = (x + 0.35, y)
            ax.text(x, y, name, ha="right", va="center", fontsize=11, fontweight="bold", color="#0f172a")
            ax.plot([x + 0.08, x + 0.35], [y, y], color="#1e293b", linewidth=2.0)
            ax.scatter([x + 0.08], [y], s=32, facecolor="white", edgecolor="#2563eb", linewidth=1.8, zorder=5)
            track(x - 0.4, y)
            track(x + 0.4, y)

        # Outputs
        for idx, out in enumerate(output_items):
            if isinstance(out, str):
                pid, name, x, y = out, out, 9.0, float(idx) * 1.4
            else:
                pid = str(out.get("id", out.get("name", f"OUT{idx}")))
                name = str(out.get("label", out.get("name", pid)))
                pos = out.get("pos") or [out.get("x", 9.0), out.get("y", idx * 1.4)]
                x, y = _f(pos[0]), _f(pos[1])
            pins[pid] = (x - 0.35, y)
            pins[name] = (x - 0.35, y)
            ax.text(x, y, name, ha="left", va="center", fontsize=11, fontweight="bold", color="#dc2626")
            ax.plot([x - 0.35, x - 0.08], [y, y], color="#1e293b", linewidth=2.0)
            ax.scatter([x - 0.08], [y], s=32, facecolor="white", edgecolor="#dc2626", linewidth=1.8, zorder=5)
            track(x - 0.4, y)
            track(x + 0.5, y)

        auto_wires: list[list[str]] = []

        # Gates & Flip-Flops
        for idx, g in enumerate(spec.get("gates") or []):
            if not isinstance(g, dict):
                continue
            gid = str(g.get("id", g.get("name", f"G{idx + 1}")))
            gtype = str(g.get("type", "AND")).strip().upper()
            pos = g.get("pos") or [g.get("x", 3.5), g.get("y", idx * 2.0)]
            gx, gy = _f(pos[0]), _f(pos[1])
            raw_inputs = g.get("inputs")
            if isinstance(raw_inputs, list):
                n_in = max(len(raw_inputs), 1)
                for in_idx, src_ref in enumerate(raw_inputs):
                    if isinstance(src_ref, str) and src_ref.strip():
                        auto_wires.append([src_ref.strip(), f"{gid}.in{in_idx + 1}"])
            elif raw_inputs is not None:
                n_in = max(int(raw_inputs), 1)
            else:
                n_in = 1 if gtype in {"NOT", "BUF"} else 2

            raw_outputs = g.get("outputs")
            if isinstance(raw_outputs, list):
                for dst_ref in raw_outputs:
                    if isinstance(dst_ref, str) and dst_ref.strip():
                        auto_wires.append([f"{gid}.out", dst_ref.strip()])

            label = str(g.get("label", "")).strip()

            if gtype in {"DFF", "JKFF", "SRFF", "TFF", "MUX", "BOX"}:
                w, h = 1.6, max(1.6, 0.55 * n_in + 0.5)
                box = FancyBboxPatch(
                    (gx - w / 2, gy - h / 2),
                    w,
                    h,
                    boxstyle="round,pad=0.06,rounding_size=0.12",
                    facecolor="#eff6ff",
                    edgecolor="#1d4ed8",
                    linewidth=2.0,
                    zorder=4,
                )
                ax.add_patch(box)
                ax.text(gx, gy + h * 0.28, label or gtype, ha="center", va="center", fontsize=10, fontweight="bold", color="#1e3a8a", zorder=5)
                in_names = g.get("in_pins") or (["D", "CLK"] if gtype == "DFF" else ["J", "CLK", "K"] if gtype == "JKFF" else ["S", "CLK", "R"] if gtype == "SRFF" else [f"in{i + 1}" for i in range(n_in)])
                out_names = g.get("out_pins") or (["Q", "Q̄"] if gtype.endswith("FF") else ["out"])
                for i, pn in enumerate(in_names):
                    py = gy + h * 0.25 - i * (h * 0.5 / max(len(in_names) - 1, 1)) if len(in_names) > 1 else gy
                    ax.plot([gx - w / 2 - 0.3, gx - w / 2], [py, py], color="#1e293b", linewidth=1.9)
                    ax.text(gx - w / 2 + 0.1, py, pn, ha="left", va="center", fontsize=8.5, fontweight="bold", color="#334155", zorder=5)
                    pins[f"{gid}.{pn}"] = (gx - w / 2 - 0.3, py)
                    pins[f"{gid}.in{i + 1}"] = (gx - w / 2 - 0.3, py)
                for i, pn in enumerate(out_names):
                    py = gy + h * 0.22 - i * (h * 0.44 / max(len(out_names) - 1, 1)) if len(out_names) > 1 else gy
                    ax.plot([gx + w / 2, gx + w / 2 + 0.3], [py, py], color="#1e293b", linewidth=1.9)
                    ax.text(gx + w / 2 - 0.1, py, pn, ha="right", va="center", fontsize=8.5, fontweight="bold", color="#334155", zorder=5)
                    pins[f"{gid}.{pn}"] = (gx + w / 2 + 0.3, py)
                    if i == 0:
                        pins[f"{gid}.out"] = (gx + w / 2 + 0.3, py)
                        pins[gid] = (gx + w / 2 + 0.3, py)
                track(gx - w, gy - h)
                track(gx + w, gy + h)
                continue

            # Standard combinational gates
            w, h = 1.35, 1.0
            has_bubble = gtype in {"NOT", "NAND", "NOR", "XNOR"}
            base_type = {"NAND": "AND", "NOR": "OR", "XNOR": "XOR", "NOT": "BUF"}.get(gtype, gtype)
            left_x, right_x = gx - w / 2, gx + w / 2
            top_y, bot_y = gy + h / 2, gy - h / 2

            if base_type == "BUF":
                verts = [(left_x, top_y), (left_x, bot_y), (right_x - 0.12, gy), (left_x, top_y)]
                codes = [MplPath.MOVETO, MplPath.LINETO, MplPath.LINETO, MplPath.CLOSEPOLY]
                ax.add_patch(PathPatch(MplPath(verts, codes), facecolor="#f0fdf4", edgecolor="#15803d", linewidth=2.1, zorder=4))
            elif base_type == "AND":
                mid_x = gx + 0.05
                # For cubic Bezier with equal horizontal control points, apex at t=0.5 is mid_x + 0.75*(ctrl_x - mid_x).
                ctrl_x = mid_x + (right_x - mid_x) / 0.75
                verts = [
                    (left_x, bot_y),
                    (mid_x, bot_y),
                    (ctrl_x, bot_y),
                    (ctrl_x, top_y),
                    (mid_x, top_y),
                    (left_x, top_y),
                    (left_x, bot_y),
                ]
                codes = [MplPath.MOVETO, MplPath.LINETO, MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4, MplPath.LINETO, MplPath.CLOSEPOLY]
                ax.add_patch(PathPatch(MplPath(verts, codes), facecolor="#eff6ff", edgecolor="#2563eb", linewidth=2.1, zorder=4))
            else:
                # OR / XOR curved shape
                verts = [
                    (left_x, bot_y),
                    (gx + 0.15, bot_y),
                    (right_x, gy),
                    (gx + 0.15, top_y),
                    (left_x, top_y),
                    (left_x + 0.32, gy),
                    (left_x, bot_y),
                ]
                codes = [MplPath.MOVETO, MplPath.CURVE3, MplPath.CURVE3, MplPath.CURVE3, MplPath.CURVE3, MplPath.CURVE3, MplPath.CURVE3]
                ax.add_patch(PathPatch(MplPath(verts, codes), facecolor="#fefce8", edgecolor="#ca8a04", linewidth=2.1, zorder=4))
                if base_type == "XOR":
                    xv = [(left_x - 0.16, bot_y), (left_x + 0.16, gy), (left_x - 0.16, top_y)]
                    xc = [MplPath.MOVETO, MplPath.CURVE3, MplPath.CURVE3]
                    ax.add_patch(PathPatch(MplPath(xv, xc), facecolor="none", edgecolor="#ca8a04", linewidth=2.0, zorder=4))

            out_x = right_x
            if has_bubble:
                bub_x = (right_x - 0.02) if base_type == "BUF" else (right_x + 0.10)
                ax.add_patch(Circle((bub_x, gy), 0.11, facecolor="white", edgecolor="#dc2626", linewidth=2.0, zorder=5))
                out_x = bub_x + 0.11

            ax.text(gx - 0.06, gy, label or gtype, ha="center", va="center", fontsize=8.5, fontweight="bold", color="#0f172a", zorder=6)

            # Input pins
            in_anchor_x = left_x - 0.32
            for i in range(n_in):
                py = gy if n_in == 1 else (gy + 0.28 - i * (0.56 / (n_in - 1)))
                ax.plot([in_anchor_x, left_x + (0.14 if base_type in {"OR", "XOR"} else 0.0)], [py, py], color="#1e293b", linewidth=1.9, zorder=3)
                pins[f"{gid}.in{i + 1}"] = (in_anchor_x, py)
            # Output pin (start slightly inside gate outline to avoid any sub-pixel gap)
            out_anchor_x = out_x + 0.32
            ax.plot([out_x - 0.03, out_anchor_x], [gy, gy], color="#1e293b", linewidth=1.9, zorder=3)
            pins[f"{gid}.out"] = (out_anchor_x, gy)
            pins[gid] = (out_anchor_x, gy)
            track(in_anchor_x - 0.2, bot_y - 0.3)
            track(out_anchor_x + 0.2, top_y + 0.3)

        # Orthogonal wires with staggered vertical trunks per source & fan-out junction dots
        all_wires = list(spec.get("wires") or []) + auto_wires
        parsed_wires: list[tuple[str, tuple[float, float], tuple[float, float], str]] = []
        src_counts: dict[str, int] = {}
        src_order: dict[str, int] = {}
        for w in all_wires:
            if isinstance(w, (list, tuple)) and len(w) == 2:
                src, dst = w[0], w[1]
                wcolor = "#1e293b"
            elif isinstance(w, dict):
                src, dst = w.get("from", w.get("start")), w.get("to", w.get("end"))
                wcolor = str(w.get("color", "#1e293b"))
            else:
                continue
            p1, p2 = _pt(src, pins), _pt(dst, pins)
            src_key = str(src)
            src_counts[src_key] = src_counts.get(src_key, 0) + 1
            if src_key not in src_order:
                src_order[src_key] = len(src_order)
            parsed_wires.append((src_key, p1, p2, wcolor))

        total_sources = max(len(src_order), 1)
        junction_drawn: set[str] = set()
        for src_key, p1, p2, wcolor in parsed_wires:
            if abs(p1[1] - p2[1]) < 1e-4:
                ax.plot([p1[0], p2[0]], [p1[1], p2[1]], color=wcolor, linewidth=1.9, zorder=2)
                continue
            idx = src_order[src_key]
            # Spread vertical trunks across [32%, 68%] of horizontal span so parallel signals never overlap
            frac = 0.5 if total_sources == 1 else (0.34 + 0.32 * (idx / (total_sources - 1)))
            mx = p1[0] + (p2[0] - p1[0]) * frac
            ax.plot([p1[0], mx, mx, p2[0]], [p1[1], p1[1], p2[1], p2[1]], color=wcolor, linewidth=1.9, zorder=2)
            if src_counts.get(src_key, 0) > 1 and src_key not in junction_drawn:
                ax.scatter([mx], [p1[1]], s=28, color=wcolor, zorder=5)
                junction_drawn.add(src_key)

        if xs_all and ys_all:
            pad = 0.9
            ax.set_xlim(min(xs_all) - pad, max(xs_all) + pad)
            ax.set_ylim(min(ys_all) - pad, max(ys_all) + pad)
        ax.set_title(str(spec.get("title") or "数字逻辑电路图"), fontsize=13, fontweight="bold", pad=12)
        path = s._save_figure(fig, cache_key)
        return pl.PlotResult(path=path, description=str(spec.get("title") or "数字逻辑电路图"))

    # ==================================================================
    # 4. Digital Electronics Timing Diagram (WaveDrom-style)
    # ==================================================================
    def plot_timing_diagram(self, spec: dict[str, Any]) -> Any:
        from matplotlib.patches import Polygon
        from . import plotting as pl

        s = self.service
        s._ensure_ready()
        signals = spec.get("signals") or []
        if not signals:
            raise ValueError("timing_diagram requires a non-empty `signals` list.")

        cache_key = s._cache_key("timing_diagram", spec)
        cached = s._cached_result(cache_key, str(spec.get("title") or "数字时序波形图"))
        if cached is not None:
            return cached

        n_sig = len(signals)
        dpi = s._bounded_int("plot_dpi", 140, 72, 320)
        fig, ax = pl.plt.subplots(figsize=(10.5, max(3.6, 1.15 * n_sig + 1.4)), dpi=dpi, constrained_layout=True)

        max_len = 1
        parsed_sigs = []
        for sig in signals[:12]:
            name = str(sig.get("name", "SIG"))
            if isinstance(sig.get("values"), list):
                wave = "".join(str(v) for v in sig["values"])
            else:
                wave = str(sig.get("wave", "0101")).replace(" ", "")
            data = list(sig.get("data") or [])
            max_len = max(max_len, len(wave))
            parsed_sigs.append((name, wave, data, str(sig.get("color", ""))))

        # Period vertical gridlines
        for t in range(max_len + 1):
            ax.axvline(t, color="#cbd5e1", linestyle="--", linewidth=0.9, zorder=1)

        palette = s._palette()
        for row_idx, (name, wave, data, custom_color) in enumerate(parsed_sigs):
            y_base = (n_sig - 1 - row_idx) * 1.45
            y_lo = y_base
            y_hi = y_base + 0.85
            y_mid = y_base + 0.425
            color = custom_color or palette[row_idx % len(palette)]

            ax.text(-0.25, y_mid, name, ha="right", va="center", fontsize=11, fontweight="bold", color="#0f172a")

            # Expand '.' repeats
            tokens: list[str] = []
            prev = "0"
            for ch in wave:
                if ch == ".":
                    tokens.append(prev)
                else:
                    tokens.append(ch)
                    prev = ch

            data_idx = 0
            i = 0
            prev_level: float | None = None
            while i < len(tokens):
                ch = tokens[i]
                if ch in {"p", "P", "n", "N"}:
                    # Clock pulse within 1 cycle
                    rising = ch in {"p", "P"}
                    y_a, y_b = (y_hi, y_lo) if rising else (y_lo, y_hi)
                    if prev_level is not None and prev_level != y_a:
                        ax.plot([i, i], [prev_level, y_a], color=color, linewidth=2.2, zorder=4)
                    ax.plot([i, i, i + 0.5, i + 0.5, i + 1], [y_b, y_a, y_a, y_b, y_b], color=color, linewidth=2.2, zorder=4)
                    if ch in {"P", "N"}:
                        ax.annotate("", xy=(i, y_mid + (0.18 if rising else -0.18)), xytext=(i, y_mid - (0.18 if rising else -0.18)), arrowprops={"arrowstyle": "->", "color": "#dc2626", "lw": 1.8}, zorder=6)
                    prev_level = y_b
                    i += 1
                    continue

                if ch in {"=", "d", "D", "x", "X"}:
                    # Group contiguous same tokens into a bus/unknown block
                    j = i + 1
                    while j < len(tokens) and (tokens[j] == ch and (ch in {"x", "X"} or j < len(wave) and wave[j] == ".")):
                        j += 1
                    slope = 0.08
                    poly = Polygon(
                        [
                            [i, y_mid],
                            [i + slope, y_hi],
                            [j - slope, y_hi],
                            [j, y_mid],
                            [j - slope, y_lo],
                            [i + slope, y_lo],
                        ],
                        closed=True,
                        facecolor="#e2e8f0" if ch in {"x", "X"} else "#dbeafe",
                        edgecolor="#64748b" if ch in {"x", "X"} else color,
                        hatch="///" if ch in {"x", "X"} else None,
                        linewidth=1.8,
                        zorder=4,
                    )
                    ax.add_patch(poly)
                    if ch not in {"x", "X"}:
                        lbl = str(data[data_idx]) if data_idx < len(data) else f"D{data_idx}"
                        data_idx += 1
                        ax.text(0.5 * (i + j), y_mid, lbl, ha="center", va="center", fontsize=9.5, fontweight="bold", color="#1e3a8a", zorder=5)
                    prev_level = y_mid
                    i = j
                    continue

                if ch in {"z", "Z"}:
                    if prev_level is not None and prev_level != y_mid:
                        ax.plot([i, i], [prev_level, y_mid], color="#94a3b8", linewidth=1.8, zorder=3)
                    ax.plot([i, i + 1], [y_mid, y_mid], color="#94a3b8", linewidth=2.0, linestyle=":", zorder=4)
                    prev_level = y_mid
                    i += 1
                    continue

                # Standard 0 / 1 / H / L
                level = y_hi if ch in {"1", "h", "H"} else y_lo
                if prev_level is not None and prev_level != level:
                    ax.plot([i, i], [prev_level, level], color=color, linewidth=2.2, zorder=4)
                ax.plot([i, i + 1], [level, level], color=color, linewidth=2.2, zorder=4)
                prev_level = level
                i += 1

        ax.set_xlim(-0.2, max_len + 0.3)
        ax.set_ylim(-0.45, n_sig * 1.45 + 0.15)
        ax.set_xticks(range(max_len + 1))
        ax.set_xticklabels([f"T{t}" for t in range(max_len + 1)], fontsize=9.5)
        ax.set_yticks([])
        for spine in ("top", "right", "left"):
            ax.spines[spine].set_visible(False)
        ax.set_title(str(spec.get("title") or "数字时序波形图"), fontsize=13, fontweight="bold", pad=12)
        path = s._save_figure(fig, cache_key)
        return pl.PlotResult(path=path, description=str(spec.get("title") or "数字时序波形图"))

    # ==================================================================
    # 5. University Physics Diagrams (Mechanics / Optics / EM)
    # ==================================================================
    def plot_physics(self, spec: dict[str, Any]) -> Any:
        scene = str(spec.get("scene_type", spec.get("subtype", ""))).strip().lower()
        if not scene:
            if spec.get("focal_length") is not None or spec.get("lens_type") or spec.get("object_x") is not None:
                scene = "optics"
            elif spec.get("charges") or spec.get("magnetic_field"):
                scene = "electromagnetism"
            else:
                scene = "mechanics"

        if scene in {"optics", "lens", "ray", "light"}:
            return self._plot_physics_optics(spec)
        if scene in {"electromagnetism", "em", "electric", "magnetic", "field"}:
            return self._plot_physics_em(spec)
        return self._plot_physics_mechanics(spec)

    def _plot_physics_mechanics(self, spec: dict[str, Any]) -> Any:
        from matplotlib.patches import Arc, Circle, Polygon, Rectangle
        from . import plotting as pl

        s = self.service
        s._ensure_ready()
        cache_key = s._cache_key("physics_mechanics", spec)
        cached = s._cached_result(cache_key, str(spec.get("title") or "力学受力分析图"))
        if cached is not None:
            return cached

        fig, ax = s._make_2d_figure()
        ax.set_aspect("equal", adjustable="box")
        ax.axis("off")

        angle_deg = _f(spec.get("incline_angle", spec.get("angle", 0.0)), 0.0)
        rad = math.radians(angle_deg)
        base_len = _f(spec.get("base_length", 6.5), 6.5)

        if abs(angle_deg) > 1e-3:
            # Draw inclined plane triangle + ground hatching
            h = base_len * math.tan(rad)
            tri = Polygon([[0, 0], [base_len, 0], [base_len, h]], closed=True, facecolor="#e2e8f0", edgecolor="#334155", linewidth=2.2, zorder=2)
            ax.add_patch(tri)
            ax.plot([-0.8, base_len + 0.8], [0, 0], color="#0f172a", linewidth=2.4, zorder=3)
            ax.add_patch(Arc((0, 0), 1.8, 1.8, angle=0, theta1=0, theta2=angle_deg, color="#2563eb", linewidth=1.8, zorder=4))
            ax.text(1.15 * math.cos(rad / 2), 1.15 * math.sin(rad / 2), f"θ={angle_deg:g}°", fontsize=10, fontweight="bold", color="#2563eb", ha="left", va="center")
            # Block centered along incline
            frac = _f(spec.get("block_pos", 0.52), 0.52)
            bw, bh = 1.25, 0.85
            ux, uy = math.cos(rad), math.sin(rad)
            nx, ny = -uy, ux
            bx0 = base_len * frac * ux / math.cos(rad) if math.cos(rad) > 0.1 else base_len * 0.5
            bx_surf = bx0
            by_surf = bx0 * math.tan(rad)
            cx = bx_surf + nx * (bh / 2)
            cy = by_surf + ny * (bh / 2)
            corners = [
                [bx_surf - ux * bw / 2, by_surf - uy * bw / 2],
                [bx_surf + ux * bw / 2, by_surf + uy * bw / 2],
                [bx_surf + ux * bw / 2 + nx * bh, by_surf + uy * bw / 2 + ny * bh],
                [bx_surf - ux * bw / 2 + nx * bh, by_surf - uy * bw / 2 + ny * bh],
            ]
            ax.add_patch(Polygon(corners, closed=True, facecolor="#dbeafe", edgecolor="#1d4ed8", linewidth=2.2, zorder=4))
            ax.text(cx, cy, str(spec.get("block_label", "m")), ha="center", va="center", fontsize=12, fontweight="bold", color="#1e3a8a", zorder=5)
        else:
            # Flat horizontal surface
            ax.plot([-4.0, 4.0], [0, 0], color="#0f172a", linewidth=2.5, zorder=3)
            for hx in pl.np.linspace(-3.8, 3.8, 22):
                ax.plot([hx, hx - 0.25], [0, -0.25], color="#64748b", linewidth=1.0, zorder=2)
            cx, cy = 0.0, 0.55
            ax.add_patch(Rectangle((-0.75, 0.0), 1.5, 1.1, facecolor="#dbeafe", edgecolor="#1d4ed8", linewidth=2.2, zorder=4))
            ax.text(cx, cy, str(spec.get("block_label", "m")), ha="center", va="center", fontsize=12, fontweight="bold", color="#1e3a8a", zorder=5)

        # Optional pulley at top of incline
        if spec.get("pulley") and abs(angle_deg) > 1e-3:
            h = base_len * math.tan(rad)
            px, py = base_len + 0.18, h + 0.35
            ax.add_patch(Circle((px, py), 0.32, facecolor="#f8fafc", edgecolor="#334155", linewidth=2.2, zorder=5))
            ax.plot([base_len, px], [h, py], color="#334155", linewidth=2.0, zorder=4)
            ax.plot([cx + math.cos(rad) * 0.62, px - math.sin(rad) * 0.3], [cy + math.sin(rad) * 0.62, py + math.cos(rad) * 0.3], color="#475569", linewidth=1.8, zorder=4)
            ax.plot([px + 0.32, px + 0.32], [py, py - 1.7], color="#475569", linewidth=1.8, zorder=4)
            ax.add_patch(Rectangle((px - 0.12, py - 2.4), 0.88, 0.7, facecolor="#fef3c7", edgecolor="#d97706", linewidth=2.0, zorder=5))
            ax.text(px + 0.32, py - 2.05, str(spec.get("hanging_label", "M")), ha="center", va="center", fontsize=11, fontweight="bold", color="#92400e", zorder=6)

        # Forces
        forces = spec.get("forces")
        if not forces:
            # Sensible default forces for incline or flat block
            if abs(angle_deg) > 1e-3:
                forces = [
                    {"label": "mg", "angle_deg": -90, "length": 2.2, "color": "#dc2626"},
                    {"label": "N", "angle_deg": 90 + angle_deg, "length": 1.9, "color": "#2563eb"},
                    {"label": "f", "angle_deg": angle_deg, "length": 1.3, "color": "#16a34a"},
                ]
            else:
                forces = [
                    {"label": "mg", "angle_deg": -90, "length": 1.8, "color": "#dc2626"},
                    {"label": "N", "angle_deg": 90, "length": 1.8, "color": "#2563eb"},
                    {"label": "F", "angle_deg": 0, "length": 2.0, "color": "#f59e0b"},
                    {"label": "f", "angle_deg": 180, "length": 1.3, "color": "#16a34a"},
                ]

        ax.scatter([cx], [cy], s=36, color="#0f172a", zorder=7)
        for f_item in forces[:10]:
            if not isinstance(f_item, dict):
                continue
            flbl = str(f_item.get("label", "F"))
            fcol = str(f_item.get("color", "#dc2626"))
            if "dx" in f_item and "dy" in f_item:
                fdx, fdy = _f(f_item["dx"]), _f(f_item["dy"])
            else:
                ang = math.radians(_f(f_item.get("angle_deg", f_item.get("angle", 0.0))))
                flen = _f(f_item.get("length", 1.8), 1.8)
                fdx, fdy = flen * math.cos(ang), flen * math.sin(ang)
            ax.annotate(
                "",
                xy=(cx + fdx, cy + fdy),
                xytext=(cx, cy),
                arrowprops={"arrowstyle": "->,head_width=0.35,head_length=0.55", "color": fcol, "lw": 2.4},
                zorder=6,
            )
            ax.text(cx + fdx * 1.12, cy + fdy * 1.12, flbl, ha="center", va="center", fontsize=11, fontweight="bold", color=fcol, zorder=8)

        # Optional gravity decomposition on incline
        if spec.get("decompose_gravity", abs(angle_deg) > 1e-3) and abs(angle_deg) > 1e-3:
            g_len = 2.2
            g_par = g_len * math.sin(rad)
            g_perp = g_len * math.cos(rad)
            px1, py1 = cx - g_par * math.cos(rad), cy - g_par * math.sin(rad)
            px2, py2 = cx + g_perp * math.sin(rad), cy - g_perp * math.cos(rad)
            ax.annotate("", xy=(px1, py1), xytext=(cx, cy), arrowprops={"arrowstyle": "->", "color": "#f97316", "lw": 1.6, "ls": "--"}, zorder=5)
            ax.annotate("", xy=(px2, py2), xytext=(cx, cy), arrowprops={"arrowstyle": "->", "color": "#f97316", "lw": 1.6, "ls": "--"}, zorder=5)
            ax.plot([px1, cx], [py1, cy - g_len], color="#94a3b8", linestyle=":", linewidth=1.2)
            ax.plot([px2, cx], [py2, cy - g_len], color="#94a3b8", linestyle=":", linewidth=1.2)
            ax.text(px1 - 0.35, py1, "mg sinθ", fontsize=8.5, color="#ea580c", fontweight="bold")
            ax.text(px2 + 0.35, py2 - 0.1, "mg cosθ", fontsize=8.5, color="#ea580c", fontweight="bold")

        ax.autoscale()
        xl, xr = ax.get_xlim()
        yl, yr = ax.get_ylim()
        ax.set_xlim(xl - 0.8, xr + 0.8)
        ax.set_ylim(yl - 0.8, yr + 0.8)
        ax.set_title(str(spec.get("title") or "力学受力分析示意图"), fontsize=13, fontweight="bold", pad=12)
        path = s._save_figure(fig, cache_key)
        return pl.PlotResult(path=path, description=str(spec.get("title") or "力学受力分析示意图"))

    def _plot_physics_optics(self, spec: dict[str, Any]) -> Any:
        from matplotlib.patches import Ellipse
        from . import plotting as pl

        s = self.service
        s._ensure_ready()
        cache_key = s._cache_key("physics_optics", spec)
        cached = s._cached_result(cache_key, str(spec.get("title") or "几何光学光路图"))
        if cached is not None:
            return cached

        lens_type = str(spec.get("lens_type", "convex")).strip().lower()
        f_mag = max(abs(_f(spec.get("focal_length", spec.get("f", 2.0)), 2.0)), 0.3)
        f = f_mag if lens_type != "concave" else -f_mag
        u = max(abs(_f(spec.get("object_distance", spec.get("u", abs(_f(spec.get("object_x", -3.5), -3.5)))), 3.5)), 0.3)
        obj_x = -u
        obj_h = _f(spec.get("object_height", spec.get("object_h", 1.4)), 1.4)

        # Thin-lens formula: 1/v = 1/f - 1/u
        inv_v = (1.0 / f) - (1.0 / u)
        has_image = abs(inv_v) > 1e-5
        v = (1.0 / inv_v) if has_image else None
        img_h = (-v / u) * obj_h if v is not None else None

        fig, ax = s._make_2d_figure()
        x_extent = max(abs(obj_x), abs(v) if v is not None and abs(v) < 25 else 0.0, 2.5 * f_mag) * 1.25
        y_extent = max(abs(obj_h), abs(img_h) if img_h is not None and abs(img_h) < 12 else 0.0, 2.0) * 1.35

        # Principal axis
        ax.axhline(0, color="#334155", linewidth=1.4, linestyle="-.", zorder=1)
        ax.axvline(0, color="#94a3b8", linewidth=1.0, linestyle=":", zorder=1)

        # Lens symbol
        lens_h = y_extent * 0.85
        if lens_type == "concave":
            ax.plot([-0.15, 0.15], [lens_h, lens_h], color="#0284c7", linewidth=2.2)
            ax.plot([-0.15, 0.15], [-lens_h, -lens_h], color="#0284c7", linewidth=2.2)
            ys_l = pl.np.linspace(-lens_h, lens_h, 60)
            xs_curve = 0.06 + 0.09 * (ys_l / lens_h) ** 2
            ax.fill_betweenx(ys_l, -xs_curve, xs_curve, color="#bae6fd", alpha=0.55, edgecolor="#0284c7", linewidth=2.0, zorder=3)
        else:
            ax.add_patch(Ellipse((0, 0), 0.36, 2 * lens_h, facecolor="#bae6fd", alpha=0.55, edgecolor="#0284c7", linewidth=2.2, zorder=3))

        # Focal points F and 2F
        for fx, lbl in [(-f_mag, "F"), (f_mag, "F'"), (-2 * f_mag, "2F"), (2 * f_mag, "2F'")]:
            ax.scatter([fx], [0], color="#0f172a", s=34, zorder=5)
            ax.text(fx, -0.22 * y_extent * 0.35, lbl, ha="center", va="top", fontsize=9.5, fontweight="bold", color="#334155")

        # Object arrow
        ax.annotate("", xy=(obj_x, obj_h), xytext=(obj_x, 0), arrowprops={"arrowstyle": "->,head_width=0.35,head_length=0.5", "color": "#16a34a", "lw": 2.6}, zorder=6)
        ax.text(obj_x, obj_h + 0.15, "物 (Object)", ha="center", va="bottom", fontsize=9.5, fontweight="bold", color="#15803d")

        # Ray 1: Parallel to axis -> through F' (or appears from F)
        ax.plot([obj_x, 0], [obj_h, obj_h], color="#ef4444", linewidth=1.8, zorder=4)
        slope1 = -obj_h / f
        ax.plot([0, x_extent], [obj_h, obj_h + slope1 * x_extent], color="#ef4444", linewidth=1.8, zorder=4)
        if v is not None and v < 0:
            ax.plot([0, v], [obj_h, img_h], color="#ef4444", linewidth=1.4, linestyle="--", zorder=4)

        # Ray 2: Through optical center O (straight line)
        slope2 = -obj_h / obj_x
        ax.plot([obj_x, x_extent], [obj_h, obj_h + slope2 * (x_extent - obj_x)], color="#2563eb", linewidth=1.8, zorder=4)
        if v is not None and v < 0:
            ax.plot([obj_x, v], [obj_h, img_h], color="#2563eb", linewidth=1.4, linestyle="--", zorder=4)

        # Image arrow
        if v is not None and img_h is not None and abs(v) < 30:
            is_virtual = v < 0
            ax.annotate(
                "",
                xy=(v, img_h),
                xytext=(v, 0),
                arrowprops={"arrowstyle": "->,head_width=0.35,head_length=0.5", "color": "#9333ea", "lw": 2.5, "ls": "--" if is_virtual else "-"},
                zorder=6,
            )
            tag = f"{'虚像' if is_virtual else '实像'} (v={v:.2f})"
            ax.text(v, img_h + (0.18 if img_h >= 0 else -0.22), tag, ha="center", va="bottom" if img_h >= 0 else "top", fontsize=9.5, fontweight="bold", color="#7e22ce")

        ax.set_xlim(-x_extent, x_extent)
        ax.set_ylim(-y_extent, y_extent)
        s._style_2d_axes(ax, title=str(spec.get("title") or f"{'凹透镜' if lens_type == 'concave' else '凸透镜'}成像光路图 (f={f:g}, u={u:g})"), xlabel="光轴 x", ylabel="y")
        path = s._save_figure(fig, cache_key)
        return pl.PlotResult(path=path, description=str(spec.get("title") or "几何光学光路图"))

    def _plot_physics_em(self, spec: dict[str, Any]) -> Any:
        from matplotlib.patches import Circle, Rectangle
        from . import plotting as pl

        s = self.service
        s._ensure_ready()
        cache_key = s._cache_key("physics_em", spec)
        cached = s._cached_result(cache_key, str(spec.get("title") or "电磁场示意图"))
        if cached is not None:
            return cached

        xmin, xmax = s._parse_range(str(spec.get("x_range", "")), "-4,4")
        ymin, ymax = s._parse_range(str(spec.get("y_range", "")), "-4,4")
        fig, ax = s._make_2d_figure()

        charges = spec.get("charges") or []
        if charges:
            gx = pl.np.linspace(xmin, xmax, 160)
            gy = pl.np.linspace(ymin, ymax, 160)
            X, Y = pl.np.meshgrid(gx, gy)
            Ex = pl.np.zeros_like(X)
            Ey = pl.np.zeros_like(Y)
            V = pl.np.zeros_like(X)
            for ch in charges[:10]:
                q = _f(ch.get("q", 1.0), 1.0)
                qx, qy = _f(ch.get("x", 0.0)), _f(ch.get("y", 0.0))
                dx, dy = X - qx, Y - qy
                r2 = dx * dx + dy * dy + 0.06
                r = pl.np.sqrt(r2)
                Ex += q * dx / (r2 * r)
                Ey += q * dy / (r2 * r)
                V += q / r

            mag = pl.np.hypot(Ex, Ey)
            ax.streamplot(X, Y, Ex, Ey, color=pl.np.log1p(mag), cmap="inferno", density=1.35, linewidth=1.2)
            if spec.get("show_equipotential", True):
                v_lim = float(pl.np.percentile(pl.np.abs(V), 92))
                if v_lim > 1e-4:
                    levels = pl.np.linspace(-v_lim, v_lim, 15)
                    ax.contour(X, Y, V, levels=levels, colors="#0284c7", linewidths=0.9, linestyles="--", alpha=0.55)
            for ch in charges[:10]:
                q = _f(ch.get("q", 1.0), 1.0)
                qx, qy = _f(ch.get("x", 0.0)), _f(ch.get("y", 0.0))
                col = "#dc2626" if q > 0 else "#2563eb"
                ax.add_patch(Circle((qx, qy), 0.24, facecolor=col, edgecolor="white", linewidth=1.8, zorder=7))
                ax.text(qx, qy, "+" if q > 0 else "−", ha="center", va="center", fontsize=12, fontweight="bold", color="white", zorder=8)
                lbl = str(ch.get("label", f"{q:+g}q"))
                ax.text(qx, qy + 0.34, lbl, ha="center", va="bottom", fontsize=9.5, fontweight="bold", color=col, zorder=8)

        bfield = spec.get("magnetic_field")
        if isinstance(bfield, dict):
            direction = str(bfield.get("direction", "in")).strip().lower()
            reg = bfield.get("region") or [xmin + 0.5, xmax - 0.5, ymin + 0.5, ymax - 0.5]
            rx1, rx2, ry1, ry2 = _f(reg[0], -3), _f(reg[1], 3), _f(reg[2], -3), _f(reg[3], 3)
            ax.add_patch(Rectangle((rx1, ry1), rx2 - rx1, ry2 - ry1, facecolor="#eff6ff", edgecolor="#3b82f6", linestyle="--", linewidth=1.5, alpha=0.45, zorder=1))
            sym = "×" if direction in {"in", "into", "x"} else "⊙"
            for bx in pl.np.linspace(rx1 + 0.45, rx2 - 0.45, 7):
                for by in pl.np.linspace(ry1 + 0.45, ry2 - 0.45, 6):
                    ax.text(bx, by, sym, ha="center", va="center", fontsize=12, color="#2563eb", alpha=0.55, zorder=2)
            ax.text(rx2 - 0.2, ry2 - 0.2, str(bfield.get("label", "B")), ha="right", va="top", fontsize=12, fontweight="bold", color="#1d4ed8", zorder=4)

        for tr in (spec.get("trajectories") or [])[:6]:
            if not isinstance(tr, dict):
                continue
            cx, cy = _f(tr.get("center", [0, 0])[0]), _f(tr.get("center", [0, 0])[1])
            r = max(_f(tr.get("radius", 1.5), 1.5), 0.1)
            th1 = math.radians(_f(tr.get("start_deg", 0.0)))
            th2 = math.radians(_f(tr.get("end_deg", 180.0)))
            ths = pl.np.linspace(th1, th2, 120)
            ax.plot(cx + r * pl.np.cos(ths), cy + r * pl.np.sin(ths), color=str(tr.get("color", "#dc2626")), linewidth=2.4, label=str(tr.get("label", "粒子轨迹")), zorder=6)

        ax.set_xlim(xmin, xmax)
        ax.set_ylim(ymin, ymax)
        ax.set_aspect("equal", adjustable="box")
        s._style_2d_axes(ax, title=str(spec.get("title") or "电磁场分布示意图"), xlabel="x", ylabel="y")
        if spec.get("trajectories"):
            ax.legend(loc="best", frameon=True)
        path = s._save_figure(fig, cache_key)
        return pl.PlotResult(path=path, description=str(spec.get("title") or "电磁场分布示意图"))
