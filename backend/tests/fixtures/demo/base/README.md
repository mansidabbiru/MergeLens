# mergelens-demo

A tiny online-shop codebase used to demonstrate [MergeLens](https://github.com/) on three pull requests:

| PR | Branch | What it shows |
| --- | --- | --- |
| 1 | `scenario-1-low-risk` | Small change to a helper, with its test updated: low risk |
| 2 | `scenario-2-payment-rounding` | Change to `calculate_payment()`, which other modules depend on, with no test change |
| 3 | `scenario-3-order-export` | New export feature with unsafe patterns that static analysis should flag |

Run the tests: `python -m pytest`
