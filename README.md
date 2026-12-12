# FrameSense

A Windows-first desktop dashboard for understanding gaming-system performance.

## Version 0.5 — Dashboard status and telemetry clarity

- Live CPU and memory monitoring.
- Optional NVIDIA GPU telemetry through NVML.
- CPU temperature when the platform exposes sensor readings.
- Read-only CPU, core-count, memory, operating-system, and architecture inventory.
- Refined dark dashboard with consistent page headers, live-status badges, styled metric cards, clearer chart legends, and a live local status bar.
- Performance timestamps are displayed in the user's local time zone.
- Interactive Overview, Performance, Hardware, Games, and Settings pages.
- Live CPU and memory history charts and hardware sensor details.
- Read-only discovery of installed Steam games, including additional Steam libraries.
- Read-only discovery of installed Epic Games titles from launcher manifests.
- Manual rescan of supported game libraries from the Games page.\n- Read-only detection of running games by matching process executable paths to installed game folders.
- Clear capability states for telemetry that is not yet connected.

## Important scope notes

This release is a monitoring and game-library foundation. AMD and Intel GPU-specific utilization/temperature providers and reliable in-game FPS/frame-time capture are not yet connected. The application does not change Windows settings, terminate processes, or overclock hardware.

## Run locally

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py -m framesense.main
```

Python 3.11+ is recommended. NVIDIA telemetry is optional; install the NVIDIA driver with NVML support for GPU readings.

Install development checks with `py -m pip install -e ".[dev]"` and run `py -m pytest -q`.

## Project structure

- `src/framesense/main.py` — desktop interface and application entry point
- `src/framesense/monitoring.py` — isolated system telemetry collection
- `src/framesense/hardware.py` — read-only host hardware inventory
- `src/framesense/games.py` — read-only Steam and Epic Games discovery
- `tests/` — automated tests

## Safety

The application is read-only. Any future system-changing action will require explicit user confirmation and a clear explanation of its effects.
