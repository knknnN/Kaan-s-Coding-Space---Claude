# Budgetly

A simple, sleek budget tracker. Pure HTML/CSS/JS, no build step, no dependencies.

## Features

- Add income/expense transactions with description, amount, category, and date
- Live balance, income, and expense totals
- Recent transactions list with per-category filter and delete
- Spending-by-category breakdown with bar chart
- Light/dark theme toggle
- Data persisted locally in the browser (`localStorage`)
- Installable PWA (manifest + service worker) with offline support

## Usage

Open `index.html` directly in a browser, or serve the folder:

```bash
python3 -m http.server 8000
```

Then visit `http://localhost:8000`.

## Deployment (GitHub Pages)

A workflow at `.github/workflows/deploy-pages.yml` deploys this folder to GitHub
Pages on every push to `main` (or the current feature branch) that touches
`budget-tracker/`.

One-time setup required in the repo: go to **Settings → Pages** and set
**Source** to **GitHub Actions**. After that, pushes trigger a deploy
automatically and the app is served at
`https://<owner>.github.io/<repo>/` (or the workflow's reported Pages URL).

Once deployed, visitors can install it as an app via the browser's
"Install app" / "Add to Home Screen" option.
