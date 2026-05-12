const searchForm = document.getElementById('search-form');
const resultsContainer = document.getElementById('results-container');
const upcomingContainer = document.getElementById('upcoming-concerts-container');
const upcomingSection = document.getElementById('upcoming-section');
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

function showErrorMessage(message, action = null) {
    let statusEl = document.getElementById('results-status');
    if (!statusEl) {
        statusEl = document.createElement('div');
        statusEl.id = 'results-status';
        resultsContainer.parentNode.insertBefore(statusEl, resultsContainer);
    }
    statusEl.innerHTML = '';
    statusEl.style.cssText = 'text-align:center; color:#ff0000; background-color:#000000; padding:15px; border-radius:5px; margin-bottom:12px; font-weight:bold; font-size:1.1rem;';

    const messageEl = document.createElement('div');
    messageEl.textContent = message;
    statusEl.appendChild(messageEl);

    if (action && action.label && typeof action.onClick === 'function') {
        const actionBtn = document.createElement('button');
        actionBtn.type = 'button';
        actionBtn.textContent = action.label;
        actionBtn.className = 'search-button';
        actionBtn.style.cssText = 'margin-top: 14px;';
        actionBtn.addEventListener('click', action.onClick);
        statusEl.appendChild(actionBtn);
    }
}

