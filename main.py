"""Run with Python 3.10+; no additional packages required."""
import argparse
import os
from pathlib import Path
import tkinter as tk

from cafeflow.gui import App
from cafeflow.storage import Store


def main():
    parser = argparse.ArgumentParser(description="CafeFlow 2.0 — Thu ngân, pha chế và thực nghiệm")
    parser.add_argument("--data-dir", type=Path, help="Optional directory for local SQLite data")
    args = parser.parse_args()
    data_dir = args.data_dir or Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share")) / "CafeFlowOperations2"
    root = tk.Tk()
    store = Store(data_dir / "cafeflow.db")
    App(root, store)
    root.mainloop()


if __name__ == "__main__":
    main()
