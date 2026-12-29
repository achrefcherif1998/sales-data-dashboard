# Model and measures

## Model (star schema)

| Table | Source | Joins to `Sales` on |
|---|---|---|
| `Sales` (order lines) | `data/clean/orders.csv` | |
| `Products` | `data/clean/products.csv` | `product_id` |
| `Customers` | `data/clean/customers.csv` | `customer_id` |
| `Date` | calculated in DAX | `Date[Date]` = `Sales[order_date]` |
| `Quality` | `data/clean/quality_counts.csv` | no relationship |

All relationships are many-to-one, single direction.

## Calculated table and column

```dax
Date =
ADDCOLUMNS(
    CALENDAR(DATE(YEAR(MIN(Sales[order_date])), 1, 1), DATE(YEAR(MAX(Sales[order_date])), 12, 31)),
    "Year", YEAR([Date]),
    "Month number", MONTH([Date]),
    "Month", FORMAT([Date], "MMM", "en-US")
)

customer = Customers[name] & " (" & Customers[customer_id] & ")"   -- column in Customers
```

## Measures

```dax
Revenue = SUMX(Sales, Sales[quantity] * Sales[unit_price] * (1 - Sales[discount]))
Cost = SUMX(Sales, Sales[quantity] * RELATED(Products[unit_cost]))
Gross margin = [Revenue] - [Cost]
Gross margin % = DIVIDE([Gross margin], [Revenue])
Orders = DISTINCTCOUNT(Sales[order_id])
Average order value = DIVIDE([Revenue], [Orders])
Revenue previous year = CALCULATE([Revenue], SAMEPERIODLASTYEAR('Date'[Date]))

Revenue YoY % =
VAR LatestYear = MAX('Date'[Year])
VAR ThisYear = CALCULATE([Revenue], 'Date'[Year] = LatestYear)
VAR YearBefore = CALCULATE([Revenue previous year], 'Date'[Year] = LatestYear)
RETURN DIVIDE(ThisYear - YearBefore, YearBefore)

Clean rows = COUNTROWS(Sales)
Rejected rows = CALCULATE(SUM(Quality[row_count]), Quality[outcome] = "Rejected")
Raw rows = [Clean rows] + [Rejected rows]
Rows affected = SUM(Quality[row_count])
```

## Rebuild by hand

The report is stored as text in `sales.pbip`, so this is only needed to build it yourself.

1. Get data > Text/CSV, load the four files in `data/clean/`. Set the locale to English (United States) for types.
2. Modeling > New table: paste the `Date` table. Table tools > Mark as date table, column `Date`.
   Select `Date[Month]` > Sort by column > `Month number`.
3. Model view: create the three relationships above.
4. Modeling > New measure: add each measure.
5. Page "Overview": five cards (Revenue, Gross margin %, Orders, Average order value, Revenue YoY %);
   line chart with `Date[Month]` on the X axis, `Date[Year]` as legend, `Revenue` on Y.
6. Page "Products and customers": bar charts for Revenue by `Products[name]` and by `Customers[customer]`
   (both with a Top 10 filter by Revenue), Gross margin % by category, Revenue by country.
7. Page "Data quality": cards (Raw rows, Clean rows, Rejected rows, Rows affected filtered to outcome Kept);
   bar chart of Rows affected by `rule` (outcome Rejected); table of `table_name`, `rule`, Rows affected
   (outcome Fixed, totals off).
