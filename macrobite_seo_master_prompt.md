# MacroBite — SEO Implementation Master Prompt
> Copy this entire prompt and paste it directly into your coding agent (Claude Code, Cursor, Copilot, etc.)

---

## CONTEXT

You are implementing a complete SEO overhaul for a web app called **MacroBite** — a budget meal planner and macro tracker targeting users in India. The site was previously called CaloRupee. The domain is `macrobite.com`.

Do not ask clarifying questions. Execute every task below in order. For each task, confirm what file was changed and what was added.

---

## GLOBAL RULES (apply to every file you touch)

- All page titles follow the pattern: `[Page Topic] | MacroBite`
- Homepage title is the exception: `MacroBite — Budget Meal Planner & Macro Tracker`
- All meta descriptions are 150–160 characters, include the primary keyword naturally, no keyword stuffing
- All URLs are lowercase, hyphen-separated, no trailing slashes, no query string IDs (e.g. `/macro-tracker` not `/page?id=4`)
- Every `<img>` tag must have: `alt=""` (descriptive), `loading="lazy"`, explicit `width` and `height` attributes
- Hero image (above the fold on homepage) gets `loading="eager"` and a `<link rel="preload">` in `<head>` — NOT lazy
- Every page has exactly one `<h1>` — the primary keyword phrase for that page
- Internal links: every page must link to at least 2 other pages on the site
- Never use `<b>` or `<i>` for headings — use proper `<h1>`–`<h6>` tags
- All structured data uses JSON-LD format inside `<script type="application/ld+json">` tags in `<head>`

---

## TASK 1 — `<head>` TEMPLATE (apply to ALL pages)

Add the following to the `<head>` of every page. Replace placeholder values per page.

```html
<!-- Primary SEO -->
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>MacroBite — Budget Meal Planner & Macro Tracker</title>
<meta name="description" content="Plan budget meals and track macros for free. MacroBite includes an Indian food database, calorie counter, and weekly meal plans — all under ₹300/day." />
<link rel="canonical" href="https://macrobite.com/" />

<!-- Geo targeting — India -->
<meta name="geo.region" content="IN-MH" />
<meta name="geo.placename" content="India" />
<link rel="alternate" hreflang="en-in" href="https://macrobite.com/" />
<link rel="alternate" hreflang="en" href="https://macrobite.com/" />

<!-- Open Graph -->
<meta property="og:type" content="website" />
<meta property="og:site_name" content="MacroBite" />
<meta property="og:title" content="MacroBite — Budget Meal Planner & Macro Tracker" />
<meta property="og:description" content="Plan budget meals and track macros for free. Indian food database included." />
<meta property="og:url" content="https://macrobite.com/" />
<meta property="og:image" content="https://macrobite.com/og-image.jpg" />
<meta property="og:image:width" content="1200" />
<meta property="og:image:height" content="630" />

<!-- Twitter Card -->
<meta name="twitter:card" content="summary_large_image" />
<meta name="twitter:title" content="MacroBite — Budget Meal Planner & Macro Tracker" />
<meta name="twitter:description" content="Plan budget meals and track macros for free." />
<meta name="twitter:image" content="https://macrobite.com/og-image.jpg" />

<!-- Performance -->
<link rel="preload" as="image" href="/images/hero.webp" fetchpriority="high" />
<link rel="preconnect" href="https://fonts.googleapis.com" />
```

**Per-page overrides** — update `<title>`, `<meta name="description">`, `<link rel="canonical">`, and all `og:` / `twitter:` tags to match each page's topic and URL.

---

## TASK 2 — STRUCTURED DATA: Homepage (WebApplication schema)

