const searchForm = document.getElementById('search-form');
const resultsContainer = document.getElementById('results-container');
const upcomingContainer = document.getElementById('upcoming-concerts-container');
const scrapingBtn = document.getElementById('scraping-btn');
const scrapingStatus = document.getElementById('scraping-status');
const API_BASE_URL = 'https://metal-finder-api.fly.dev';
const DEFAULT_LOCATION_RADIUS_KM = 30;
const NEARBY_RESULTS_LIMIT = 5;

function showResultsHeader(show) {
    let header = document.getElementById('results-header');
    if (show) {
        if (!header) {
            header = document.createElement('h1');
            header.id = 'results-header';
            header.className = 'titre-principal';
            header.textContent = 'Search results';
            resultsContainer.parentNode.insertBefore(header, resultsContainer);
        }
    } else if (header) {
        header.remove();
    }
}

function formatGenres(genres) {
    if (Array.isArray(genres)) {
        return genres.join(', ');
    }
    return genres || 'Unknown';
}

function formatDistance(distanceKm) {
    if (typeof distanceKm !== 'number') {
        return '';
    }
    return `${distanceKm.toFixed(1)} km away`;
}

function createConcertCard(concert, options = {}) {
    const { showDistance = false } = options;
    const card = document.createElement('div');
    card.className = 'evenement-card';

    const dateObj = new Date(concert.date_concert);
    const dateReadable = `${dateObj.toLocaleDateString()} ${dateObj.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}`;
    const distanceLine = showDistance && typeof concert.distance_km === 'number'
        ? `<p class="event-details distance-line">Distance: ${formatDistance(concert.distance_km)}</p>`
        : '';

    card.innerHTML = `
        <div class="card-image" style="background-color: #333; display:flex; align-items:center; justify-content:center;">
            <span style="font-size: 2rem;">🤘</span>
        </div>
        <div class="card-content">
          <h3 class="band-name">${concert.groupe_nom}</h3>
          <p class="event-details" style="color: #bbb;">Genre: ${formatGenres(concert.subgenre)}</p>
          <p class="event-details">📍 ${concert.lieu_ville}</p>
          <p class="event-details">🗓️ ${dateReadable}</p>
          ${distanceLine}
          <button class="buy-button">Details</button>
        </div>
    `;

    return card;
}

function createResultsSection(title, concerts, options = {}) {
    const section = document.createElement('section');
    section.className = 'results-section';

    const titleEl = document.createElement('h2');
    titleEl.className = 'results-section-title';
    titleEl.textContent = title;
    section.appendChild(titleEl);

    const grid = document.createElement('div');
    grid.className = 'evenements-container';
    concerts.forEach((concert) => {
        grid.appendChild(createConcertCard(concert, options));
    });

    section.appendChild(grid);
    return section;
}

function renderDateInfo(date, totalConcerts) {
    if (!date) {
        return null;
    }

    const dateObj = new Date(date);
    const endDate = new Date(dateObj);
    endDate.setMonth(endDate.getMonth() + 3);

    const infoDiv = document.createElement('div');
    infoDiv.className = 'search-info-banner';
    infoDiv.innerHTML = `
        <p style="margin: 0; font-size: 1.1rem;">
            📅 Showing ${totalConcerts} concerts from ${dateObj.toLocaleDateString()} to ${endDate.toLocaleDateString()}
        </p>
    `;
    return infoDiv;
}

function renderStandardResults(concerts, date) {
    resultsContainer.innerHTML = '';

    const infoDiv = renderDateInfo(date, concerts.length);
    if (infoDiv) {
        resultsContainer.appendChild(infoDiv);
    }

    const grid = document.createElement('div');
    grid.className = 'evenements-container';
    concerts.forEach((concert) => {
        grid.appendChild(createConcertCard(concert));
    });
    resultsContainer.appendChild(grid);
}

function renderSplitResults(generalConcerts, nearbyConcerts, date) {
    resultsContainer.innerHTML = '';

    const infoDiv = renderDateInfo(date, generalConcerts.length);
    if (infoDiv) {
        resultsContainer.appendChild(infoDiv);
    }

    const nearbyIds = new Set(
        nearbyConcerts
            .map((concert) => concert.id)
            .filter((id) => id !== undefined && id !== null)
    );

    const remainingGeneralConcerts = nearbyIds.size > 0
        ? generalConcerts.filter((concert) => !nearbyIds.has(concert.id))
        : generalConcerts;

    if (nearbyConcerts.length > 0) {
        resultsContainer.appendChild(
            createResultsSection('Résultats les plus proches', nearbyConcerts, { showDistance: true })
        );
    }

    if (remainingGeneralConcerts.length > 0) {
        resultsContainer.appendChild(
            createResultsSection('Résultats généraux', remainingGeneralConcerts)
        );
    }
}

