# CafeFlow 2.0

CafeFlow is a Windows desktop app for coordinating café orders and comparing preparation schedules. Staff can receive multi-item orders, assign work to available preparation stations, confirm handover, and review shift activity. A separate simulator compares scheduling policies on the same generated workload.

**Python · Tkinter · SQLite · Windows x64**

[Download CafeFlow for Windows](https://github.com/indominusrex932005-arch/CafeFlow/releases/tag/v2.0.0) · [Vietnamese user guide](README.vi.md)

## Run the app

Extract the Windows ZIP from the release, then open `CafeFlow_2_0.exe`. The packaged app does not require Python. For an isolated demo, run `DEMO_MOT_LAPTOP.cmd`, open **Theo dõi ca**, and choose **Nạp 6 hóa đơn demo**. The interface is in Vietnamese.

To run from source, use Python 3.10+ with Tkinter:

```powershell
python main.py --data-dir .\du_lieu_demo
```

The app uses the Python standard library. Without `--data-dir`, the database is stored at `%LOCALAPPDATA%\CafeFlowOperations2\cafeflow.db`.

## What it does

- **Cashier and barista workflow.** Accept multi-item bills, assign compatible batches across 1–4 independent stations, and hand over a bill once every item is ready.
- **Shift tracking.** Review event history, manage sold-out items, export CSV/JSON, and back up the local SQLite database.
- **Scheduling simulator.** Generate seeded workloads, compare FCFS, non-preemptive SJF, and Priority with Aging and optional batching, then inspect Gantt timelines and per-order results.

## Sample experiment

These results use the same 300 synthetic orders (436 cups), a single simulated station, and seed `24020001`. Batching is enabled only for the Priority configuration in this comparison.

| Policy | Mean wait before prep | All orders finished at |
|---|---:|---:|
| FCFS | 23,957.44 s | 51,400 s |
| SJF | 16,654.66 s | 51,400 s |
| Priority + Aging + Batching | 18,557.96 s | 40,839 s |

On this workload, SJF reduces mean waiting by **30.48%** versus FCFS. Priority with batching reduces the final completion time by **20.55%** under the model's batching assumption. The workload deliberately overloads one station. Times are simulated, and the batching coefficient still needs calibration at a café.

To reproduce the comparison, keep the default menu, open **Đơn hàng**, generate **300** orders with seed **24020001**, then run **Thực nghiệm → Chạy 3 thuật toán** with Aging **120 s**, batching enabled, factor **0.75**, and a maximum of **4 orders per batch**.

![Five-order Gantt comparison from CafeFlow's simulator](docs/gantt.png)

## Source and tests

| Path | Purpose |
|---|---|
| `main.py` | Desktop entry point |
| `cafeflow/operations.py` | Bill lifecycle, dispatch, and station forecasts |
| `cafeflow/operations_gui.py` | Cashier, barista, and shift views |
| `cafeflow/scheduling.py` | Discrete-event scheduling simulation |
| `cafeflow/storage.py` | SQLite and CSV handling |
| `cafeflow/experiments.py` | Comparisons and reproducible export bundles |
| `tests/` | Unit and GUI interaction tests |
| `samples/` | Sample CSV inputs |

```powershell
python -m unittest discover -s tests -v
python -m pip install pyinstaller
.\build_windows.ps1
```

The operating workflow runs locally on one laptop. Shared equipment scheduling, payments, and synchronization between devices are outside the scope of this version.

**Author:** Đặng Đức Minh
