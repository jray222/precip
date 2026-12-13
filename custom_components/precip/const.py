"""Constants for the Precip integration."""

from __future__ import annotations

from homeassistant.const import Platform

DOMAIN = "precip"
NAME = "Precip"
VERSION = "0.2.1"
REPO_URL = "https://github.com/jray222/precip"
USER_AGENT = f"precip/{VERSION} ({REPO_URL})"

PLATFORMS: list[Platform] = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.CAMERA,
]

# Configuration keys
CONF_NAME = "name"
CONF_LATITUDE = "latitude"
CONF_LONGITUDE = "longitude"
CONF_PROVIDERS = "providers"
CONF_OWM_API_KEY = "owm_api_key"

# AI configuration keys
CONF_AI_BACKEND = "ai_backend"
CONF_AI_TASK_ENTITY = "ai_task_entity"
CONF_AI_API_KEY = "ai_api_key"
CONF_AI_MODEL = "ai_model"
CONF_AI_BASE_URL = "ai_base_url"
CONF_AI_PRICE_IN = "ai_price_in_per_m"
CONF_AI_PRICE_OUT = "ai_price_out_per_m"

# Notification & spatial options
CONF_NOTIFY_TARGETS = "notify_targets"
CONF_UNIT_SYSTEM = "unit_system"
CONF_WATCH_RADIUS_KM = "watch_radius_km"
CONF_ALERT_RADIUS_KM = "alert_radius_km"
CONF_LEAD_TIME_MIN = "lead_time_min"
CONF_MIN_SEVERITY = "min_severity"
CONF_SOUND_FIRST_ONLY = "sound_only_first_or_severity_change"
CONF_SILENT_END_UPDATES = "silent_end_updates"
CONF_NOTIFY_ON_END = "notify_on_end"
CONF_NOTIFY_MISLEADING_HIGH = "notify_misleading_high"
CONF_NWS_BYPASS = "nws_warning_bypass"
CONF_UPDATE_INTERVAL_MIN = "update_interval_min"
CONF_CLICK_PATH = "click_path"

# Distance / speed unit systems
UNIT_SYSTEM_AUTO = "auto"
UNIT_SYSTEM_IMPERIAL = "imperial"
UNIT_SYSTEM_METRIC = "metric"
UNIT_SYSTEMS = [UNIT_SYSTEM_AUTO, UNIT_SYSTEM_IMPERIAL, UNIT_SYSTEM_METRIC]
DEFAULT_UNIT_SYSTEM = UNIT_SYSTEM_AUTO
KM_TO_MI = 0.621371192237334
MI_TO_KM = 1.609344

# AI Backends
AI_BACKEND_NONE = "none"
AI_BACKEND_HA_AI_TASK = "ha_ai_task"
AI_BACKEND_OPENAI_COMPAT = "openai_compat"
AI_BACKEND_ANTHROPIC = "anthropic"
AI_BACKEND_GEMINI = "gemini"

AI_BACKENDS = [
    AI_BACKEND_HA_AI_TASK,
    AI_BACKEND_GEMINI,
    AI_BACKEND_ANTHROPIC,
    AI_BACKEND_OPENAI_COMPAT,
    AI_BACKEND_NONE,
]

# Provider keys
PROVIDER_RAINVIEWER = "rainviewer"
PROVIDER_IEM_NEXRAD = "iem_nexrad"
PROVIDER_NOAA_MRMS = "noaa_mrms"
PROVIDER_OPENWEATHERMAP = "openweathermap"
PROVIDER_OPENMETEO = "openmeteo"
PROVIDER_NWS_ALERTS = "nws_alerts"
PROVIDER_NOAA_LIGHTNING = "noaa_lightning"

ALL_PROVIDERS = [
    PROVIDER_RAINVIEWER,
    PROVIDER_IEM_NEXRAD,
    PROVIDER_NOAA_MRMS,
    PROVIDER_OPENWEATHERMAP,
    PROVIDER_OPENMETEO,
    PROVIDER_NWS_ALERTS,
    PROVIDER_NOAA_LIGHTNING,
]

