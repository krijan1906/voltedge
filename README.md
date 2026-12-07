# VoltEdge Electronics

A production-conscious electronics storefront built with **Django, Django REST Framework, MySQL/MariaDB, HTML5, CSS3, and vanilla JavaScript**. The project has a premium blue/cyan customer storefront and a separate dark "control room" staff console.

No React, Vue, Angular, Next.js, Tailwind, Node, or JWT is used.

---

## Feature overview

### Customer storefront

- Homepage with hero banners, promotional strips, featured/latest/discounted products, categories, brands, approved reviews, and store statistics.
- Catalog with server-side search, category/brand/price/availability filters, sorting, and pagination.
- Product detail pages with gallery, specifications, stock state, related products, reviews, wishlist, and add-to-cart.
- Authentication-only cart, wishlist, checkout, orders, and customer dashboard.
- Checkout with saved or new delivery address, order notes, cash on delivery, and bank transfer.
- Customer order tracking timeline, order cancellation while pending/confirmed, stock restoration, and payment status.
- Customer dashboard tabs for overview, orders, wishlist, addresses, profile, and password security.
- Contact form and newsletter subscription, both stored as admin-visible messages.
- Responsive layouts, mobile navigation, accessible forms, toast notifications, modals, and image fallbacks.

### Registration and email OTP

1. Registration creates an inactive, unverified account.
2. A cryptographically random four-digit OTP is generated.
3. Only a Django password hash of the OTP is stored in MySQL.
4. A Gmail-compatible HTML and plain-text email is sent through Gmail SMTP.
5. The customer enters the code on a four-box OTP page.
6. Successful verification activates the account, marks the email verified, and signs the customer in automatically.
7. If SMTP delivery fails, the pending account and OTP are removed and the API returns a safe `503` response.

OTP safeguards:

- Five-minute expiry.
- 60-second resend cooldown.
- Five verification attempts before lockout.
- Previous codes invalidated when a new code is issued.
- Hashed OTP storage; the plaintext code is never stored or returned by the API.
- Per-IP and per-scope throttling.
- Email enumeration masking on resend for unknown addresses.
- Professional HTML email with logo mark, welcome copy, expiry, and security warning.

### Staff control room

- Separate staff-only dashboard and page shells, independent of Django's built-in admin.
- KPI cards, seven-day revenue chart, order-status breakdown, recent orders/users, low-stock and out-of-stock alerts, and top products.
- Product CRUD with specifications, cover image, gallery upload/delete, primary-image switching, and initial/edit inventory history.
- Category and brand CRUD with protected deletion when products still reference them.
- Customer management: search, block/unblock, activate/deactivate, staff/superuser rules, and superuser-only deletion.
- Order management: filters, status transitions, tracking number, internal notes, manual payment verification, and refunds.
- Inventory: stock summary, low/out filters, manual adjustments with history, and transaction-safe stock updates.
- Review moderation with automatic product rating recalculation.
- Banners, rotating announcements, contact messages, and admin replies/statuses.

### Payments

- Cash on delivery and bank transfer are real pending/manual-verification flows.
- Staff explicitly mark COD/bank payments paid or refunded after verification.
- eSewa v2 online payments are integrated for Nepal. The default `sandbox` mode is free to test and moves no real money.
- The server builds a signed eSewa form; the merchant secret never reaches the browser. eSewa's signed success callback is verified for signature, order number, product code, complete status, and NPR amount before the order is marked paid.
- The catalog is priced in USD and eSewa settles in NPR, so checkout shows and sends the configured conversion (`ESEWA_USD_TO_NPR_RATE`). Live eSewa use requires merchant onboarding and standard eSewa merchant fees.

---

## Technology stack

| Layer | Technology |
|---|---|
| Backend | Python 3.14.6, Django 6.0.7 |
| API | Django REST Framework 3.17.1 |
| Database | MySQL 8+ / MariaDB 10.6+ (tested with MariaDB 10.11.10) |
| Auth | Django session authentication and hashed passwords |
| Email | Gmail SMTP with an App Password |
| Images | Pillow 13.0.0 and MySQL-backed media paths |
| Frontend | HTML5, CSS3, vanilla JavaScript |
| Driver | mysqlclient 2.3.2 |
| Config | python-dotenv 1.2.4 |

---

## Project structure

