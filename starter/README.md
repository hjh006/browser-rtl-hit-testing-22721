# Starter Workspace — `browser-rtl-hit-testing-22721`

Deterministic Python 3.12 browser-engine hit-testing module (`engine.py`) passing 8 baseline smoke tests (`test_base.py`), with 4 categories of realistic browser-engine bugs involving RTL horizontal scrolling & scrollbar gutters, nested overflow clipping & CSS containing blocks, 2D affine transform matrix inversion & singular rejection, and CSS 2.1 Appendix E stacking contexts (`z_index`, `opacity`, `transform`, `isolation`, `pointer_events`, `visibility`).

```bash
python3 -m unittest test_base.py -v
python3 engine.py sample.json
```

See `../task.md` for the complete mathematical specification. Use Python 3.12 standard library only.
