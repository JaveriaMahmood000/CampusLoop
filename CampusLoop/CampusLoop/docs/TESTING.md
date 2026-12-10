# Testing checklist

Start the server first (see the README). Open http://127.0.0.1:8000 and work through the list.
To start again from clean demonstration data, stop the server and delete `data/campusloop.db`.

## Manual workflow

| # | Step | Expected result |
|---|------|-----------------|
| 1 | Open the dashboard as **Student** | Five cards show 9, 3, 4, 1 and 4 with the demo data |
| 2 | Open **Explore items** | 9 reports, newest first |
| 3 | **Report an item** > "I lost something", fill in every field, submit | Success message; the new report is first in the list |
| 4 | Report an item > "I found something", fill in every field, submit | Success message; the new report appears in the list |
| 5 | Type `calculator` in the search box | Only matching items remain |
| 6 | Clear the search, then choose category *Electronics* and type *Found* | Only found electronics are shown |
| 7 | Click **Claim this item** on a found item, complete the form, submit | Success message. Submitting again with the same email shows "You already have a pending claim" |
| 8 | Switch the role selector to **Administrator** | Report and Track links disappear; Review claims appears |
| 9 | Open **Review claims** | Pending claims are listed first, with explanation and identifying details |
| 10 | Approve one claim for an item that has two pending claims | The item becomes Claimed; the other pending claim becomes Rejected |
| 11 | Reject a different pending claim | Its status changes to Rejected |
| 12 | On an approved claim, click **Mark item as returned** | The item shows as Returned |
| 13 | Open the dashboard | Pending, returned and unresolved numbers have changed |
| 14 | Stop the server (Ctrl+C), start it again, reopen the dashboard | Your reports and claim decisions are still there |

## Error handling to try
- Submit a report with an invalid email such as `abc@` and check the message.
- Open http://127.0.0.1:8000/docs, call `GET /api/admin/claims` with `X-Role: student` and confirm a 403 response.
- Try to claim a lost item through the API and confirm a 400 response.

## Automated tests

```
pip install -r requirements-dev.txt
python -m pytest -v
```

The tests use a temporary database, so your own data is not changed.
