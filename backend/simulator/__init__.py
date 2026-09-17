"""Simulator package: correlated city-data generation (Phase 3).

Modules compose per tick: weather -> traffic -> incidents -> emergencies ->
hospitals -> ambulances. See tests/test_simulator.py for the asserted
correlation relationships.
"""

from backend.simulator.state import SimulationState  # noqa: F401


def step(state: SimulationState, dt_min: float = 1.0) -> None:
    """Advance the whole simulation by dt_min simulated minutes."""
    from backend.simulator import ambulances, emergencies, hospitals, incidents, traffic, weather

    state.advance(dt_min)
    weather.update(state, dt_min)
    traffic.update(state, dt_min)
    incidents.update(state, dt_min)
    emergencies.update(state, dt_min)
    ambulances.update(state, dt_min)
    hospitals.update(state, dt_min)
