# Medsuite website

The website of Medsuite Systems Ltd: a front page where a visitor chooses a solution, and one site for each solution (medical equipment, software, IoT, solar). It has an admin section where the owner edits the words, contacts, logo and pictures. Python standard library only, no packages to install. This branch is separate from the rent app (`main`) and Bomaly (`bomaly`); they share nothing.

## Homedroid settings (S21)

| Field | Value |
|---|---|
| Name | `medsuite` |
| Repository URL | `https://github.com/allanmum6-arch/rentapp` |
| Branch | `medsuite` |
| Port | `8930` |
| Runtime | Python |
| Build command | *(leave empty)* |
| Start command | `python3 medsuite.py` |

| Environment variable | Value |
|---|---|
| `MEDSUITE_ADMIN_PASSWORD` | a new password, 10 characters or more |
| `MEDSUITE_DATA` | `~/medsuite-data` |

`MEDSUITE_DATA` must be outside the app's folder, so an update never touches the words and pictures. Open the website at the phone's address with `:8930`, and the admin section at `/admin`.

## The admin section

- **Start:** new enquiries, and what is still missing.
- **Enquiries:** what visitors sent, with buttons to call or write on WhatsApp.
- **Website:** contacts and address, logo and colour, front page, jobs done, documents (company profile, privacy, terms, warranty).
- **Solutions:** the words, lists and pictures of each one. Untick *Show this solution* to hide one.
- **Settings:** web addresses, undo changes (last 40 versions), password and backup.

Anything left empty is not shown to visitors.

## Pictures

`pictures/` holds six pictures made with AI. The first time this version starts, they go into the picture boxes that are still empty; a picture that is already there is never replaced. From then on they are changed in the admin section like any other. Use them as general pictures only, never as finished jobs or as equipment for sale.

## Web addresses

Until addresses are set, everything works on one address (`/health`, `/software`, `/iot`, `/solar`) and Google is asked not to list it. To go live: add a public hostname for each address to the Cloudflare tunnel, all with the service `http://localhost:8930`, then type them under *Settings*, *Web addresses*. Each one is tested before it is saved. A solution without its own address stays on the front page's address.

If an address already has a record in Cloudflare (for example `medsuite.co.ke` itself), look at what uses it before replacing it. Email often depends on it.

## Backup

*Password and backup*, *Download a backup*: one file with the words, pictures and enquiries. It holds people's phone numbers, so keep it private.

## Files

`medsuite.py` server, `pages.py` public pages, `admin.py` admin screens, `content.py` the starting words and the list of what can be edited, `store.py` saving, `art.py` line drawings. `python3 test_medsuite.py` runs the checks.
