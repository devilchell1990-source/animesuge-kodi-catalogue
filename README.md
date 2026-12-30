# AnimeSuge Catalogue 0.1.0

### Kodi installation source

Use `https://devilchell1990-source.github.io/animesuge-kodi-catalogue/` in Kodi File Manager once Pages is deployed. Install [the repository ZIP](docs/repository.animesuge.catalogue-1.0.0.zip), then choose Install from repository > AnimeSuge Catalogue Repository > Video add-ons. Alternatively, install [the direct catalogue ZIP](dist/plugin.video.animesuge.catalogue-0.1.0.zip).

Independent Kodi catalogue browser. This release is **catalogue and metadata only**; it does not extract video streams or implement playback. It is a new project unrelated to AnimePulse or other Kodi add-ons.

## Installation
1. In Kodi, open Settings > System > Add-ons and enable Unknown sources if needed.
2. Open Add-ons > Install from zip file. Choose the ZIP package.
3. Open Video add-ons > AnimeSuge Catalogue.

## Catalogue
The main menu offers Latest updated, Recently added, Most viewed, Currently airing, Completed, Genres, Search AnimeSuge, and a local watchlist. Listing HTML may change, and a site policy, network error, or access restriction can prevent loading. The add-on does not bypass such restrictions.

## API Manager
1. Select **API Manager** from the add-on menu.
2. Choose **Add custom JSON API**. Enter its display name, HTTPS endpoint (or loopback HTTP address), GET/POST method, optional POST JSON body, results array path and title field.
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

The provider list and watchlist are stored in the Kodi add-on profile. Bearer tokens are stored locally in its provider configuration; protect your profile and do not share it. Only HTTPS or local loopback HTTP endpoints are accepted, with cross-origin redirects declined. Use only authorised services and respect their terms, credentials and rate limits. Custom provider configuration can map metadata fields only, not video or audio URLs.

## Validation
Includes parser and API mapping logic written in Python 3, with no third-party Python dependencies. Package targets Kodi's Python 3 add-on interface (Kodi 19+). Runtime installation/playback has not been tested in Kodi itself. See API Manager > API configuration help.
