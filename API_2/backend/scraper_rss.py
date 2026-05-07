import feedparser
import re
import json
import os
import sys
from datetime import datetime
import time
import requests
import urllib3
from bs4 import BeautifulSoup
from typing import Any, Dict, List, Optional
from metrics import log_event

try:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# Tolérance SSL pour petites infrastructures mal configurées.
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

SOURCES_FILE = os.path.join(os.path.dirname(__file__), "..", "sources.json")
TARGET_COUNTRY_CODE = "FR"

METAL_SIGNAL_KEYWORDS = {
    # Générique
    "metal",
    "heavy metal",
    "nwobhm",
    # Core
    "metalcore",
    "deathcore",
    "grindcore",
    "mathcore",
    "hardcore",
    # Death / Black
    "death metal",
    "black metal",
    "melodic death metal",
    "technical death metal",
    "brutal death metal",
    "symphonic black metal",
    "atmospheric black metal",
    # Thrash / Power / Folk
    "thrash metal",
    "thrash",
    "power metal",
    "speed metal",
    "folk metal",
    "viking metal",
    "pagan metal",
    # Doom / Stoner / Sludge
    "doom metal",
    "doom",
    "stoner metal",
    "sludge metal",
    # Progressif / Technique
    "progressive metal",
    "prog metal",
    "djent",
    # Autres
    "nu metal",
    "nu-metal",
    "symphonic metal",
    "gothic metal",
    "industrial metal",
    "post-metal",
    "alternative metal",
}

EVENT_SIGNAL_KEYWORDS = {
    # Anglais
    "concert", "live", "show", "tour", "ticket", "tickets",
    # Français billetterie
    "billetterie", "billeterie", "reservation", "reservations",
    "achat", "places",
    # Signaux agenda page salle (même sans date lisible)
    "programmation", "agenda", "evenement", "evenements",
    "soiree", "spectacle", "en savoir plus",
}

NON_CONCERT_BLACKLIST = {
    "atelier",
    "workshop",
    "vernissage",
    "projection",
    "dj set",
    "blind test",
    "match",
    "ligue",
    "reseaux sociaux",
    "contact",
    "avis",
    "infos",
    "marche",
    "concours",
    "session latina",
    "disco bingo",
}


