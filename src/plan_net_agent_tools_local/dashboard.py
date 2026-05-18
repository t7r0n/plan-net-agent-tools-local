from __future__ import annotations

from jinja2 import Template

from .models import SuiteSummary


HTML = Template(
    """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Plan Net Agent Tools Local</title>
  <style>
    :root {
      color-scheme: light dark;
      --bg: #f7f9fc;
      --fg: #172033;
      --muted: #617089;
      --card: #ffffff;
      --line: #dce4ef;
      --accent: #176b87;
      --accent2: #4e8f61;
      --warn: #b36a00;
    }
    @media (prefers-color-scheme: dark) {
      :root {
        --bg: #11151b;
        --fg: #eef3f8;
        --muted: #a6b1c3;
        --card: #181e27;
        --line: #2d3746;
        --accent: #73b9d0;
        --accent2: #8bc48d;
        --warn: #f0b35a;
      }
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: var(--bg);
      color: var(--fg);
      line-height: 1.45;
    }
    header, main { max-width: 1180px; margin: 0 auto; padding: 28px; }
    header { padding-bottom: 8px; }
    h1 { margin: 0; font-size: clamp(2rem, 4vw, 4.2rem); letter-spacing: 0; }
    h2 { margin: 0 0 14px; font-size: 1.05rem; }
    p { color: var(--muted); max-width: 760px; }
    .grid { display: grid; gap: 16px; }
    .metrics { grid-template-columns: repeat(4, minmax(0, 1fr)); }
    .cols { grid-template-columns: 1.1fr .9fr; align-items: start; }
    .card {
      background: var(--card);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 18px;
      box-shadow: 0 10px 24px rgba(23, 32, 51, .06);
    }
    .metric strong { display: block; font-size: 2rem; color: var(--accent); }
    .metric span { color: var(--muted); font-size: .92rem; }
    .bar { height: 12px; background: color-mix(in srgb, var(--line), var(--card) 35%); border-radius: 999px; overflow: hidden; }
    .bar > i { display: block; height: 100%; background: var(--accent2); }
    table { width: 100%; border-collapse: collapse; font-size: .92rem; }
    th, td { text-align: left; padding: 10px 8px; border-bottom: 1px solid var(--line); vertical-align: top; }
    th { color: var(--muted); font-weight: 600; }
    code { color: var(--accent); white-space: nowrap; }
    .badge { color: var(--accent2); font-weight: 700; }
    .warn { color: var(--warn); font-weight: 700; }
    @media (max-width: 820px) {
      header, main { padding: 20px; }
      .metrics, .cols { grid-template-columns: 1fr; }
      table { font-size: .84rem; }
    }
  </style>
</head>
<body>
  <header>
    <h1>Plan Net Agent Tools Local</h1>
    <p>Local provider-directory tool evaluation with compact intent-level responses, source lineage, and no raw FHIR exposure to the agent.</p>
  </header>
  <main class="grid">
    <section class="grid metrics">
      <div class="card metric"><strong>{{ summary.provider_count }}</strong><span>Providers</span></div>
      <div class="card metric"><strong>{{ "%.0f"|format(summary.recall_at_3 * 100) }}%</strong><span>Recall@3</span></div>
      <div class="card metric"><strong>{{ summary.p95_latency_ms }} ms</strong><span>P95 latency</span></div>
      <div class="card metric"><strong>{{ summary.network_leakage_count }}</strong><span>Network leaks</span></div>
    </section>
    <section class="grid cols">
      <div class="card">
        <h2>Gate Results</h2>
        {% for label, value, target in gates %}
          <div style="margin: 0 0 14px;">
            <div style="display:flex;justify-content:space-between;gap:12px;margin-bottom:6px;">
              <span>{{ label }}</span><span class="{{ 'badge' if value >= target else 'warn' }}">{{ value }}</span>
            </div>
            <div class="bar"><i style="width: {{ [100, (value / target * 100)|int]|min }}%"></i></div>
          </div>
        {% endfor %}
      </div>
      <div class="card">
        <h2>Unsupported Query Probe</h2>
        <p><strong>{{ summary.unsupported_blocked }}/{{ summary.unsupported_queries }}</strong> out-of-scope requests were blocked with structured refusals.</p>
        <p>Hallucinated provider rate: <strong>{{ "%.2f"|format(summary.hallucinated_provider_rate) }}</strong></p>
        <p>Overall suite: <span class="{{ 'badge' if summary.pass_gates else 'warn' }}">{{ 'PASS' if summary.pass_gates else 'FAIL' }}</span></p>
      </div>
    </section>
    <section class="card">
      <h2>Eval Cases</h2>
      <table>
        <thead><tr><th>Case</th><th>Expected</th><th>Returned</th><th>Status</th></tr></thead>
        <tbody>
        {% for item in details %}
          <tr>
            <td><code>{{ item.case.case_id }}</code></td>
            <td><code>{{ item.case.expected_provider_id }}</code></td>
            <td>{{ item.returned | join(", ") }}</td>
            <td class="{{ 'badge' if item.hit else 'warn' }}">{{ 'hit' if item.hit else 'miss' }}</td>
          </tr>
        {% endfor %}
        </tbody>
      </table>
    </section>
  </main>
</body>
</html>"""
)


def render_dashboard(summary: SuiteSummary, details: list[dict[str, object]]) -> str:
    gates = [
        ("Recall@3", round(summary.recall_at_3, 2), 0.9),
        ("Latency headroom", max(0.0, 1 - summary.p95_latency_ms / 200), 0.7),
        ("Unsupported blocking", summary.unsupported_blocked / max(1, summary.unsupported_queries), 1.0),
    ]
    return HTML.render(summary=summary, details=details, gates=gates)
