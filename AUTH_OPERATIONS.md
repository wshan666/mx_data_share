# Account And License Operations

This project now has a lightweight commercial access layer in `serve.py`.

## Customer Flow

- Customers open `https://YOUR_DOMAIN.example.com/login.html`.
- A new account gets a 7-day trial by default.
- The first successful login binds the account to that browser or app device.
- Core pages and APIs require a valid login and a non-expired license.

Protected pages:

- `/index.html`
- `/panel.html`
- `/mx.html`
- `/news.html`
- `/morning.html`

Protected API paths:

- all `/api/*` paths except `/api/auth/*`

## Runtime Files

These files are runtime-only and must not be committed:

- `auth_store.json`
- `auth_admin_config.json`

`auth_store.json` stores users, password hashes, sessions, license expiry, and device binding.

`auth_admin_config.json` stores the operator API token:

```json
{
  "admin_token": "replace-with-a-long-random-secret"
}
```

The server can also read the admin token from environment variable `MX_ADMIN_TOKEN`.

## Admin APIs

All admin requests must include:

```text
X-Admin-Token: your-admin-token
```

### Create Admin Account

```powershell
Invoke-RestMethod `
  -Method Post `
  -Uri "https://YOUR_DOMAIN.example.com/api/admin/users/create" `
  -Headers @{"X-Admin-Token"="your-admin-token"} `
  -ContentType "application/json" `
  -Body '{"account":"admin","password":"change-this-password","displayName":"绠＄悊鍛?,"role":"admin","plan":"internal","expires_at":"2036-12-31T23:59:59+08:00"}'
```

### List Users

```powershell
Invoke-RestMethod `
  -Uri "https://YOUR_DOMAIN.example.com/api/admin/users" `
  -Headers @{"X-Admin-Token"="your-admin-token"}
```

### Renew Or Change License

`expires_at` accepts ISO time. Use China local date converted to an ISO timestamp when possible.
`role` can be `user` or `admin`. Normal registered customers are `user` by default.

```powershell
Invoke-RestMethod `
  -Method Post `
  -Uri "https://YOUR_DOMAIN.example.com/api/admin/users/update-license" `
  -Headers @{"X-Admin-Token"="your-admin-token"} `
  -ContentType "application/json" `
  -Body '{"account":"customer001","plan":"monthly","status":"active","expires_at":"2026-06-20T23:59:59+08:00"}'
```

### Promote Existing Account To Admin

```powershell
Invoke-RestMethod `
  -Method Post `
  -Uri "https://YOUR_DOMAIN.example.com/api/admin/users/update-license" `
  -Headers @{"X-Admin-Token"="your-admin-token"} `
  -ContentType "application/json" `
  -Body '{"account":"customer001","role":"admin","plan":"internal","status":"active","expires_at":"2036-12-31T23:59:59+08:00"}'
```

### Disable Account

```powershell
Invoke-RestMethod `
  -Method Post `
  -Uri "https://YOUR_DOMAIN.example.com/api/admin/users/update-license" `
  -Headers @{"X-Admin-Token"="your-admin-token"} `
  -ContentType "application/json" `
  -Body '{"account":"customer001","status":"disabled","expires_at":"2026-06-20T23:59:59+08:00"}'
```

### Reset Bound Device

Use this when a paying customer changes phone or browser.

```powershell
Invoke-RestMethod `
  -Method Post `
  -Uri "https://YOUR_DOMAIN.example.com/api/admin/users/reset-device" `
  -Headers @{"X-Admin-Token"="your-admin-token"} `
  -ContentType "application/json" `
  -Body '{"account":"customer001"}'
```

After reset, the customer's next login binds the new device.

## Current Limitations

- This is a file-backed first version for fast rollout.
- It is enough for pilot sales and small customer batches.
- Before larger paid rollout, move users and sessions to SQLite/MySQL and add a visual admin page.


