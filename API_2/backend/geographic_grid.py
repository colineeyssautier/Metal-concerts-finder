# -*- coding: utf-8 -*-
"""
Geographic grid module for France
Dynamically generates search points spaced by configurable distance
No hardcoded city lists - uses grid-based approach
"""

import math
import warnings
from typing import List, Tuple
from geopy.geocoders import Nominatim
import time

from geo_constants import FRANCE_BOUNDS, DEFAULT_GRID_SIZE_KM

LEGACY_ALIAS_REMOVAL_NOTE = "Deprecated legacy alias kept temporarily; remove after callers migrate to France-only names."

# Conversion approximative: à l'équateur, 1° = 111.32 km
# À 50° de latitude, 1° longitude = 111.32 * cos(50°) ≈ 71.5 km
# À 50° de latitude, 1° latitude = 111.32 km (constant)
KM_PER_DEGREE_LAT = 111.32  # Constant à toutes les latitudes
KM_PER_DEGREE_LON_AT_EQUATOR = 111.32

def km_to_degrees_lat(km: float) -> float:
    """Convertit des km en degrés de latitude"""
    return km / KM_PER_DEGREE_LAT

def km_to_degrees_lon(km: float, latitude: float) -> float:
    """Convertit des km en degrés de longitude à une latitude donnée"""
    cos_lat = math.cos(math.radians(latitude))
    return km / (KM_PER_DEGREE_LON_AT_EQUATOR * cos_lat)

def generate_france_grid(grid_size_km: int = DEFAULT_GRID_SIZE_KM) -> List[Tuple[float, float, str]]:
    """
    Génère une grille de points de recherche centrée sur la France
    
    Args:
        grid_size_km: Taille de chaque cellule du grid en km (default: 30km)
    
    Returns:
        Liste de tuples (latitude, longitude, cell_id)
    """
    grid_points = []
    
    # Latitude moyenne de la zone cible pour le calcul de longitude
    avg_latitude = (FRANCE_BOUNDS['min_lat'] + FRANCE_BOUNDS['max_lat']) / 2
    
    # Convertir les tailles de grid en degrés
    lat_step = km_to_degrees_lat(grid_size_km)
    lon_step = km_to_degrees_lon(grid_size_km, avg_latitude)
    
    print("[GRID] Generating geographic grid")
    print(f"   Cell size: {grid_size_km}km x {grid_size_km}km")
    print(f"   Latitude step: {lat_step:.3f} degrees")
    print(f"   Longitude step: {lon_step:.3f} degrees")
    
    # Parcourir la grille
    cell_id = 0
    lat = FRANCE_BOUNDS['min_lat']
    
    while lat < FRANCE_BOUNDS['max_lat']:
        lon = FRANCE_BOUNDS['min_lon']
        
        while lon < FRANCE_BOUNDS['max_lon']:
            # Point central de la cellule
            center_lat = lat + lat_step / 2
            center_lon = lon + lon_step / 2
            
            # Vérifier que le point est dans les limites
            if (FRANCE_BOUNDS['min_lat'] <= center_lat <= FRANCE_BOUNDS['max_lat'] and
                FRANCE_BOUNDS['min_lon'] <= center_lon <= FRANCE_BOUNDS['max_lon']):
                
                grid_points.append((center_lat, center_lon, f"cell_{cell_id}"))
                cell_id += 1
            
            lon += lon_step
        
        lat += lat_step
    
    print(f"   ✅ Grille générée: {len(grid_points)} cellules de recherche\n")
    
    return grid_points

def get_grid_point_info(lat: float, lon: float, grid_size_km: int = DEFAULT_GRID_SIZE_KM) -> dict:
    """
    Retourne les informations sur une cellule de grid
    
    Args:
        lat: Latitude du centre de la cellule
        lon: Longitude du centre de la cellule
        grid_size_km: Taille de la cellule en km
    
    Returns:
        Dict avec les limites de la cellule et le rayon de recherche
    """
    avg_latitude = (FRANCE_BOUNDS['min_lat'] + FRANCE_BOUNDS['max_lat']) / 2
    
    lat_offset = km_to_degrees_lat(grid_size_km / 2)
    lon_offset = km_to_degrees_lon(grid_size_km / 2, avg_latitude)
    
    return {
        'center_lat': lat,
        'center_lon': lon,
        'min_lat': lat - lat_offset,
        'max_lat': lat + lat_offset,
        'min_lon': lon - lon_offset,
        'max_lon': lon + lon_offset,
        'search_radius_km': grid_size_km / 1.4,  # Rayon du cercle inscrit
    }

