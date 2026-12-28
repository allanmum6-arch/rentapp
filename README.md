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
- **Rent never passes through Bomaly.** For each building, the client chooses whose account tenants pay into: the agent's or the owner's. *Money* works out the commission and who owes whom.
- **Commission** is a percentage of rent only, or of all money received. A payment settles the oldest charge first. Deposits are not income.
- **M-Pesa prompts:** each building can have its own till or Paybill keys (Building, *Settings*). Payments then record themselves. Keys are kept with the records on the phone, never in this repository, and are not shown again.
- **Bank, SACCO, Pochi or Paybill paid by hand:** the tenant types the code on their Pay page. Whoever receives the rent checks it and taps *Confirm*.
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
| `BOMALY_URL` | the address people open, for example `https://bomaly.medsuite.co.ke`. Leave out while testing on the Wi-Fi. |

`BOMALY_DATA` must be outside the app's folder, so an update never touches the records.

**So people outside the Wi-Fi can use it:** in Cloudflare, add a public hostname to the S21's tunnel, service `http://localhost:8920`. Do not put Cloudflare Access in front of it: owners and tenants could not get in. Then set `BOMALY_URL` and redeploy.

## Backup, and moving to a VPS

*More*, *Download the backup* gives one file with everything. It has no password, so keep it private. Take one every week while Bomaly runs on a phone. To move: unzip it into the new server's `BOMALY_DATA` folder, start Bomaly there with the same settings, and point the hostname to the new server.

## Tests

`python3 test_bomaly.py` (separation of clients, money, bills, logins, M-Pesa against a pretend Safaricom) and `python3 test_ui.py` (needs Playwright and Chrome).
