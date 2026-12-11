# Config Spring Destination Fixture

This is a small, synthetic Spring Batch project for testing configuration-dependent
analysis. It is the Spring counterpart of `cu-config-destination-fixture` (Airflow, JSON)
and `cu-config-yaml-destination-fixture` (Airflow, YAML). One job's SQL takes its source
and destination table names from `application.yml`. Supplying a different
`application.yml` changes only the destination.

Everything here is illustrative. The table names are not catalog bindings, and nothing
has been built, run against a database, or published. There are no real credentials,
connections or data.

## Files

| Path | What it is |
| --- | --- |
| `src/main/java/com/example/orders/OrdersCleanJobConfiguration.java` | The job `ordersCleanJob` and its three steps |
| `src/main/resources/application.yml` | The configuration the job reads (repository default) |
| `examples/staging/application.yml` | Example content for a "staging" configuration upload |
| `examples/prod/application.yml` | Example content for a "prod" configuration upload |
| `negative_samples/missing_destination/application.yml` | Has no destination key. Used for the negative check. |
| `fixture.manifest.json` | Exact cited lines, pointers and the expected reading per configuration |
| `tests/test_fixture_offline.py` | Offline checks. They need no JVM, Maven or database. |

`@Value("${pipeline.source.table}")` (line 29) and `@Value("${pipeline.destination.table}")`
(line 32) have no default. The steps run in this order:

```
checkSource  ->  loadOrdersClean  ->  verifyDestination
```

| Step | Line | SQL (repository default) |
| --- | --- | --- |
| `checkSource` | 40 | `SELECT COUNT(*) FROM raw.orders` |
| `loadOrdersClean` (reader) | 51 | `SELECT order_id, customer_id, amount FROM raw.orders WHERE amount IS NOT NULL` |
| `loadOrdersClean` (writer) | 60 | `INSERT INTO dev.orders_clean (order_id, customer_id, amount) VALUES (...)` |
| `verifyDestination` | 80 | `SELECT COUNT(*) FROM dev.orders_clean` |

## Configurations

To analyse a configuration, upload the example content **at the logical path
`src/main/resources/application.yml`** with media type `application/yaml`.

| Configuration | Content to upload | Expected effect |
| --- | --- | --- |
| `staging` | `examples/staging/application.yml` | `loadOrdersClean` writes and `verifyDestination` counts `staging.orders_clean` |
| `prod` | `examples/prod/application.yml` | `loadOrdersClean` writes and `verifyDestination` counts `prod.orders_clean` |
| `missing_destination` | `negative_samples/missing_destination/application.yml` | No destination value. At runtime the job fails to start, so the destination is unknown, never the default. |

In every configuration the job has the same three steps, and the source stays `raw.orders`.
Only the destination table changes. These are expected readings of the source code, not
observed runs.

Run the offline checks with: `python -m unittest discover -s tests` (requires PyYAML).

## Scope and limits
- The offline checks treat the Java as text. They read each `@Value("${key}")` binding
  and each SQL concatenation from the source, resolve the key in each configuration file,
  render the SQL, and compare it with `fixture.manifest.json`. They do **not** build or
  run the application, start a Spring context, or touch a database. Nothing here is
  application runtime proof.
- The expected effects are readings of the source code. They are not observations of a
  Code Understanding analysis.
- The fixture contains no credentials, hosts, connection strings or personal data.
