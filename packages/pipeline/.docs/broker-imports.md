# Broker imports

[Pipeline architecture](../ARCHITECTURE.md)

## Adding an account or format

1. Check the existing [input formats](../README.md). A new account using
   an existing format usually needs data and an `account_groups.csv` entry
   only. Keep the stable account ID separate from its display label.
2. For a new layout, group related files in
   [broker_file_discovery.py](../src/infrastructure/broker_file_discovery.py).
   Keep vendor-specific headers and date formats inside a
   [parser](../src/infrastructure/parsers/). Share the normalized operations
   and calculations across providers. Preserve raw evidence.
3. Register the parser in [CsvBrokerOperationsReader](../src/infrastructure/csv_broker_operations_reader.py)
   and its [BrokerLoader](../src/ports/parsers.py) in
   [FileBrokerLoaderSource](../src/infrastructure/file_broker_loader_source.py).
   Verify both passes see the same trades through the cutoff. The price pass
   runs first, so repeated reads must be safe.
4. Use [combine_operation_exports](../src/domain/parsing/broker_exports.py)
   to block overlapping exports. Identical rows inside a single export can
   represent separate trades. Apply stricter identity rules only where
   supported by the format. [BrokerDataCollector](../src/application/broker_data_collector.py)
   also rejects an account supplied by two loaders. Its recoverable parse
   failures appear in the error report.

## Example across providers

The [commodity parser](../src/infrastructure/parsers/commodities.py)
accepts one `input/brokers/commodities/<key>/` folder per account.
`confirmations.csv` can stand alone. Additional top-level CSVs must match
the supported exchange format and reconcile by timestamp and ticker.
Store unsupported originals in a subfolder until a parser is available.

A fully funded buy creates a deposit and purchase. A sale creates a sale
and withdrawal. Match net units and balances, count fees once and verify
zero residual cash. Keep [valuation and FX](prices-and-allocations.md)
separate. During migration, compare the old ledger to the new operations
on a copy, then archive the superseded ledger outside the active inputs.
Never generate a second ledger under `direct/` for the same account.

Use [the commodity tests](../tests/unit/infrastructure/parsers/test_commodities.py)
as examples for partial sales, full exits, duplicate imports, malformed
confirmations and two providers holding the same asset.
