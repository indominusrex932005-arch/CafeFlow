"""Comparable results and a reproducible evidence bundle for the report."""
import csv
import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import __version__
from .scheduling import ALGORITHMS, simulate
from .storage import export_input, export_result
from .visuals import export_charts

BANGKOK = timezone(timedelta(hours=7))


def timestamp():
    return datetime.now(BANGKOK).isoformat(timespec="seconds")


def snapshot(orders):
    return [asdict(o) for o in orders]


def input_hash(orders):
    raw = json.dumps(snapshot(orders), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Experiment:
    orders: tuple
    results: tuple
    parameters: dict
    generation: dict | None
    created_at: str


def compare(orders, aging_interval=120, batching=True, batch_factor=.75, max_batch=4, generation=None):
    orders = tuple(orders)
    if not orders:
        raise ValueError("Chưa có đơn hàng. Hãy tạo dữ liệu trước khi chạy thực nghiệm.")
    results = tuple(simulate(orders, algorithm, aging_interval, batching, batch_factor, max_batch)
                    for algorithm in ALGORITHMS)
    return Experiment(orders, results, {"aging_interval_s": aging_interval, "batching": batching,
                      "batch_factor": batch_factor, "max_batch_orders": max_batch},
                      dict(generation) if generation else None, timestamp())


def reduction(baseline, value):
    return (baseline - value) / baseline * 100 if baseline else None


def report_text(experiment):
    orders, results, config = experiment.orders, experiment.results, experiment.parameters
    first = min(o.arrival for o in orders)
    last = max(o.arrival for o in orders)
    cups = sum(o.quantity for o in orders)
    nominal = sum(o.service for o in orders)
    baseline = results[0]
    best_wait = min(results, key=lambda r: r.average_wait)
    fastest = min(results, key=lambda r: r.finish)
    gen = experiment.generation
    source = (f"Dữ liệu sinh ngẫu nhiên, seed **{gen['seed']}**. "
              "Chọn đều trong menu tại thời điểm sinh; số ly 1/2/3 có trọng số 8/3/1; "
              "ưu tiên chọn đều 1–10; tối đa 8 đơn đầu đến lúc 0, "
              "các đơn còn lại đến ngẫu nhiên trong 15–2400 giây.") if gen else (
              "Đầu vào hiện tại gồm đơn nhập tay/CSV hoặc đã được chỉnh sửa; "
              "không gán seed cho bộ dữ liệu này. Dùng input_snapshot.json để tái lập chính xác.")
    lines = [f"# Kết quả thực nghiệm với {len(orders)} đơn hàng", "",
        f"Thời điểm chạy: {experiment.created_at} (UTC+07:00). CafeFlow {__version__}.", "",
        "## Thiết lập và dữ liệu đầu vào", "",
        f"Thực nghiệm sử dụng **{len(orders)} đơn**, **{cups} ly**, "
        f"**{len({o.drink_id for o in orders})} loại đồ uống**, trên một quầy pha chế không ngắt.", "",
        source, "",
        f"Đơn đến trong khoảng {first}–{last} giây. Tổng thời gian pha riêng là {nominal:,} giây "
        f"({nominal/3600:.2f} giờ công). Đây là mức tải mô phỏng; tăng số đơn trong cùng cửa sổ đến "
        "làm hàng đợi nặng hơn, không đồng nghĩa mở thêm quầy hoặc tăng công suất.", "",
        f"Aging: {config['aging_interval_s']} giây; Batching: {'bật' if config['batching'] else 'tắt'}; "
        f"hệ số gộp: {config['batch_factor']}; tối đa {config['max_batch_orders']} đơn/mẻ. "
        "Các cấu hình này chỉ tác động thuật toán Priority; FCFS và SJF pha riêng từng đơn.", "",
        "Ba thuật toán chạy trên **cùng một bộ đơn và cùng bản chụp thời gian pha**. "
        "Đơn vị trong bảng là giây mô phỏng, không phải thời gian máy tính chạy chương trình.", "",
        "## Bảng kết quả", "",
        "| Thuật toán | Chờ TB (s) | Turnaround TB (s) | Chờ lâu nhất (s) | Kết thúc tại (s) | Lượt pha |",
        "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for r in results:
        lines.append(f"| {r.algorithm} | {r.average_wait:.2f} | {r.average_turnaround:.2f} | "
                     f"{r.max_wait} | {r.finish} | {len(r.segments)} |")
    lines += ["", "## Phân tích kết quả", "",
        f"Trong bộ dữ liệu này, **{best_wait.algorithm}** có thời gian chờ trung bình nhỏ nhất "
        f"({best_wait.average_wait:.2f} giây). **{fastest.algorithm}** kết thúc toàn bộ đơn "
        f"sớm nhất hoặc đồng hạng sớm nhất (mốc {fastest.finish} giây).", ""]
    for r in results[1:]:
        changes = []
        for title, base, value in [("thời gian chờ trung bình", baseline.average_wait, r.average_wait),
                                   ("Turnaround trung bình", baseline.average_turnaround, r.average_turnaround),
                                   ("mốc hoàn tất toàn bộ đơn", baseline.finish, r.finish)]:
            percent = reduction(base, value)
            if percent is None:
                changes.append(f"{title}: không tính tỷ lệ vì giá trị FCFS bằng 0")
            elif abs(percent) < .005:
                changes.append(f"{title} gần bằng FCFS")
            else:
                changes.append(f"{title} {'giảm' if percent > 0 else 'tăng'} {abs(percent):.2f}%")
        lines.append(f"- So với FCFS, **{r.algorithm}**: " + "; ".join(changes) + ".")
    lines += ["", "SJF ưu tiên công việc ngắn trong các đơn đã đến nên có thể giảm trung bình chờ, "
        "nhưng cần xem thêm đơn chờ lâu nhất. Priority sử dụng mức ưu tiên và Aging để điều phối; "
        "Batching có thể giảm lượng công việc theo công thức giả định, đồng thời làm các đơn "
        "trong mẻ chờ giao đến lúc cả mẻ hoàn tất.", "",
        "## Giới hạn và cách trình bày trong báo cáo", "",
        "- Đây là kết quả của một bộ dữ liệu mô phỏng, chưa phải số liệu đo tại quán thực tế.",
        "- Không kết luận một thuật toán luôn tốt nhất từ một lần sinh đơn. Nên chạy nhiều seed "
        "và các quy mô, ví dụ 100, 300, 500 đơn, trên từng bộ đầu vào chung.",
        "- Khi Batching bật, sự khác biệt đồng thời chứa tác động của lập lịch và giả định tiết kiệm "
        "thời gian. Nên chạy thêm một lần tắt Batching để tách hai tác động.",
        "- Hệ số gộp cần được giải thích hoặc đo; mẻ được tính ceil(D × (1 + (N−1) × hệ số)). "
        "Mọi đơn trong mẻ cùng bắt đầu và cùng hoàn thành; trung bình tính theo đơn.",
        "- Bảng trên mô tả thời gian phục vụ mô phỏng. Chưa đo tốc độ thực thi, bộ nhớ hoặc "
        "độ phức tạp thực nghiệm của phần mềm.", "",
        "## Bằng chứng và tái lập", "",
        "- `input.csv`: dữ liệu đầu vào theo định dạng nhập của ứng dụng, tham chiếu menu.",
        "- `input_snapshot.json`: toàn bộ đơn theo thứ tự đầu vào, kèm tên và thời gian pha đã chụp; "
        "không phụ thuộc menu thay đổi về sau.",
        "- `metadata.json`: tham số, nguồn sinh và mã SHA-256 của đầu vào.",
        "- `summary.csv`: bảng tổng hợp số liệu.",
        "- `result_fcfs.csv`, `result_sjf.csv`, `result_priority.csv`: kết quả chi tiết mỗi đơn.",
        f"- SHA-256 đầu vào: `{input_hash(orders)}`.", ""]
    return "\n".join(lines)


def export_experiment(folder, experiment):
    """Write into a new folder; existing evidence is never silently overwritten."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=False)
    export_input(folder / "input.csv", experiment.orders)
    (folder / "input_snapshot.json").write_text(json.dumps(snapshot(experiment.orders), ensure_ascii=False, indent=2), encoding="utf-8")
    metadata = {"app_version": __version__, "created_at": experiment.created_at,
                "order_count": len(experiment.orders), "input_sha256": input_hash(experiment.orders),
                "generation": experiment.generation, "parameters": experiment.parameters,
                "algorithms": list(ALGORITHMS), "time_unit": "simulated_seconds", "baristas": 1}
    (folder / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    with (folder / "summary.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["algorithm", "orders", "average_wait_s", "average_turnaround_s", "max_wait_s",
                         "finish_at_s", "busy_s", "batches", "wait_reduction_vs_fcfs_percent"])
        for r in experiment.results:
            change = reduction(experiment.results[0].average_wait, r.average_wait)
            writer.writerow([r.algorithm, len(r.rows), r.average_wait, r.average_turnaround,
                             r.max_wait, r.finish, r.busy, len(r.segments), change])
    for name, result in zip(("fcfs", "sjf", "priority"), experiment.results):
        export_result(folder / f"result_{name}.csv", result)
    (folder / "BAO_CAO_KET_QUA.md").write_text(report_text(experiment), encoding="utf-8")
    export_charts(folder, experiment)
    return folder
