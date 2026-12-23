# Rent app

Landlord app at `/admin`; tenants log in at `/` with their phone number and PIN. Python standard library only — no packages to install.

**Tenant pages:** Home (amount due and status, how to pay, this month's bill with meter readings, water/electricity use, latest receipts, landlord notices), Bills (every month, printable bill slip), Receipts (printable receipt slips), Repairs (report a problem with a photo and follow its progress) and Me (tenancy details, documents, call/WhatsApp the landlord). Tenants only ever see their own account.

**Landlord app extras:** Notices (shown to all tenants until an end date, optional WhatsApp send) and Repairs (mark in progress or fixed, add notes the tenant sees, record the cost as an expense).

## Homedroid deployment settings

| Field | Value |
|---|---|
| Repository URL | `https://github.com/allanmum6-arch/rentapp` |
| Branch | `main` |
| Port | `8910` |
| Runtime | Python |
| Build command | *(leave empty)* |
| Start command | `python3 server.py` |

Environment variables:

| Name | Value |
|---|---|
| `ADMIN_PASSWORD` | the landlord password (8+ characters) |
| `RENT_DATA` | `~/rentapp-data` |

- Records are kept in `RENT_DATA`, outside the app folder, so new versions of the app never touch them. Daily copies go to `RENT_DATA/backup/`.
- To change the landlord password, edit `ADMIN_PASSWORD` and restart the deployment.
- Records, PINs and passwords are never stored in this repository.

## Running it by hand (e.g. Termux)

```
python server.py
```

It asks for a landlord password on first start and keeps records in `data/` next to `server.py`.
