# AnimeSuge Catalogue 0.2.0

### Kodi installation source

Use `https://devilchell1990-source.github.io/animesuge-kodi-catalogue/` in Kodi File Manager. Install [the repository ZIP](docs/repository.animesuge.catalogue-1.0.0.zip) if you have not already, then Install from repository > AnimeSuge Catalogue Repository > Video add-ons. Alternatively, install [the 0.2.0 ZIP](dist/plugin.video.animesuge.catalogue-0.2.0.zip).

Independent Kodi catalogue browser. This release supports catalogue and episode metadata, plus Kodi playback of user-linked local video files. It does **not** extract or play online streams. It is a new project unrelated to AnimePulse or other Kodi add-ons.

## Installation
1. In Kodi, open Settings > System > Add-ons and enable Unknown sources if needed.
2. Open Add-ons > Install from zip file. Choose the ZIP package.
3. Open Video add-ons > AnimeSuge Catalogue.

## Catalogue
The main menu offers Latest updated, Recently added, Most viewed, Currently airing, Completed, Genres, Search AnimeSuge, and a local watchlist. Listing HTML may change, and a site policy, network error, or access restriction can prevent loading. The add-on does not bypass such restrictions.

## API Manager
Select **API Manager** from the add-on menu.

### Fast setup
- **Quick setup — detect JSON metadata automatically**: enter a running, documented GET JSON catalogue endpoint. Enter a test search phrase if it contains `{query}`. The add-on detects the array and common fields, shows sample titles, and asks before saving.
- **Add AniList metadata preset (test & save)**: tests AniList metadata; no external backend is needed. If the test fails, you can save the preset disabled and retry later.
- **Anime Bench local metadata preset**: tests only the documented metadata search interface of an already running local service. It does not install, start, integrate or access its video extraction functions.
- **Import metadata provider JSON**: pick a local JSON profile. The import validates metadata fields, does not import secrets and saves the provider disabled until you set any credentials and test/enable it. An editable illustrative profile is included as `provider-profile.example.json`.
- **Advanced manual API configuration**: for unusual schemas or POST JSON APIs.

### Advanced manual configuration
1. Open API Manager.
2. Choose **Advanced manual API configuration**. Enter its display name, HTTPS endpoint (or loopback HTTP address), GET/POST method, optional POST JSON body, results array path and title field.
3. On the API editing screen, set optional fields such as synopsis, artwork URL, alternative title, type, episode count, and has-next-page boolean.
4. Choose **Test connection**. This fetches metadata and shows the mapped count and a sample title.
5. Return to **My custom APIs**, open the new provider, then Browse or Search. The manager supports multiple independent providers, enabling/disabling, editing and deleting them.

### GET example (fictional API contract)
- URL: `https://your-authorised-api.example/catalogue?q={query}&page={page}`
- Results array mapping: `data.items`
- Title mapping: `name`
- Alternative title: `original_name`
- Type: `format`
- Artwork URL: `images.poster`
- Episode count: `episode_count`
- Has next page: `data.has_next`

An example response:
```json
{"data":{"items":[{"name":"Example series","format":"TV","episode_count":12}],"has_next":false}}
```
The above URL is an illustration, not a live provider. Enter your own documented API URL and actual field mappings.

Path syntax: dots traverse objects, numeric segments index arrays, and the pipe operator chooses the first non-empty alternative. Leave the result array path empty if the response is itself an array. URLs substitute percent-encoded search terms and positive page numbers. For POST requests, JSON string values equal to "{query}" or "{page}" are replaced with the search value or integer page number; other strings may contain placeholders. Use the boolean next-page mapping to enable pagination. Set a bearer token via Edit Provider > Bearer token when authorised. Never paste secrets into a URL.

An **AniList metadata preset** is available in the manager. It uses the documented GraphQL service for title catalogue data. Network tests were not performed against it from the development environment.

The provider list and watchlist are stored in the Kodi add-on profile. Bearer tokens are stored locally in its provider configuration; protect your profile and do not share it. Only HTTPS or local loopback HTTP endpoints are accepted, with cross-origin redirects declined. Use only authorised services and respect their terms, credentials and rate limits. Custom provider configuration can map metadata fields only, not video or audio URLs. No online playback provider is included.

## Episode navigation and local media
Open an anime title and select Episodes. If the catalogue supplies an episode count, the add-on displays numbered navigation slots; these slots are not claims that videos are available. If a custom metadata provider has an episode-list URL, the add-on lists the mapped episode numbers, titles and language returned by that provider. If the count is unknown, use Select an episode manually. Slots are paginated in groups of 50.

For your own or otherwise authorised local media files, open an episode and choose Link a local video file. Select a local file or an existing connected local network-library file using the Kodi file picker, then label the edition (original/subtitled, dubbed or other) and quality. These are manual labels, not automatic detection or quality switching. Once linked, choose Play local file. Remove a local link to delete the association without deleting the actual video. Paths and associations stay in the add-on profile. Public HTTP/HTTPS video URLs, remote player embeds, streaming proxies, plugins and stream resolution are not accepted.

### Optional episode metadata endpoint
In API Manager, edit a provider and configure:
- Catalogue title ID field (e.g. `id`)
- Episode metadata URL: a documented JSON metadata endpoint using `{id}` and optionally `{page}`
- Episode results array path (e.g. `data.episodes`; blank for root array)
- Episode number, title, language and optional pagination boolean field paths.

Episode metadata requests use GET. Bearer-token episode requests must stay on the same origin as their catalogue API. Only metadata fields are retained; URLs, stream locators, iframe data and player fields are not included. Vary the mapping for each provider according to its documentation.

## Validation
Includes parser and API mapping logic written in Python 3, with no third-party Python dependencies. Package targets Kodi's Python 3 add-on interface (Kodi 19+). Nineteen automated metadata, validation and episode tests and Kodi stand-in menu/resolve checks passed. Runtime installation/playback has not been tested in Kodi itself. See API Manager > API configuration help.