async function showUpcomingConcertsFallback() {
    resultsContainer.innerHTML = '';
    showResultsHeader(false);
    const statusEl = document.getElementById('results-status');
    if (statusEl) statusEl.textContent = '';
    if (upcomingSection) upcomingSection.style.display = '';
    upcomingContainer.style.display = '';
    const upcomingBanner = document.querySelector('.upcoming-banner');
    if (upcomingBanner) upcomingBanner.style.display = '';
    await loadUpcomingConcerts();
    if (upcomingSection) {
        upcomingSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
}

function formatGenres(genres) {
    if (Array.isArray(genres)) {
        return genres.join(', ');
    }
    return genres || 'Unknown';
}

function formatDateLong(dateObj) {
    const days   = ['Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday'];
    const months = ['January','February','March','April','May','June',
                    'July','August','September','October','November','December'];
    const d = dateObj.getDate();
    const suffix = d % 10 === 1 && d !== 11 ? 'st'
                 : d % 10 === 2 && d !== 12 ? 'nd'
                 : d % 10 === 3 && d !== 13 ? 'rd' : 'th';
    return `${days[dateObj.getDay()]}, ${months[dateObj.getMonth()]} ${d}${suffix}, ${dateObj.getFullYear()}`;
}

function formatTimeLong(dateObj) {
    return dateObj.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit', hour12: true });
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

    const dateObj    = new Date(concert.date_concert);
    const dateLong   = formatDateLong(dateObj);
    const timeLong   = formatTimeLong(dateObj);
    const detailsUrl = concert.source_url || '';

    const venueLine    = concert.lieu_nom
        ? `<p class="event-details card-venue">${concert.lieu_nom}</p>` : '';
    const distanceLine = showDistance && typeof concert.distance_km === 'number'
        ? `<p class="event-details distance-line">${formatDistance(concert.distance_km)}</p>` : '';
    const priceLine    = concert.prix
        ? `<p class="event-details card-price">Starting from ${concert.prix}</p>` : '';

    const imageContent = concert.image_url
        ? `<img src="${concert.image_url}" alt="${concert.groupe_nom}" loading="lazy" onerror="this.outerHTML='<span style=\\'font-size:2.2rem;\\'>🤘</span>'">`
        : `<span style="font-size:2.2rem;">🤘</span>`;

    const calendarSvg = `<svg class="card-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 2a1 1 0 0 1 1 1v1h8V3a1 1 0 1 1 2 0v1h1a3 3 0 0 1 3 3v12a3 3 0 0 1-3 3H5a3 3 0 0 1-3-3V7a3 3 0 0 1 3-3h1V3a1 1 0 0 1 1-1Zm13 9H4v8a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-8ZM5 6a1 1 0 0 0-1 1v2h16V7a1 1 0 0 0-1-1H5Z"/></svg>`;
    const clockSvg    = `<svg class="card-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2a10 10 0 1 0 0 20A10 10 0 0 0 12 2Zm0 4a1 1 0 0 1 1 1v4.6l2.7 2.7a1 1 0 0 1-1.4 1.4l-3-3A1 1 0 0 1 11 12V7a1 1 0 0 1 1-1Z"/></svg>`;
    const pinSvg      = `<svg class="card-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2a7 7 0 0 1 7 7c0 4.29-2.9 8.29-6.27 11.84a1 1 0 0 1-1.46 0C7.9 17.29 5 13.29 5 9a7 7 0 0 1 7-7Zm0 4a3 3 0 1 0 0 6 3 3 0 0 0 0-6Z"/></svg>`;

    card.innerHTML = `
        <div class="card-image">${imageContent}</div>
        <div class="card-content">
            <h2 class="band-name">${concert.groupe_nom}</h2>
            <div class="card-info">
                ${venueLine}
                <p class="event-details">${pinSvg}${concert.lieu_ville}</p>
                <p class="event-details">${calendarSvg}${dateLong}</p>
                <p class="event-details">${clockSvg}${timeLong}</p>
                <p class="event-details">🎸 ${formatGenres(concert.subgenre)}</p>
                ${priceLine}
                ${distanceLine}
            </div>
            <div class="card-footer">
                <button class="details-button" data-details-url="${detailsUrl}">Details</button>
            </div>
        </div>
    `;

    const detailsBtn = card.querySelector('.details-button');
    if (detailsBtn) {
        const url = detailsBtn.dataset.detailsUrl;
        if (url && url.trim() !== '') {
            detailsBtn.addEventListener('click', () => {
                window.open(url, '_blank', 'noopener');
            });
        } else {
            detailsBtn.classList.add('disabled');
            detailsBtn.addEventListener('click', (e) => {
                e.preventDefault();
                alert('No detail link available for this concert yet.');
            });
        }
    }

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

function renderDateInfo(dateFrom, dateTo, totalConcerts) {
    if (!dateFrom && !dateTo) {
        return null;
    }

    let fromStr = 'any date';
    let toStr = 'any date';
    
    if (dateFrom) {
        const fromObj = new Date(dateFrom);
        fromStr = fromObj.toLocaleDateString();
    }
    if (dateTo) {
        const toObj = new Date(dateTo);
        toStr = toObj.toLocaleDateString();
    }

    const infoDiv = document.createElement('div');
    infoDiv.className = 'search-info-banner';
    infoDiv.innerHTML = `
        <p style="margin: 0; font-size: 1.1rem;">
            📅 Showing ${totalConcerts} concerts from ${fromStr} to ${toStr}
        </p>
    `;
    return infoDiv;
}

function renderStandardResults(concerts, dateFrom, dateTo) {
    resultsContainer.innerHTML = '';

    const infoDiv = renderDateInfo(dateFrom, dateTo, concerts.length);
    if (infoDiv) {
        resultsContainer.appendChild(infoDiv);
    }

    const grid = document.createElement('div');
    grid.className = 'evenements-container';
    concerts.forEach((concert) => {
        grid.appendChild(createConcertCard(concert));
    });
    resultsContainer.appendChild(grid);

    // Add reset button at the bottom
    const resetBtn = document.createElement('button');
    resetBtn.textContent = 'Redéfinir la recherche';
    resetBtn.className = 'search-button';
    resetBtn.style.cssText = 'margin-top: 30px; display: block; margin-left: auto; margin-right: auto;';
    resetBtn.addEventListener('click', () => {
        searchForm.reset();
        resultsContainer.innerHTML = '';
        if (upcomingSection) upcomingSection.style.display = '';
        upcomingContainer.style.display = '';
        const upcomingBanner = document.querySelector('.upcoming-banner');
        if (upcomingBanner) upcomingBanner.style.display = '';
        showResultsHeader(false);
        const statusEl = document.getElementById('results-status');
        if (statusEl) statusEl.textContent = '';
        window.scrollTo({ top: 0, behavior: 'smooth' });
    });
    resultsContainer.appendChild(resetBtn);
}

function renderSplitResults(generalConcerts, nearbyConcerts, dateFrom, dateTo) {
    resultsContainer.innerHTML = '';

    const infoDiv = renderDateInfo(dateFrom, dateTo, generalConcerts.length);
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
    // Add reset button at the bottom
    const resetBtn = document.createElement('button');
    resetBtn.textContent = 'Redéfinir la recherche';
    resetBtn.className = 'search-button';
    resetBtn.style.cssText = 'margin-top: 30px; display: block; margin-left: auto; margin-right: auto;';
    resetBtn.addEventListener('click', () => {
        searchForm.reset();
        resultsContainer.innerHTML = '';
        if (upcomingSection) upcomingSection.style.display = '';
        upcomingContainer.style.display = '';
        const upcomingBanner = document.querySelector('.upcoming-banner');
        if (upcomingBanner) upcomingBanner.style.display = '';
        showResultsHeader(false);
        const statusEl = document.getElementById('results-status');
        if (statusEl) statusEl.textContent = '';
        window.scrollTo({ top: 0, behavior: 'smooth' });
    });
    resultsContainer.appendChild(resetBtn);}

function buildSearchUrl({ groupeNom, subgenre, dateFrom, dateTo, ville, lat, lon, radiusKm, sortByDistance = false, limit }) {
    const url = new URL(`${API_BASE_URL}/api/concerts/search`);

    if (groupeNom) url.searchParams.append('groupe_nom', groupeNom);
    if (subgenre) url.searchParams.append('subgenre', subgenre);
    if (dateFrom) url.searchParams.append('date_from', dateFrom);
    if (dateTo) url.searchParams.append('date_to', dateTo);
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

async function loadUpcomingConcerts() {
    try {
        // Récupérer les 9 prochains concerts (triés par date)
        const response = await fetch(`${API_BASE_URL}/api/concerts/upcoming?limit=20`);
        
        if (!response.ok) {
            throw new Error(`HTTP error: ${response.status}`);
        }
        
        const concerts = await response.json();
        
        upcomingContainer.innerHTML = '';
        
        if (concerts.length === 0) {
            upcomingContainer.innerHTML = `
                <div style="text-align: center; color: white; padding: 40px;">
                    <p style="font-size: 1.2rem; margin-bottom: 20px;">🎸 Pas encore de concerts affichés pour le moment.</p>
                    <p style="color: #bbb;">On ajoute régulièrement de nouvelles dates metal en France. Reviens un peu plus tard.</p>
                </div>
            `;
            return;
        }
        
        concerts.forEach(concert => {
            upcomingContainer.appendChild(createConcertCard(concert));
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

searchForm.addEventListener('submit', async function(event) {
    event.preventDefault(); 
    
    // Clear previous search results and hide upcoming concerts
    resultsContainer.innerHTML = '';
    if (upcomingSection) upcomingSection.style.display = 'none';
    upcomingContainer.style.display = 'none';
    const upcomingBanner = document.querySelector('.upcoming-banner');
    if (upcomingBanner) upcomingBanner.style.display = 'none';
    
    // Show a small status message while searching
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
    const dateFrom = document.getElementById('date-from').value;
    const dateTo = document.getElementById('date-to').value;
    const ville = document.getElementById('localisation').value.trim();

    try {
        if (ville) {
            let searchUrl = buildSearchUrl({ groupeNom, subgenre, dateFrom, dateTo });

            try {
                const geoData = await geocodeCity(ville);
                searchUrl = buildSearchUrl({
                    groupeNom,
                    subgenre,
                    dateFrom,
                    dateTo,
                    lat: geoData.latitude,
                    lon: geoData.longitude,
                    radiusKm: DEFAULT_LOCATION_RADIUS_KM
                });
            } catch (error) {
                console.error('Erreur de géocodage:', error);
                searchUrl = buildSearchUrl({ groupeNom, subgenre, dateFrom, dateTo, ville });
            }
            const concerts = await fetchConcerts(searchUrl);
            if (statusEl) statusEl.textContent = '';

            if (concerts.length === 0) {
                showResultsHeader(false);
                showErrorMessage('No concerts found. Try another search!', {
                    label: 'Voir les concerts à venir',
                    onClick: showUpcomingConcertsFallback
                });
                return;
            }

            showResultsHeader(true);
            renderStandardResults(concerts, dateFrom, dateTo);
            return;
        }

        const generalSearchUrl = buildSearchUrl({ groupeNom, subgenre, dateFrom, dateTo });
        const generalConcerts = await fetchConcerts(generalSearchUrl);
        if (statusEl) statusEl.textContent = '';

        if (generalConcerts.length === 0) {
            showResultsHeader(false);
            showErrorMessage('No concerts found. Try another search!', {
                label: 'Voir les concerts à venir',
                onClick: showUpcomingConcertsFallback
            });
            return;
        }

        showResultsHeader(true);
        renderStandardResults(generalConcerts, dateFrom, dateTo);

        try {
            const position = await getCurrentPositionWithTimeout();
            const nearbySearchUrl = buildSearchUrl({
                groupeNom,
                subgenre,
                dateFrom,
                dateTo,
                lat: position.lat,
                lon: position.lon,
                sortByDistance: true,
                limit: NEARBY_RESULTS_LIMIT
            });

            const nearbyConcerts = await fetchConcerts(nearbySearchUrl);
            if (nearbyConcerts.length > 0) {
                renderSplitResults(generalConcerts, nearbyConcerts, dateFrom, dateTo);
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

// Trigger search on Enter key in any input field
searchForm.addEventListener('keypress', function(event) {
    if (event.key === 'Enter') {
        const activeElement = event.target;
        // Don't trigger on reset button
        if (!activeElement.classList.contains('search-button') || activeElement.type !== 'reset') {
            event.preventDefault();
            searchForm.dispatchEvent(new Event('submit'));
        }
    }
});

// ─── Logique du modal de soumission ───────────────────────────────────────
(function () {
    const btn     = document.getElementById('submit-concert-btn');
    const modal   = document.getElementById('submit-modal');
    const backdrop = document.getElementById('modal-backdrop');
    const closeBtn = document.getElementById('modal-close-btn');
    const form    = document.getElementById('submit-form');
    const feedback = document.getElementById('submit-feedback');
    const submitBtn = document.getElementById('modal-submit-btn');

    function openModal() {
        modal.hidden = false;
        document.body.style.overflow = 'hidden';
        form.querySelector('#s-groupe').focus();
    }
    function closeModal() {
        modal.hidden = true;
        document.body.style.overflow = '';
    }

    btn.addEventListener('click', openModal);
    closeBtn.addEventListener('click', closeModal);
    backdrop.addEventListener('click', closeModal);
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && !modal.hidden) closeModal();
    });

    function showFeedback(msg, type) {
        feedback.textContent = msg;
        feedback.className = `modal-feedback ${type}`;
        feedback.hidden = false;
    }

    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        feedback.hidden = true;

        const data = {
            groupe_nom:    form.groupe_nom.value.trim(),
            subgenre:      form.subgenre.value,
            date_concert:  form.date_concert.value,
            lieu_ville:    form.lieu_ville.value.trim(),
            lieu_nom:      form.lieu_nom.value.trim() || null,
            source_url:    form.source_url.value.trim() || null,
            contact_email: form.contact_email.value.trim(),
            website:       form.website.value,  // honeypot
        };

        if (!data.groupe_nom || !data.subgenre || !data.date_concert || !data.lieu_ville || !data.contact_email) {
            showFeedback('Please fill in all required fields.', 'error');
            return;
        }

        submitBtn.disabled = true;
        submitBtn.textContent = 'Sending…';

        try {
            const resp = await fetch(`${API_BASE_URL}/api/concerts/submit`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(data),
            });
            const result = await resp.json();

            if (resp.ok) {
                showFeedback('✅ ' + (result.message || 'Submission received! Thank you.'), 'success');
                form.reset();
                submitBtn.disabled = false;
                submitBtn.textContent = 'Submit for review';
            } else {
                showFeedback('❌ ' + (result.detail || 'Submission failed.'), 'error');
                submitBtn.disabled = false;
                submitBtn.textContent = 'Submit for review';
            }
        } catch (err) {
            showFeedback('❌ Network error. Please try again.', 'error');
            submitBtn.disabled = false;
            submitBtn.textContent = 'Submit for review';
        }
    });
})();

// Restore upcoming concerts when form is reset
searchForm.addEventListener('reset', function() {
    resultsContainer.innerHTML = '';
    if (upcomingSection) upcomingSection.style.display = '';
    upcomingContainer.style.display = '';
    const upcomingBanner = document.querySelector('.upcoming-banner');
    if (upcomingBanner) upcomingBanner.style.display = '';
    showResultsHeader(false);
    const statusEl = document.getElementById('results-status');
    if (statusEl) statusEl.textContent = '';
});
