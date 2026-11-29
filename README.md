# Facebook Groups Market Collector

A small Python collector for posts from public Facebook groups using the ScrapeCreators API. It stores results in SQLite, resumes cursor pagination, avoids duplicate post IDs, and exports JSON or CSV.

## Requirements

- Python 3.10+
- A ScrapeCreators API key (kept private; never commit it)
- Access to the target public groups and permission to collect their content

## Setup

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Put your API key in `.env`:

```env
SCRAPE_CREATORS_API_KEY=your_key_here
API_BASE_URL=https://api.scrapecreators.com/v1/facebook/group/posts
REQUEST_TIMEOUT=45
REQUEST_DELAY_SECONDS=2
```

Edit `groups.txt` and put one public Facebook group URL per line.

## Commands

Collect (continues from each group's saved cursor):

```bash
python main.py collect
```

Limit calls per group:

```bash
python main.py collect --max-pages 5
```

Restart pagination from the beginning (existing posts remain deduplicated):

```bash
python main.py collect --from-start
```

Collect one group:

```bash
python main.py collect --group "https://www.facebook.com/groups/GROUP_ID/"
```

Export:

```bash
python main.py export --format json --output posts.json
python main.py export --format csv --output posts.csv
python main.py stats
```

## Notes and limitations

- The provider endpoint is `GET /v1/facebook/group/posts`; it accepts a group URL (or group ID), `sort_by`, and an optional cursor. The provider currently documents a small page size (typically 3 posts), so collecting large histories requires many calls and may consume credits.
- A successful first page is not proof that the full group archive is available. Facebook/provider visibility, pagination, rate limits, and API changes can limit results.
- Image/video URLs and other media fields are stored as returned; media files are not downloaded.
- Keep the API key in environment variables or a secret manager. Do not commit `.env`.
- Collect only content you are authorized to process. Public visibility alone does not automatically grant permission for automated collection or republication. Review Meta and provider terms and applicable privacy/copyright rules.

## Data

SQLite database: `collector.db` (created automatically).
Tables:
- `posts`: raw provider post records plus group URL and collection timestamp.
- `group_state`: latest cursor and run state for each group.