```text
final project/
├── manage.py
├── requirements.txt
├── .env.example
├── .gitignore
├── electrohub/              # Settings, root URLs, WSGI/ASGI
├── authentication/          # Custom user, profiles, OTP, auth APIs
├── client_site/             # Storefront page views
├── admin_side/              # Staff page views and admin APIs
├── products/                # Catalog, reviews, product APIs
├── cart/                    # Cart and wishlist APIs
├── orders/                  # Orders, stock transactions, inventory history
├── payments/                # COD/bank/eSewa payment records and gateway adapter
├── core/                    # Shared models, home/chrome/config/contact APIs,
│                            # middleware, seed command, test helpers
├── templates/
│   ├── base.html
│   ├── auth/
│   ├── client/
│   ├── admin/
│   └── authentication/emails/
├── static/
│   ├── css/client.css
│   ├── css/auth.css
│   ├── css/admin.css
│   └── js/
└── media/                   # Product/category/banner demo images
```

---

## Requirements

- Python **3.12 or newer** (tested on 3.14.6).
- MySQL **8.x** or MariaDB **10.6 or newer**. Django 6 rejects older MariaDB versions.
- A database named `electrohub`.
- Gmail account with SMTP enabled and a **Google App Password** for OTP delivery.
- Windows PowerShell is assumed below; macOS/Linux equivalents work with the same commands.

---

## Local installation

Open PowerShell in the project root:

```powershell
cd "C:\Users\Krijan\Desktop\final project"

python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Create the environment file:

```powershell
Copy-Item .env.example .env
notepad .env
```

Set at least these values in `.env`:

```dotenv
SECRET_KEY=replace-with-a-long-random-string
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost
CSRF_TRUSTED_ORIGINS=http://127.0.0.1:8000,http://localhost:8000
SITE_URL=http://127.0.0.1:8000

# Free eSewa sandbox. Public test credentials are built into settings.
# For live, set ESEWA_PRODUCT_CODE, ESEWA_SECRET_KEY and ESEWA_FORM_URL.
ESEWA_ENABLED=True
ESEWA_MODE=sandbox
ESEWA_USD_TO_NPR_RATE=138.00

DB_NAME=electrohub
DB_USER=root
DB_PASSWORD=
DB_HOST=127.0.0.1
DB_PORT=3306

EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=your.address@gmail.com
EMAIL_HOST_PASSWORD=your-16-character-google-app-password
DEFAULT_FROM_EMAIL=VoltEdge Electronics <your.address@gmail.com>
SUPPORT_EMAIL=your.address@gmail.com
```

Secrets belong only in `.env`. `.env` is ignored by Git; commit `.env.example` instead.

### Database setup

For a normal MySQL/MariaDB installation on port 3306:

```powershell
mysql -u root -p -e "CREATE DATABASE electrohub CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
```

If you use the portable MariaDB setup from this development environment, its server is on port **3307** and its data directory is already initialized. Start it with:

```powershell
Start-Process -FilePath ".\.tools\mariadb-10.11.10-winx64\bin\mysqld.exe" `
  -ArgumentList '--defaults-file=.\.tools\mariadb-data\my.ini' `
  -WindowStyle Hidden
```

Then create the database against port `3307`:

```powershell
mysql -h 127.0.0.1 -P 3307 -u root -e "CREATE DATABASE electrohub CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
```

and set `DB_PORT=3307` in `.env`.

### Migrate and seed

```powershell
python manage.py migrate
python manage.py seed_demo
python manage.py runserver 127.0.0.1:8000
```

Open:

- Storefront: <http://127.0.0.1:8000/>
- Customer sign in: <http://127.0.0.1:8000/login/>
- Staff console: <http://127.0.0.1:8000/admin-panel/login/>

`seed_demo` is idempotent and creates demo categories, brands, products, demo users, orders, reviews, banners, announcements, and messages. Demo images are served from `media/`; missing images fall back to the bundled placeholder.

### Demo accounts

| Role | Email | Password |
|---|---|---|
| Superuser / admin | `admin@voltedge.com` | `Admin@12345` |
| Staff manager | `manager@voltedge.com` | `Manager@12345` |
| Customer | `demo@voltedge.com` | `Customer@12345` |
| Customer | `sarah@example.com` | `Customer@12345` |
| Customer | `nisha@example.com` | `Customer@12345` |

Change or remove these accounts before any real deployment.

---

## OTP and SMTP behavior

- Gmail requires an **App Password**; a normal Gmail password will not work.
- `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `SUPPORT_EMAIL`, and `DEFAULT_FROM_EMAIL` are read from `.env` only.
- Registration returns `503 otp_delivery_failed` and deletes the pending user if email delivery fails.
- The API never returns the plaintext OTP. The database stores only a salted password hash.
- Resend requests inside the cooldown return `429` with `retry_after`.
- After five wrong attempts, the OTP is locked and marked used.
- Verification uses the server-side `pending_email` session value when the email is not supplied.
- Unverified login returns `403 email_not_verified` and redirects the UI to the OTP page.

