# Metal Concert Finder - Complete Setup Guide

## Overview

This is a metal concert discovery platform for Europe using dynamic geographic grid-based scraping.

### Architecture
- **Frontend**: Static HTML/CSS/JS website (served on port 8080)
- **Backend**: Python FastAPI server (runs on port 8000)
- **Database**: SQLite (concerts.db)
- **Scraping**: Continuous grid-based system (no hardcoded city lists)

## Quick Start

### 1. Start the Backend API Server

```bash
cd API_2/backend
python main.py
```

This will:
- Start FastAPI on `http://127.0.0.1:8000`
- Auto-launch scraping if database is empty
- Scrape continuously every 24 hours

**Note**: The backend MUST be running for the frontend to work.

### 2. Start the Frontend Dev Server

In a separate terminal:

```bash
npm run dev
```

This will:
- Start http-server on `http://127.0.0.1:8080`
- Open the website in your default browser
- Serve the Metal_website folder

Frontend will be accessible at: **http://127.0.0.1:8080**

## Alternative Commands

### Frontend Server Options

```bash
# Development mode (auto-opens browser)
npm run dev

# Production/persistent mode (no auto-open)
npm start

# Alias for npm start
npm run serve
```

### Backend Scraping Options

```bash
# Standalone mode - single cycle
python launcher.py --cycle

# Standalone mode - continuous loop (24h interval)
python launcher.py --continuous

# With custom settings
python launcher.py --continuous --grid-size 100 --interval 24
```

## Project Structure

```
METAL_WEBSITE_COMPLET/
├── package.json              # Frontend npm config
├── package-lock.json         # npm dependencies lock
├── Metal_website/            # Frontend website files
│   ├── Metal website.html    # Main page
│   ├── admin.html            # Admin panel
│   ├── app.js                # Main JavaScript
│   ├── style.css             # Styling
│   └── test_api.html         # API testing
├── API_2/backend/            # Backend API
│   ├── main.py               # FastAPI server
│   ├── models.py             # Database models
│   ├── database.py           # DB configuration
│   ├── continuous_scraper.py # Grid-based scraper
│   ├── geographic_grid.py    # Geographic grid generator
│   ├── launcher.py           # Scraper launcher script
│   ├── scraper_*.py          # Various scrapers
│   ├── requirements.txt      # Python dependencies
│   ├── .env                  # Environment variables (API keys)
│   ├── concerts.db           # SQLite database
│   └── .scraping_state.json  # Scraper progress tracker
└── .venv/                    # Python virtual environment
```

## Configuration

### Environment Variables (.env)

The backend requires API keys in `API_2/backend/.env`:

```
SETLIST_FM_KEY=your_key_here
BANDSINTOWN_APP_ID=your_app_id_here
API_KEY=changeme
```

### Grid Scraper Configuration

Edit `continuous_scraper.py` to adjust:
- `grid_size_km`: Size of grid cells (default: 100km)
- All of Europe is covered (~1320 cells at 100km)

## How It Works

### Frontend (No Hardcoding)
1. User enters a city name or filters by genre/date
2. Frontend geocodes the city name to coordinates (via Nominatim)
3. Backend searches database for concerts within radius
4. Results displayed on website

### Backend Scraping (No Hardcoding)
1. Geographic grid divides Europe into ~100km cells
2. For each cell:
   - Reverse geocode to find nearby city
   - Query Setlist.fm API for concerts in that city
   - Filter for metal genres only
   - Insert into database
3. Automatically repeats every 24 hours
4. Progress saved in `.scraping_state.json`

### Supported Metal Genres
- Core: metalcore, deathcore, mathcore, grindcore, hardcore
- Extreme: black-metal, death-metal, thrash-metal, grindcore
- Progressive: progressive-metal, djent
- Specialty: doom-metal, folk-metal, symphonic-metal, gothic-metal, nu-metal, industrial-metal
- Generic: metal (for unclassified)

## Troubleshooting

### Frontend starts but no concerts showing
- Check that backend is running on port 8000
- Open browser console (F12) to see API errors
- Check `.env` file has valid Setlist.fm API key

### "npm error: Could not read package.json"
- Ensure you're in the root directory (METAL_WEBSITE_COMPLET)
- `package.json` should be in the root, not in Metal_website folder

### Port 8080 or 8000 already in use
- Change port in `package.json` (frontend, line 5-7)
- Change port in `main.py` (backend, if using custom setup)
- Or close the application using that port

### Scraper not finding concerts
- Check logs for API errors
- Verify `.env` file has correct Setlist.fm API key
- Try `python launcher.py --cycle` to test manually
- Check `.scraping_state.json` for progress

### Database issues
- Delete `concerts.db` to reset
- Run `python launcher.py --cycle --no-resume` for fresh scrape

## Development Notes

### No City Hardcoding
The frontend has NO hardcoded city lists. The backend dynamically:
- Generates a geographic grid (100km cells)
- Reverse geocodes to find cities in each cell
- Searches for concerts in those cities
- Deduplicates results automatically

### Continuous Scraping
The system automatically:
- Scrapes at startup if database is empty
- Repeats every 24 hours thereafter
- Maintains progress in `.scraping_state.json`
- Can resume from last position if interrupted

### Genre Detection
Metal detection includes:
- 50+ keyword patterns
- Known metal band names
- Dark/aggressive theme keywords
- Multiple subgenres (not just "metal")

## Next Steps

1. Install Python dependencies: `pip install -r API_2/backend/requirements.txt`
2. Get Setlist.fm API key: https://www.setlist.fm/
3. Add key to `.env` file
4. Start backend: `cd API_2/backend && python main.py`
5. Start frontend: `npm run dev`
6. Visit http://127.0.0.1:8080

## API Endpoints

### Public Endpoints
- `GET /api/concerts/upcoming` - Next 9 concerts
- `GET /api/concerts/search` - Advanced search (genre, date, location, radius)
- `GET /api/geocode` - Geocode city name (with caching)

### Admin Endpoints
- `POST /api/data/update` - Insert concerts (requires API key)
- `POST /api/scraping/start` - Manual scraping (admin panel)

## Support

For issues or questions, check:
1. Backend logs (console output)
2. `.scraping_state.json` for scraper progress
3. Browser console (F12) for frontend errors
4. [GRID_SCRAPER_DOCUMENTATION.md](./GRID_SCRAPER_DOCUMENTATION.md) for detailed scraper docs
