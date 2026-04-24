# Household Expense Tracker

A small, zero-dependency web app for keeping track of household spending.
Data lives in your browser's `localStorage`, so there's nothing to install
and no server to run.

## Run it

Open `index.html` in any modern browser. That's it.

Optional — serve it locally if you'd rather use `http://`:

```sh
python3 -m http.server 8000
# then open http://localhost:8000
```

## Features

- Add expenses with date, amount, category, payer, and description
- Filter by month
- Totals and breakdowns by category and by payer
- Delete individual entries or clear everything
- Export the current view to CSV

## Files

- `index.html` — markup
- `styles.css` — styling
- `app.js` — state, rendering, storage
