from fastapi import APIRouter, Query, HTTPException
import httpx

router = APIRouter(prefix="/api/weather", tags=["weather"])

WMO = {
    0: ("Clear sky", "☀️"), 1: ("Mainly clear", "🌤️"), 2: ("Partly cloudy", "⛅"), 3: ("Overcast", "☁️"),
    45: ("Fog", "🌫️"), 48: ("Rime fog", "🌫️"),
    51: ("Light drizzle", "🌦️"), 53: ("Drizzle", "🌦️"), 55: ("Dense drizzle", "🌧️"),
    61: ("Light rain", "🌦️"), 63: ("Rain", "🌧️"), 65: ("Heavy rain", "🌧️"),
    71: ("Light snow", "🌨️"), 73: ("Snow", "🌨️"), 75: ("Heavy snow", "❄️"),
    80: ("Rain showers", "🌦️"), 81: ("Rain showers", "🌧️"), 82: ("Violent showers", "⛈️"),
    95: ("Thunderstorm", "⛈️"), 96: ("Thunderstorm + hail", "⛈️"), 99: ("Thunderstorm + hail", "⛈️"),
}

def clothing_advice(feels, rain, wind, code):
    tips = []
    if feels <= 8: tips.append("Heavy coat, scarf, closed shoes.")
    elif feels <= 15: tips.append("Jacket or trench over a knit.")
    elif feels <= 21: tips.append("Light cardigan or blazer over a tee.")
    elif feels <= 27: tips.append("Breathable cotton, linen, flowy dress.")
    else: tips.append("Hot — go light and airy: cotton, linen, sandals, hat.")
    if rain >= 60: tips.append(f"High chance of rain ({rain}%) — umbrella.")
    elif rain >= 30: tips.append(f"Slight chance of showers ({rain}%) — packable umbrella.")
    if wind >= 35: tips.append("Very windy — tie hair back.")
    elif wind >= 22: tips.append("A bit breezy — light layer.")
    if code >= 95: tips.append("Thunderstorms — keep plans indoor-friendly.")
    if 71 <= code <= 86: tips.append("Snow possible — waterproof boots.")
    return tips

@router.get("")
async def get_weather(lat: float = Query(...), lon: float = Query(...)):
    url = (
        f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
        "&current=temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m"
        "&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code"
        "&timezone=auto&forecast_days=3"
    )
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(url)
        if r.status_code != 200:
            raise HTTPException(502, "Weather service unavailable")
        w = r.json()
        place = "your location"
        try:
            g = await client.get(
                f"https://api.bigdatacloud.net/data/reverse-geocode-client"
                f"?latitude={lat}&longitude={lon}&localityLanguage=en"
            )
            if g.status_code == 200:
                gj = g.json()
                parts = [gj.get("city") or gj.get("locality") or gj.get("principalSubdivision"),
                         gj.get("countryName")]
                place = ", ".join([p for p in parts if p]) or place
        except Exception:
            pass

    c, d = w["current"], w["daily"]
    code = c["weather_code"]
    desc, icon = WMO.get(code, ("—", "🌡️"))
    rain = (d.get("precipitation_probability_max") or [0])[0] or 0
    tips = clothing_advice(c["apparent_temperature"], rain, c["wind_speed_10m"], code)

    return {
        "place": place,
        "current": {
            "temperature": c["temperature_2m"],
            "feels_like": c["apparent_temperature"],
            "humidity": c["relative_humidity_2m"],
            "wind": c["wind_speed_10m"],
            "code": code,
            "description": desc,
            "icon": icon,
        },
        "daily": {
            "high": (d.get("temperature_2m_max") or [None])[0],
            "low": (d.get("temperature_2m_min") or [None])[0],
            "rain_chance": rain,
        },
        "advice": tips,
    }