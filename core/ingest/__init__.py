"""Statement uploads (FinSaathi Coach C1-C3): parsers turn a CSV or PDF statement or a batch of bank SMS into RawTxn
rows, duplicates are removed, and the normaliser in core/signals/normalise.py categorises them like Account Aggregator
data."""
