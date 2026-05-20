# mx_data Commercialization Plan

## Goal

Turn the current chip-monitoring web dashboard and iOS shell into a sellable product with:

- stable mobile experience
- account registration and login
- paid authorization with expiry
- per-device login restriction
- operator controls for renew, disable, and device reset

This document focuses on the minimum practical path instead of a full platform rewrite.

## Current state

- Web pages are the primary product surface today.
- The iOS app in `mobile_shell/` is a Capacitor shell that loads the hosted site.
- Core pages such as `panel.html` are dense single-page views with mobile overlays, fixed bottom navigation, and large tables.
- This architecture is fast to ship but weak for mobile ergonomics, App-style polish, and commercial access control.

## Main problems to solve

1. Mobile UX
- nested scroll regions
- heavy table-first layouts
- fixed bottom navigation inside WebView
- interaction quality depends on remote page behavior

2. Commercial control
- no first-class user account system
- no server-enforced license expiry
- no device binding
- no operator workflow for renewals and support

3. Product delivery
- current iOS app behaves like a shell, not a normal App
- future customers will expect stable login, paid access, and device-level enforcement

## Recommended product architecture

Use a staged hybrid model:

1. Short term
- keep the current Python service and generated pages
- add a backend auth/license layer
- improve mobile page structure for current users

2. Mid term
- build a new native iOS client for core flows
- keep some secondary or fast-changing pages as web content

3. Long term
- move the most important customer workflows fully to native/mobile API-driven screens

## Phase 1: Stabilize the current product

Goal: make the existing app usable while commercial infrastructure is added.

### Web/mobile priorities

1. Reduce nested scrolling on mobile
- prefer one vertical page scroll
- avoid `max-height + overflow:auto` on main content blocks
- limit horizontal table scrolling to explicit table mode only

2. Split mobile-heavy pages
- `panel.html#signals`: mobile-first vertical signal cards
- `panel.html#snapshots`: session-based list view instead of dense desktop blocks
- `panel.html#table`: mobile card list by default, full table only when explicitly toggled

3. Keep WebView-safe layout rules
- avoid large fixed overlays where possible
- reduce simultaneous scrollable drawer + modal + table combinations
- keep bottom navigation simple and predictable

### Expected outcome

- fewer "stuck scrolling" complaints
- better usability for current internal and pilot users
- cleaner base for the commercial login layer

## Phase 2: Add accounts, licenses, and device binding

Goal: make access control server-enforced instead of front-end-only.

### Core backend modules

1. User account service
- phone registration
- SMS code login or password login
- optional Apple Sign In for iOS

2. License service
- trial
- monthly plan
- quarterly plan
- annual plan
- manual renewal and manual disable

3. Device binding service
- bind a user to a device id
- block access from unapproved devices
- support forced unbind by operator

4. Session/token service
- issue access tokens
- validate token + license + device on every protected request

### Suggested data model

#### users
- `id`
- `phone`
- `password_hash`
- `display_name`
- `status`
- `created_at`
- `updated_at`

#### licenses
- `id`
- `user_id`
- `plan_code`
- `status`
- `start_at`
- `expire_at`
- `grace_days`
- `created_at`
- `updated_at`

#### devices
- `id`
- `user_id`
- `device_id`
- `device_name`
- `platform`
- `app_version`
- `status`
- `is_primary`
- `bound_at`
- `last_seen_at`

#### sessions
- `id`
- `user_id`
- `device_id`
- `access_token_hash`
- `refresh_token_hash`
- `expire_at`
- `revoked_at`
- `created_at`

#### operator_actions
- `id`
- `operator_name`
- `action_type`
- `target_user_id`
- `payload_json`
- `created_at`

### Minimum access rules

On each protected API request, validate:

1. token is valid
2. user status is active
3. license status is active or trial
4. current time is before `expire_at`
5. requesting device is bound and allowed

If any check fails, return explicit codes such as:

- `auth_required`
- `license_expired`
- `license_revoked`
- `device_not_allowed`
- `session_revoked`

## Device restriction policy

Recommended first commercial rule:

- one paid account can be active on one device at a time

### iOS device id approach

Use:

1. generate a random UUID on first launch
2. store it in Keychain
3. reuse it as the stable app-level `device_id`

This is not perfect anti-tamper protection, but it is good enough for a practical first commercial version.

### Suggested operator policy

- first login binds the device
- device replacement requires:
  - manual support unbind, or
  - a self-service reset limited by cooldown

Suggested cooldown:

- one self-service device reset every 30 days

## Phase 3: Build a real iOS app

Goal: replace the shell-style experience on the highest-value paths.

### Native-first pages

Build these as native screens first:

1. Login / registration
2. Home dashboard
3. Strong signals
4. Snapshots
5. Watchlist
6. Account and membership center
7. Device management / logout

### Web pages that can remain temporary

- news detail pages
- AI roundtable or experimental workflows
- low-frequency admin or content pages

### App architecture recommendation

- SwiftUI front end
- API-driven data loading
- local caching for recent lists
- Keychain for token and device id
- native tab navigation

## Phase 4: Operator console

Goal: support real sales and customer service.

Minimum operator capabilities:

1. create user
2. look up user by phone
3. extend expiry
4. disable account
5. view bound device
6. unbind device
7. inspect recent login activity

This can start as a simple internal admin page and does not need a polished CRM on day one.

## Recommended implementation order

### Track A: current product stabilization

1. simplify mobile scrolling in `panel.html`
2. change mobile table default to card/list mode
3. split strong signals and snapshots into lighter mobile layouts

### Track B: commercial backend

1. design auth/license tables
2. add registration and login APIs
3. add token validation middleware
4. add device binding checks
5. add operator renewal/unbind tools

### Track C: native iOS

1. start a new native app shell
2. implement login and token storage
3. implement home, signals, and snapshots
4. migrate watchlist and account center

## Suggested success criteria

Version 1 can be considered sellable when:

1. users can register and log in
2. license expiry is enforced on the server
3. one account can be restricted to one device
4. strong signals and snapshots are smooth on iPhone
5. operator can renew or disable an account without code changes

## Notes for future agents

- The current iOS shell is intentionally simple and should not be treated as the final commercial client.
- Do not try to solve commercial access control purely in front-end code.
- Treat `device binding`, `license expiry`, and `token validation` as server-side responsibilities.