def find_nearest_city_to_grid_point(lat: float, lon: float) -> Tuple[str, float, float]:
    """
    Trouve la ville la plus proche d'un point de grid
    Utile pour les API qui nécessitent un nom de ville
    
    Args:
        lat: Latitude du point
        lon: Longitude du point
    
    Returns:
        Tuple (nom_ville, lat, lon) ou None
    """
    try:
        geolocator = Nominatim(user_agent="metal_concert_grid_finder")
        time.sleep(1)  # Respecter les limites de l'API
        
        location = geolocator.reverse(f"{lat}, {lon}", language='en', timeout=10)
        
        if location:
            # Extraire le nom de la ville de l'adresse
            address_parts = location.address.split(',')
            # Retourner le plus petit administratif qui n'est pas un code postal
            for part in reversed(address_parts[:-1]):
                part = part.strip()
                if len(part) < 40 and not part.isdigit():  # Pas un code postal
                    return part, lat, lon
        
        return None, None, None
        
    except Exception as e:
        print(f"⚠️ Erreur reverse geocoding ({lat}, {lon}): {e}")
        return None, None, None

def get_france_bounds_grid_cells(grid_size_km: int = DEFAULT_GRID_SIZE_KM) -> List[dict]:
    """
    Retourne les bounding boxes de toutes les cellules du grid
    Utile pour les APIs qui acceptent des limites géographiques
    
    Args:
        grid_size_km: Taille de chaque cellule en km
    
    Returns:
        Liste de dicts avec les détails de chaque cellule
    """
    grid_points = generate_france_grid(grid_size_km)
    cells = []
    
    for lat, lon, cell_id in grid_points:
        info = get_grid_point_info(lat, lon, grid_size_km)
        info['cell_id'] = cell_id
        cells.append(info)
    
    return cells


def generate_europe_grid(grid_size_km: int = DEFAULT_GRID_SIZE_KM) -> List[Tuple[float, float, str]]:
    """Alias legacy déprécié vers generate_france_grid."""
    warnings.warn(
        f"generate_europe_grid() is deprecated; use generate_france_grid() instead. {LEGACY_ALIAS_REMOVAL_NOTE}",
        DeprecationWarning,
        stacklevel=2,
    )
    return generate_france_grid(grid_size_km)


def get_europe_bounds_grid_cells(grid_size_km: int = DEFAULT_GRID_SIZE_KM) -> List[dict]:
    """Alias legacy déprécié vers get_france_bounds_grid_cells."""
    warnings.warn(
        f"get_europe_bounds_grid_cells() is deprecated; use get_france_bounds_grid_cells() instead. {LEGACY_ALIAS_REMOVAL_NOTE}",
        DeprecationWarning,
        stacklevel=2,
    )
    return get_france_bounds_grid_cells(grid_size_km)

if __name__ == "__main__":
    # Test
    print("Test du module de grid géographique\n")
    
    # Generate grid
    grid = generate_france_grid(grid_size_km=DEFAULT_GRID_SIZE_KM)
    
    print(f"Premiers 5 points du grid:")
    for i, (lat, lon, cell_id) in enumerate(grid[:5]):
        print(f"  {cell_id}: ({lat:.2f}, {lon:.2f})")
    
    # Show grid info for first point
    if grid:
        info = get_grid_point_info(grid[0][0], grid[0][1])
        print(f"\nDétails de la première cellule:")
        print(f"  Limites: {info['min_lat']:.2f}°N-{info['max_lat']:.2f}°N, {info['min_lon']:.2f}°E-{info['max_lon']:.2f}°E")
        print(f"  Rayon de recherche: {info['search_radius_km']:.1f}km")
