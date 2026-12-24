"""Berkeley's project types -> the 15 project types the map (and Flora's Carbon Intel) uses.

Every type in release v2026-10 is listed. A type a later release adds is placed by keyword, and the refresh report
names it, so a person can add it here.
"""
from __future__ import annotations

import re

PROJECT_TYPES = (
    "afforestation_reforestation", "redd_avoided_deforestation", "improved_forest_management",
    "agroforestry_agriculture", "soil_carbon_grassland", "wetland_blue_carbon", "renewable_energy",
    "energy_efficiency_cookstoves", "waste_methane", "industrial_gases_process", "transport", "biochar",
    "enhanced_weathering", "direct_air_capture_storage", "other",
)

_BY_TYPE = {
    "afforestation_reforestation": ["Afforestation/Reforestation"],
    "redd_avoided_deforestation": ["REDD+", "Jurisdictional REDD+", "Avoided Forest Conversion"],
    "improved_forest_management": ["Improved Forest Management"],
    "agroforestry_agriculture": [
        "Rice Emission Reductions", "Sustainable Agriculture", "Feed Additives", "Improved Irrigation Management",
        "Nitrogen Management", "Bundled Compost Production and Soil Application",
    ],
    "soil_carbon_grassland": ["Sustainable Grassland Management", "Avoided Grassland Conversion"],
    "wetland_blue_carbon": ["Wetland Restoration"],
    "renewable_energy": [
        "Wind", "Hydropower", "Solar - Centralized", "Solar - Distributed", "Biomass", "RE Bundled", "Geothermal",
        "Solar Water Heaters", "Energy Storage", "Grid Expansion & Mini-Grids",
    ],
    "energy_efficiency_cookstoves": [
        "Cookstoves", "Clean Water", "Community Boreholes", "Bundled Energy Efficiency", "Lighting", "Solar Lighting",
        "Waste Heat Recovery", "Energy Efficiency", "Weatherization", "University Campus Emission Reductions",
        "Brick Manufacturing Emission Reductions",
    ],
    "waste_methane": [
        "Manure Methane Digester", "Landfill Methane", "Biodigesters", "Mine Methane Capture",
        "Methane Recovery in Wastewater", "Composting", "Waste Recycling", "Waste Diversion", "Waste Incineration",
        "Plugging Oil & Gas Wells", "Solid Waste Separation", "Waste Gas Recovery",
        "Leak Detection & Repair in Gas Systems", "Waste Reduction", "Pneumatic Retrofit", "Oil Recycling",
    ],
    "industrial_gases_process": [
        "Ozone Depleting Substances Recovery & Destruction", "HFC Replacement in Foam Production",
        "HFC Refrigerant Reclamation", "Advanced Refrigerants", "N2O Destruction in Nitric Acid Production",
        "N2O Destruction in Adipic Acid Production", "SF6 Replacement", "HFC23 Destruction",
        "Refrigerant Leak Detection", "Aluminum Smelters Emission Reductions", "Propylene Oxide Production",
        "Lower Carbon Cement & Concrete", "Carbon-Absorbing Concrete", "Carbon Capture in Concrete",
        "Carbon Capture in Plastic", "Road Construction Emission Reductions",
    ],
    "transport": [
        "Electric Vehicles & Charging", "Truck Stop Electrification", "Shipping", "Mass Transit", "Fleet Efficiency",
        "Bicycles", "Fuel Transport",
    ],
    "biochar": ["Biochar"],
    "enhanced_weathering": [
        "Enhanced Rock Weathering", "Wastewater Alkalinity Enhancement", "River Alkalinity Enhancement",
        "Ocean Alkalinity Enhancement", "Carbon Mineralization",
    ],
    "direct_air_capture_storage": ["Direct Air Capture", "BECCS", "Biomass Carbon Removal & Storage"],
    "other": [
        "Fuel Switching", "Natural Gas Electricity Generation", "Carbon Capture & Enhanced Oil Recovery",
        "Carbon Capture in Geologic Storage",
    ],
}
TYPE_MAP = {label.lower(): key for key, labels in _BY_TYPE.items() for label in labels}

# Only for a type the table above does not know yet. First match wins.
_KEYWORDS: list[tuple[str, str]] = [
    (r"afforestation|reforestation", "afforestation_reforestation"),
    (r"redd|avoided (forest|deforestation)", "redd_avoided_deforestation"),
    (r"forest management", "improved_forest_management"),
    (r"wetland|mangrove|seagrass|blue carbon|peat", "wetland_blue_carbon"),
    (r"grassland|soil|rangeland", "soil_carbon_grassland"),
    (r"agricultur|agroforest|rice|livestock|fertili", "agroforestry_agriculture"),
    (r"biochar", "biochar"),
    (r"weathering|alkalinity|mineraliz", "enhanced_weathering"),
    (r"air capture|carbon removal", "direct_air_capture_storage"),
    (r"methane|landfill|compost|waste|digester", "waste_methane"),
    (r"cookstove|water|efficien|lighting", "energy_efficiency_cookstoves"),
    (r"wind|solar|hydro|geothermal|renewable|biomass", "renewable_energy"),
    (r"refrigerant|hfc|n2o|sf6|pfc|cement|concrete|steel", "industrial_gases_process"),
    (r"vehicle|transport|truck|transit|shipping", "transport"),
]


def project_type(source_type: str | None) -> tuple[str, bool]:
    """(map type, True when the type is in the table). An unknown or missing type falls back on keywords, then "other"."""
    text = re.sub(r"\s+", " ", (source_type or "").strip().lower())
    if text in TYPE_MAP:
        return TYPE_MAP[text], True
    for pattern, key in _KEYWORDS:
        if re.search(pattern, text):
            return key, False
    return "other", False
