# Rent app

Landlord app at `/admin`; tenants log in at `/` with their phone number and PIN. Python standard library only — no packages to install.

**Tenant pages (one tab per task):**
- **Home** — highlights only: amount due with *Pay now*, anything that needs an answer, landlord notices, *New for you* alerts, shortcuts.
- **Pay** — M-Pesa prompt (when set up), one line for paying by hand (e.g. *Send to Pochi la Biashara*), all receipts.
- **Bills** — every month's bill, water and electricity use, and a printable statement for any months.
- **Requests** — report a repair (with photo), give notice to move out, ask for more time to pay, ask a question; acknowledge or question a repair charge.
- **Me** — tenancy and deposit, inspection reports, documents, WhatsApp number, change PIN.

**Landlord app (one tab per task):** Home (collected, owed, alerts, next tasks), Month (readings → bills → money in → reminders and late fees), Requests (repairs and who pays, notices to move out, more time, questions, damage you found), People (two lists: *Tenants*, with what each owes, and *Houses*, with rent, meter readings, repairs, costs and who lived there; also announcements and PINs), More (expenses and tax, backup, settings).

- **Repairs the tenant caused:** choose who pays (you, tenant or split). The tenant's share is charged only after they acknowledge it in their app, or they can question it. It goes on their bill or is taken from the deposit at move-out. The repair cost is recorded as your expense.
- **Notice to move out:** the tenant picks a date at least one notice period away (from the tenancy agreement). You accept it or suggest another date, book the inspection, then *Move out* fills the deposit deductions. Once a date is agreed, the tenant can only ask to stay; you decide.
- **More time to pay:** if you approve, no late fee for that month before the agreed date.
- **Inspections:** move-in and move-out checklists, room by room, with photos. The tenant confirms the report in their app, or questions it. At move-out the tenant sees the damage found (or *No damage found*) and what comes from the deposit, and acknowledges it before leaving; *Move out* shows whether they have.
- **Agreed stays agreed:** a repair charge or inspection report the tenant has answered can't be changed quietly. Changing a report turns it back into a draft to send again, and the version they agreed to is kept. If you change something while they are looking at it, they are asked to look again first.
- **Move-out day:** rent is charged up to the day before the tenant leaves. A tenant who is paid up to that day owes nothing for the next rent month. A move-out is confirmed on the day, not before. *Undo move-out* puts everything back. After moving out, tenants can still see their account and ask a question, but not report repairs.
- **Deposits:** a payment marked *Deposit* goes to *Deposit held*, never to rent. Older deposit payments that were counted as rent show an alert; one tap corrects each.
- **Two tenants in one month:** when a house changes hands, *Meter readings* shows a row for each, and each pays for their own units. Put the meter readings at move-in in the new tenant's details, so their first bill starts there.
- **Rates:** each month keeps the water, electricity and garbage price it was billed at. *Use today's rates* in Meter readings changes it on purpose.
- **Cancelled payments and history:** a payment is cancelled with a reason, not deleted, and its receipt number is never used again. More → *History* lists cancelled payments and every change made in the landlord app.
- **Deleting a tenant** removes their payments, bills, repairs, reports, documents, photos and PIN for good. Older backups still hold them. For someone who only moved out, use *Move out*.
- **One tap, app and WhatsApp:** saving an update puts it in the tenant's app and opens WhatsApp with the message ready, with a link to that exact item. Tenants' reports and answers reach your app and open WhatsApp to you in the same way. If a phone blocks it, a WhatsApp button is shown instead. More → Business details can switch one tap off, so the message is shown first. Notices open WhatsApp to pick your tenants' group; rent reminders also show in the tenant's app.
- **Leak alert** when a house uses at least twice its usual water.
- **Pay in bits:** the M-Pesa prompt has amount buttons (all, half, 1,000, 500). Once a tenant is paid up, Home shows how much is put aside for next month's rent, with a *Pay ahead* button.
- **Water and electricity use:** the Bills page compares each month with the month before and with the building average (shown only when 3 or more houses have readings), with a tip when use jumps.
- **Wi-Fi login:** add each tenant's hotspot username and password in their details, and the network name in More → Business details. Tenants see them on their Me page with copy buttons, plus a *Wi-Fi login* shortcut.
- **Rent day in the calendar:** the Pay page adds a monthly *Rent due* event to the tenant's phone calendar (Google Calendar, or a calendar file for iPhone and others) with reminders 2 days before and on the day.
- **Still not fixed:** when you mark a repair fixed, the tenant is asked *Is it working now?* They confirm it, or tap *Still not fixed* with a reason, which reopens it for you (in the app and on WhatsApp).
- **Welcome page:** More → *Welcome page for tenants* for your message, house rules, garbage day and emergency numbers. Tenants see it with how to pay, rent day, Wi-Fi and your contacts; new tenants get it on Home for their first month.
- **On-time streak:** tenants see how many months in a row they paid by the due date (plus grace days, or the date you agreed). Bills you enter after the due date don't count against them. A month counts once its rent is due.
- **Refer a friend:** when a house is free, tenants can share it on WhatsApp with your number and their name. Pick *Referred by* in the new tenant's details.
- **Rewards (optional):** More → *Rewards for tenants*: an amount after so many months on time, and for a referral. When one is earned you get an alert; one tap takes it off the tenant's rent and tells them.
- **Meter photos:** tap 📷 beside a reading to attach a photo of the meter; tenants see it on that month's bill.
- **Camera links:** People → 📹 Cameras. Paste the link to each camera's live video (your DVR's web address, an RTSP link for the VLC app, or a share link from the camera's app) and tick the ones tenants may open. Tenants get a *Compound cameras* button on Home. The app only shows the links; the video never passes through it. Tenants can see the link itself, so if it holds a DVR login, use a view-only user for those cameras.
- **Apps and services:** More → Apps and services for tenants. Tick ready-made links (football scores, Glovo, Naivas, jobs and so on) and add your own contacts, such as gas delivery, with an offer. Tenants see them on Home once you tap Save. They are plain links; no tenant details are passed on.
- **On a phone:** the tenant's Home shows their own door and window beside the amount due. Green door: paid. Blue: not due yet. Yellow: part paid. Red: nothing paid. The login pages show a drawing of a house at night with your property name. The drawing is the same for everyone and tells nothing about who has paid.
- **On a laptop:** the landlord app has a side menu, and Home shows a door for every house. A lit window means nothing is owed today, half lit means part is paid, dark means nothing is paid. Click a door to see that bill. The tenant's pages have the menu on top, and Home shows the tenant's own door and window in the same colours you see, with this month's bill, apps and services, and water and electricity use beside it. Screens narrower than 1024 pixels keep the phone layout.
- **Backup:** More → Backup downloads one file with all records, PINs, photos and documents. The file has no password, so keep it somewhere private. *Restore from backup* checks the whole file first, then puts it back (the replaced records are kept in `RENT_DATA/backup/`).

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

