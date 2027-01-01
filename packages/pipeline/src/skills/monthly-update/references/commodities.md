# Direct commodity accounts

Use one folder per account under `input/brokers/commodities/<key>/`.
Keep funds and equities in their usual broker workflow.

- Check for new trades and missing confirmations. Record only documented
  trade details in `confirmations.csv` using the existing header. For a
  new account use the pipeline format below. Archive unsupported raw
  formats in a subfolder. The pipeline reconciles supported statements,
  converts currencies and produces the operations automatically.
- Request a dated EUR value from the provider for each holding, even
  without trades. Confirm whether it is included in another balance.
  Record the EUR unit price in `input/asset_prices/others/` with the
  account ID in `account` and both dates set to the observation day.
  Keep the source. Never substitute a public commodity quote.
- Check the account category and allocation are `commodities`. After
  ingestion verify the net units, fees, valuation, zero residual cash and
  allocation. Flag stale or missing values and report the FX source.

For a new account use a lowercase key with underscores. Its ID is
`<key>_commodities`. The two input headers are

```csv
date,ticker,side,units,price,traded,fee,total,currency,currency_per_eur,fx_source,name
```

```csv
name,ticker,isin,price,currency,date_from,date_to,account
```

Use the execution timestamp, BUY or SELL, positive net units and positive
amounts in the trade currency. If the execution FX rate is unavailable,
leave both FX fields empty for the pipeline to fill. Keep the same ticker
and unit across files. Leave unavailable identifiers empty.
