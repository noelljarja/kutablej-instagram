# kutablej.com: Instagram autopost

Every 6 hours this posts **one feed post and one story** to the kutablej Instagram account:

1. **Claude writes the copy**: Albanian first, English second. Each run gets a different theme (the "Ku ta blej?" brand hook, a category spotlight, gifts from the diaspora, seasonal/holiday tie-ins, follower questions, follow-and-share asks). It sees the last 12 posts so it doesn't repeat itself, and it is told never to invent prices, discounts or delivery promises.
2. **Pillow draws the images** in brand colours: 1080×1350 feed image (4:5 takes up the most room in the feed) and 1080×1920 story. It rotates through three layouts (red / dark / white) so the grid stays varied. If you put product photos in `assets/products/`, they are used as hero images.
3. **The Instagram Graph API publishes** the feed post (with caption and hashtags) and the story.
4. **GitHub Actions runs it** at 02:17, 08:17, 14:17 and 20:17 Albania time (the 02:17 slot is 20:17 in New York, for the US diaspora).

```
config.yaml                 brand, facts, categories, themes, hashtags, colours  ← edit this
autopost/content.py         Claude copywriting
autopost/render.py          image design
autopost/hosting.py         puts images at a public URL (Instagram requires one)
autopost/instagram.py       publishing + token refresh
.github/workflows/          the 6-hour schedule + monthly token refresh
state/history.json          log of everything posted (written by the workflow)
examples/                   sample output
```

## Setup (about 30 minutes, once)

### 1. Instagram account
1. Create the account (e.g. `@kutablej`) in the Instagram app.
2. Switch it to a **Business account** (Settings → Account type and tools → Switch to professional → *Business*, category "Shopping & retail"). It must be Business, not Creator: the API only publishes stories to Business accounts.
3. Put `https://kutablej.com` in the bio link.

### 2. Instagram API access (Meta developer app)
1. At developers.facebook.com create an app → use case **"Manage messaging & content on Instagram"** (this is the *Instagram API with Instagram Login*; no Facebook Page needed).
2. Under *API setup with Instagram login*, add the kutablej account as a tester/account and **generate an access token** with the `instagram_business_basic` and `instagram_business_content_publish` permissions.
3. Note the **Instagram user ID** shown next to the token. The generated token is long-lived (60 days); the refresh workflow keeps renewing it.
4. While the app is in *Development* mode it can publish to accounts you've added as testers, which is all you need for your own account.

> Connecting through a Facebook Page instead? Also fine: set the repository variable `IG_API_HOST=graph.facebook.com` and use a Page-linked token. The auto-refresh workflow only applies to Instagram Login tokens.

### 3. Image hosting
Instagram downloads the image from a public URL. Choose one:

- **`ftp` (recommended)**: upload to your own hosting, so images are served from `https://kutablej.com/ig/...`. On Hostinger: hPanel → Files → FTP Accounts gives you host, user and password. Create `public_html/ig`.
- **`github`**: if this repository is **public**, the images are committed and served from raw.githubusercontent.com. No extra accounts, but the images live in git (old ones are pruned after 14 days).

### 4. Put it on GitHub
Create a repository, push this folder, then in *Settings → Secrets and variables → Actions* add:

| Secrets | |
|---|---|
| `ANTHROPIC_API_KEY` | from console.anthropic.com |
| `IG_ACCESS_TOKEN` | from step 2 |
| `IG_USER_ID` | from step 2 |
| `FTP_HOST`, `FTP_USER`, `FTP_PASSWORD` | only for `ftp` hosting |
| `GH_ADMIN_TOKEN` | fine-grained PAT for this repo with *Secrets: read & write*; lets the refresh workflow save the renewed Instagram token |

| Variables | |
|---|---|
| `IMAGE_HOST` | `ftp` or `github` |
| `PUBLIC_BASE_URL` | e.g. `https://kutablej.com/ig` (ftp only) |
| `FTP_DIR` | e.g. `public_html/ig` (ftp only, default shown) |

### 5. Test, then let it run
- *Actions → Instagram autopost → Run workflow* with **dry run** ticked: it generates the post and attaches the images and caption as a downloadable artifact, without publishing. Check the Albanian, the design and the claims.
- Run it again without dry run to publish for real. After that the schedule takes over.
- If a run fails (expired token, Instagram error), GitHub emails you. The run log shows Instagram's error message.

## Before going live: edit `config.yaml`
- **`facts`** is the most important list. Claude may only claim what's there. Add real selling points: delivery areas and times, payment methods (cash on delivery?), return policy, ongoing offers.
- **`categories`** should list what the store actually sells.
- Add a few good **product photos** to `assets/products/`. Posts with real products usually do much better than text-only graphics.

## Run locally
```bash
pip install -r requirements.txt
python -m autopost.main generate --sample     # design test, no API key needed
export ANTHROPIC_API_KEY=...                  # or: ant auth login
python -m autopost.main generate              # real copy from Claude → posts/<run_id>/
python -m autopost.main publish <run_id>      # needs the IG_* and hosting env vars
```

## Good to know
- **Instagram limits:** the API allows 100 published posts per 24 hours; this uses 8 (4 posts + 4 stories).
- **Stories posted via the API cannot carry link stickers.** The story shows the URL and handle as text. For clickable story links, add a sticker by hand now and then, or save a "Shop" highlight.
- **Posting 4 times a day** is a lot for a new account. If engagement per post drops, change the cron to `17 7,19 * * *` (twice a day) in the workflow. More reach comes from replying to comments, Reels, and collaborations with Albanian creators than from post volume alone.
- **Hashtags:** Instagram now allows only 5 per post (reported from December 2025), so captions use the 3 core tags plus Claude's 2 most relevant. Change `hashtags.max` in `config.yaml` if this changes.
- The Poppins font is bundled under the SIL Open Font License (`assets/fonts/OFL.txt`).
