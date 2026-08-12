# Worked prompts

Paste these into Claude Code once the `scrapeless` MCP server is connected (`/mcp` shows 21 tools). Each one names the tool to use — being explicit about the tool is the difference between Claude guessing and Claude fetching.

## Research with real sources

```
Use google_search to find the top results for "vector database benchmarks 2026".
Then use scrape_markdown on the five most relevant URLs and write me a summary of
what each source actually claims, with the numbers they report. Flag any two
sources that contradict each other.
```

Why it works: `google_search` returns links, `scrape_markdown` turns each into clean text. Asking for contradictions forces Claude to read rather than pattern-match.

## SERP snapshot for SEO tracking

```
Use google_search for "best crm software" and save the organic results to
serp-snapshot.json with position, title, and URL. Then tell me which domains
appear more than once.
```

## Competitive page monitoring

```
Use scrape_markdown on https://example.com/pricing and save it to
snapshots/pricing-<today's date>.md. If snapshots/ already has an earlier file,
diff them and summarize only what changed in the plans or prices.
```

The value is the diff: Claude reads both snapshots and reports substantive changes instead of formatting noise.

## Build a scraper against a live target

```
I want to scrape product listings from <url>.
1. Use scrape_html on it and show me the markup around the product cards.
2. Propose CSS selectors for title, price, and rating.
3. Write a Python scraper using those selectors.
4. Use scrape_html again to confirm the selectors match before we finish.
```

This is the loop local models cannot do — write, verify against the real page, correct, in one session.

## Visual verification of a deployment

```
Use scrape_screenshot on https://<my-staging-url> and describe what rendered.
Is the hero image visible, and does any text overflow its container?
```

## Multi-step browser flow

```
Use browser_create, then:
1. browser_goto https://books.toscrape.com/
2. browser_wait_for the selector "article.product_pod"
3. browser_get_text and list the first ten book titles with prices
4. browser_click the "next" link, repeat for page two
5. browser_close
Give me all twenty as a JSON array.
```

Order matters: `browser_create` first, `browser_close` last. `browser_wait_for` before reading is what keeps you from capturing an unsettled page.

## Handling a protected page

```
Use browser_create, browser_goto <url>, then browser_wait_for a selector that
only exists on the real content (not the challenge page). Then browser_get_html.
If the HTML is under 20 KB, wait longer and read again — you are still holding
the interstitial.
```

Bot-managed sites serve a small interstitial first. The size check is a reliable tell: a few KB means challenge, tens of KB means content.

## Tips

- **Name the tool.** "Use `scrape_markdown` on X" beats "read X".
- **`scrape_markdown` before `browser_*`.** One call, less noise, no session to clean up. Escalate to the browser only when you need interaction or a wait.
- **Always close sessions.** An unclosed session burns runtime until its TTL expires.
- **Ask for a file.** "Save it to results.json" gives you an artifact to diff next week instead of chat scrollback.
