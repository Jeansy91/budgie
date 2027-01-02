# Household and users

One Budgie server holds one household. Everyone gets their own login. Categories, rules and settings belong to all of you.

## Add a person

Only admins can do this.

1. Open **Settings** and choose **Add person** under **Who uses Budgie**.
2. Enter username, name and a password with at least 8 characters.
3. Turn on **Admin** if the person should manage users too.

Tell the person the password. They can change it under **Settings › Change password**.

## Who may do what

| | Member | Admin |
|---|---|---|
| See and edit transactions of visible accounts | yes | yes |
| Change categories, rules and settings | yes | yes |
| Add own bank logins | yes | yes |
| Add and delete people | no | yes |
| Reset the sign-in protection of others | no | yes |

An admin does not automatically see private accounts of others.

## Shared and private accounts

A new account is visible to everyone in the household. To change that, open it under **Accounts**, turn off **Visible to everyone in the household** and tick the people who may see it. You cannot remove yourself.

A private account does not appear anywhere for the others: not in the list, not in the overview and not in the search. Each person's overview therefore only counts the accounts they can see.

Rules and categories are still shared. The text of a rule can give away where someone shops.

## Bank logins are personal

A bank login belongs to the person who added it. Others see the accounts it brings along if they are shared, but not the login. They cannot fetch with it.

## Lost phone or passkey

Everyone can protect their login with [two-factor sign-in and passkeys](../user/settings.md#two-factor-sign-in). If someone has lost the device and the recovery codes, an admin can help: choose **Reset sign-in protection** in the menu behind the person's name.

This turns two-factor sign-in off, removes all passkeys and signs the person out everywhere. They then sign in with their password and can set everything up again. Make sure that the request really comes from that person.

If the only admin is locked out, use the [command on the server](troubleshooting.md#an-admin-lost-the-second-factor).

## Delete a person

Choose **Delete** in the menu behind the person's name. This removes the login, their sessions and their bank logins. Accounts and transactions stay.

> [!WARNING]
> Private accounts that only this person could see are then visible to nobody. Let the person share them first.