Add inside `<head>` of `index.html`:

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "WebApplication",
  "name": "MacroBite",
  "url": "https://macrobite.com",
  "applicationCategory": "HealthApplication",
  "operatingSystem": "Web, iOS, Android",
  "description": "Free budget meal planner and macro tracker with Indian food database. Plan weekly meals under ₹300/day.",
  "offers": {
    "@type": "Offer",
    "price": "0",
    "priceCurrency": "INR"
  },
  "author": {
    "@type": "Organization",
    "name": "MacroBite",
    "url": "https://macrobite.com"
  }
}
</script>
```

---

## TASK 3 — STRUCTURED DATA: Blog post template (Article schema)

Add inside `<head>` of every blog post. Replace values dynamically from your CMS/frontmatter:

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Article",
  "headline": "{{POST_TITLE}}",
  "description": "{{POST_DESCRIPTION}}",
  "image": "{{POST_OG_IMAGE_URL}}",
  "datePublished": "{{POST_DATE_ISO}}",
  "dateModified": "{{POST_MODIFIED_ISO}}",
  "author": {
    "@type": "Organization",
    "name": "MacroBite",
    "url": "https://macrobite.com"
  },
  "publisher": {
    "@type": "Organization",
    "name": "MacroBite",
    "logo": {
      "@type": "ImageObject",
      "url": "https://macrobite.com/logo.png"
    }
  },
  "mainEntityOfPage": {
    "@type": "WebPage",
    "@id": "{{POST_CANONICAL_URL}}"
  }
}
</script>
```

---

## TASK 4 — STRUCTURED DATA: FAQ schema (landing pages)

Add to any page with a FAQ section. Populate `mainEntity` with actual Q&As from that page:

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "FAQPage",
  "mainEntity": [
    {
      "@type": "Question",
      "name": "Is MacroBite free to use?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "Yes, MacroBite is completely free. You can track macros, plan meals, and access the Indian food database at no cost."
      }
    },
    {
      "@type": "Question",
      "name": "Does MacroBite include Indian foods?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "Yes. MacroBite has a dedicated Indian food database covering dal, roti, sabzi, rice dishes, and common Indian snacks — with accurate macro information."
      }
    },
    {
      "@type": "Question",
      "name": "How do I plan meals on a budget with MacroBite?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "Enter your daily budget in rupees and MacroBite generates a weekly meal plan that hits your macro targets while staying within your budget."
      }
    }
  ]
}
</script>
```

---

## TASK 5 — Create `/public/robots.txt`

Create this file exactly:

```
User-agent: *
Allow: /

