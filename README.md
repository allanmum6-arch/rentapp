# Rent app

Landlord app at `/admin`; tenants log in at `/` with their phone number and PIN. Python standard library only — no packages to install.

**Tenant pages:** Home (amount due and status, how to pay, this month's bill with meter readings, water/electricity use, latest receipts, landlord notices), Bills (every month, printable bill slip), Receipts (printable receipt slips), Repairs (report a problem with a photo and follow its progress) and Me (tenancy details, documents, call/WhatsApp the landlord). Tenants only ever see their own account.

**Pay with an M-Pesa prompt:** with the M-Pesa settings below, a tenant enters an amount on Home and taps *Send M-Pesa prompt*; their phone asks for the M-Pesa PIN, and the payment and receipt are recorded by themselves.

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

## M-Pesa prompt (Buy Goods till)

Off until these environment variables are added to the deployment (keep them out of this repository):

| Name | Value |
|---|---|
| `MPESA_KEY` | Consumer Key of your live app on developer.safaricom.co.ke |
| `MPESA_SECRET` | Consumer Secret of the same app |
| `MPESA_PASSKEY` | Lipa na M-Pesa Online passkey Safaricom sends after going live |
| `MPESA_SHORTCODE` | the till's **store number** (head office number) |
| `MPESA_TILL` | the **till number** tenants pay to (leave out for a Paybill; then `MPESA_SHORTCODE` is the paybill) |
| `MPESA_ENV` | optional: `sandbox` to test with Safaricom's test system |
| `MPESA_CALLBACK_URL` | optional: see below |

Getting them:
1. Till: apply at https://m-pesaforbusiness.co.ke. The till number and store number come by SMS.
2. On https://developer.safaricom.co.ke create an account and an app, then *Go Live* with the store number. Going live needs a Business Administrator or Business Manager for the till on the M-Pesa org portal.
3. The passkey comes by email after going live (if not, ask apisupport@safaricom.co.ke).

After a restart the log says `M-Pesa prompt is on: Buy Goods till …` or what is wrong. **Tenant PINs** shows the same, plus the last prompts and their results.

How payments are confirmed: the app asks Safaricom every few seconds, so it works with the app on the home network only. A confirmed prompt is saved as an M-Pesa payment with a receipt number. When you later paste the till's M-Pesa SMS, it is matched to that payment and only adds the M-Pesa code, so nothing is counted twice.

Optional `MPESA_CALLBACK_URL`: a public https address for this app, e.g. a Cloudflare Tunnel hostname pointing to `http://localhost:8910` (no Cloudflare Access on it, and no words like *mpesa* or *safaricom* in it). Safaricom then sends the M-Pesa code straight away. Anything else that arrives through Cloudflare gets "Not found", so tenants still use the portal only on the house Wi-Fi.

## Running it by hand (e.g. Termux)

```
python server.py
```

It asks for a landlord password on first start and keeps records in `data/` next to `server.py`.
