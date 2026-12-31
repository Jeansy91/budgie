# Categories, rules and AI

Every transaction belongs to a subcategory, such as *Groceries › Supermarket*. Budgie looks for it in a fixed order.

## How Budgie decides

1. **Your own choice** always stays.
2. **Transfers** between your own accounts are recognized by the IBAN.
3. **Rules** you have created. The highest priority wins.
4. **The learned AI** assigns the category if it is at least 60 % sure. Otherwise it makes a suggestion.
5. **The language model** looks at what is still unclear, if your admin has [turned it on](../admin/language-model.md).

You see the current state under **Categories › Automation**.

![The Automation tab](../screenshots/automation-light.webp)

## Work through "To review"

**Transactions › To review** collects everything that needs you:

- **The AI is not sure:** choose **Matches** if the category is right, or **Change**.
- **Assign orders:** suggestions for [Amazon and PayPal](amazon-and-paypal.md).
- **Still without a category:** choose one.

![The review page](../screenshots/review-light.webp)

## How the AI learns

Every category you change or confirm is an example. A few seconds later, Budgie trains again and takes another look at the open transactions. It knows typical German payees from the start.

This happens on your server, only with the data of your household.

If the AI is wrong again and again for one payee, create a rule.

**Sort now** on the Automation tab takes another look at transactions without a category and at AI assignments nobody has confirmed. **Retrain** starts the training by hand; you rarely need it.

## Rules

A rule always assigns the same category. That is ideal for rent, insurance or subscriptions.

![The rules](../screenshots/rules-light.webp)

The quickest way is from a transaction: open it and choose **Create a rule from this transaction**. Budgie fills in the payee and shows whether the rule matches.

Under **Categories › Rules** you create one from scratch:

| Part | Options |
|---|---|
| **Field** | Payee or sender, payee (outgoing), sender (incoming), reference, name or reference |
| **Condition** | contains, equals, starts with, matches regex |
| **Text** | For example `REWE`. Upper and lower case make no difference. |
| **Category** | Where the transaction goes |
| **Priority** | If several rules match, the highest number wins |

**Apply to open transactions** runs the rules over everything without a category. **Recompute all** also checks earlier assignments made by rules. Your own choices stay in both cases.

If you turn off or delete a rule, the transactions it sorted keep their category.

## Change the categories

Under **Categories** you can rename, add, move, merge and delete. The menu is behind the three dots.

![The categories](../screenshots/categories-light.webp)

- **Move** puts a subcategory under another main category.
- **Merge** moves all transactions and rules to another category and removes this one. This cannot be undone.
- **Delete** leaves the transactions without a category and deletes the rules that point to it. To keep the assignments, merge instead.

The **kind** of a main category decides how it counts: as an expense, as income or as a transfer.

Default categories appear in the language of each person. Once you rename one, everyone sees your name.