RADAR_IMAGERY_PROVIDERS = {
    PROVIDER_RAINVIEWER,
    PROVIDER_IEM_NEXRAD,
    PROVIDER_NOAA_MRMS,
    PROVIDER_OPENWEATHERMAP,
}

# Provider weights for consensus
PROVIDER_WEIGHTS: dict[str, float] = {
    PROVIDER_IEM_NEXRAD: 1.0,
    PROVIDER_NOAA_MRMS: 1.0,
    PROVIDER_RAINVIEWER: 0.8,
    PROVIDER_OPENWEATHERMAP: 0.6,
    PROVIDER_OPENMETEO: 0.5,
}

# Provider metadata, attribution, and Terms of Service URLs
PROVIDER_INFO: dict[str, dict[str, str]] = {
    PROVIDER_RAINVIEWER: {
        "name": "RainViewer",
        "coverage": "global",
        "attribution": "Radar data provided by RainViewer (https://www.rainviewer.com)",
        "tos_url": "https://www.rainviewer.com/terms.html",
        "docs_url": "https://www.rainviewer.com/api/weather-maps-api.html",
    },
    PROVIDER_IEM_NEXRAD: {
        "name": "IEM NEXRAD (US)",
        "coverage": "us",
        "attribution": "NEXRAD composite courtesy of Iowa Environmental Mesonet, Iowa State University",
        "tos_url": "https://mesonet.agron.iastate.edu/disclaimer.php",
        "docs_url": "https://mesonet.agron.iastate.edu/ogc/",
    },
    PROVIDER_NOAA_MRMS: {
        "name": "NOAA MRMS (US)",
        "coverage": "us",
        "attribution": "NOAA/NCEP Multi-Radar Multi-Sensor (MRMS) OpenGeo WMS",
        "tos_url": "https://www.weather.gov/disclaimer",
        "docs_url": "https://opengeo.ncep.noaa.gov/geoserver/www/index.html",
    },
    PROVIDER_OPENWEATHERMAP: {
        "name": "OpenWeatherMap",
        "coverage": "global",
        "attribution": "Weather map data by OpenWeather (https://openweathermap.org)",
        "tos_url": "https://openweather.co.uk/storage/app/media/Terms/Openweather_terms_and_conditions_of_sale.pdf",
        "docs_url": "https://openweathermap.org/api/weathermaps",
    },
    PROVIDER_OPENMETEO: {
        "name": "Open-Meteo Numeric",
        "coverage": "global",
        "attribution": "Weather data by Open-Meteo.com (CC BY 4.0)",
        "tos_url": "https://open-meteo.com/en/terms",
        "docs_url": "https://open-meteo.com/en/docs",
    },
    PROVIDER_NWS_ALERTS: {
        "name": "NWS Alerts (US)",
        "coverage": "us",
        "attribution": "National Weather Service API (api.weather.gov)",
        "tos_url": "https://www.weather.gov/documentation/services-web-api",
        "docs_url": "https://www.weather.gov/documentation/services-web-api",
    },
    PROVIDER_NOAA_LIGHTNING: {
        "name": "NOAA Lightning (Americas)",
        "coverage": "americas",
        "attribution": "Lightning Strike Density via NOAA nowCOAST (NLDN/GLD360)",
        "tos_url": "https://www.weather.gov/disclaimer",
        "docs_url": "https://nowcoast.noaa.gov/",
    },
}

# Defaults
DEFAULT_NAME = "Precip"
DEFAULT_WATCH_RADIUS_KM = 80
DEFAULT_ALERT_RADIUS_KM = 25
DEFAULT_LEAD_TIME_MIN = 60
DEFAULT_MIN_SEVERITY = 1
DEFAULT_SOUND_FIRST_ONLY = False
DEFAULT_SILENT_END_UPDATES = True
DEFAULT_NOTIFY_ON_END = False
DEFAULT_NOTIFY_MISLEADING_HIGH = True
DEFAULT_NWS_BYPASS = True
DEFAULT_UPDATE_INTERVAL_MIN = 15
DEFAULT_CLICK_PATH = "/precip"
DEFAULT_AI_PRICE_IN = 0.25
DEFAULT_AI_PRICE_OUT = 1.50
DEFAULT_SNOOZE_HOURS = 3.0

