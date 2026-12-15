from abc import ABC, abstractmethod
from urllib.parse import quote

from rechorder.core.models import Song


class OfficialSongSelectAdapter(ABC):
    """Extension contract for a separately configured, documented official authorization."""

    @abstractmethod
    def retrieve(self, ccli_number: str) -> Song:
        """Retrieve only under the provider's documented authorization and licensing."""


def songselect_lookup(number: str) -> dict:
    Song(title="Validation", ccli_number=number)
    return {
        "status": "unavailable",
        "reason": "No documented authorized SongSelect API adapter is configured. A CCLI number does not grant lyric access.",
        "url": f"https://songselect.ccli.com/songs/{number}",
        "fallback": "Open SongSelect, sign in, and import your permitted lyric export locally.",
    }


PROVIDERS = {
    "hymnary": ("Hymnary", "https://hymnary.org/search?qu="),
    "genius": ("Genius", "https://genius.com/search?q="),
    "elevation": ("Elevation Worship", "https://www.elevationworship.com/"),
    "hillsong": ("Hillsong", "https://hillsong.com/lyrics/"),
    "spotify": ("Spotify metadata", "https://open.spotify.com/search/"),
}


def discover(provider: str, query: str) -> dict:
    if provider not in PROVIDERS:
        raise ValueError("Unknown source provider")
    name, base = PROVIDERS[provider]
    url = base + quote(query) if provider in {"hymnary", "genius", "spotify"} else base
    return {
        "provider": name,
        "query": query,
        "url": url,
        "status": "manual_discovery",
        "full_lyrics": False,
        "message": "Open the provider to search. Import text or a file you are authorized to use. No automatic lyric retrieval is configured.",
    }
