"""Recreate the documentation figure from logged Trainer measurements (stdlib)."""
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
HISTORY = ROOT / "experiments/v2/training_history.json"


def render(history):
    def x(step):
        return 92 + step * 800 / 2500

    def y(loss):
        return 350 - loss * 1400

    svg = ['''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 428" role="img" aria-labelledby="title desc">
<title id="title">DistilBERT v2 loss by optimizer step</title>
<desc id="desc">Training loss fell from 0.1702 to 0.0435 over 25 logged intervals. Two gold markers show the epoch-end validation losses.</desc>
<rect width="960" height="428" rx="16" fill="#f6f8f5"/>
<g font-family="Segoe UI,Arial,sans-serif" fill="#244738" font-size="16">
<text x="36" y="44" font-size="23" font-weight="bold">Token classification loss</text>
<path d="M510 39h35" stroke="#20694b" stroke-width="4"/>
<text x="556" y="44">Training (100 steps)</text>
<circle cx="746" cy="38" r="6" fill="#af5918"/>
<text x="760" y="44">Validation</text>''']
    for i in range(6):
        loss = i * 0.04
        svg.append(f'<path d="M92 {y(loss)}h800" stroke="#cad9ce"/>')
        svg.append(f'<text x="73" y="{y(loss)+6}" text-anchor="end">{loss:.2f}</text>')
    for step in range(0, 2501, 500):
        svg.append(f'<text x="{x(step)}" y="377" text-anchor="middle">{step:,}</text>')
    svg.append('<text x="492" y="408" text-anchor="middle">Optimizer step</text>')
    points = [(x(r["step"]), y(r["loss"])) for r in history if "loss" in r]
    coords = " ".join(f"{a:.1f},{b:.1f}" for a, b in points)
    svg.append(f'<polyline points="{coords}" fill="none" stroke="#20694b" stroke-width="3"/>')
    for a, b in points:
        svg.append(f'<circle cx="{a:.1f}" cy="{b:.1f}" r="4" fill="#20694b"/>')
    for row in history:
        if "eval_loss" in row:
            a, b = x(row["step"]), y(row["eval_loss"])
            svg.append(f'<circle cx="{a:.1f}" cy="{b:.1f}" r="6" stroke="white" stroke-width="2" fill="#af5918"/>')
            svg.append(f'<text x="{a}" y="{b+26:.1f}" text-anchor="middle" fill="#91420c">{row["eval_loss"]:.4f}</text>')
    return "\n".join(svg + ["</g></svg>\n"])


if __name__ == "__main__":
    records = json.loads(HISTORY.read_text(encoding="utf-8"))
    (ROOT / "docs/figures/training-loss.svg").write_text(render(records), encoding="utf-8")
