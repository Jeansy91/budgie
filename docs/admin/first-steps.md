# First steps

After the [installation](installation.md) you open Budgie in the browser and set up your household.

## 1. Create the household

On the first visit, Budgie asks for the name of the household and for your own account. The password needs at least 8 characters. This first account is the **admin**.

Budgie also creates 14 main categories with subcategories, such as Housing, Groceries and Leisure. You can change all of them later under **Categories**.

## 2. Get transactions in

An empty budget book shows little. There are two ways:

- **CSV file:** works at once. Export the transactions of an account in your online banking and upload the file under **Accounts › Add › Upload CSV file**. More under [CSV import](../user/csv-import.md).
- **Bank sync:** needs [two values in `.env`](bank-access.md) first. Then add your login under **Accounts › Add › Bank login**. More under [Bank sync](../user/bank-sync.md).

The best mix: load the older history once as CSV, then use the bank sync. Budgie recognizes transactions that are already there.

## 3. Check the first categories

Budgie already knows typical German payees. Everything it is unsure about is under **Transactions › To review**. Work through the first page or two. It learns from every answer and sorts the rest again.

For fixed payments such as rent, a rule is worth it: see [Categories, rules and AI](../user/categorization.md#rules).

## 4. Look at two settings

Under **Settings**:

- **Assign salary to the following month** is right for you if your salary arrives at the end of the month. See [Settings](../user/settings.md#salary-and-the-budget-month).
- **Detect transfers automatically** keeps money moved between your own accounts out of income and expenses. Add accounts that are not in Budgie under **Own accounts**.

## 5. Add the others

Create logins for the people in your household, see [Household and users](users.md).

## 6. Set up a backup

Your corrections, notes and receipts exist only in Budgie's database. Set up the [backup](backup-and-updates.md#back-up) before you put a lot of work into it.
