# CSV import

Every online banking can export transactions as a CSV file. This is the way for banks without FinTS, such as N26, and for older history.

## Import a file

1. Export the transactions of an account as **CSV** in your online banking.
2. Open **Accounts › Add › Upload CSV file** in Budgie.
3. Drop the file there. Several at once are fine.

Budgie recognizes the bank by the columns and the account by its IBAN. It creates the account if needed. If the file contains no IBAN, as with comdirect and N26, first choose the account under **Import into**.

Afterwards you see how many transactions are new and how many were already there. Overlapping periods are no problem. Pending transactions are left out.

## Banks it recognizes

ING, Sparkasse (CSV-CAMT and CSV-MT940), Volksbank and Raiffeisenbank, DKB, comdirect, Commerzbank, Deutsche Bank and N26.

## Another bank

If Budgie does not know the columns, it shows the first rows of the file. Tell it once what each column contains.

![Mapping the columns of an unknown file](../screenshots/csv-mapping-light.webp)

1. Assign at least the **booking date** and the **amount**. The amount is either one column with a sign, or two columns for debit and credit.
2. Check the date and number format.
3. Enter a name under **Save as template**. Budgie then recognizes such files on its own.
4. Choose **Import**.

You can delete templates under **Accounts › Add › CSV templates**.

## Limits of CSV files

Files often contain less than the bank sync delivers. The export of ING, for example, has no IBAN of the other side. Budgie then cannot recognize [transfers](settings.md#transfers-between-your-own-accounts) between your accounts on its own. A rule helps.
