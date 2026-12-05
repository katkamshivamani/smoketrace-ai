"""Fictional Nova City geography, districts, neighbourhoods, roads, and scenarios.

All coordinates belong to a clearly defined fictional coordinate space
centered at (24.00, 82.00) and do not represent any real-world location.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class DistrictDef:
    id: str
    name: str
    center_lat: float
    center_lon: float
    polygon: list[list[float]]  # [[lat, lon], ...]
    neighbourhoods: tuple[str, ...]
    base_pm25: float
    base_pm10: float
    risk_profile: str


DISTRICTS: list[DistrictDef] = [
    DistrictDef(
        id="nova-city",
        name="Nova City Core (North)",
        center_lat=28.610,
        center_lon=77.210,
        polygon=[[28.15, 76.75], [29.05, 76.75], [29.05, 77.65], [28.15, 77.65]],
        neighbourhoods=("Civic Plaza", "Central Metro", "Founders Quarter", "Clocktower Ward"),
        base_pm25=34.0,
        base_pm10=62.0,
        risk_profile="urban_dense",
    ),
    DistrictDef(
        id="greenfield",
        name="Greenfield District (West)",
        center_lat=23.020,
        center_lon=72.570,
        polygon=[[22.55, 72.10], [23.45, 72.10], [23.45, 73.05], [22.55, 73.05]],
        neighbourhoods=("Meadowbrook", "Oakridge", "Botanical Terrace", "Sunlit Commons"),
        base_pm25=20.0,
        base_pm10=38.0,
        risk_profile="residential_green",
    ),
    DistrictDef(
        id="ember-valley",
        name="Ember Valley (Central)",
        center_lat=22.720,
        center_lon=75.860,
        polygon=[[22.25, 75.40], [23.15, 75.40], [23.15, 76.35], [22.25, 76.35]],
        neighbourhoods=("Pinecrest Ridge", "Cinder Hollow", "Timberline", "Drybrush Basin"),
        base_pm25=30.0,
        base_pm10=56.0,
        risk_profile="brushfire_prone",
    ),
    DistrictDef(
        id="riverside",
        name="Riverside Zone (East)",
        center_lat=22.570,
        center_lon=88.360,
        polygon=[[22.10, 87.90], [23.00, 87.90], [23.00, 88.85], [22.10, 88.85]],
        neighbourhoods=("Harbourfront", "Bridgewater", "Siltbank", "Ferryman Reach"),
        base_pm25=24.0,
        base_pm10=44.0,
        risk_profile="river_corridor",
    ),
    DistrictDef(
        id="northstar",
        name="Northstar Township (Foothills)",
        center_lat=30.730,
        center_lon=76.780,
        polygon=[[30.25, 76.30], [31.15, 76.30], [31.15, 77.25], [30.25, 77.25]],
        neighbourhoods=("Beacon Hill", "Polaris Estate", "Highland Gate", "Starlight Park"),
        base_pm25=22.0,
        base_pm10=40.0,
        risk_profile="suburban_highland",
    ),
    DistrictDef(
        id="industrial-arc",
        name="Industrial Arc (Konkan)",
        center_lat=19.080,
        center_lon=72.880,
        polygon=[[18.60, 72.40], [19.50, 72.40], [19.50, 73.35], [18.60, 73.35]],
        neighbourhoods=("Foundry Row", "Smelter Yard", "Freight Terminal", "Turbine Sector"),
        base_pm25=42.0,
        base_pm10=78.0,
        risk_profile="industrial_emissions",
    ),
    DistrictDef(
        id="willow-park",
        name="Willow Park (South)",
        center_lat=12.970,
        center_lon=77.590,
        polygon=[[12.50, 77.10], [13.40, 77.10], [13.40, 78.05], [12.50, 78.05]],
        neighbourhoods=("Willow Creek", "Elmwood", "Fernvale", "Quietwater"),
        base_pm25=17.0,
        base_pm10=32.0,
        risk_profile="parkland_residential",
    ),
    DistrictDef(
        id="lakeview",
        name="Lakeview Sector (Deccan)",
        center_lat=17.390,
        center_lon=78.490,
        polygon=[[16.90, 78.00], [17.85, 78.00], [17.85, 78.95], [16.90, 78.95]],
        neighbourhoods=("Mirror Bay", "Promenade", "Reedshore", "South Quay"),
        base_pm25=21.0,
        base_pm10=39.0,
        risk_profile="lakeside_residential",
    ),
]

DISTRICT_BY_ID: dict[str, DistrictDef] = {d.id: d for d in DISTRICTS}

FICTIONAL_ROADS: list[dict[str, Any]] = [
    {
        "id": "road-north-south",
        "name": "North-South Express Corridor",
        "type": "orbital",
        "coordinates": [
            [30.73, 76.78],
            [28.61, 77.21],
            [22.72, 75.86],
            [17.39, 78.49],
            [12.97, 77.59],
        ],
    },
    {
        "id": "road-west-east",
        "name": "Trans-India East-West Corridor",
        "type": "arterial",
        "coordinates": [[23.02, 72.57], [22.72, 75.86], [22.57, 88.36]],
    },
    {
        "id": "road-western-arc",
        "name": "Western Industrial Arterial",
        "type": "arterial",
        "coordinates": [[23.02, 72.57], [19.08, 72.88], [12.97, 77.59]],
    },
]


SCENARIOS: dict[str, dict[str, Any]] = {
    "normal": {
        "id": "normal",
        "name": "Normal Environmental Conditions",
        "description": "Baseline seasonal conditions across Nova City with low background particulates and isolated nominal hotspots.",
        "default_intensity": 1.0,
    },
    "gradual_worsening": {
        "id": "gradual_worsening",
        "name": "Gradually Worsening Air Quality",
        "description": "Steady particulate accumulation across Industrial Arc and Nova City Core over successive simulation ticks.",
        "default_intensity": 1.2,
    },
    "sudden_spike": {
        "id": "sudden_spike",
        "name": "Sudden Pollution Spike",
        "description": "Rapid, localized PM2.5 and PM10 surge in Industrial Arc and downwind districts.",
        "default_intensity": 1.6,
    },
    "localised_fire": {
        "id": "localised_fire",
        "name": "Localised Fire Outbreak",
        "description": "Concentrated synthetic thermal cluster in Ember Valley with moderate downwind smoke drift.",
        "default_intensity": 1.4,
    },
    "multiple_fires": {
        "id": "multiple_fires",
        "name": "Multiple Nearby Fire Outbreaks",
        "description": "Concurrent synthetic fire clusters across Ember Valley and Northstar Township.",
        "default_intensity": 1.6,
    },
    "high_wind_fire": {
        "id": "high_wind_fire",
        "name": "High-Wind Fire Propagation Simulation",
        "description": "Strong prevailing winds aligning Ember Valley fire hotspots toward Nova City Core and Riverside Zone.",
        "default_intensity": 1.8,
    },
    "multi_hazard": {
        "id": "multi_hazard",
        "name": "Multiple Simultaneous Hazards",
        "description": "Combined fire outbreaks in Ember Valley and severe industrial particulate spike in Industrial Arc.",
        "default_intensity": 2.0,
    },
    "recovery": {
        "id": "recovery",
        "name": "Recovery After Pollution Event",
        "description": "Dispersion and clean-air recovery returning elevated sensors and active incidents toward normal levels.",
        "default_intensity": 1.0,
    },
    "sensor_malfunction": {
        "id": "sensor_malfunction",
        "name": "Sensor Malfunction",
        "description": "Simulated hardware faults on selected stations producing unavailable/erroneous states without fake zeroes.",
        "default_intensity": 1.0,
    },
    "missing_delayed": {
        "id": "missing_delayed",
        "name": "Missing Data & Delayed Readings",
        "description": "Intermittent telemetry lag and dropped packets producing explicit delayed and unavailable statuses.",
        "default_intensity": 1.0,
    },
}


def get_fictional_geography() -> dict[str, Any]:
    """Return complete geography payload for the India-wide map."""
    return {
        "coordinate_space": "India Multi-Region Grid",
        "is_simulated": True,
        "center": {"latitude": 22.50, "longitude": 79.00},
        "bounds": {"south": 8.00, "west": 68.00, "north": 35.00, "east": 97.00},
        "districts": [
            {
                "id": d.id,
                "name": d.name,
                "center_lat": d.center_lat,
                "center_lon": d.center_lon,
                "polygon": d.polygon,
                "neighbourhoods": list(d.neighbourhoods),
                "risk_profile": d.risk_profile,
            }
            for d in DISTRICTS
        ],
        "roads": FICTIONAL_ROADS,
    }
