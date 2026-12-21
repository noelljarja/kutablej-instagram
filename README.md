# Ku ta blej? (kutablej.com): Instagram autopost

Every 6 hours this posts **one feed post and one story** to the Ku ta blej? Instagram account:

1. **It reads the live site**: the current product and shop counts ("279 432 produkte nga 157 dyqane"), the categories with their counts, and the discounted products on the homepage. Posts quote real, current numbers and deals.
2. **An AI writes the copy** (Google Gemini on its free tier by default, or Claude): Albanian first, English second. Each run gets a different theme: *deal of the day* (a real discounted product with shop and price), the "Ku ta blej …?" name hook, a category spotlight, "one search instead of 20 tabs", compare prices, shops from Albania, Kosovo, North Macedonia and Montenegro, seasonal tie-ins, a call to shop owners to get listed, and follower questions. It sees the last 12 posts so it doesn't repeat itself. It knows Ku ta blej? is a search engine, not a shop, and may not invent prices, shops or counts.
3. **Pillow draws the images** in the site's style: Inter, the barcode logo with the orange scanner line, the blue "Kërko" search button, the dark rounded hero card and the light canvas. There are three layouts: *search* (hero card with a search bar), *dark* (big barcode logo) and *deal* (product card with the real photo, discount badge, price, old price and shop). Sizes are 1080×1350 for the feed and 1080×1920 for the story.
4. **The Instagram Graph API publishes** the feed post (with caption and hashtags) and the story.
5. **GitHub Actions runs it** at 02:17, 08:17, 14:17 and 20:17 Albania time (the 02:17 slot is 20:17 in New York, for the US diaspora).

```
config.yaml                 brand, facts, themes, hashtags, colours, site_urls  ← edit this
autopost/site.py            reads live counts, categories and deals from the site
autopost/content.py         copywriting prompt and themes
autopost/llm.py             Gemini (default, free) or Claude
autopost/render.py          image design
autopost/hosting.py         puts images at a public URL (Instagram requires one)
autopost/instagram.py       publishing + token refresh
.github/workflows/          hourly check (posts every 6 h) + token refresh
state/history.json          log of everything posted (written by the workflow)
examples/                   sample output
```

## Setup (about 30 minutes, once)

