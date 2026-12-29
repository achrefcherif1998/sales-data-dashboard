# Sales data cleaning and Power BI dashboard

**Send me messy sales files, get back clean data, a dashboard and a short report.**

This demo does that for an invented retail business (2025-2026). All data is synthetic.

## The problem

The raw files have duplicate rows, three date formats, prices such as `€12.50` and `12,50 €`,
stray spaces, mixed case, missing values, negative quantities and unknown product IDs.

## The result

| Order lines | Rows |
|---|---|
| Raw | 10,265 |
| Clean, used in the dashboard | 9,742 |
| of which needed a fix | 5,684 |
| Rejected, with a reason | 523 |

Nothing is dropped silently: clean + rejected = raw. Details in [quality_report.md](data/clean/quality_report.md).

![Overview](docs/screenshots/1-overview.jpg)
![Products and customers](docs/screenshots/2-products-customers.jpg)
![Data quality](docs/screenshots/3-data-quality.jpg)

[75-second video](docs/demo.mp4)

## Cleaning rules

| Problem | What happens |
|---|---|
| Duplicate row | rejected |
| Unknown product, missing customer, missing quantity or price | rejected |
| Negative or zero quantity | rejected |
| Missing discount / channel | filled with 0 / `Unknown` |
| Missing customer city | filled with `Unknown` |
| Spaces, case, date formats, price text | converted |

Each rule is a small function in [src/clean.py](src/clean.py) with a test.

## How to run

Needs Python 3 (tested with 3.15) and, for the dashboard, Power BI Desktop on Windows.

```powershell
pip install -r requirements.txt
python src/generate_data.py
python src/clean.py
python tests/test_generate_data.py
python -m unittest discover -s tests -p "test_clean.py"
```

Open `dashboard/sales.pbip` and click Refresh. The report reads from
`C:\sales-data-dashboard\data\clean\`, so clone the project to `C:\sales-data-dashboard`, or change
`DataFolder` in Transform data > Edit parameters (keep the final `\`) before refreshing.

With the report open, `python tests/check_totals.py` compares the dashboard's totals with pandas
(needs the Microsoft Store version of Power BI Desktop).

Measures and model: [dashboard/measures.md](dashboard/measures.md).
