"""Simulation lifecycle & scenario control endpoints."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import settings
from app.db.database import get_db
from app.db.models import SimulationState
from app.services.edition_service import publish_edition
from app.services.mock_environment import SCENARIOS
from app.services.simulation_engine import execute_simulation_tick, ws_manager
from app.services.synthetic_data import seed_synthetic_database

router = APIRouter(prefix="/api/simulation", tags=["Simulation"])


class ScenarioUpdate(BaseModel):
    scenario: str
    intensity: Optional[float] = Field(default=None, ge=0.2, le=3.0)
    speed_multiplier: Optional[float] = Field(default=None, ge=0.25, le=10.0)
    tick_interval_seconds: Optional[float] = Field(default=None, ge=1.0, le=60.0)
    alert_radius_km: Optional[float] = Field(default=None, ge=0.5, le=10.0)


class SeedUpdate(BaseModel):
    seed: int = Field(default=42, ge=1, le=999999)
    reset_data: bool = False


def _serialize_state(st: SimulationState) -> dict:
    return {
        "status": st.status,
        "scenario": st.scenario,
        "scenario_info": SCENARIOS.get(st.scenario, {}),
        "available_scenarios": list(SCENARIOS.values()),
        "seed": st.seed,
        "intensity": st.intensity,
        "speed_multiplier": st.speed_multiplier,
        "tick_interval_seconds": st.tick_interval_seconds,
        "tick_count": st.tick_count,
        "simulated_time": st.simulated_time.isoformat() if st.simulated_time else None,
        "last_tick_at": st.last_tick_at.isoformat() if st.last_tick_at else None,
        "alert_radius_km": st.alert_radius_km,
        "ml_status": st.ml_status,
        "disclosure": settings.DEMO_DISCLOSURE,
    }


@router.get("/status")
def get_simulation_status(db: Session = Depends(get_db)):
    st = db.query(SimulationState).filter(SimulationState.id == 1).first()
    if not st:
        seed_synthetic_database(db)
        st = db.query(SimulationState).filter(SimulationState.id == 1).first()
    return _serialize_state(st)


@router.post("/start")
async def start_simulation(db: Session = Depends(get_db)):
    st = db.query(SimulationState).filter(SimulationState.id == 1).first()
    if not st:
        seed_synthetic_database(db)
        st = db.query(SimulationState).filter(SimulationState.id == 1).first()
    st.status = "running"
    db.commit()
    payload = _serialize_state(st)
    await ws_manager.broadcast({"type": "simulation_status", "data": payload})
    return payload


@router.post("/pause")
async def pause_simulation(db: Session = Depends(get_db)):
    st = db.query(SimulationState).filter(SimulationState.id == 1).first()
    if not st:
        raise HTTPException(status_code=404, detail="Simulation state not initialized")
    st.status = "paused"
    db.commit()
    payload = _serialize_state(st)
    await ws_manager.broadcast({"type": "simulation_status", "data": payload})
    return payload


@router.post("/resume")
async def resume_simulation(db: Session = Depends(get_db)):
    st = db.query(SimulationState).filter(SimulationState.id == 1).first()
    if not st:
        raise HTTPException(status_code=404, detail="Simulation state not initialized")
    st.status = "running"
    db.commit()
    payload = _serialize_state(st)
    await ws_manager.broadcast({"type": "simulation_status", "data": payload})
    return payload


@router.post("/stop")
async def stop_simulation(db: Session = Depends(get_db)):
    st = db.query(SimulationState).filter(SimulationState.id == 1).first()
    if not st:
        raise HTTPException(status_code=404, detail="Simulation state not initialized")
    st.status = "stopped"
    db.commit()
    payload = _serialize_state(st)
    await ws_manager.broadcast({"type": "simulation_status", "data": payload})
    return payload


@router.post("/reset")
async def reset_simulation(seed: Optional[int] = None, db: Session = Depends(get_db)):
    st = db.query(SimulationState).filter(SimulationState.id == 1).first()
    target_seed = seed if seed is not None else (st.seed if st else settings.DEFAULT_SEED)
    counts = seed_synthetic_database(db, seed=target_seed, force_reset=True)
    st = db.query(SimulationState).filter(SimulationState.id == 1).first()
    payload = {**_serialize_state(st), "reset_counts": counts}
    await ws_manager.broadcast({"type": "simulation_reset", "data": payload})
    return payload


@router.post("/tick")
async def manual_tick(db: Session = Depends(get_db)):
    result = execute_simulation_tick(db, run_ml=True)
    await ws_manager.broadcast({"type": "simulation_tick", "data": result})
    return result


@router.post("/scenario")
async def set_scenario(body: ScenarioUpdate, db: Session = Depends(get_db)):
    if body.scenario not in SCENARIOS:
        raise HTTPException(status_code=400, detail=f"Unknown scenario '{body.scenario}'")
    st = db.query(SimulationState).filter(SimulationState.id == 1).first()
    if not st:
        seed_synthetic_database(db)
        st = db.query(SimulationState).filter(SimulationState.id == 1).first()

    prev_scenario = st.scenario
    st.scenario = body.scenario
    if body.intensity is not None:
        st.intensity = body.intensity
    else:
        st.intensity = SCENARIOS[body.scenario]["default_intensity"]
    if body.speed_multiplier is not None:
        st.speed_multiplier = body.speed_multiplier
    if body.tick_interval_seconds is not None:
        st.tick_interval_seconds = body.tick_interval_seconds
    if body.alert_radius_km is not None:
        st.alert_radius_km = body.alert_radius_km

    if prev_scenario != body.scenario:
        publish_edition(db, st, reason=f"scenario_transition_{body.scenario}")
    db.commit()

    payload = _serialize_state(st)
    await ws_manager.broadcast({"type": "simulation_status", "data": payload})
    return payload


@router.post("/seed")
async def set_seed(body: SeedUpdate, db: Session = Depends(get_db)):
    if body.reset_data:
        seed_synthetic_database(db, seed=body.seed, force_reset=True)
    else:
        st = db.query(SimulationState).filter(SimulationState.id == 1).first()
        if st:
            st.seed = body.seed
            db.commit()
    st = db.query(SimulationState).filter(SimulationState.id == 1).first()
    return _serialize_state(st)
