# Amazon and PayPal

A bank statement only says "AMAZON PAYMENTS" or "PayPal Europe". If you upload your data from there, Budgie shows what is behind it. It never logs in to Amazon or PayPal.

![An Amazon payment with its order](../screenshots/transaction-detail-light.webp)

## Amazon

1. At Amazon, open [Request my data](https://www.amazon.de/hz/privacy-central/data-requests/preview.html), choose **Your Orders** and request the data.
2. Amazon sends an e-mail, usually after a few days. Download the ZIP file.
3. In Budgie, open **Accounts › Add › Amazon** and drop the file there. Do not unzip it.

The items then appear in the details of each payment.

## PayPal

1. At PayPal, open [Activity](https://www.paypal.com/myaccount/transactions/) and choose **Download**.
2. Choose **All transactions**, the period and the format **CSV**.
3. In Budgie, open **Accounts › Add › PayPal** and drop the file there.

The list then shows the real merchant with the note *via PayPal*. The search finds it too, and the AI uses it to choose the category.

## Check the suggestions

Budgie links on its own if the order number or the bank reference is in the text of the transaction. If only amount and date fit, it makes a suggestion.

Answer suggestions one by one under **Transactions › To review**. For many at once, open **All assignments for Amazon** there:

![Matching Amazon orders](../screenshots/amazon-review-light.webp)

- **Confirm all** accepts all suggestions at once.
- **Without booking** lists orders for which nothing was found. Choose a matching transaction there, or look for one.

Not every order has a transaction. Vouchers, for example, never reach your bank account.

A wrong link can be removed in the details of the transaction with **Remove link**.

## New orders

Repeat the download from time to time and upload the new file with **Upload file** next to the shop. Orders that are already there are updated, not duplicated.

## What Budgie keeps

Order number, date, amounts, items and status, and for PayPal the merchant and the payment source. Addresses, e-mail addresses, phone numbers and tracking numbers are not stored.

If you delete the shop under **Accounts**, its orders and links go too. Your transactions stay.
