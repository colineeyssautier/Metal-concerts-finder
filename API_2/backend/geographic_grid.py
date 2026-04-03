# -*- coding: utf-8 -*-
"""
Geographic grid module for Europe
Dynamically generates search points spaced ~100km apart
No hardcoded city lists - uses grid-based approach
"""

import math
from typing import List, Tuple
from geopy.geocoders import Nominatim
import time

# Limites géographiques de l'Europe (excluant l'Afrique du Nord)
# Longitude: -10°W à 40°E (50° de largeur)
# Latitude: 36.5°N à 71°N (34.5° de hauteur)
EUROPE_BOUNDS = {
    'min_lat': 36.5,     # Sud (Méditerranée, première île de Grèce)
    'max_lat': 71.0,     # Nord (Norvège)
    'min_lon': -10.0,    # Ouest (Portugal)
    'max_lon': 40.0,     # Est (Russie)
}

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

def generate_europe_grid(grid_size_km: int = 100) -> List[Tuple[float, float, str]]:
    """
    Génère une grille de points de recherche sur l'Europe
    
    Args:
        grid_size_km: Taille de chaque cellule du grid en km (default: 100km)
    
    Returns:
        Liste de tuples (latitude, longitude, cell_id)
    """
    grid_points = []
    
    # Latitude moyenne de l'Europe pour le calcul de longitude
    avg_latitude = (EUROPE_BOUNDS['min_lat'] + EUROPE_BOUNDS['max_lat']) / 2
    
    # Convertir les tailles de grid en degrés
    lat_step = km_to_degrees_lat(grid_size_km)
    lon_step = km_to_degrees_lon(grid_size_km, avg_latitude)
    
    print("[GRID] Generating geographic grid")
    print(f"   Cell size: {grid_size_km}km x {grid_size_km}km")
    print(f"   Latitude step: {lat_step:.3f} degrees")
    print(f"   Longitude step: {lon_step:.3f} degrees")
    
    # Parcourir la grille
    cell_id = 0
    lat = EUROPE_BOUNDS['min_lat']
    
    while lat < EUROPE_BOUNDS['max_lat']:
        lon = EUROPE_BOUNDS['min_lon']
        
        while lon < EUROPE_BOUNDS['max_lon']:
            # Point central de la cellule
            center_lat = lat + lat_step / 2
            center_lon = lon + lon_step / 2
            
            # Vérifier que le point est dans les limites
            if (EUROPE_BOUNDS['min_lat'] <= center_lat <= EUROPE_BOUNDS['max_lat'] and
                EUROPE_BOUNDS['min_lon'] <= center_lon <= EUROPE_BOUNDS['max_lon']):
                
                grid_points.append((center_lat, center_lon, f"cell_{cell_id}"))
                cell_id += 1
            
            lon += lon_step
        
        lat += lat_step
    
    print(f"   ✅ Grille générée: {len(grid_points)} cellules de recherche\n")
    
    return grid_points

def get_grid_point_info(lat: float, lon: float, grid_size_km: int = 100) -> dict:
    """
    Retourne les informations sur une cellule de grid
    
    Args:
        lat: Latitude du centre de la cellule
        lon: Longitude du centre de la cellule
        grid_size_km: Taille de la cellule en km
    
    Returns:
        Dict avec les limites de la cellule et le rayon de recherche
    """
    avg_latitude = (EUROPE_BOUNDS['min_lat'] + EUROPE_BOUNDS['max_lat']) / 2
    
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
    Trouve la ville europenne la plus proche d'un point de grid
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

def get_europe_bounds_grid_cells(grid_size_km: int = 100) -> List[dict]:
    """
    Retourne les bounding boxes de toutes les cellules du grid
    Utile pour les APIs qui acceptent des limites géographiques
    
    Args:
        grid_size_km: Taille de chaque cellule en km
    
    Returns:
        Liste de dicts avec les détails de chaque cellule
    """
    grid_points = generate_europe_grid(grid_size_km)
    cells = []
    
    for lat, lon, cell_id in grid_points:
        info = get_grid_point_info(lat, lon, grid_size_km)
        info['cell_id'] = cell_id
        cells.append(info)
    
    return cells

if __name__ == "__main__":
    # Test
    print("Test du module de grid géographique\n")
    
    # Generate grid
    grid = generate_europe_grid(grid_size_km=100)
    
    print(f"Premiers 5 points du grid:")
    for i, (lat, lon, cell_id) in enumerate(grid[:5]):
        print(f"  {cell_id}: ({lat:.2f}, {lon:.2f})")
    
    # Show grid info for first point
    if grid:
        info = get_grid_point_info(grid[0][0], grid[0][1])
        print(f"\nDétails de la première cellule:")
        print(f"  Limites: {info['min_lat']:.2f}°N-{info['max_lat']:.2f}°N, {info['min_lon']:.2f}°E-{info['max_lon']:.2f}°E")
        print(f"  Rayon de recherche: {info['search_radius_km']:.1f}km")
