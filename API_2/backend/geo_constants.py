"""Constantes géographiques partagées pour la couverture France."""

FRANCE_BOUNDS = {
    "min_lat": 41.0,
    "max_lat": 51.0,
    "min_lon": -5.0,
    "max_lon": 10.0,
}

DEFAULT_GRID_SIZE_KM = 30


def is_in_france_bounds(lat: float, lon: float) -> bool:
    return (
        FRANCE_BOUNDS["min_lat"] <= lat <= FRANCE_BOUNDS["max_lat"]
        and FRANCE_BOUNDS["min_lon"] <= lon <= FRANCE_BOUNDS["max_lon"]
    )