Disallow: /api/
Disallow: /admin/
Disallow: /login
Disallow: /signup
Disallow: /user/
Disallow: /settings
Disallow: /dashboard/private
Disallow: /*?*sort=
Disallow: /*?*filter=

Sitemap: https://macrobite.com/sitemap.xml
```

---

## TASK 6 — Create `/public/sitemap.xml`

Create a static sitemap now, then set up auto-regeneration on each new blog post publish:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">

  <!-- Core pages -->
  <url>
    <loc>https://macrobite.com/</loc>
    <changefreq>weekly</changefreq>
    <priority>1.0</priority>
  </url>
  <url>
    <loc>https://macrobite.com/macro-tracker</loc>
    <changefreq>monthly</changefreq>
    <priority>0.9</priority>
  </url>
  <url>
    <loc>https://macrobite.com/budget-meal-planner</loc>
    <changefreq>monthly</changefreq>
    <priority>0.9</priority>
  </url>
  <url>
    <loc>https://macrobite.com/recipes</loc>
    <changefreq>weekly</changefreq>
    <priority>0.8</priority>
  </url>
  <url>
    <loc>https://macrobite.com/blog</loc>
    <changefreq>weekly</changefreq>
    <priority>0.8</priority>
  </url>

  <!-- Blog posts — add new entries here as you publish -->
  <url>
    <loc>https://macrobite.com/blog/budget-meal-plan-india-7-day</loc>
    <changefreq>monthly</changefreq>
    <priority>0.7</priority>
  </url>
  <url>
    <loc>https://macrobite.com/blog/how-to-track-macros-free</loc>
    <changefreq>monthly</changefreq>
    <priority>0.7</priority>
  </url>
  <url>
    <loc>https://macrobite.com/blog/high-protein-meals-budget-india</loc>
    <changefreq>monthly</changefreq>
    <priority>0.7</priority>
  </url>

</urlset>
```

---

## TASK 7 — Image SEO (all existing images)

Find every `<img>` tag in the codebase and apply these rules:

**Rule 1 — Add missing alt text:**
```html
<!-- Before -->
<img src="/meals/dal-rice.jpg" />

<!-- After -->
<img src="/meals/dal-rice.jpg" alt="dal and rice high protein budget meal with macro breakdown" width="800" height="500" loading="lazy" />
```

**Rule 2 — Convert all images to WebP** (if not already):
- Use a build-time script or Next.js `<Image>` component / similar framework equivalent
- Fallback `<picture>` tag pattern if WebP not supported:

```html
<picture>
  <source srcset="/images/hero.webp" type="image/webp" />
  <img src="/images/hero.jpg" alt="macrobite budget meal planner dashboard" width="1200" height="675" loading="eager" />
</picture>
```

**Rule 3 — Hero image preload** (already in Task 1 head template, confirm it points to the correct hero image path).

---

## TASK 8 — URL structure audit

Check all routes in the router config. Rename any that violate these rules:

| Bad pattern | Correct pattern |
|---|---|
| `/MacroTracker` | `/macro-tracker` |
| `/meal_plan` | `/meal-plan` |
| `/blog/post?id=12` | `/blog/high-protein-meals-budget` |
| `/Blog` | `/blog` |
| `/user/mealplan/view` | Keep private — already blocked in robots.txt |

After renaming, add **301 redirects** from old URLs to new ones so existing links don't 404.

---

## TASK 9 — Heading hierarchy audit

Check every page template and enforce:

```html
<!-- HOMEPAGE -->
<h1>Budget meal planner & free macro tracker</h1>
  <h2>Plan your week in minutes</h2>
  <h2>Track macros with Indian foods</h2>
    <h3>Dal, roti, sabzi and 500+ Indian foods</h3>
  <h2>Stay under budget, hit your goals</h2>

<!-- MACRO TRACKER PAGE -->
<h1>Free macro tracker — log calories, protein, carbs & fat</h1>

<!-- BLOG POST -->
<h1>7-day budget meal plan for India under ₹300/day</h1>
  <h2>What you need before you start</h2>
  <h2>Day 1 — high protein breakfast</h2>
    <h3>Macros for day 1 breakfast</h3>

<!-- RULE: Never skip levels. Never use H1 more than once per page. -->
```

---

## TASK 10 — Performance: add `<link rel="preconnect">` for third-party origins

Add to `<head>` if any of these external services are used:

```html
<!-- Google Fonts -->
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />

<!-- Analytics (if using Google Analytics) -->
<link rel="preconnect" href="https://www.googletagmanager.com" />

<!-- Add only the ones actually used — don't add unused preconnects -->
```

---

## TASK 11 — Internal linking rules (enforce in all templates)

Add these internal links where they are missing:

1. **Every blog post** must contain a link to `/macro-tracker` or `/budget-meal-planner`
2. **Tool pages** (`/macro-tracker`, `/budget-meal-planner`) must link to 2+ related blog posts
3. **Homepage** must link to all main tool pages and the blog index
4. **Blog index** must link to featured posts with descriptive anchor text (not "click here")

```html
<!-- Good anchor text — describes the destination -->
<a href="/macro-tracker">free macro tracker</a>
<a href="/blog/budget-meal-plan-india-7-day">7-day budget meal plan for India</a>

<!-- Bad anchor text — never use these -->
<a href="/macro-tracker">click here</a>
<a href="/macro-tracker">learn more</a>
<a href="/macro-tracker">this page</a>
```

---

## TASK 12 — `<meta name="robots">` control

Add this to pages that should NOT be indexed (auth, private, settings pages):

```html
<!-- Add ONLY to pages you want excluded from Google -->
<meta name="robots" content="noindex, nofollow" />
```

Pages that must NEVER be indexed:
- `/login`
- `/signup`
- `/user/*` (all user-specific pages)
- `/admin/*`
- `/settings`
- Any page with `?sort=` or `?filter=` query params

All other pages: do NOT add a robots meta tag (default is index, follow).

---

## VERIFICATION CHECKLIST

After completing all tasks above, confirm the following pass:

- [ ] Google Search Console — submit `https://macrobite.com/sitemap.xml`
- [ ] Run `https://macrobite.com/` through [PageSpeed Insights](https://pagespeed.web.dev/) — LCP must be under 2.5s
- [ ] Run homepage through [Google Rich Results Test](https://search.google.com/test/rich-results) — WebApplication schema must show as valid
- [ ] Check `https://macrobite.com/robots.txt` loads in browser and is correct
- [ ] Check `https://macrobite.com/sitemap.xml` loads and all URLs are correct
- [ ] Confirm no page has more than one `<h1>`
- [ ] Confirm every `<img>` has a non-empty `alt` attribute
- [ ] Confirm `/login` and `/user/` pages have `noindex` meta tag

---

*MacroBite SEO Master Prompt — implement all 12 tasks in order. Confirm each task completion before moving to the next.*
