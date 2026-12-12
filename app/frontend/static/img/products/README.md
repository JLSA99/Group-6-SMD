# Product pictures

AI illustrations of the 16 sample products, made by the team on a laptop with the open
Z-Image Turbo model (no store photos, nothing scraped). Two sizes per product:

- `<name>-160.webp`: cropped to the product, for rows and small tiles
- `<name>-720.webp`: the whole picture, for the product page and big tiles

`static/js/media.js` (OWN_PHOTOS) picks them by the product's exact catalogue name when the
product has no `image_url`. A product's own `image_url` always comes first.
