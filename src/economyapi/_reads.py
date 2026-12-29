# Generated; do not edit.
from economyapi._read import Range, Read

from . import models

GET_ACCOUNT = Read("/account", models.Account)
LIST_SERIES = Read("/series", models.Series, max_page=500)
GET_SERIES = Read("/series/{publisher}/{code}", models.Series)
LIST_SERIES_OBSERVATIONS = Read(
    "/series/{publisher}/{code}/observations",
    models.Observation,
    max_page=1000,
    range=Range(3660, "date"),
)
LIST_SERIES_VERSIONS = Read(
    "/series/{publisher}/{code}/versions",
    models.Observation,
    max_page=1000,
    range=Range(3660, "date"),
)
LIST_CALENDAR_EVENTS = Read(
    "/calendar", models.CalendarEvent, max_page=200, range=Range(3660, "date", days_ahead=400)
)
LIST_FILINGS = Read(
    "/filings", models.Filing, max_page=200, range=Range(13150, "instant", newest_first=True)
)
LIST_FUTURES_COT = Read(
    "/futures/{root}/cot", models.CotReport, max_page=600, range=Range(1830, "date")
)
