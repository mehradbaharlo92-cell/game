# FrameSense

**A Windows-first desktop dashboard for understanding gaming-system performance.**

FrameSense provides a clean, local, read-only view of system performance and installed games.

## Current capabilities

- Live CPU and memory monitoring.
- Optional NVIDIA GPU telemetry through NVML.
- CPU temperature when the platform exposes a supported sensor.
- Read-only CPU, core-count, memory, operating-system, and graphics-adapter inventory.
- Live utilization history charts.
- Read-only discovery of installed Steam games, including additional Steam libraries.
- Read-only discovery of installed Epic Games titles from launcher manifests.
- Read-only detection of running games by matching process executable paths to installed game folders.
- Clear capability states when a telemetry provider is unavailable.
- Dark desktop interface with Overview, Performance, Hardware, Games, and Settings pages.

## Scope and limitations

This release is a monitoring and game-library foundation. AMD and Intel GPU-specific utilization/temperature providers and reliable in-game FPS/frame-time capture are not yet connected. The application does not change Windows settings, terminate processes, overclock hardware, or send monitoring data to a cloud service.

## Requirements

- Windows 10 or later (primary target).
- Python 3.11+ for running from source.
- NVIDIA telemetry is optional and requires a compatible NVIDIA driver with NVML support.
- FPS/frame-time capture is optional and requires PresentMon Service 2.3.1 or later; FrameSense connects to the installed service and does not install or manage Windows services.

## Run from source

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -e .
py -m framesense.main
```

Install development checks and run tests:

```powershell
py -m pip install -e ".[dev]"
py -m pytest -q
```

## Windows distribution

Tagged releases (`v*`) build two Windows x64 packages automatically:

- **Portable ZIP** — extract the `FrameSense` folder and run `FrameSense.exe`.
- **Installer** — a per-user setup executable; it does not require administrator privileges.

Release packages are built on GitHub Actions. The application can also be packaged locally with PyInstaller:

```powershell
py -m pip install pyinstaller
pyinstaller --noconfirm --clean --windowed --name FrameSense --paths src src/framesense/main.py
```

## Project structure

- `src/framesense/main.py` — desktop interface and application entry point
- `src/framesense/monitoring.py` — isolated system telemetry collection
- `src/framesense/presentmon.py` — optional PresentMon frame telemetry client
- `src/framesense/hardware.py` — read-only host hardware inventory
- `src/framesense/games.py` — read-only Steam and Epic Games discovery
- `tests/` — automated tests
- `packaging/` — Windows installer definition

## Privacy and safety

Monitoring and game-library discovery run locally. The application is read-only. Any future system-changing action must require explicit user confirmation and clearly explain its effects.
