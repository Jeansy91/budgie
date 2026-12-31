# Bank sync

Budgie fetches your transactions straight from the bank, through the interface FinTS. If **Bank login** is greyed out, your admin has to [set it up](../admin/bank-access.md) first.

## Add your bank

1. Open **Accounts › Add › Bank login**.
2. Search for your bank by name, city, bank code or BIC.
3. Enter the **login name** you use for online banking. Depending on the bank it is called login number, legitimation ID or VR-NetKey.
4. Choose **Save login**.

![Adding a bank login](../screenshots/bank-login-light.webp)

You find the address of the bank and a separate customer ID under **Advanced**. You only need them if your bank asks for it.

## Fetch transactions

1. Choose **Sync** next to your bank and enter your PIN.
2. The first time, Budgie may ask for the **TAN method** and the device. It remembers your choice.
3. Approve the request in your banking app, or enter the TAN. Budgie then continues on its own.

![Waiting for the approval in the banking app](../screenshots/bank-approval-light.webp)

Budgie fetches all accounts of this login and creates those that are missing. The first time you get the last 90 days, after that everything since the last fetch.

With **From date** you can go further back. Many banks then want another approval, and some deliver only a limited period. For older history, a [CSV file](csv-import.md) is the better way.

Your PIN is not stored. It is only used for this one fetch.

> [!WARNING]
> Your bank locks the access after several wrong PINs. If a PIN is rejected, check it in your online banking first.

## Automatic fetch

Budgie can fetch in the background, every 6, 12 or 24 hours.

1. Fetch once by hand, so that Budgie knows your TAN method.
2. Open the menu behind the three dots of your bank and choose **Automatic fetch**.
3. Choose the interval, enter the PIN and choose **Turn on**.

For this, **the PIN is stored**, encrypted. Whoever has access to the server and its key could read it. If you do not want that, keep fetching by hand. Turning automatic fetching off deletes the PIN.

### If it pauses

An automatic fetch never waits for you. It pauses in these cases:

| Reason | What to do |
|---|---|
| The bank asked for a TAN or an approval | Fetch once by hand. Many banks want this every few months. |
| The bank rejected the PIN | Enter it again. Budgie has deleted the old one, so that your access is not locked. |
| Your access is locked | Unlock it in online banking, then fetch once by hand. |

If the bank just cannot be reached, Budgie tries again later on its own.

## Change or remove

In the menu behind the three dots:

- **Change TAN method:** Budgie asks again at the next fetch.
- **Remove:** deletes the login. Accounts and transactions stay.

The login belongs to you alone. Others in the household see the accounts, but cannot fetch with your login.

## Together with CSV files

You can mix both. A transaction with the same day and the same amount that is already there from the other source is not added again.