function buildSearchUrl({ groupeNom, subgenre, date, ville, lat, lon, radiusKm, sortByDistance = false, limit }) {
    const url = new URL(`${API_BASE_URL}/api/concerts/search`);

    if (groupeNom) url.searchParams.append('groupe_nom', groupeNom);
    if (subgenre) url.searchParams.append('subgenre', subgenre);
    if (date) url.searchParams.append('date', date);
    if (ville) url.searchParams.append('ville', ville);
    if (lat !== undefined && lon !== undefined) {
        url.searchParams.append('lat', lat);
        url.searchParams.append('lon', lon);
    }
    if (radiusKm !== undefined) url.searchParams.append('radius_km', radiusKm);
    if (sortByDistance) url.searchParams.append('sort_by_distance', 'true');
    if (limit !== undefined) url.searchParams.append('limit', limit);

    return url;
}

async function fetchConcerts(url) {
    const response = await fetch(url);
    if (!response.ok) {
        throw new Error(`HTTP error: ${response.status}`);
    }
    return response.json();
}

async function geocodeCity(ville) {
    const response = await fetch(
        `${API_BASE_URL}/api/geocode?city=${encodeURIComponent(ville)}`
    );

    if (!response.ok) {
        throw new Error(`Geocoding failed: ${response.status}`);
    }

    return response.json();
}

function getCurrentPositionWithTimeout(timeoutMs = 4000) {
    return new Promise((resolve, reject) => {
        if (!navigator.geolocation) {
            reject(new Error('Geolocation unavailable'));
            return;
        }

        let settled = false;
        const timer = window.setTimeout(() => {
            if (settled) return;
            settled = true;
            reject(new Error('Geolocation timeout'));
        }, timeoutMs);

        navigator.geolocation.getCurrentPosition(
            (position) => {
                if (settled) return;
                settled = true;
                window.clearTimeout(timer);
                resolve({
                    lat: position.coords.latitude,
                    lon: position.coords.longitude
                });
            },
            (error) => {
                if (settled) return;
                settled = true;
                window.clearTimeout(timer);
                reject(error);
            },
            {
                enableHighAccuracy: false,
                timeout: timeoutMs,
                maximumAge: 300000
            }
        );
    });
}

// --- FONCTION POUR CHARGER LES CONCERTS À VENIR ---
async function loadUpcomingConcerts() {
    try {
        // Récupérer les 9 prochains concerts (triés par date)
        const response = await fetch(`${API_BASE_URL}/api/concerts/upcoming?limit=9`);
        
        if (!response.ok) {
            throw new Error(`HTTP error: ${response.status}`);
        }
        
        const concerts = await response.json();
        
        upcomingContainer.innerHTML = '';
        
        if (concerts.length === 0) {
            upcomingContainer.innerHTML = `
                <div style="text-align: center; color: white; padding: 40px;">
                    <p style="font-size: 1.2rem; margin-bottom: 20px;">🎸 No concerts in database yet!</p>
                    <p style="color: #bbb;">Click the "Update Database (Admin)" button above to fetch metal concerts from the web.</p>
                </div>
            `;
            return;
        }
        
        concerts.forEach(concert => {
            const card = document.createElement('div');
            card.className = 'evenement-card';
            const dateObj = new Date(concert.date_concert);
            const dateReadable = dateObj.toLocaleDateString() + ' ' + dateObj.toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'});
            
            let genres = concert.subgenre;
            if (Array.isArray(genres)) genres = genres.join(', ');
            
                        card.innerHTML = `
                                <div class="card-image" style="background-color: #333; display:flex; align-items:center; justify-content:center;">
                                        <span style="font-size: 2rem;">🤘</span>
                                </div>
                                <div class="card-content">
                                    <h3 class="band-name">${concert.groupe_nom}</h3>
                                    <p class="event-details" style="color: #bbb;">Genre: ${genres}</p>
                                    <p class="event-details">📍 ${concert.lieu_ville}</p>
                                    <p class="event-details">🗓️ ${dateReadable}</p>
                                    <div class="card-actions">
                                        <button class="buy-button details-button">Details</button>
                                        <button class="ticket-button" data-ticket-url="${concert.ticket_url || ''}">Get Tickets</button>
                                    </div>
                                </div>
                        `;
                        upcomingContainer.appendChild(card);

                        // Attach behavior to ticket button: open link if provided, otherwise show a placeholder message
                        const ticketBtn = card.querySelector('.ticket-button');
                        if (ticketBtn) {
                            const url = ticketBtn.dataset.ticketUrl;
                            if (url && url.trim() !== '') {
                                ticketBtn.addEventListener('click', () => {
                                    window.open(url, '_blank', 'noopener');
                                });
                            } else {
                                ticketBtn.classList.add('disabled');
                                ticketBtn.addEventListener('click', (e) => {
                                    e.preventDefault();
                                    // Friendly placeholder for future behaviour
                                    alert('Ticket links will be available when the site is live.');
                                });
                            }
                        }
        });
        
    } catch (error) {
        console.error('Error loading upcoming concerts:', error);
        upcomingContainer.innerHTML = '';
    }
}

