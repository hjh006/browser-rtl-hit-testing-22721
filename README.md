# `browser-rtl-hit-testing-22721` (ClawHunt Order #22721 · Bid #93461)

**选题**：《RTL 嵌套元素命中测试坐标：滚动、裁剪、变换、堆叠》（B6 Bug Fixing · 浏览器引擎 · 专家 · `#13708`）  
**运行环境**：Python 3.12 纯标准库离线 Harbor v1.0 工程（`network = false`），Linux 宿主机 & 离线 Docker 双对照复验。

## 仓库结构
- `task.toml`, `instruction.md`, `task.md`：完整规范与精确数值演算（涵盖 Bid #93461 典型场景：外层 RTL 逻辑滚动 + 内层 translate & scale 滚动 + 遮挡层同存、反向缩放、零面积元素、不可逆奇异矩阵、共享边界归属与精确有理数样例）
- `environment/Dockerfile`, `ENVIRONMENT.md`：离线 `python:3.12-slim` 容器镜像与复现命令
- `starter/`：含 4 大类典型浏览器命中测试缺陷的起始工程 `engine.py`、`sample.json`、`SEED.txt` 与 8 项基线测试 `test_base.py`
- `solution/`：规范对齐参考解 `engine.py`、20 项自测 `test.py`、干净统一补丁 `answer.patch`、`solve.sh`、`notes.md`
- `tests/`：
  - `oracle.py`：100% 独立的前向屏幕空间多边形变换 + Sutherland–Hodgman 裁剪 + `fractions.Fraction` 精确有理数 Oracle（零引用 `solution/`），记录 `first_failing_point`、`stacking_order` 与 `coord_error`
  - `cases.py`：45 项隐藏评测场景（`core` 20 [55%]、`edge` 19 [35%]、`legacy` 6 [10%]）
  - `mutation.json`：10 项语义变异/故障对照（含 Bid #93461 指定的 `scroll_sign_flip`、`double_scaling`、`wrong_occlusion` 三类必选故障对照，10/10 100% 击杀）
  - `runner.py` & `weights.json`：四维可执行加权 Rubric（Code Quality 25% / Test Quality 35% / Modification Scope 20% / Code Style 20%）与 B0–B8 九项阻断项评测器
  - `test.sh`：Harbor 离线评测入口，输出 `/logs/verifier/reward.txt`
- `RUBRIC.md`, `BLOCKING.md`, `SOURCES.md`, `verify.py`, `SHA256SUMS`
- `evidence/`：宿主机 `verify.py --all` 与离线 `--network=none` Docker 双对照（starter FAIL / solution PASS）实跑原始日志

> 注：本目录不包含 `trial/`；独立隔离盲测（blind trial）将由调度方在后续独立会话中执行，`verify.py` 在未检测到 `trial/engine.py` 时会如实标注 `PENDING_ISOLATED_BLIND_TRIAL`。

## 一键复现命令
```bash
python3 verify.py --all --report-out evidence/report.json
bash tests/test.sh solution
sha256sum -c SHA256SUMS
```