For local UI work without sending real email, `EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend` can print messages to the server console. Production must use SMTP.

---

## API summary

All APIs are session-authenticated JSON endpoints. CSRF protection applies to state-changing requests.

### Authentication

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/auth/register/` | Create pending account and send OTP |
| POST | `/api/auth/verify-otp/` | Verify OTP, activate account, sign in |
| POST | `/api/auth/resend-otp/` | Resend OTP after cooldown |
| POST | `/api/auth/login/` | Email/password login with role redirect |
| POST | `/api/auth/logout/` | Secure session logout |
| GET | `/api/auth/session/` | Current session/user state |
| GET/PATCH | `/api/auth/profile/` | Profile and phone/city/avatar |
| POST | `/api/auth/change-password/` | Change password |
| GET | `/api/auth/dashboard/` | Customer dashboard summary |
| GET/POST | `/api/auth/addresses/` | Saved address list/create |
| PATCH/DELETE | `/api/auth/addresses/<id>/` | Address update/delete |
| POST | `/api/auth/addresses/<id>/default/` | Set default address |

### Catalog and content

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/products/` | Paginated catalog; `search`, `category`, `brand`, `min_price`, `max_price`, `availability`, `featured`, `discounted`, `ordering`, `page` |
| GET | `/api/products/<slug>/` | Product detail |
| GET/POST | `/api/products/<slug>/reviews/` | Approved reviews / moderated review submission |
| GET | `/api/categories/` | Categories with active product counts |
| GET | `/api/brands/` | Brands with active product counts |
| GET | `/api/home/` | Aggregate homepage payload |
| GET | `/api/chrome/` | Header/footer categories and live announcements |
| GET | `/api/config/` | Public store configuration |
| POST | `/api/contact/` | Contact form / newsletter message |

### Cart, wishlist, orders, payments

| Method | Endpoint | Purpose |
|---|---|---|
| GET/DELETE | `/api/cart/` | Current cart / clear cart |
| POST | `/api/cart/add/` | Add or accumulate item |
| PATCH | `/api/cart/update/<id>/` | Change quantity |
| DELETE | `/api/cart/remove/<id>/` | Remove item |
| GET | `/api/wishlist/` | Wishlist items |
| GET | `/api/wishlist/ids/` | Product IDs for UI state |
| POST | `/api/wishlist/toggle/` | Add/remove wishlist item |
| DELETE | `/api/wishlist/remove/<product_id>/` | Remove by product |
| POST | `/api/orders/create/` | Transactional checkout and stock decrement |
| GET | `/api/orders/` | Customer order list |
| GET | `/api/orders/<number>/` | Order tracking detail |
| POST | `/api/orders/<number>/cancel/` | Customer cancellation and stock restore |
| GET | `/api/payments/gateway/` | Public eSewa availability, mode and NPR rate |
| GET | `/api/payments/order/<number>/` | Payment state/instructions |
| POST | `/api/payments/order/<number>/select/` | Select payment method |
| POST | `/api/payments/order/<number>/esewa/` | Build/retry the signed eSewa payment form |
| GET | `/api/payments/esewa/success/<number>/` | eSewa browser callback; verifies signature and marks paid |
| GET | `/api/payments/esewa/failure/<number>/` | eSewa cancellation/failure return |

