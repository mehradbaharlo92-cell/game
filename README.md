# FrameSense

A Windows-first desktop dashboard for understanding gaming-system performance.

## Version 0.3 — Game library

- Live CPU and memory monitoring.
- Optional NVIDIA GPU telemetry through NVML.
- CPU temperature when the platform exposes sensor readings.
- Interactive dark dashboard with Overview, Performance, Hardware, Games, and Settings pages.
- Live CPU and memory history charts and hardware sensor details.
- Read-only discovery of installed Steam games, including additional Steam libraries.
- Read-only discovery of installed Epic Games titles from launcher manifests.
- Manual rescan of supported game libraries from the Games page.
- Clear capability states for telemetry that is not yet connected.

## Important scope notes

This release is a monitoring and game-library foundation. It does not change Windows settings, terminate processes, overclock hardware, or claim to measure in-game FPS. Reliable frame-time/FPS capture is planned as a separate integration using a supported capture provider.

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
- `src/framesense/games.py` — read-only Steam and Epic Games discovery
- `tests/` — automated tests
- `requirements.txt` — runtime dependencies

## Safety

The application is read-only in this release. Optimization actions will require explicit user confirmation and will be introduced only after their effects can be explained and tested.