# Timeouts & limits
PROVIDER_TIMEOUT_SEC = 20
AI_TIMEOUT_SEC = 30
TILE_CACHE_TTL_SEC = 3 * 3600
TILE_CACHE_MAX_ITEMS = 2048
ANALYSIS_GRID_SIZE = 256
CAMERA_IMAGE_SIZE = 512
COMPOSITE_IMAGE_SIZE = 768
EVENT_MERGE_WINDOW_MIN = 30
FILE_RETENTION_DAYS = 7
MISLEADING_HIGH_MIN_DIFF_C = 5.0
MISLEADING_HIGH_DAYTIME_START_HOUR = 10
MISLEADING_HIGH_DAYTIME_END_HOUR = 17

# Phases / states
PHASE_CLEAR = "clear"
PHASE_APPROACHING = "approaching"
PHASE_RAINING = "raining"

PHASES = [PHASE_CLEAR, PHASE_APPROACHING, PHASE_RAINING]

INTENSITY_NONE = "none"
INTENSITY_LIGHT = "light"
INTENSITY_MODERATE = "moderate"
INTENSITY_HEAVY = "heavy"
INTENSITY_SEVERE = "severe"

INTENSITIES = [
    INTENSITY_NONE,
    INTENSITY_LIGHT,
    INTENSITY_MODERATE,
    INTENSITY_HEAVY,
    INTENSITY_SEVERE,
]

SEVERITY_LABELS: dict[int, str] = {
    0: "None/Trace",
    1: "Light",
    2: "Moderate",
    3: "Strong",
    4: "Severe",
    5: "Dangerous",
}

VALID_HAZARDS = (
    "hail",
    "wind",
    "heavy_rain",
    "flooding",
    "lightning",
    "snow",
    "ice",
    "tornado",
)

# Events & Services
EVENT_PRECIP = "precip_event"
ACTION_SNOOZE = "PRECIP_SNOOZE"

SERVICE_ANALYZE_NOW = "analyze_now"
SERVICE_SNOOZE = "snooze"
SERVICE_UNSNOOZE = "unsnooze"
SERVICE_BENCHMARK_AI = "benchmark_ai"

# Static frontend paths
STATIC_URL_BASE = "/precip_static"
CARD_FILENAME = "precip-card.js"
PANEL_URL_PATH = "precip"
PANEL_COMPONENT_NAME = "precip-panel"


def is_us_location(latitude: float, longitude: float) -> bool:
    """Return True if coordinates fall within US bounds (CONUS, AK, HI, PR)."""
    # CONUS
    if 24.0 <= latitude <= 50.0 and -126.0 <= longitude <= -66.0:
        return True
    # Alaska
    if 51.0 <= latitude <= 72.0 and -170.0 <= longitude <= -129.0:
        return True
    # Hawaii
    if 18.5 <= latitude <= 22.5 and -161.0 <= longitude <= -154.5:
        return True
    # Puerto Rico / USVI
    if 17.5 <= latitude <= 18.7 and -67.5 <= longitude <= -64.5:
        return True
    return False


def default_providers_for_location(latitude: float, longitude: float) -> list[str]:
    """Return default enabled provider keys based on location."""
    if is_us_location(latitude, longitude):
        return [
            PROVIDER_RAINVIEWER,
            PROVIDER_IEM_NEXRAD,
            PROVIDER_NOAA_MRMS,
            PROVIDER_OPENMETEO,
            PROVIDER_NWS_ALERTS,
            PROVIDER_NOAA_LIGHTNING,
        ]
    return [
        PROVIDER_RAINVIEWER,
        PROVIDER_OPENMETEO,
    ]