- Records are kept in `RENT_DATA`, outside the app folder, so new versions of the app never touch them. Daily copies of the records and PINs go to `RENT_DATA/backup/` (kept for 30 days, then one a month for a year); photos are only in the backup you download. If the records file is ever damaged, the app opens the last good copy and tells you on Home.
- To change the landlord password, edit `ADMIN_PASSWORD` and restart the deployment.
- Records, PINs and passwords are never stored in this repository.

## Logins and PINs

- Tenants stay logged in for 30 days, the landlord for 12 hours, also after a restart or update.
- PINs have 6 digits; easy ones such as 123456 are refused. A PIN you issue is hidden once the tenant has used it. If they forget it, tap *New* on Tenant PINs: that also logs out their phones.
- On the house Wi-Fi the app uses plain http, so use your https address for the landlord app even at home if you have set it up (see below).

## Wrong passwords

Five wrong tries lock that phone for 15 minutes. A phone that has logged in before keeps its own count, so nobody else's guesses can lock you out.

## If the log says "Address in use"

Another program already holds the port. After an update, Homedroid can lose track of the older copy of the app, which keeps running and holds the port. The app finds that older copy (same port, and the same folder or the same records), stops it and starts normally; the log says *An older copy of the rent app … Stopping it*. A copy that keeps its records somewhere else is left alone, and the log names both records folders. If Homedroid has two deployments of the rent app, delete the older one. If something else holds the port, the log says what, and the app leaves it alone: stop that program, or set `PORT` to a free port. If it still won't start, restart the phone.

## Opening the landlord app away from home (optional)

Tenants always use the house Wi-Fi. To open the landlord app from anywhere, it goes through your Cloudflare Tunnel with Cloudflare Access in front:

1. Cloudflare Zero Trust → Networks → Tunnels → your tunnel → *Public hostname* → add `rent.medsuite.co.ke`, service `HTTP`, URL `localhost:8910`.
2. Zero Trust → Access → Applications → *Add* → *Self-hosted* → `rent.medsuite.co.ke`, with a policy that allows only your email (one-time PIN).
3. In Homedroid add the environment variable `RENT_REMOTE_URL` = `https://rent.medsuite.co.ke` and restart.
4. So the app can check that Cloudflare really sent you: in Zero Trust → Access → Applications → your app, copy the *Application Audience (AUD) tag*. In Homedroid add `RENT_ACCESS_AUD` = that tag and `RENT_ACCESS_TEAM` = your team name (the first part of `yourteam.cloudflareaccess.com`), then restart.
5. Open `https://rent.medsuite.co.ke/admin` → email code → landlord password.

From the internet only the landlord app answers (`/admin`, its data and photos), and only when Cloudflare Access has checked you; tenant pages say they work on the house Wi-Fi only. Tenants' WhatsApp messages then link to this address. Without `RENT_REMOTE_URL` nothing is reachable from outside except the M-Pesa confirmation.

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

If Safaricom doesn't answer in time, the tenant sees *Not confirmed yet, do not pay again*, you get an alert, and the app keeps asking for 24 hours. The payment is recorded once, whether the prompt confirms late or you paste the SMS first.

Optional `MPESA_CALLBACK_URL`: a public https address for this app, e.g. a Cloudflare Tunnel hostname pointing to `http://localhost:8910` (no Cloudflare Access on it, and no words like *mpesa* or *safaricom* in it). Safaricom then sends the M-Pesa code straight away. Anything else that arrives through Cloudflare gets "Not found", so tenants still use the portal only on the house Wi-Fi.

## Running it by hand (e.g. Termux)

```
python server.py
```

It asks for a landlord password on first start and keeps records in `data/` next to `server.py`.
