from framesense.monitoring import SystemSnapshot


def test_snapshot_serializes_all_monitoring_fields():
    snapshot = SystemSnapshot(
        timestamp="2026-12-12T12:00:00+00:00",
        cpu_percent=12.5,
        memory_percent=40.0,
        memory_used_gb=8.0,
        memory_total_gb=20.0,
        cpu_temperature_c=None,
        gpu_name=None,
        gpu_percent=None,
        gpu_memory_used_mb=None,
        gpu_memory_total_mb=None,
        gpu_temperature_c=None,
        gpu_error="GPU telemetry unavailable",
    )

    data = snapshot.to_dict()

    assert data["cpu_percent"] == 12.5
    assert data["memory_percent"] == 40.0
    assert data["gpu_name"] is None
    assert data["gpu_error"] == "GPU telemetry unavailable"
