# Data quality report

## Order lines

| Measure | Rows |
|---|---|
| Rows in | 10265 |
| Rows kept (clean) | 9742 |
| of which fixed | 5684 |
| Rows rejected | 523 |

Check: 9742 clean + 523 rejected = 10265 of 10265 raw rows.

## Fixes in clean rows

One row can have several fixes.

| Rule | Rows |
|---|---|
| product_id trimmed or upper-cased | 225 |
| date converted to YYYY-MM-DD | 3921 |
| price text converted to a number | 1959 |
| missing discount filled with 0 | 195 |
| missing channel filled with Unknown | 100 |
| channel trimmed or re-cased | 778 |

## Rejected rows

One reason per row (the first that applies). Details in `rejected_rows.csv`.

| Reason | Rows |
|---|---|
| duplicate row | 201 |
| negative or zero quantity | 97 |
| unknown product | 80 |
| missing customer | 49 |
| missing quantity | 49 |
| bad or missing price | 47 |

## Customers

| Rule | Rows |
|---|---|
| name trimmed or re-cased | 50 |
| city trimmed or re-cased | 50 |
| missing city filled with Unknown | 15 |
| country trimmed or re-cased | 50 |

## Products

| Rule | Rows |
|---|---|
| name trimmed or re-cased | 9 |
| category trimmed or re-cased | 9 |