def _load_sources_catalog() -> List[Dict[str, Any]]:
    try:
        with open(SOURCES_FILE, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
        return payload if isinstance(payload, list) else []
    except FileNotFoundError:
        print(f"[WARN] Fichier sources introuvable: {SOURCES_FILE}")
    except json.JSONDecodeError as exc:
        print(f"[WARN] JSON invalide dans {SOURCES_FILE}: {exc}")
    except Exception as exc:
        print(f"[WARN] Impossible de charger {SOURCES_FILE}: {exc}")
    return []


def _source_country_code(source: Dict[str, Any]) -> str:
    return str(source.get("country_code") or source.get("country") or "").strip().upper()


def _infer_source_city(source: Dict[str, Any]) -> str:
    for field_name in ["ville", "city"]:
        raw_value = str(source.get(field_name) or "").strip()
        if raw_value:
            return raw_value

    name = str(source.get("name") or "").strip()
    match = re.search(r"\(([^()]+)\)", name)
    if match:
        return match.group(1).strip()

    country_code = _source_country_code(source)
    if country_code == TARGET_COUNTRY_CODE:
        return "France"

    fallback_country = str(source.get("country") or source.get("country_code") or "France").strip()
    return fallback_country or "France"


def _build_runtime_source_config(source: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    source_id = str(source.get("id") or "").strip()
    url = str(source.get("url") or "").strip()

    if not source_id or not url:
        return None

    return {
        "id": source_id,
        "url": url,
        "ville": _infer_source_city(source),
        "lieu": str(source.get("lieu") or source.get("venue") or source.get("name") or source_id).strip(),
        "country_code": _source_country_code(source) or TARGET_COUNTRY_CODE,
        "genre_hints": source.get("genre_hints") if isinstance(source.get("genre_hints"), list) else None,
        "selectors": source.get("selectors") if isinstance(source.get("selectors"), list) else None,
        "parser_type": str(source.get("parser_type") or "").strip().lower(),
    }


def _load_scraper_source_groups() -> tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    rss_sources: Dict[str, Dict[str, Any]] = {}
    universal_sources: Dict[str, Dict[str, Any]] = {}

    for source in _load_sources_catalog():
        config = _build_runtime_source_config(source)
        if not config:
            continue
        if config.get("country_code") != TARGET_COUNTRY_CODE:
            continue

        source_id = config["id"]
        parser_type = config.get("parser_type")

        if parser_type == "rss_feed":
            rss_sources[source_id] = config
        elif parser_type in {"universel", "universal", "generic_html", "wix"}:
            universal_sources[source_id] = config

    return rss_sources, universal_sources


def detecter_genre_metal(titre, description=""):
    """Détecte si c'est un concert metal. Utilise des termes précis pour éviter les faux positifs."""
    texte = (titre + " " + description).lower()

    # Termes composés d'abord (plus précis, évitent les collisions)
    mots_cles_precis = [
        'metal', 'metalcore', 'deathcore', 'grindcore', 'mathcore',
        'death metal', 'black metal', 'thrash metal', 'doom metal',
        'heavy metal', 'power metal', 'folk metal', 'viking metal',
        'progressive metal', 'prog metal', 'symphonic metal',
        'industrial metal', 'gothic metal', 'nu metal', 'nu-metal',
        'speed metal', 'sludge metal', 'stoner metal',
        'djent', 'nwobhm', 'hardcore', 'beatdown',
    ]

    return any(re.search(rf'\b{re.escape(mot)}\b', texte) for mot in mots_cles_precis)

SUBGENRE_PATTERNS = [
    # Ordre du plus spécifique au plus général
    ("deathcore",        [r"\bdeathcore\b"]),
    ("metalcore",        [r"\bmetalcore\b", r"\bmelodic metalcore\b"]),
    ("grindcore",        [r"\bgrindcore\b", r"\bgoregrind\b"]),
    ("mathcore",         [r"\bmathcore\b", r"\bmath core\b"]),
    ("djent",            [r"\bdjent\b"]),
    ("death-metal",      [r"\bdeath metal\b", r"\bmelodiceath metal\b", r"\btechnical death metal\b", r"\bbrutal death metal\b", r"\bmelodie death\b"]),
    ("black-metal",      [r"\bblack metal\b", r"\batmospheric black metal\b", r"\bsymphonic black metal\b"]),
    ("thrash-metal",     [r"\bthrash metal\b", r"\bcrossover thrash\b"]),
    ("doom-metal",       [r"\bdoom metal\b", r"\bsludge metal\b", r"\bstoner metal\b", r"\bfuneral doom\b"]),
    ("progressive-metal",[r"\bprogressive metal\b", r"\bprog metal\b", r"\btech(?:nical)? metal\b"]),
    ("folk-metal",       [r"\bfolk metal\b", r"\bviking metal\b", r"\bpagan metal\b", r"\bceltic metal\b"]),
    ("symphonic-metal",  [r"\bsymphonic metal\b"]),
    ("gothic-metal",     [r"\bgothic metal\b"]),
    ("industrial-metal", [r"\bindustrial metal\b"]),
    ("nu-metal",         [r"\bnu[- ]metal\b", r"\brap metal\b"]),
    ("power-metal",      [r"\bpower metal\b", r"\bspeed metal\b"]),
    ("heavy-metal",      [r"\bheavy metal\b", r"\bnwobhm\b", r"\btraditional metal\b"]),
    ("hardcore",         [r"\bhardcore\b", r"\bbeatdown\b"]),
    ("metal",            [r"\bmetal\b"]),
]


def detecter_sous_genres(texte: str) -> list:
    """Extrait tous les sous-genres métal depuis un texte. Retourne [] si aucun."""
    texte_norm = texte.lower()
    found = []
    for label, patterns in SUBGENRE_PATTERNS:
        if any(re.search(p, texte_norm) for p in patterns):
            found.append(label)
    # Dédoublonner en gardant l'ordre, supprimer 'metal' générique si des sous-genres précis existent
    if len(found) > 1 and "metal" in found:
        found.remove("metal")
    return found


def extraire_date(entry):
    """Extrait et convertit la date en format ISO"""
    try:
        # Essayer published_parsed
        if hasattr(entry, 'published_parsed') and entry.published_parsed:
            dt = datetime(*entry.published_parsed[:6])
            return dt.isoformat()
        
        # Essayer updated_parsed
        if hasattr(entry, 'updated_parsed') and entry.updated_parsed:
            dt = datetime(*entry.updated_parsed[:6])
            return dt.isoformat()

        return None
    except:
        return None


_FR_MONTHS = {
    "janvier": 1, "janv": 1, "jan": 1,
    "fevrier": 2, "fevr": 2, "fev": 2,
    "mars": 3,
    "avril": 4, "avr": 4,
    "mai": 5,
    "juin": 6,
    "juillet": 7, "juil": 7,
    "aout": 8, "août": 8,
    "septembre": 9, "sept": 9,
    "octobre": 10, "oct": 10,
    "novembre": 11, "nov": 11,
    "decembre": 12, "dec": 12,
}

_FR_MONTH_PAT = "|".join(sorted(_FR_MONTHS.keys(), key=len, reverse=True))

# Pré-compilé pour performance
_DATE_PATTERNS_NUMERIC = [
    (re.compile(r"\b(\d{4}-\d{2}-\d{2})\b"), "%Y-%m-%d"),
    (re.compile(r"\b(\d{2}/\d{2}/\d{4})\b"), "%d/%m/%Y"),
    (re.compile(r"\b(\d{2}-\d{2}-\d{4})\b"), "%d-%m-%Y"),
]
_DATE_PATTERN_FR_FULL = re.compile(
    rf"\b(\d{{1,2}})\s+({_FR_MONTH_PAT})\.?\s+(\d{{4}})\b", re.IGNORECASE
)
_DATE_PATTERN_FR_SHORT = re.compile(
    rf"\b(\d{{1,2}})\s+({_FR_MONTH_PAT})\.?\b", re.IGNORECASE
)


def extraire_date_html(text):
    """Extraction de date depuis un texte HTML. Supporte formats numériques et texte français."""
    if not text:
        return None

    text_norm = text.lower()

    # 1. Formats numériques ISO / EU
    for pat, fmt in _DATE_PATTERNS_NUMERIC:
        m = pat.search(text)
        if not m:
            continue
        try:
            dt = datetime.strptime(m.group(1), fmt)
            return dt.replace(hour=20, minute=0, second=0).isoformat()
        except Exception:
            continue

    # 2. Texte français avec année : "07 mai 2026", "7 juillet 2026"
    m = _DATE_PATTERN_FR_FULL.search(text_norm)
    if m:
        day, month_name, year = int(m.group(1)), m.group(2), int(m.group(3))
        month_num = _FR_MONTHS.get(month_name.rstrip("."))
        if month_num:
            try:
                dt = datetime(year, month_num, day, 20, 0, 0)
                return dt.isoformat()
            except Exception:
                pass

    # 3. Texte français sans année : "07 mai", "Jeu. 7 mai." → assume l'année courante ou suivante
    m = _DATE_PATTERN_FR_SHORT.search(text_norm)
    if m:
        day, month_name = int(m.group(1)), m.group(2).rstrip(".")
        month_num = _FR_MONTHS.get(month_name)
        if month_num:
            try:
                now = datetime.now()
                year = now.year
                dt = datetime(year, month_num, day, 20, 0, 0)
                # Si la date est déjà passée, essayer l'année suivante
                if dt < now:
                    dt = datetime(year + 1, month_num, day, 20, 0, 0)
                return dt.isoformat()
            except Exception:
                pass

    return None


def _normalize_text(text: Any) -> str:
    return " ".join(str(text or "").lower().split())


def _contains_keyword(text: str, keyword: str) -> bool:
    escaped = re.escape(keyword)
    pattern = rf"(?<![a-z0-9]){escaped}(?![a-z0-9])"
    return re.search(pattern, text) is not None


def _contains_any_keyword(text: str, keywords: List[str]) -> bool:
    return any(_contains_keyword(text, keyword) for keyword in keywords if keyword)


def _is_noise_content(text: str) -> bool:
    normalized = _normalize_text(text)
    return _contains_any_keyword(normalized, list(NON_CONCERT_BLACKLIST))


def _has_event_signal(text: str) -> bool:
    normalized = _normalize_text(text)
    has_event_keyword = _contains_any_keyword(normalized, list(EVENT_SIGNAL_KEYWORDS))
    has_date = extraire_date_html(normalized) is not None
    return has_event_keyword or has_date


def _has_metal_signal(text: str, genre_hints: Optional[List[str]] = None) -> bool:
    normalized = _normalize_text(text)
    if _contains_any_keyword(normalized, list(METAL_SIGNAL_KEYWORDS)):
        return True
    if genre_hints:
        normalized_hints = [str(hint or "").strip().lower() for hint in genre_hints if str(hint or "").strip()]
        if _contains_any_keyword(normalized, normalized_hints):
            return True
    return False


def _short_excerpt(text: str, max_len: int = 180) -> str:
    snippet = " ".join(str(text or "").split())
    return snippet[:max_len]


def _init_parser_funnel(config: Dict[str, Any]) -> Dict[str, int]:
    stats = {
        "fetched_ok": 0,
        "jsonld_candidates": 0,
        "html_candidates": 0,
        "noise_rejected": 0,
        "missing_required_fields": 0,
        "missing_date": 0,
        "no_event_signal_rejected": 0,
        "strict_metal_rejected": 0,
        "normalized_ok": 0,
    }
    config["_parser_stats"] = stats
    config["_parser_rejection_samples"] = []
    return stats


def _record_parser_rejection(
    config: Dict[str, Any],
    source_id: str,
    rule_name: str,
    raw_text: str,
    source_url: str,
    details: str,
    counter_key: Optional[str] = None,
) -> None:
    parser_stats = config.get("_parser_stats") if isinstance(config.get("_parser_stats"), dict) else {}
    if counter_key and counter_key in parser_stats:
        parser_stats[counter_key] += 1

    sample = {
        "_diagnostic_bucket": rule_name,
        "rule_name": rule_name,
        "details": details,
        "raw_text_excerpt": _short_excerpt(raw_text),
        "source_url": source_url,
    }
    samples = config.get("_parser_rejection_samples")
    if isinstance(samples, list):
        if len(samples) >= 20:
            samples.pop(0)
        samples.append(sample)

    log_event(
        event_type="parser_reject",
        source=f"universel:{source_id}",
        status="failure",
        details=details,
        pipeline_stage="parser_filter",
        parser_type=str(config.get("parser_type") or "universel"),
        rule_name=rule_name,
        raw_text_excerpt=_short_excerpt(raw_text),
        source_url=source_url,
        run_id=str(config.get("run_id") or ""),
    )


def extract_universal_events(config: Dict[str, Any], timeout: int = 15) -> List[Dict[str, Any]]:
    """Extracteur Universel : Tente le JSON-LD d'abord, puis le HTML en secours."""
    events: List[Dict[str, Any]] = []
    url = str(config.get("url") or "").strip()
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

    if not url:
        return events

    try:
        strict_metal_filter = bool(config.get("strict_metal_filter"))
        genre_hints = config.get("genre_hints") if isinstance(config.get("genre_hints"), list) else None
        parser_stats = config.get("_parser_stats") if isinstance(config.get("_parser_stats"), dict) else _init_parser_funnel(config)
        source_id = str(config.get("source_key") or config.get("id") or "unknown")

        # 1. Télécharger la page en tolérant les petits soucis SSL.
        response = requests.get(url, timeout=timeout, headers=headers, verify=False)
        if response.status_code != 200:
            _record_parser_rejection(
                config,
                source_id=source_id,
                rule_name="fetch_http_error",
                raw_text="",
                source_url=url,
                details=f"HTTP status {response.status_code}",
            )
            return events
        parser_stats["fetched_ok"] += 1

        soup = BeautifulSoup(response.text, "html.parser")

        scripts = soup.find_all("script", attrs={"type": "application/ld+json"})
        for script in scripts:
            raw = script.string or script.get_text("", strip=True)
            if not raw:
                continue

            try:
                payload = json.loads(raw)
            except json.JSONDecodeError:
                continue

            items = payload if isinstance(payload, list) else [payload]
            for item in items:
                if not isinstance(item, dict):
                    continue

                type_event = str(item.get("@type", "")).lower()
                if type_event in ["event", "musicevent", "festivalevent"]:
                    parser_stats["jsonld_candidates"] += 1
                    name = str(item.get("name", "")).strip()
                    if not name:
                        _record_parser_rejection(
                            config,
                            source_id=source_id,
                            rule_name="missing_required_fields",
                            raw_text=json.dumps(item, ensure_ascii=False),
                            source_url=url,
                            details="JSON-LD event without name",
                            counter_key="missing_required_fields",
                        )
                        continue

                    date_value = _normalize_date_from_jsonld(item)
                    if not date_value:
                        _record_parser_rejection(
                            config,
                            source_id=source_id,
                            rule_name="missing_date",
                            raw_text=json.dumps(item, ensure_ascii=False),
                            source_url=url,
                            details="JSON-LD event missing parseable date",
                            counter_key="missing_date",
                        )
                        continue

                    description = str(item.get("description") or "").strip()
                    text_blob = " ".join(part for part in [name, description] if part)
                    if _is_noise_content(text_blob):
                        _record_parser_rejection(
                            config,
                            source_id=source_id,
                            rule_name="html_noise",
                            raw_text=text_blob,
                            source_url=str(item.get("url") or url),
                            details="Matched noise keyword during JSON-LD filtering",
                            counter_key="noise_rejected",
                        )
                        continue
                    if not _has_event_signal(text_blob):
                        _record_parser_rejection(
                            config,
                            source_id=source_id,
                            rule_name="no_event_signal",
                            raw_text=text_blob,
                            source_url=str(item.get("url") or url),
                            details="No event markers found during JSON-LD filtering",
                            counter_key="no_event_signal_rejected",
                        )
                        continue

                    if strict_metal_filter and not _has_metal_signal(text_blob, genre_hints=genre_hints):
                        _record_parser_rejection(
                            config,
                            source_id=source_id,
                            rule_name="strict_metal_filter",
                            raw_text=text_blob,
                            source_url=str(item.get("url") or url),
                            details="Strict metal filter rejected JSON-LD event",
                            counter_key="strict_metal_rejected",
                        )
                        continue

                    events.append(
                        {
                            "groupe": name,
                            "ville": config.get("ville", "Inconnue"),
                            "date": date_value,
                            "date_brute": str(item.get("startDate", "")).strip(),
                            "lieu": config.get("lieu", "Lieu inconnu"),
                            "source_url": str(item.get("url") or url),
                            "source_id": config.get("id") or config.get("source_key", "universel"),
                            "raw_text": text_blob,
                            "genre": detecter_sous_genres(text_blob) or [],
                        }
                    )
                    parser_stats["normalized_ok"] += 1

        if len(events) > 0:
            print(f"✅ [JSON-LD] {len(events)} concerts trouves sur {url}")
            return events

        # Sélecteurs par défaut couvrant les CMS français courants.
        # Les sélecteurs per-source (config["selectors"]) ont la priorité.
        config_selectors = config.get("selectors") if isinstance(config.get("selectors"), list) else []
        default_selectors = [
            # WordPress / The Events Calendar
            "article",
            ".event",
            ".agenda-item",
            ".post",
            ".views-row",
            ".node--type-event",
            ".type-tribe_events",
            # Salles françaises identifiées (patterns communs)
            ".nq-c-eventMiniature",       # Ninkasi
            ".agenda--item",              # Aéronef, autres
            ".evenement-agenda--illustration-container",  # Stereolux, Aéronef
            "[class*=agenda--item]",
            "[class*=concert-item]",
            "[class*=event-item]",
            "[class*=evenement]",
            # Schema.org microdata
            "[itemscope][itemtype*='MusicEvent']",
            "[itemscope][itemtype*='Event']",
        ]
        active_selectors = config_selectors if config_selectors else default_selectors

        candidates = []
        for selector in active_selectors:
            try:
                candidates.extend(soup.select(selector))
            except Exception:
                continue

        # Supprimer les doublons de noeuds
        candidates = list({id(node): node for node in candidates}.values())

        if not candidates:
            candidates = soup.find_all(["h2", "h3", "article"])[:50]

        for node in candidates:
            text_complet = " ".join(node.get_text(" ", strip=True).split())
            if len(text_complet) < 8:
                _record_parser_rejection(
                    config,
                    source_id=source_id,
                    rule_name="missing_required_fields",
                    raw_text=text_complet,
                    source_url=url,
                    details="HTML candidate too short",
                    counter_key="missing_required_fields",
                )
                continue
            parser_stats["html_candidates"] += 1

            if _is_noise_content(text_complet):
                _record_parser_rejection(
                    config,
                    source_id=source_id,
                    rule_name="html_noise",
                    raw_text=text_complet,
                    source_url=url,
                    details="Matched noise keyword during HTML filtering",
                    counter_key="noise_rejected",
                )
                continue
            if not _has_event_signal(text_complet):
                _record_parser_rejection(
                    config,
                    source_id=source_id,
                    rule_name="no_event_signal",
                    raw_text=text_complet,
                    source_url=url,
                    details="No event markers found during HTML filtering",
                    counter_key="no_event_signal_rejected",
                )
                continue

            if strict_metal_filter and not _has_metal_signal(text_complet, genre_hints=genre_hints):
                _record_parser_rejection(
                    config,
                    source_id=source_id,
                    rule_name="strict_metal_filter",
                    raw_text=text_complet,
                    source_url=url,
                    details="Strict metal filter rejected HTML candidate",
                    counter_key="strict_metal_rejected",
                )
                continue

            
            group_name = "Concert Inconnu"
            titre_tag = node.find(["h2", "h3", "h4", "strong", "b", "a"])
            if titre_tag:
                group_name = titre_tag.get_text(strip=True)
            else:
                group_name = text_complet.split("-")[0].strip()[:60]

            a_tag = node.find("a", href=True)
            lien = a_tag["href"] if a_tag else url
            if lien and lien.startswith("/"):
                base = re.match(r"https?://[^/]+", url)
                lien = base.group(0) + lien if base else url

            date_value = extraire_date_html(text_complet)
            if not date_value:
                _record_parser_rejection(
                    config,
                    source_id=source_id,
                    rule_name="missing_date",
                    raw_text=text_complet,
                    source_url=lien,
                    details="HTML candidate missing parseable date",
                    counter_key="missing_date",
                )
                continue

            events.append(
                {
                    "groupe": group_name,
                    "ville": config.get("ville", "Inconnue"),
                    "date": date_value,
                    "date_brute": text_complet,
                    "lieu": config.get("lieu", "Lieu inconnu"),
                    "source_url": lien,
                    "source_id": config.get("id") or config.get("source_key", "universel_html"),
                    "raw_text": text_complet,
                    "genre": detecter_sous_genres(text_complet) or [],
                }
            )
            parser_stats["normalized_ok"] += 1

        print(f"⚠️ [HTML] {len(events)} elements candidats trouves sur {url}")
    except Exception as e:
        print(f"❌ [ERREUR] Impossible de scraper {url}: {e}")

    return events


def _as_list(value: Any) -> List[Any]:
    if isinstance(value, list):
        return value
    if value is None:
        return []
    return [value]


def _is_event_type(raw_type: Any) -> bool:
    for candidate in _as_list(raw_type):
        normalized = str(candidate or "").strip().lower()
        if normalized in {"event", "musicevent"}:
            return True
    return False


def _extract_jsonld_nodes(payload: Any) -> List[Dict[str, Any]]:
    """Extrait tous les objets JSON-LD potentiellement exploitables, y compris @graph."""
    nodes: List[Dict[str, Any]] = []

    def _walk(item: Any) -> None:
        if isinstance(item, list):
            for element in item:
                _walk(element)
            return
        if not isinstance(item, dict):
            return
        nodes.append(item)
        graph = item.get("@graph")
        if isinstance(graph, list):
            for graph_item in graph:
                _walk(graph_item)

    _walk(payload)
    return nodes


def _normalize_date_from_jsonld(item: Dict[str, Any]) -> str:
    """Normalise la date depuis JSON-LD avec fallback robuste."""
    try:
        start_date_raw = str(item.get("startDate") or "").strip()
    except Exception:
        start_date_raw = ""

    if start_date_raw:
        date_value = start_date_raw.replace("Z", "")
        if "T" not in date_value:
            date_value = f"{date_value}T20:00:00"
        return date_value

    try:
        blob = json.dumps(item, ensure_ascii=False)
    except Exception:
        blob = ""
    return extraire_date_html(blob)


def _extract_group_from_html_node(node: Any, fallback_text: str) -> str:
    """Extrait le nom du groupe via balises enfants logiques avant fallback brut."""
    if hasattr(node, "select"):
        for child in node.select("h2, h3, h4, strong, a"):
            child_text = " ".join(child.get_text(" ", strip=True).split())
            if len(child_text) >= 3:
                return child_text[:120]

    cleaned_fallback = " ".join((fallback_text or "").split())
    return cleaned_fallback[:120] if cleaned_fallback else ""


def _extract_html_events(config: Dict[str, Any], timeout: int = 12) -> List[Dict[str, Any]]:
    """Compatibilité interne: adapte extract_universal_events au format historique."""
    raw_events = extract_universal_events(config, timeout=timeout)
    source_key = str(config.get("source_key") or config.get("id") or config.get("lieu", "source")).lower().replace(" ", "-")

    events: List[Dict[str, Any]] = []
    for item in raw_events:
        date_brute = str(item.get("date_brute") or "").strip()
        normalized_date = str(item.get("date") or "").strip()
        if not normalized_date and date_brute:
            normalized_date = extraire_date_html(date_brute) or ""
        if not normalized_date:
            continue

        events.append(
            {
                "groupe": item.get("groupe") or "Concert Inconnu",
                "ville": item.get("ville") or config.get("ville", "Inconnue"),
                "date": normalized_date,
                "genre": item.get("genre") or [],
                "lieu": item.get("lieu") or config.get("lieu", "Lieu inconnu"),
                "source": f"html:{source_key}",
                "source_url": item.get("source_url") or config.get("url", ""),
                "date_brute": date_brute,
                "source_id": item.get("source_id") or config.get("id") or source_key,
                "raw_text": item.get("raw_text") or date_brute,
            }
        )

    return events


def universel(
    url: str,
    source_id: str,
    ville: str = "France",
    lieu: str = "Source universelle",
    genre_hints: Optional[List[str]] = None,
    selectors: Optional[List[str]] = None,
    strict_metal_filter: bool = False,
    run_id: Optional[str] = None,
    parser_type: Optional[str] = None,
    return_meta: bool = False,
    timeout: int = 12,
) -> List[Dict[str, Any]]:
  
    config: Dict[str, Any] = {
        "url": url,
        "ville": ville,
        "lieu": lieu,
        "source_key": source_id,
        "run_id": run_id,
        "parser_type": parser_type or "universel",
    }
    parser_stats = _init_parser_funnel(config)
    if genre_hints:
        config["genre_hints"] = genre_hints
    if selectors:
        config["selectors"] = selectors
    if strict_metal_filter:
        config["strict_metal_filter"] = True

    events = extract_universal_events(config, timeout=timeout)
    normalized_events: List[Dict[str, Any]] = []

    for event in events:
        date_brute = str(event.get("date_brute") or "").strip()
        normalized_date = str(event.get("date") or "").strip()
        if not normalized_date:
            normalized_date = extraire_date_html(date_brute) or ""
        if not normalized_date:
            _record_parser_rejection(
                config,
                source_id=source_id,
                rule_name="missing_date",
                raw_text=date_brute,
                source_url=str(event.get("source_url") or url),
                details="Normalization step missing date",
                counter_key="missing_date",
            )
            continue

        full_text = " ".join(
            part
            for part in [event.get("groupe"), event.get("raw_text"), date_brute]
            if part
        )
        if strict_metal_filter and not _has_metal_signal(full_text, genre_hints=genre_hints):
            _record_parser_rejection(
                config,
                source_id=source_id,
                rule_name="strict_metal_filter",
                raw_text=full_text,
                source_url=str(event.get("source_url") or url),
                details="Strict metal filter rejected during normalization step",
                counter_key="strict_metal_rejected",
            )
            continue

        normalized_events.append(
            {
                "groupe": event.get("groupe") or f"Event {lieu}",
                "ville": event.get("ville") or ville,
                "date": normalized_date,
                "genre": event.get("genre") or [],
                "lieu": event.get("lieu") or lieu,
                "source": f"universel:{source_id}",
                "source_id": source_id,
                "source_url": event.get("source_url") or url,
                "raw_text": event.get("raw_text") or full_text,
            }
        )

    parser_stats["normalized_ok"] = len(normalized_events)

    if return_meta:
        return normalized_events, {
            "parser_funnel": dict(config.get("_parser_stats") or {}),
            "parser_rejection_samples": list(config.get("_parser_rejection_samples") or []),
        }

    return normalized_events

def scraper_rss_feeds():
    """Scrape RSS + HTML publics FR-first et renvoie des concerts standardisés."""
    concerts = []
    salles_fr, universal_sources_fr = _load_scraper_source_groups()

    if not salles_fr and not universal_sources_fr:
        print("[WARN] Aucune source RSS/universelle chargee depuis sources.json")
        return concerts
    
    print(
        f"[RSS] Scraping config-driven ({len(salles_fr)} RSS) + "
        f"{len(universal_sources_fr)} sources universelles...\n"
    )
    
    for nom_salle, config in salles_fr.items():
        try:
            print(f"  [RSS] {nom_salle} ({config['ville']})...")
            
            feed = feedparser.parse(config['url'])
            
            if not feed.entries:
                print(f"    [WARN] Aucun evenement trouve")
                continue
            
            concerts_salle = 0
            
            for entry in feed.entries:
                titre = entry.get('title', '')
                description = entry.get('description', '') or entry.get('summary', '')
                
                # Filtrer seulement les concerts metal/rock
                if not detecter_genre_metal(titre, description):
                    continue
                
                # Extraire le nom du groupe (souvent avant " - " ou " | ")
                groupe = titre
                if ' - ' in titre:
                    groupe = titre.split(' - ')[0].strip()
                elif ' | ' in titre:
                    groupe = titre.split(' | ')[0].strip()
                
                # Détecter le(s) sous-genre(s) métal
                texte_complet = titre + " " + description
                genre = detecter_sous_genres(texte_complet) or ["metal"]

                extracted_date = extraire_date(entry)
                if not extracted_date:
                    continue
                
                concerts.append({
                    "groupe": groupe,
                    "ville": config['ville'],
                    "date": extracted_date,
                    "genre": genre,
                    "lieu": config.get("lieu", nom_salle),
                    "source": f"rss:{nom_salle}",
                    "source_url": config["url"],
                    "raw_text": (titre + " " + description).strip(),
                })
                
                concerts_salle += 1
            
            if concerts_salle > 0:
                print(f"    [OK] {concerts_salle} concerts metal trouves")
            else:
                print(f"    [INFO] Pas de concerts metal")
            
            time.sleep(1)  # Respecter les serveurs
            
        except Exception as e:
            print(f"    [ERROR] Erreur: {e}")
            continue

    print("\n[UNIVERSEL] Scraping pages HTML configurees...\n")
    for key, config in universal_sources_fr.items():
        config = {**config, "source_key": key}
        print(f"  [UNIVERSEL] {key} ({config['lieu']})...")
        events = _extract_html_events(config)
        if events:
            concerts.extend(events)
            print(f"    [OK] {len(events)} evenements detectes")
        else:
            print("    [INFO] Aucun evenement exploitable")
        time.sleep(0.8)
    
    print(f"\n[TOTAL] {len(concerts)} concerts trouves via RSS+UNIVERSEL\n")
    return concerts


if __name__ == "__main__":
    print("[RUN] Lancement manuel du scraper RSS/HTML universel...")
    results = scraper_rss_feeds()
    print(f"[DONE] {len(results)} concerts recuperes")
    for row in results[:5]:
        group = row.get("groupe") or row.get("name") or "Unknown"
        city = row.get("ville") or row.get("city") or "Unknown"
        date = row.get("date") or row.get("date_brute") or "Unknown"
        print(f"  - {group} | {city} | {date}")
