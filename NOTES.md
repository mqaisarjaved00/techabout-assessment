# PKHosting Renewal Data Cleaning Notes

## Analysis Date

2026-08-03

## Renewal Analysis Period

2026-08-03 to 2026-09-02 (inclusive).

## Dataset

Original records: 34

Final retained records: 28

Dropped or merged record IDs: 6

Flagged records: 14

## Date Parsing Rules

- ISO dates are parsed directly.
- Dates with an unambiguous day greater than 12 are interpreted as DD/MM/YYYY.
- Dates with an unambiguous month greater than 12 are interpreted as MM/DD/YYYY.
- Ambiguous slash-separated dates default to MM/DD/YYYY.
- Impossible dates are rejected.
- Invalid registration dates are left blank and flagged.
- Invalid renewal dates cause the record to be dropped.

## Money Parsing Rules

- PKR, Rs and rupee symbols are removed.
- Commas and /- suffixes are handled.
- Parentheses indicate negative values.
- Decimal is used for accurate financial representation.
- USD amounts are not converted because no exchange rate was supplied.
- Missing amounts remain blank.
- Zero amounts are retained but excluded from the positive payable total.

## Domain Rules

- Domains are converted to lowercase.
- HTTP and HTTPS prefixes are removed.
- WWW prefixes are removed.
- URL paths, query strings and trailing dots are removed.
- Invalid or missing domains are not guessed.

## Duplicate Rules

- Duplicates are identified using customer, canonical domain,
  service, billing cycle, registration date, renewal date,
  status and contact email.
- When all normalized fields and amounts match, the later
  record is merged into the record with the lower record ID.
- When the amounts conflict, both records are retained and flagged.

## Renewal Calculation

Included statuses:
- Active
- Pending

Only positive, known PKR amounts are included.

Cancelled, suspended, refunded and expired records are excluded.

Missing amounts, USD amounts, zero-value records and
unresolved conflicting duplicate amounts are excluded.

## Included Records

R001, R002, R003, R004, R006,
R018, R019, R023, R025, R028.

Confirmed total: PKR 115,250.00

## Exclusions Within the Renewal Window

- R007 and R026: Suspended services.
- R008: Cancelled service.
- R009: Refunded amount.
- R010 and R011: Conflicting duplicate amounts.
- R012: USD amount; no conversion rate supplied.
- R013: Missing amount.
- R030: Zero-value renewal.

## Limitations

- Conflicting renewal amounts require source verification.
- Invalid registration dates cannot be reliably reconstructed.
- Domain typos are not automatically guessed.
- Email validation checks basic format, not mailbox existence.
- The renewal total represents confirmed payable candidates
  under the stated assumptions, not verified payments.

## Further Improvements

- Add stronger email validation.
- Add more date format tests.
- Add configurable date and currency rules.
- Improve duplicate review with a manual reconciliation report.
