# Bomaly

Rent records for agents and landlords. One place where the admin opens accounts, and each client runs their own buildings. Python standard library only, no packages to install. This branch is a separate app from the rent app on `main`; the two never share records.

## Who sees what

| Login | Sees |
|---|---|
| Admin | Clients, their number of houses, their Bomaly bills and payments. Not their tenants or rent. |
| Account holder (agent or landlord) | Their own buildings: full rent app for each one, money, repairs, team. |
| Owner | Only their own buildings: what came in, commission, what the agent owes them, repairs to approve, a monthly statement. The agent chooses what each owner sees. |
| Caretaker | The buildings they were given: next meter to read, repairs, houses. Names, who has paid and cash are switches. |
| Tenant | Their own house, the same pages as the rent app. |

Everybody logs in on the same page with a phone number and a PIN or password. A new login gets a temporary one, shown once, and must choose their own.

- **Price:** KES 100 a month for each of the first 20 houses, KES 50 for each one after. All of a client's buildings are counted together. Change it under *Price*. The bill is made at the start of the month for the houses there are then.
- **Rent never passes through Bomaly.** For each building, the client chooses whose account tenants pay into: the agent's or the owner's. *Rent* works out the commission and who owes whom.
- **Commission** is a percentage of rent only, or of all money received. A payment settles the oldest charge first. Deposits are not income.
- **Payments record themselves.** Four ways in, and each M-Pesa code is recorded once:
  1. *Prompt:* the tenant taps Pay and enters the M-Pesa PIN.
  2. *Paid from the M-Pesa menu:* Safaricom reports the payment to Bomaly (C2B). Bomaly finds the house from the account number (`A1`, `house a1`, `SUN A1`), the tenant's or their next of kin's phone number, or somebody who paid for that house before. Somebody who pays for two houses is asked about each time, unless the account number says which. When several buildings share one Paybill, each house number gets three letters in front, shown on the tenant's Pay page and bill.
  3. *Catch-up:* every 10 minutes Bomaly asks Safaricom for the last 48 hours, so payments made while the server was off are not lost.
  4. *Pochi, personal number, bank or SACCO:* paste the messages under *Rent*, or share them from the phone's SMS app to Bomaly (Add to Home screen first). Tenants can paste their own message on the Pay page.
- **Never guessed:** a payment that does not clearly belong to one house waits under *Payments to match*. The answer is remembered for that payer. *Wrong house?* takes a payment off again.
- **To switch it on for a Paybill or till:** save the final https address (admin, *Settings*), then Building, *Settings*, put in the keys, and *Switch it on*. Safaricom keeps the address, and changing it later needs approval on their portal. Keys are kept with the records, never in this repository, and are not shown again.
- **Pay link:** on the Pay page a tenant taps *Let someone pay for me* and gets a link for one person, for example a parent. It needs no login, only pays in for that house, and shows what is owed only if the tenant allows it. The tenant can stop it; all of them stop at move-out. At most 4 pop-ups per link, and 3 per phone number, in 15 minutes.
- **QR code at the gate:** Building, *Settings*, switch it on and print the poster. The payer types the house number, sees part of the name, and pays. The amount owed is never shown.
- **A client who has not paid** can be made read-only. Their tenants go on using the app.

## Homedroid settings (S21)

| Field | Value |
|---|---|
| Name | `bomaly` |
| Repository URL | `https://github.com/allanmum6-arch/rentapp` |
| Branch | `bomaly` |
| Port | `8920` |
| Runtime | Python |
| Build command | *(leave empty)* |
| Start command | `python3 bomaly.py` |

| Environment variable | Value |
|---|---|
| `BOMALY_ADMIN_PHONE` | your phone number |
| `BOMALY_ADMIN_PASSWORD` | a new password, 10 characters or more |
| `BOMALY_ADMIN_NAME` | your name |
| `BOMALY_DATA` | `~/bomaly-data` |
| `BOMALY_URL` | optional: easier to set in Bomaly itself, as admin, under *Settings*, *Bomaly's address* |

`BOMALY_DATA` must be outside the app's folder, so an update never touches the records.

**So people outside the Wi-Fi can use it:** in Cloudflare, add a public hostname to the S21's tunnel, service `http://localhost:8920`. Do not put Cloudflare Access in front of it: owners and tenants could not get in. Then log in as admin and save the address under *More*.

## Backup, and moving to a VPS

*Settings*, *Download the backup* gives one file with everything. It has no password, so keep it private. Take one every week while Bomaly runs on a phone. To move: unzip it into the new server's `BOMALY_DATA` folder, start Bomaly there with the same settings, and point the hostname to the new server.

## Moving a building from the single rent app

Rent app: *Settings*, *Backup*, download. Bomaly: add the building, open it, *Settings*, *Backup*, *Restore from backup*, choose the file. Tenants keep their phone number and PIN. Stop the old app afterwards, so nothing is recorded in two places.

## Tests

`python3 test_bomaly.py` (separation of clients, money, bills, logins), `python3 test_pay.py` (payments against a pretend Safaricom), `python3 test_link.py` (pay links and the gate) and `python3 test_ui.py` (needs Playwright and Chrome).

Before a release also run `test_audit.py` (every login on every page and form, odd input, double taps), `test_figures.py` (the same figures on every page, across New Year), `test_day.py` (a landlord from nothing to a full month, by tapping only) and `test_screens.py` (every screen, small phone to laptop, light and dark).

## The website

`website.py` is the public website: what Bomaly does, a price calculator that follows the price in Settings, and a form to ask for an account. It is at `/about`. To give it an address of its own, add a public hostname in Cloudflare for the same service, and type it in under *Settings*, *Website* (admin). People who ask for an account show under *Clients*. `python3 test_site.py` checks it.
