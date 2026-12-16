---
name: math-render-diagramming
description: Authoritative JSON schema and best-practice guide for AstrBot Math Render (`render_math_solution_card`, `render_latex_formula`, `plot_math_graph`). Load this skill whenever answering or illustrating math, calculus, ODE, linear algebra, probability/statistics, complex analysis, plane geometry, analog/digital electronics (circuits, Bode plots, logic gates, timing waveforms), or physics (mechanics, optics, electromagnetism) problems.
---

# Math Render Diagramming & Card Rendering Skill

Use the plugin tools (`render_math_solution_card`, `render_latex_formula`, `plot_math_graph`) instead of writing Python/Matplotlib scripts in a code sandbox. The plugin provides CJK fonts, MathJax, standard IEEE/IEC circuit & logic-gate symbols, and clean solution cards.

## 1. Choosing the Right Tool

1. **`render_math_solution_card`** (DEFAULT for problem solving + diagram):
   - Use when the user asks to solve, explain, derive, prove, or compare a math/EE/physics question — especially when a diagram helps.
   - Pass `plot_spec_json` (for any 2D/3D/university-math/EE/physics/canvas graph) OR `geometry_scene_json` (for Euclidean plane geometry) in the **same call** so text, formulas, tables, and diagram appear on **one unified card**.
   - Put a blank line before Markdown tables (`\n\n| A | B |\n|---|---|\n...`) and wrap formulas in `$...$` or `$$...$$`.
   - Do not leave dangling placeholders like “如下图所示：” at the end of `markdown_content`.
2. **`render_latex_formula`**:
   - Use when the user only wants a single formula, piecewise function, or expression rendered cleanly.
3. **`plot_math_graph`**:
   - Use when the user only wants a standalone graph/diagram without a full solution card.

---

## 2. Canonical `plot_spec_json` / `spec_json` Examples

### A. Analog & Digital Electronics

**Circuit schematic (`circuit`)** — supports both `nodes` + `from`/`to` AND `pos` + pin refs (`.top`, `.bottom`, `.left`, `.right`, `.pos`, `.neg`):
```json
{
  "kind": "circuit",
  "title": "一阶 RC 低通滤波电路",
  "nodes": {"Vin": [0, 2.5], "Mid": [3.5, 2.5], "Vout": [5.5, 2.5], "G1": [0, 0], "G2": [3.5, 0]},
  "elements": [
    {"type": "ac_source", "from": "G1", "to": "Vin", "label": "Vin", "value": "5Vpp"},
    {"type": "resistor", "from": "Vin", "to": "Mid", "label": "R1", "value": "10kΩ"},
    {"type": "capacitor", "from": "Mid", "to": "G2", "label": "C1", "value": "100nF"},
    {"type": "wire", "from": "Mid", "to": "Vout"},
    {"type": "terminal", "at": "Vout", "label": "Vout"},
    {"type": "wire", "from": "G1", "to": "G2"},
    {"type": "gnd", "at": "G2"}
  ]
}
```
Supported element `type`: `resistor`/`R`, `capacitor`/`C`, `inductor`/`L`, `voltage_source`/`V`, `ac_source`, `current_source`/`I`, `diode`/`D`, `led`, `switch`/`SW`, `opamp`, `npn`, `pnp`, `nmos`, `pmos`, `gnd`, `vcc`, `ammeter`, `voltmeter`, `terminal`, `node`, `current_arrow`, `wire`.

**Bode plot (`bode_plot`)**:
```json
{
  "kind": "bode_plot",
  "title": "一阶 RC 低通滤波器波特图",
  "num": [1],
  "den": [0.001, 1],
  "freq_range": [1, 100000],
  "freq_unit": "hz"
}
```
(Or pass `"expression": "1 / (0.001*s + 1)"`.)

**Digital logic gates (`logic_circuit`)**:
```json
{
  "kind": "logic_circuit",
  "title": "半加器逻辑门电路",
  "inputs": [{"name": "A", "pos": [0, 3]}, {"name": "B", "pos": [0, 1]}],
  "gates": [
    {"id": "G1", "type": "XOR", "pos": [3.8, 3]},
    {"id": "G2", "type": "AND", "pos": [3.8, 1]}
  ],
  "outputs": [{"name": "S", "pos": [7.5, 3]}, {"name": "C", "pos": [7.5, 1]}],
  "wires": [["A", "G1.in1"], ["B", "G1.in2"], ["A", "G2.in1"], ["B", "G2.in2"], ["G1.out", "S"], ["G2.out", "C"]]
}
```
Supported gate `type`: `AND`, `OR`, `NOT`, `NAND`, `NOR`, `XOR`, `XNOR`, `BUF`, `DFF`, `JKFF`, `SRFF`, `MUX`, `BOX`.

