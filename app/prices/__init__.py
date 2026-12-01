"""Module prices: price offers and history. Owner: Emile H.

Every reading of a product's price in a store is saved as a new PriceOffer row,
so the table keeps the full price history. Products and stores are referenced by
plain ids and checked through their own API, never their tables.
"""
