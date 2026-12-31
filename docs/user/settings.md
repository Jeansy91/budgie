# Settings

**Settings** contains what applies to the whole household, and a few things just for you.

![The settings](../screenshots/settings-light.webp)

## Salary and the budget month

Many people get their salary at the end of the month and live on it in the next one. With **Assign salary to the following month**, such a payment counts for the next month. The booking date stays as it is.

- **End-of-month window:** how many days before the end of the month count, between 1 and 15. The default is 7.
- **Categories and payers:** what counts as salary. By default it is the category *Salary*. You can add payers by name.

For a single transaction, you choose the month in its details under **Counts towards**. That works for expenses too.

## Transfers between your own accounts

If money moves between your own accounts, that is neither income nor expense. **Detect transfers automatically** recognizes this by the IBAN of the other side.

Under **Own accounts** you can add accounts that are not in Budgie, such as a savings account at another bank.

If a transfer is not recognized, the IBAN is usually missing, as in many CSV files. Then:

- open the transaction and choose **Mark as transfer**, or
- create a [rule](categorization.md#rules) with a category of the kind *transfer*.

## People

**Who uses Budgie** lists everyone in the household. Admins can [add and delete people](../admin/users.md) here.

## Just for you

- **Language:** English, German or automatic, which follows your browser.
- **Change password:** you need the current one.
- **Sign out:** signs you out on all your devices.

Light and dark mode follow the setting of your device.
