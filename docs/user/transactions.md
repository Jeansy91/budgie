# Transactions

**Transactions** lists every payment, grouped by day.

![The transaction list](../screenshots/transactions-light.webp)

## Search and filter

- **Month:** use the arrows or choose a month. **All months** shows everything.
- **Search:** finds payees, real merchants behind PayPal, the reference, your own names and your notes.
- **All, Money in, Money out:** the three tiles show the sums and filter when you choose one.
- **Filters:** category, account and **Hide transfers**. A number on the button shows how many are active.

Nothing found? **Search all months** looks beyond the current one.

## Read a row

Below the payee you see the category and where it comes from: **manual**, **rule**, **AI** with its confidence, or **transfer**. A parcel means a linked order, a paper clip means a receipt.

For a suggestion, choose **Accept**. For an AI assignment, the tick confirms it. Both teach the AI. To change the category, choose it right in the row.

## Details

Choose a row to see everything about it. It opens at the side, on a phone from below.

![A transaction with its details](../screenshots/transaction-detail-light.webp)

| Section | What you can do |
|---|---|
| **Category** | Change it, confirm it, **Mark as transfer** or **Split** |
| **Counts towards** | Move the transaction to the following month, or back |
| **Receipts** | Attach a PDF or a photo, see [Receipts and splitting](receipts.md) |
| **Order** or **PayPal payment** | What is behind the payment, see [Amazon and PayPal](amazon-and-paypal.md) |
| **Custom name** | A name you recognize, such as "Birthday present for Mum". The original stays visible. |
| **Note** | Anything you want to remember |
| **Create a rule from this transaction** | See [Rules](categorization.md#rules) |
| **Details** | What the bank delivered: IBAN, mandate, references and source |

You cannot change the amount and date of a transaction from the bank. They stay as the bank delivered them.

## Change a logo

Budgie shows the logos of many known companies. For others you can set your own: open the transaction and choose the logo at the top.

- **Upload image:** PNG, JPEG, WebP, GIF, ICO or SVG up to 5 MB.
- **Fetch logo:** enter the website of the company. Your Budgie server then visits this page once.

Under **Applies to payees containing** you decide for which payees the logo is used. It applies to the whole household.

## Enter cash by hand

**New transaction** records what your bank does not know about.

![Entering a transaction by hand](../screenshots/new-transaction-light.webp)

The first entry creates an account named **Cash**. You can pick another account instead. If you leave the category empty, Budgie assigns it.

Two things to keep in mind:

- **Mark cash withdrawals as a transfer** if you record what you spend the cash on. Open the withdrawal and choose **Mark as transfer**. Otherwise the money counts twice.
- **Do not record card payments in advance.** Your bank delivers them later, and Budgie does not recognize your own entry as the same payment. If it happened, delete your entry.

Only transactions entered by hand can be edited in full or deleted.