**Digital timing diagram (`timing_diagram`)**:
```json
{
  "kind": "timing_diagram",
  "title": "同步 D 触发器时序波形",
  "signals": [
    {"name": "CLK", "wave": "P.P.P.P."},
    {"name": "RST_n", "wave": "01......"},
    {"name": "D", "wave": "0.1..01."},
    {"name": "Q", "wave": "0..1..01"},
    {"name": "BUS", "wave": "x.=.=.=.", "data": ["0x1A", "0x2F", "0xFF"]}
  ]
}
```
Wave symbols: `0`, `1`, `P` (rising clock), `N` (falling clock), `.` (hold), `x` (unknown), `z` (high-Z), `=` (bus data block).

---

### B. University Physics (`physics`)

- **Mechanics (`scene_type: "mechanics"`)**:
  ```json
  {"kind": "physics", "scene_type": "mechanics", "title": "30° 斜面受力分析", "incline_angle": 30, "pulley": false, "decompose_gravity": true}
  ```
- **Optics (`scene_type: "optics"`)** — auto thin-lens ray tracing:
  ```json
  {"kind": "physics", "scene_type": "optics", "title": "凸透镜成像光路图", "lens_type": "convex", "focal_length": 2.0, "object_distance": 3.2, "object_height": 1.3}
  ```
- **Electromagnetism (`scene_type: "electromagnetism"`)**:
  ```json
  {"kind": "physics", "scene_type": "electromagnetism", "title": "电偶极子电力线与等势面", "charges": [{"q": 1, "x": -1.5, "y": 0, "label": "+q"}, {"q": -1, "x": 1.5, "y": 0, "label": "-q"}], "show_equipotential": true}
  ```

---

### C. University Math & Free Multi-Layer Canvas

- **Definite integral / Riemann sum (`integral`)**: `{"kind":"integral","expression":"sin(x)+1","a":0,"b":3.14159,"riemann_n":12,"method":"midpoint"}`
- **Taylor series (`taylor`)**: `{"kind":"taylor","expression":"sin(x)","center":0,"orders":[1,3,5,7],"x_range":"-6,6"}`
- **Fourier series (`fourier`)**: `{"kind":"fourier","preset":"square","harmonics":[1,3,7,19]}`
- **1st-order ODE slope field (`slope_field`)**: `{"kind":"slope_field","expression":"x - y","x_range":"-4,4","y_range":"-4,4","initial_conditions":[[0,1],[0,-1]]}`
- **2D ODE phase portrait (`phase_portrait`)**: `{"kind":"phase_portrait","dx_expression":"y","dy_expression":"-sin(x)-0.25*y","x_range":"-6,6","y_range":"-3,3"}`
- **3D ODE trajectory (`ode3d`)**: `{"kind":"ode3d","dx_expression":"10*(y-x)","dy_expression":"x*(28-z)-y","dz_expression":"x*y-8/3*z","initial_state":[1,1,1],"t_span":[0,30],"steps":4000}`
- **2D linear transform (`linear_transform`)**: `{"kind":"linear_transform","matrix":[[2,1],[1,2]],"show_unit_circle":true,"show_eigenvectors":true}`
- **Matrix heatmap (`matrix_heatmap`)**: `{"kind":"matrix_heatmap","matrix":[[1,0.6],[0.6,1]],"row_labels":["X","Y"],"col_labels":["X","Y"]}`
- **Probability distributions (`distribution`)**: `{"kind":"distribution","distributions":[{"family":"normal","params":{"mu":0,"sigma":1}},{"family":"t","params":{"df":3}}],"shade_ranges":[{"min":-1.96,"max":1.96,"label":"95% CI"}]}`
- **Data & regression (`data_plot`)**: `{"kind":"data_plot","x":[1,2,3,4],"y":[2.1,3.9,6.2,8.1],"chart_type":"scatter","fit_degree":1}`
- **Complex domain coloring (`complex_domain`)**: `{"kind":"complex_domain","expression":"(z^2-1)/(z+2*I)","re_range":"-3,3","im_range":"-3,3"}`
- **Fractals (`fractal`)**: `{"kind":"fractal","fractal_type":"mandelbrot","x_range":"-2.1,0.7","y_range":"-1.3,1.3"}`
- **Classic 2D/3D**: `function`, `multiple`, `implicit`, `polar`, `parametric`, `surface`, `multiple_surfaces`, `spherical`, `implicit3d`, `parametric3d`, `vector_field_2d`, `vector3d`.
- **Free multi-layer `canvas`** (with optional `subplots`): combine `function`, `parametric`, `implicit`, `fill_between`, `region` (inequality feasible regions like linear programming), `points`, `segments`, `vectors`, `hline`, `vline`, `circle`, `ellipse`, `polygon`, `slope_field`, `vector_field`, `text`.

---

### D. Plane Geometry (`geometry_scene_json`)

Pass inside `render_math_solution_card` using canonical keys: `points`, `segments`, `lines`, `rays`, `circles`, `polygons`, `angle_marks`, `annotations`.
Example:
```json
{
  "points": [{"name":"A","x":0,"y":4},{"name":"B","x":-3,"y":0},{"name":"C","x":3,"y":0},{"name":"M","type":"midpoint","points":["B","C"]}],
  "segments": [{"from":"A","to":"B"},{"from":"B","to":"C"},{"from":"C","to":"A"},{"from":"A","to":"M","style":"auxiliary"}]
}
```
