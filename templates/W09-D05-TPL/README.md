# TDS receipts log

**Production ID:** `W09-D05-TPL`

**Download:** [XLSX](tds-receipts-log.xlsx) · [CSV](tds-receipts-log.csv)

Reconcile cash and confirmed withholding against each invoice without counting a partial payment twice.

## Usage

- The Blank template sheet has 24 ready-to-use rows. If you need more, insert a row above the last entry row and copy the Balance formula from the row above into the new row.
- CSV: filter Section to Blank template and drop the Section and Usage note columns before importing elsewhere. Replace the empty row or duplicate it. CSV values are plain numbers in INR; it does not recalculate.
- Use one row per invoice. Enter cumulative cash received and confirmed TDS withheld for that invoice, not a new row per receipt.
- Balance = invoice total minus cash received minus TDS withheld. A negative balance is a cue to check for overpayment, credits or entry errors.
- Clients pay outside Omako using the freelancer's UPI ID or bank details. Record full or partial payments and confirmed TDS, and keep evidence in a private folder.
- This log and any CSV export support recordkeeping and filing prep only. They do not file returns; verify treatment with a CA.

Illustrative only: all names, businesses, references, dates or timings, and INR amounts in the examples are fictional.

## Dependencies

W06-D06-YT-H (partial payment and TDS walkthrough); W09-D06-YT-H (matching reports to records); W03-D05-TPL (follow-up scripts). The download can be used on its own.

## Claims verification

- [ ] Check that the example reconciles ₹20,000 less ₹8,000 cash and ₹2,000 TDS to ₹10,000.
- [ ] Do not infer or recommend a withholding rate from either row.
