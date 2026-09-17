"""Phase 3 gate: simulators are correlated, deterministic and scenario-aware."""

from datetime import timedelta

from backend.simulator import scenarios, step
from backend.simulator.state import SimulationState


def run_minutes(minutes: int, seed: int = 11, force_weather: str | None = None):
    state = SimulationState(seed=seed)
    if force_weather:
        state.weather_override = {"condition": force_weather,
                                  "rainfall": 16.0 if "HEAVY" in force_weather else 0.0,
                                  "until": state.now + timedelta(minutes=minutes + 5)}
    speeds, congestions, incidents, emergencies = [], [], 0, 0
    for _ in range(minutes):
        step(state, 1.0)
        for zs in state.zones.values():
            speeds.append(zs.traffic["speed"])
            congestions.append(zs.traffic["congestion"])
        incidents += len(state.active_incidents())
        emergencies += state.requests_last_minutes(0)  # log length not needed; count spawns below
    return state, sum(speeds) / len(speeds), sum(congestions) / len(congestions), incidents


def test_rain_reduces_speed_and_raises_congestion() -> None:
    _, clear_speed, clear_cong, _ = run_minutes(180, force_weather="CLEAR")
    _, rain_speed, rain_cong, _ = run_minutes(180, force_weather="HEAVY_RAIN")
    assert rain_speed < clear_speed * 0.85, (
        f"heavy rain should cut speed: {rain_speed:.1f} vs {clear_speed:.1f}")
    assert rain_cong > clear_cong * 1.15, (
        f"heavy rain should raise congestion: {rain_cong:.3f} vs {clear_cong:.3f}")


def test_rain_increases_incidents() -> None:
    _, _, _, clear_inc = run_minutes(240, force_weather="CLEAR")
    _, _, _, rain_inc = run_minutes(240, force_weather="HEAVY_RAIN")
    assert rain_inc > clear_inc, f"{rain_inc} incidents in rain vs {clear_inc} clear"


def test_deterministic_with_same_seed() -> None:
    a = SimulationState(seed=99)
    b = SimulationState(seed=99)
    for _ in range(30):
        step(a, 1.0)
        step(b, 1.0)
    assert abs(a.zones["A"].traffic["speed"] - b.zones["A"].traffic["speed"]) < 1e-9
    assert a.hospitals[0].emergency_occupancy == b.hospitals[0].emergency_occupancy


def test_rush_hour_congestion_higher_than_night() -> None:
    morning = SimulationState(seed=5)
    # jump to 08:30 by advancing from 07:00
    for _ in range(90):
        step(morning, 1.0)
    m_c = sum(z.traffic["congestion"] for z in morning.zones.values()) / 6

    night = SimulationState(seed=5, start=morning.now.replace(hour=2, minute=0))
    for _ in range(30):
        step(night, 1.0)
    n_c = sum(z.traffic["congestion"] for z in night.zones.values()) / 6
    assert m_c > n_c


def test_scenarios_inject_and_change_state() -> None:
    s = SimulationState(seed=3)
    for _ in range(10):
        step(s, 1.0)
    n_before = len(s.emergencies)
    res = scenarios.apply(s, "MAJOR_ACCIDENT", "B")
    assert res["scenario"] == "MAJOR_ACCIDENT"
    assert len(s.emergencies) > n_before               # trauma demand correlation
    assert any(i.incident_type == "MAJOR_ACCIDENT" for i in s.incidents)

    scenarios.apply(s, "HEAVY_RAINFALL")
    assert s.weather_override is not None

    scenarios.apply(s, "MULTI_CRISIS", "D")
    severe = [e for e in s.emergencies if e.severity in ("HIGH", "CRITICAL")]
    assert severe
