from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.db.models import Q, QuerySet


class LaunchMarketService:
    """
    Soft-launch visibility gate.

    This does not delete or rewrite provider data. It only narrows which
    records are treated as publicly visible while Woofer launches in a smaller
    market first.
    """

    MARKET_ALL = "ALL"
    MARKET_GREATER_LOS_ANGELES = "GREATER_LOS_ANGELES"

    # Broad Greater Los Angeles / Inland Empire / Ventura box.
    GEO_LAT_MIN = Decimal("33.45")
    GEO_LAT_MAX = Decimal("34.95")
    GEO_LON_MIN = Decimal("-119.40")
    GEO_LON_MAX = Decimal("-116.70")

    LOCATION_PREFIXES = (
        "Los Angeles",
        "Long Beach",
        "Pasadena",
        "Glendale",
        "Burbank",
        "Santa Monica",
        "Santa Clarita",
        "Torrance",
        "Downey",
        "Whittier",
        "El Monte",
        "Baldwin Park",
        "Pomona",
        "Claremont",
        "West Covina",
        "Alhambra",
        "Monterey Park",
        "Inglewood",
        "Culver City",
        "Anaheim",
        "Placentia",
        "Orange",
        "Fullerton",
        "Irvine",
        "Santa Ana",
        "Costa Mesa",
        "Huntington Beach",
        "Garden Grove",
        "Mission Viejo",
        "Corona",
        "Riverside",
        "Ontario",
        "Rancho Cucamonga",
        "San Bernardino",
        "Apple Valley",
        "Ventura",
        "Camarillo",
        "Thousand Oaks",
        "Simi Valley",
    )

    @classmethod
    def active_market(cls) -> str:
        value = str(
            getattr(settings, "WOOFER_ACTIVE_MARKET", cls.MARKET_GREATER_LOS_ANGELES)
            or cls.MARKET_GREATER_LOS_ANGELES
        ).strip().upper()
        if not value:
            return cls.MARKET_GREATER_LOS_ANGELES
        return value

    @classmethod
    def is_market_gated(cls) -> bool:
        return cls.active_market() != cls.MARKET_ALL

    @classmethod
    def organization_q(cls, prefix: str = "organization__") -> Q:
        if not cls.is_market_gated():
            return Q()

        if cls.active_market() != cls.MARKET_GREATER_LOS_ANGELES:
            return Q()

        geo_q = (
            Q(**{f"{prefix}latitude__gte": cls.GEO_LAT_MIN})
            & Q(**{f"{prefix}latitude__lte": cls.GEO_LAT_MAX})
            & Q(**{f"{prefix}longitude__gte": cls.GEO_LON_MIN})
            & Q(**{f"{prefix}longitude__lte": cls.GEO_LON_MAX})
        )

        location_q = Q(**{f"{prefix}location__iexact": "LA"})
        for city in cls.LOCATION_PREFIXES:
            location_q |= Q(**{f"{prefix}location__istartswith": f"{city},"})

        return geo_q | location_q

    @classmethod
    def filter_pet_queryset(cls, queryset: QuerySet, prefix: str = "organization__") -> QuerySet:
        if not cls.is_market_gated():
            return queryset
        return queryset.filter(cls.organization_q(prefix=prefix))
