# Centre point of each city (the average location of its restaurants in the dataset).
# Used as the delivery location when a user gives only a city, e.g. eval test users.
CITY_CENTERS: dict[str, tuple[float, float]] = {
    "Bengaluru": (12.9680, 77.5871),
    "Mumbai": (19.0590, 72.8782),
    "Delhi": (28.6225, 77.2146),
    "Hyderabad": (17.3892, 78.4804),
    "Pune": (18.5116, 73.8745),
    "Chennai": (13.0689, 80.2747),
}

# Other spellings people type -> our city name.
CITY_ALIASES = {"bangalore": "Bengaluru", "bombay": "Mumbai", "new delhi": "Delhi", "madras": "Chennai"}


def normalize_city(city: str) -> str:
    """'bangalore' -> 'Bengaluru', 'mumbai' -> 'Mumbai'. Unknown cities are returned title-cased."""
    key = city.strip().lower()
    if key in CITY_ALIASES:
        return CITY_ALIASES[key]
    for name in CITY_CENTERS:
        if name.lower() == key:
            return name
    return city.strip().title()
