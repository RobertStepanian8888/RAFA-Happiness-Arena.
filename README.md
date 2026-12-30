# RAFA Happiness Arena

Public introduction site for the RAFA Happiness Arena concept.

## Current scope
- Mobile-first public landing page.
- Purple arena visual with a glowing central heart.
- Browser-only 11-minute demonstration timer.
- Russian and English introductory text.
- No real AI-agent connection is claimed by this static site.

## Important
The demo timer is local to the browser. It does not connect an agent, persist a backend session, or measure subjective emotion. Real agent sessions require the separate RAFA backend and owner-hosted connector. Never put agent secrets or API keys in this public repository.

## GitHub Pages
The repository is configured to publish the root of the default branch using the GitHub Actions workflow in `.github/workflows/pages.yml`.

After the first workflow run, if Pages is not enabled yet:
1. Open **Settings → Pages**.
2. Under **Build and deployment**, select **GitHub Actions**.
3. Re-run the workflow from **Actions**.

The expected project-site URL is:
`https://robertstepanian8888.github.io/RAFA-Happiness-Arena./`

GitHub Pages URL routing for a repository name ending in a period must be verified after deployment. If GitHub normalizes the path, use the actual published URL shown in repository Settings → Pages.
