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
- **Change password:** you need the current one. Your other devices are signed out.
- **Two-factor sign-in** and **Passkeys:** protect your login, see below.
- **Sign out:** signs you out on all your devices.

Light and dark mode follow the setting of your device.

## Two-factor sign-in

![Two-factor sign-in and passkeys in the settings](../screenshots/sign-in-protection-light.webp)

With two-factor sign-in, Budgie asks for a code from an authenticator app after your password. A stolen password is then not enough.

1. Choose **Set up** next to **Two-factor sign-in** and enter your password.
2. Scan the QR code with an authenticator app, such as Aegis, 2FAS or the one in your password manager.
3. Enter the code the app shows.
4. Save the recovery codes. Budgie shows them only once.

Your other devices are signed out when you turn it on.

Each recovery code replaces the code from the app once, for example when your phone is gone. In the settings you see how many are left and can create new ones. The old ones then stop working.

After five wrong codes in a row, Budgie accepts no code for 15 minutes.

## Passkeys

A passkey signs you in with your fingerprint, your face or the PIN of your device, without password and code. It only works at the address of your Budgie, so a fake page cannot use it.

Choose **Add passkey**, enter your password and a name, and confirm on your device. The login page then has the button **Sign in with a passkey**.

Your password keeps working. If you want a second factor there too, turn on two-factor sign-in as well. Without it, someone who knows your password still gets in.

If you lose a device, sign in another way and remove its passkey in the settings. Passkeys need HTTPS. If you cannot add one, see [Troubleshooting](../admin/troubleshooting.md#passkeys-do-not-work).
