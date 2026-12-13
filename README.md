# Firstlight
Free daily news page. `fetch_news.py` reads RSS feeds, ranks stories by the keywords in `config.json`, and writes `docs/news.json`. A GitHub Action runs it daily; GitHub Pages serves `docs/`.

Deploy: push this folder to a new GitHub repo, then Settings > Pages > deploy from branch `main`, folder `/docs`. Then Actions > Daily news > Run workflow once.
Customize: edit interests, keywords and feeds in `config.json`.