### Staff console

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/admin/dashboard/` | KPIs, chart, order status, alerts, recent activity |
| CRUD | `/api/admin/products/` | Product management |
| POST | `/api/admin/products/<id>/images/` | Gallery/cover image upload |
| DELETE | `/api/admin/products/<id>/images/<image_id>/` | Delete gallery image |
| POST | `/api/admin/products/<id>/images/<image_id>/primary/` | Set primary image |
| CRUD | `/api/admin/categories/`, `/api/admin/brands/` | Catalog taxonomy |
| GET/POST | `/api/admin/users/<id>/block/`, `unblock/`, `activate/`, `deactivate/` | Account moderation |
| GET/PATCH | `/api/admin/orders/` | Order list/detail/status/payment |
| GET/PATCH | `/api/admin/payments/` | Payment verification/refund |
| GET | `/api/admin/inventory/`, `summary/`, `history/` | Stock views and audit log |
| POST | `/api/admin/inventory/adjust/` | Manual stock adjustment |
| GET/PATCH/DELETE | `/api/admin/reviews/` | Review moderation |
| CRUD | `/api/admin/banners/`, `/api/admin/announcements/` | Storefront content |
| GET/PATCH/DELETE | `/api/admin/contact-messages/` | Support inbox |

---

## Security design

- Django session authentication; no JWT.
- CSRF middleware plus `X-CSRFToken` on JavaScript writes.
- Passwords and OTPs hashed with Django's password hashers.
- Session cookies are HTTP-only and `SameSite=Lax`; production flags enable Secure cookies and HTTPS redirect.
- Staff APIs use an explicit `IsAdminUser` permission, not client-side checks.
- Customer endpoints require an active, verified account.
- Every order/address/wishlist query is scoped to the signed-in user.
- Order creation and cancellation use database row locks and transactions.
- eSewa payments are only confirmed through an HMAC-verified callback with an order, product-code and amount match; no client-side success path exists.
- CSP allows form posts only to the eSewa payment endpoints in addition to the site itself.
- Images are validated by size, extension, and actual content with Pillow before storage.
- Uploaded SVGs and disguised invalid files are rejected.
- Strict CSP ships with `script-src 'self'`; no inline scripts or inline event handlers.
- `X-Frame-Options: DENY`, `nosniff`, a same-origin referrer policy, and a restrictive permissions policy are applied globally.
- Django templates auto-escape output; ORM parameterization protects against SQL injection.
- Secrets are loaded from `.env`; `.env` is ignored by Git.

---

## Tests

The automated suite covers authentication, OTP success/failure/expiry/cooldown/lockout, SMTP failure cleanup, catalog filters and effective-price ordering, cart/wishlist behavior, transactional order and stock handling, customer cancellation, admin permissions, product/category/brand CRUD, user moderation, order transitions, payment verification/refunds, inventory history, review moderation, content management, image validation, contact APIs, page shells, and security headers.

Run everything:

```powershell
python manage.py test
```

Useful targeted runs:

```powershell
python manage.py test authentication
python manage.py test orders admin_side
python manage.py test core
```

The suite uses Django's in-memory email backend for deterministic OTP tests and patches SMTP failures to verify pending-account cleanup. It does not send real email during tests.

Project checks:

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
```

A verified run of the full suite passes **90 tests**.

---

## Production deployment checklist

1. Set `DEBUG=False` and use a strong random `SECRET_KEY`.
2. Set `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, and `SITE_URL` to the real HTTPS domain.
3. Set `SECURE_SSL_REDIRECT=True`, `SESSION_COOKIE_SECURE=True`, `CSRF_COOKIE_SECURE=True`, and a suitable `SECURE_HSTS_SECONDS`.
4. Use a dedicated database user with only the required privileges; do not deploy as MySQL `root`.
5. Keep `.env` outside version control and restrict file permissions.
6. Use a real Gmail App Password and a monitored support address.
7. Run `python manage.py collectstatic` and serve static/media through the reverse proxy or object storage.
8. Run migrations before starting the WSGI/ASGI server.
9. Back up the database and uploaded media regularly.
10. Change or remove all demo accounts and demo content.
11. Put a TLS-terminating reverse proxy in front of the application and keep `SECURE_PROXY_SSL_HEADER` aligned with that proxy in production.
12. For live eSewa, set `ESEWA_MODE=live`, replace the sandbox product code and secret with merchant credentials, keep `ESEWA_ENABLED=True`, set the current `ESEWA_USD_TO_NPR_RATE`, and make `SITE_URL` the public HTTPS domain. Sandbox test credentials are public and must never be used for live payments.
13. Monitor SMTP failures, OTP delivery errors, eSewa callback failures, and inventory history.

---

## Notes

- Password reset is not implemented; the sign-in page routes "Forgot password?" to support.
- Order confirmation emails are not sent. OTP delivery is the transactional email flow implemented in this project.
- Currency and shipping values are configurable through `.env`.
- The retained local portable MariaDB binary/data directory is ignored by Git; any compatible MySQL/MariaDB server can be used instead.
