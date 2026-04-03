const searchForm = document.getElementById('search-form');
const resultsContainer = document.getElementById('results-container');
const upcomingContainer = document.getElementById('upcoming-concerts-container');
const scrapingBtn = document.getElementById('scraping-btn');
const scrapingStatus = document.getElementById('scraping-status');

// --- FONCTION POUR CHARGER LES CONCERTS À VENIR ---
async function loadUpcomingConcerts() {
    try {
        // Récupérer les 9 prochains concerts (triés par date)
        const response = await fetch('http://127.0.0.1:8000/api/concerts/upcoming?limit=9');
        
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
            const response = await fetch('http://127.0.0.1:8000/api/scraping/start', {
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

    // Ensure the results header is hidden until we have results
    function showResultsHeader(show) {
        let header = document.getElementById('results-header');
        if (show) {
            if (!header) {
                header = document.createElement('h1');
                header.id = 'results-header';
                header.className = 'titre-principal';
                header.textContent = 'Research results';
                resultsContainer.parentNode.insertBefore(header, resultsContainer);
            }
        } else {
            if (header) header.remove();
        }
    }

    showResultsHeader(false);

    const groupeNom = (document.getElementById('search-bar') ? document.getElementById('search-bar').value : '') || (document.getElementById('band') ? document.getElementById('band').value : '');
    const subgenre = document.getElementById('subgenre').value;
    const date = document.getElementById('date').value;
    const ville = document.getElementById('localisation').value; // On récupère la ville

    // On prépare l'URL de base de TON API
    const url = new URL('http://127.0.0.1:8000/api/concerts/search');
    
    if (groupeNom) url.searchParams.append('groupe_nom', groupeNom);
    if (subgenre) url.searchParams.append('subgenre', subgenre);
    if (date) url.searchParams.append('date', date);

    try {
        // --- GÉOCODAGE AVEC CACHE BACKEND ---
        // Si l'utilisateur a entré une ville, on utilise notre API avec cache
        let geocodingSuccess = false;
        
        if (ville) {
            console.log(`Géocodage de la ville : ${ville}...`);
            
            try {
                // Appel à notre API backend qui gère le cache
                const geoResponse = await fetch(
                    `http://127.0.0.1:8000/api/geocode?city=${encodeURIComponent(ville)}`
                );
                
                if (!geoResponse.ok) {
                    throw new Error(`Geocoding failed: ${geoResponse.status}`);
                }
                
                const geoData = await geoResponse.json();

                // On récupère les coordonnées depuis le cache ou Nominatim
                const lat = geoData.latitude;
                const lon = geoData.longitude;
                const displayName = geoData.display_name;
                const source = geoData.source; // 'cache' ou 'nominatim'
                
                console.log(`✅ Géocodage réussi (${source}) : ${displayName} (${lat}, ${lon})`);
                
                // On ajoute ces coordonnées à la requête vers l'API
                url.searchParams.append('lat', lat);
                url.searchParams.append('lon', lon);
                url.searchParams.append('radius_km', 50);
                geocodingSuccess = true;
            } catch (error) {
                console.error("Erreur de géocodage:", error);
            }
            
            // FALLBACK : Si le géocodage échoue, chercher par nom de ville directement
            if (!geocodingSuccess) {
                console.log(`⚠️ Géocodage échoué, recherche par nom de ville : ${ville}`);
                url.searchParams.append('ville', ville);
            }
        }
        // ---------------------------

        // Appel à TON API (maintenant avec lat/lon si dispo)
        const response = await fetch(url);
        
        if (!response.ok) throw new Error(`Erreur HTTP: ${response.status}`);

        const concerts = await response.json();

        resultsContainer.innerHTML = ''; 

        // Clear status
        if (statusEl) statusEl.textContent = '';

        if (concerts.length === 0) {
            // No results: remove the header and show a friendly message, but keep previous results visible
            showResultsHeader(false);
            // Show a transient message instead of clearing results
            if (statusEl) statusEl.textContent = 'No concerts found. Try another search!';
            return;
        }

        // Message informatif pour les recherches par date
        if (date) {
            const dateObj = new Date(date);
            const endDate = new Date(dateObj);
            endDate.setMonth(endDate.getMonth() + 3);
            
            const infoDiv = document.createElement('div');
            infoDiv.style.cssText = 'text-align: center; color: #00ffff; margin-bottom: 20px; padding: 15px; background: rgba(0,255,255,0.1); border-radius: 8px;';
            infoDiv.innerHTML = `
                <p style="margin: 0; font-size: 1.1rem;">
                    📅 Showing ${concerts.length} concerts from ${dateObj.toLocaleDateString()} to ${endDate.toLocaleDateString()}
                </p>
            `;
            resultsContainer.appendChild(infoDiv);
        }

        // We have results: ensure header is visible and render them (replace previous results)
        showResultsHeader(true);
        // Replace previous results with new ones
        resultsContainer.innerHTML = '';
        concerts.forEach(concert => {
            const card = document.createElement('div');
            card.className = 'evenement-card';
            const dateObj = new Date(concert.date_concert);
            const dateReadable = dateObj.toLocaleDateString() + ' ' + dateObj.toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'});

            // Conversion propre des genres (si c'est une liste ou une string)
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
                  <button class="buy-button">Details</button>
                </div>
            `;
            resultsContainer.appendChild(card);
        });

    } catch (error) {
        console.error('Erreur:', error);
        resultsContainer.innerHTML = '';
    }
});