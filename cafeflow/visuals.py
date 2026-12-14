"""Dependency-free SVG exports and drawing helpers for the desktop charts."""
from html import escape
from pathlib import Path

COLORS = ("#23654D", "#B1854D", "#427BA1", "#8457A0", "#D77645", "#64865C")


def timeline(result):
    """Return chronological busy and idle blocks without changing time scale."""
    blocks, previous = [], 0
    for s in result.segments:
        if s.start > previous:
            blocks.append((previous, s.start, (), "Rảnh"))
        blocks.append((s.start, s.finish, s.order_ids, ", ".join(s.order_ids)))
        previous = s.finish
    return blocks


def gantt_svg(result):
    # Rows show consecutive time windows with equal seconds per horizontal unit.
    width, left, right, row_h = 1200, 75, 35, 90
    window = max(600, ((max(1, result.finish) + 7) // 8 + 59) // 60 * 60)
    row_count = max(1, (result.finish + window - 1) // window)
    height = 110 + row_count * row_h
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
             '<rect width="100%" height="100%" fill="white"/>',
             '<style>text{font-family:Arial,sans-serif;fill:#253A33;font-size:13px}</style>',
             f'<text x="{left}" y="30" font-size="22">Gantt — {escape(result.algorithm)}</text>',
             f'<text x="{left}" y="53">Đơn vị giây mô phỏng. Cùng mẻ dùng chung một khối. Rảnh có nền xám.</text>']
    usable = width - left - right
    for row in range(row_count):
        start, end, y = row * window, (row + 1) * window, 85 + row * row_h
        for tick in range(5):
            x = left + usable * tick / 4
            parts.append(f'<line x1="{x}" y1="{y}" x2="{x}" y2="{y+42}" stroke="#dddddd"/>')
            parts.append(f'<text x="{x}" y="{y+63}" text-anchor="middle">{int(start+window*tick/4)}</text>')
        for idx, (a, b, ids, title) in enumerate(timeline(result)):
            if b <= start or a >= end:
                continue
            x = left + max(0, a-start) / window * usable
            w = (min(b, end) - max(a, start)) / window * usable
            color = COLORS[idx % len(COLORS)] if ids else "#E4E6E2"
            hint = escape(f"{title}: {a}–{b} s")
            parts.append(f'<rect x="{x:.2f}" y="{y}" width="{w:.2f}" height="42" fill="{color}" stroke="white" stroke-width="0.5"><title>{hint}</title></rect>')
            if w > 58:
                text = ids[0] + (f" +{len(ids)-1}" if len(ids) > 1 else "") if ids else "Rảnh"
                parts.append(f'<text x="{x+w/2:.2f}" y="{y+26}" text-anchor="middle" style="fill:{"white" if ids else "#253A33"}">{escape(text)}</text>')
    parts.append('</svg>')
    return "\n".join(parts)


def comparison_svg(experiment):
    width, height = 1200, 710
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">',
             '<rect width="100%" height="100%" fill="white"/>',
             '<style>text{font-family:Arial,sans-serif;fill:#253A33;font-size:17px}</style>',
             f'<text x="45" y="40" font-size="26">So sánh trên cùng {len(experiment.orders)} đơn</text>']
    for panel, (title, values) in enumerate([
            ("Thời gian chờ trung bình (giây)", [r.average_wait for r in experiment.results]),
            ("Mốc hoàn tất toàn bộ đơn (giây)", [r.finish for r in experiment.results])]):
        top = 90 + panel * 300
        parts.append(f'<text x="45" y="{top}">{title}</text>')
        maximum = max(max(values), 1)
        for i, (r, value) in enumerate(zip(experiment.results, values)):
            y = top + 35 + i * 70
            name = ("FCFS", "SJF", "Priority + Aging + Batching")[i]
            parts.append(f'<text x="45" y="{y+25}">{escape(name)}</text>')
            length = value / maximum * 650
            parts.append(f'<rect x="350" y="{y}" width="{length:.2f}" height="35" fill="{COLORS[i]}"/>')
            parts.append(f'<text x="{365+length:.2f}" y="{y+25}">{value:,.2f}</text>')
    parts.append('</svg>')
    return "\n".join(parts)


def export_charts(folder, experiment):
    folder = Path(folder)
    (folder / "comparison.svg").write_text(comparison_svg(experiment), encoding="utf-8")
    for name, result in zip(("fcfs", "sjf", "priority"), experiment.results):
        (folder / f"gantt_{name}.svg").write_text(gantt_svg(result), encoding="utf-8")
