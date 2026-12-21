"""python -m vanguard entry point."""

from __future__ import annotations


def main() -> None:
    from vanguard.app import run_gui

    raise SystemExit(run_gui())


if __name__ == "__main__":
    main()