### 1. Instagram account
1. Create the account (e.g. `@kutablej`) in the Instagram app.
2. Switch it to a **Business account** (Settings → Account type and tools → Switch to professional → *Business*, category "Shopping & retail"). It must be Business, not Creator: the API only publishes stories to Business accounts.
3. Profile picture: upload `assets/brand/profile-dark.png` (the site's barcode logo; also `profile-light.png`, `profile-orange.png` and `profile.svg`; regenerate with `python tools/make_profile_icon.py`).
4. Put `https://kutablej.com` in the bio link. Bio suggestion: *Kërko produkte në të gjitha dyqanet online shqiptare 🔎 Gjej produktin, krahaso çmimet, bli direkt te dyqani.*

### 2. Instagram API access (Meta developer app)
Meta's app dashboard offers **API setup with Unified login** and **API setup with Facebook login** (older dashboards showed "Instagram login" instead).

**Unified login (recommended):**
1. At developers.facebook.com create an app for managing content on Instagram, and choose **API setup with Unified login**.
2. Connect the kutablej Instagram account (a Meta business portfolio is needed, no Facebook Page) and generate a token with the `instagram_basic` and `instagram_content_publish` permissions. Choose a token without an expiry date if offered (a business "system user" token).
3. Note the **Instagram account ID** shown for kutablej.
4. In GitHub add the secrets `IG_ACCESS_TOKEN` (starts with `EAA`) and `IG_USER_ID`. The bot sees that it's a Facebook-style token and uses `graph.facebook.com` by itself.

If you instead get a token starting with `IG` ("Instagram login"), the bot uses `graph.instagram.com` by itself. Those tokens last 60 days, and the refresh workflow renews them (needs `GH_ADMIN_TOKEN`).

Each real run first runs **Check Instagram connection**, which prints `Instagram connection OK: @kutablej` or explains what's wrong with the token, before anything is posted.

### 3. Image hosting
Instagram downloads each image from a public URL.

- **`github` (default)**: the images are committed to this repository and served from raw.githubusercontent.com. This needs the repository to be **public** (it is), and needs no extra setup. Images older than 14 days are pruned.
- **`ftp`**: uploads to your web hosting instead. This only works if that hosting serves the folder as plain files. The kutablej.com site is a Node.js app on Hostinger and does **not** serve `public_html/ig` (it returns the site's HTML page), so don't use this unless you set up a subdomain for static files. If you do, set the variables `IMAGE_HOST=ftp` and `PUBLIC_BASE_URL`, plus the `FTP_*` secrets.

### 4. Put it on GitHub
Create a repository, push this folder, then in *Settings → Secrets and variables → Actions* add:

| Secrets | |
|---|---|
| `GEMINI_API_KEY` | free, from aistudio.google.com → *Get API key* |
| `IG_ACCESS_TOKEN` | from step 2 |
| `IG_USER_ID` | from step 2 |
| `FTP_HOST`, `FTP_USER`, `FTP_PASSWORD` | only for `ftp` hosting (not needed by default) |
| `GH_ADMIN_TOKEN` | only for `IG…` tokens: fine-grained PAT for this repo with *Secrets: read & write*, so the refresh workflow can save the renewed token |

| Variables | |
|---|---|
| `IG_API_HOST` | optional; normally leave unset (chosen from the token: `EAA…` → graph.facebook.com, `IG…` → graph.instagram.com) |
| `IMAGE_HOST` | leave unset (defaults to `github`); `ftp` only with a static-file host |
| `PUBLIC_BASE_URL` | e.g. `https://kutablej.com/ig` (ftp only) |
| `FTP_DIR` | e.g. `public_html/ig` (ftp only, default shown) |

### 5. Test, then let it run
- *Actions → Instagram autopost → Run workflow* with **dry run** ticked: it generates the post and attaches the images and caption as a downloadable artifact, without publishing. Check the Albanian, the design and the claims.
- Run it again without dry run to publish for real. After that the schedule takes over.

### Holiday mode (1 December – 7 January)

During the holidays (`holiday:` in `config.yaml`) the bot switches by itself to a festive version of the same design: a string of lights, a Santa hat on the logo, a red greeting ribbon (Gëzuar Festat! / Gëzuar Krishtlindjet! / Drejt 2027! / Gëzuar 2027!, by date) and snow. The copy uses holiday themes (gift ideas, last-minute gifts, New Year party, gifts for the diaspora).

The feed post goes out as a **Reel** and the story as a **video story**: about 12 s of the design with falling snow and twinkling lights, with an instrumental carol (Jingle Bells, We Wish You a Merry Christmas, Deck the Halls). The melodies are public domain and the bot synthesises the recording itself, so there is no copyright issue. (Instagram's own music library can't be used through the API.) The profile grid shows the feed design as the Reel's cover. If a video upload fails, the bot posts the photo instead, so no slot is lost.

Switch it off with `enabled: false`, or keep the festive look as photos with `reels: false`. Examples: `examples/holiday/`.

### How the schedule works

GitHub starts scheduled workflows on a best-effort basis: runs can be late, or skipped entirely. So the workflow wakes **every hour** (minute 23). The first step, `python -m autopost.main due`, checks `state/history.json` and posts only when the latest posting time in `config.yaml` → `schedule:` (02:17 / 08:17 / 14:17 / 20:17 Albania time by default) has no post yet. Most hourly runs finish in under a minute, posting nothing. If GitHub skips a run, the next one catches up, and `min_gap_hours` keeps a late catch-up from landing right before the next post. Manual runs (Run workflow) always post.
- If a run fails (expired token, Instagram error), GitHub emails you. The run log shows Instagram's error message.

## Before going live: edit `config.yaml`
- **`site_urls`**: the bot tries `https://kutablej.com` first and falls back to the Hostinger preview address, so it keeps working before and after the domain move with no change. Posts always say kutablej.com, so ideally launch the Instagram once the domain is live. Remove the preview line when the old address is switched off.
- **`facts`**: the AI may only claim what's listed here plus the live data. Add anything true and useful, e.g. that it's free and that there's an English version.
- **`themes`**: change `weight` to post more or fewer deals, shop-owner posts and so on.

## Run locally
```bash
pip install -r requirements.txt
python -m autopost.main generate --sample                 # design test, no API key needed
python -m autopost.main generate --sample --layout deal   # same, with a live deal
export GEMINI_API_KEY=...                     # free key from aistudio.google.com
python -m autopost.main generate              # real copy → posts/<run_id>/
python -m autopost.main publish <run_id>      # needs the IG_* and hosting env vars
```

## Good to know
- **AI provider:** Gemini's free tier costs nothing and easily covers 4 requests a day. Google may use free-tier prompts and answers to improve its products. That's fine for public marketing posts, but don't put private data in `config.yaml`. To switch to Claude later, set `llm.provider: claude` and add the `ANTHROPIC_API_KEY` secret. The model is picked automatically from the Flash models your key can use, stable ones first. If one is busy (503), retired (404) or has no free quota (429), the bot tries the next one, and after a full round it waits a minute and tries once more.
- **Instagram limits:** the API allows 100 published posts per 24 hours; this uses 8 (4 posts + 4 stories).
- **Stories posted via the API cannot carry link stickers.** The story shows the URL and handle as text. For clickable story links, add a sticker by hand now and then, or save a "Shop" highlight.
- **Deals go stale.** A deal post quotes the price at the moment it was made and always says prices can change. Stories vanish after 24 hours, but feed posts stay, so treat deal posts as a snapshot.
- **Posting 4 times a day** is a lot for a new account. If engagement per post drops, set `times_local: ["08:17", "20:17"]` (twice a day) under `schedule:` in `config.yaml`. More reach comes from replying to comments, Reels, and collaborations with Albanian creators than from post volume alone.
- **Hashtags:** Instagram now allows only 5 per post (reported from December 2025), so captions use the 3 core tags plus the 2 most relevant ones the AI picks. Change `hashtags.max` in `config.yaml` if this changes.
- The Inter font is bundled under the SIL Open Font License (`assets/fonts/OFL.txt`).