// Charger les concerts à venir au chargement de la page
window.addEventListener('DOMContentLoaded', () => {
    loadUpcomingConcerts();
});

// --- NOUVEAU : BOUTON DE SCRAPING ---
if (scrapingBtn) {
    scrapingBtn.addEventListener('click', async function() {
        scrapingStatus.textContent = '⏳ Scraping en cours...';
        scrapingBtn.disabled = true;
        
        try {
            const response = await fetch(`${API_BASE_URL}/api/scraping/start`, {
                method: 'POST',
                headers: {
                    'x-api-key': 'changeme' // Même clé que dans l'API
                }
            });
            
            const data = await response.json();
            
            if (response.ok) {
                scrapingStatus.textContent = '✅ ' + data.message;
                
                // Recharger les concerts après 3 secondes
                setTimeout(() => {
                    loadUpcomingConcerts();
                    scrapingStatus.textContent = '';
                    scrapingBtn.disabled = false;
                }, 3000);
            } else {
                scrapingStatus.textContent = '❌ Erreur: ' + data.detail;
                scrapingBtn.disabled = false;
            }
        } catch (error) {
            console.error('Erreur:', error);
            scrapingStatus.textContent = '❌ Impossible de contacter l\'API';
            scrapingBtn.disabled = false;
        }
    });
}

searchForm.addEventListener('submit', async function(event) {
    event.preventDefault(); 
    // Show a small status message while searching, but keep previous results visible
    let statusEl = document.getElementById('results-status');
    if (!statusEl) {
        statusEl = document.createElement('div');
        statusEl.id = 'results-status';
        statusEl.style.cssText = 'text-align:center; color:#00ffff; margin-bottom:12px;';
        resultsContainer.parentNode.insertBefore(statusEl, resultsContainer);
    }
    statusEl.textContent = 'Searching for heavy sounds...';

    showResultsHeader(false);

    const groupeNom = (document.getElementById('search-bar') ? document.getElementById('search-bar').value : '') || (document.getElementById('band') ? document.getElementById('band').value : '');
    const subgenre = document.getElementById('subgenre').value;
    const date = document.getElementById('date').value;
    const ville = document.getElementById('localisation').value.trim();

    try {
        if (ville) {
            let searchUrl = buildSearchUrl({ groupeNom, subgenre, date });

            try {
                const geoData = await geocodeCity(ville);
                searchUrl = buildSearchUrl({
                    groupeNom,
                    subgenre,
                    date,
                    lat: geoData.latitude,
                    lon: geoData.longitude,
                    radiusKm: DEFAULT_LOCATION_RADIUS_KM
                });
            } catch (error) {
                console.error('Erreur de géocodage:', error);
                searchUrl = buildSearchUrl({ groupeNom, subgenre, date, ville });
            }
            const concerts = await fetchConcerts(searchUrl);
            if (statusEl) statusEl.textContent = '';

            if (concerts.length === 0) {
                showResultsHeader(false);
                statusEl.textContent = 'No concerts found. Try another search!';
                return;
            }

            showResultsHeader(true);
            renderStandardResults(concerts, date);
            return;
        }

        const generalSearchUrl = buildSearchUrl({ groupeNom, subgenre, date });
        const generalConcerts = await fetchConcerts(generalSearchUrl);
        if (statusEl) statusEl.textContent = '';

        if (generalConcerts.length === 0) {
            showResultsHeader(false);
            statusEl.textContent = 'No concerts found. Try another search!';
            return;
        }

        showResultsHeader(true);
        renderStandardResults(generalConcerts, date);

        try {
            const position = await getCurrentPositionWithTimeout();
            const nearbySearchUrl = buildSearchUrl({
                groupeNom,
                subgenre,
                date,
                lat: position.lat,
                lon: position.lon,
                sortByDistance: true,
                limit: NEARBY_RESULTS_LIMIT
            });

            const nearbyConcerts = await fetchConcerts(nearbySearchUrl);
            if (nearbyConcerts.length > 0) {
                renderSplitResults(generalConcerts, nearbyConcerts, date);
            }
        } catch (error) {
            console.info('Geolocation unavailable or refused:', error);
        }

    } catch (error) {
        console.error('Erreur:', error);
        resultsContainer.innerHTML = '';
        showResultsHeader(false);
        if (statusEl) statusEl.textContent = 'Unable to load search results right now.';
    }
});
