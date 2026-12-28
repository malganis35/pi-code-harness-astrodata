# `split(total_cents, weights)`

Shares an amount, in cents, between the names of `weights` (name to whole weight). Returns name to cents.

- Shares are proportional to the weights and add up exactly to the total.
- Each name first gets its exact share rounded down. The cents left over go one each to the names with the largest remainder; on a tie, the name first in alphabetical order.
- A weight of 0 gets 0.
- A negative total is a refund: each share is the opposite of the share of the positive total.
- A negative weight, or no weight above 0, raises `ValueError`.
- Totals up to 10**20 cents stay exact.
