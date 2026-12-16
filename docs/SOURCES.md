# SongSelect and web sources

**Import** accepts local files and pasted text. Lookup and discovery are available only through the developer API.

SongSelect lookup validates a 1–10 digit CCLI song identifier and provides the corresponding SongSelect page. It deliberately returns `status: unavailable` for automatic lyric retrieval because no authorized official API is configured. A CCLI number is metadata, not a lyric-access entitlement.

Open the provider link, authenticate normally, and export lyrics only as your account and license permit. Import the export using the normal local file adapters. The song model holds authors, publishers, copyright, CCLI, licensing metadata, and source provenance. Review parsed metadata before saving.

`OfficialSongSelectAdapter` defines the optional official retrieval contract for future deployments with documented authorization. It has no default implementation and does not embed, request, or store credentials. Adding one requires provider documentation, authorization, secure OS-backed token storage, response validation, and tests. Do not replace it with protected-page scraping or a simulated successful response.

The web source registry separates manual metadata discovery from full text. Hymnary, Genius, Elevation Worship, Hillsong, and Spotify each provide source/search links. They do not return retrieved lyrics or fabricated metadata search results. Spotify is for metadata discovery only. Unsupported automatic search/full-text acquisition is clearly labelled manual in the API. Use only text/files you are permitted to import. No requests are made to protected lyric pages, no DRM is bypassed, and no lyrics from these providers are bundled.
