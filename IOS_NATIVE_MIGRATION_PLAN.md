# iOS Native Migration Plan

## Goal

Move from the current Capacitor WebView shell to a normal iOS product experience without blocking ongoing web iteration.

## Current state

The existing iOS app:

- is in `mobile_shell/`
- uses Capacitor
- loads the hosted site from `APP_REMOTE_URL`
- behaves as a remote web container, not as a native product

This is acceptable for internal testing, but it is weak for:

- mobile scrolling quality
- offline tolerance
- account and membership control
- device binding and secure login
- App-style polish for paid users

## Migration strategy

Use a hybrid transition instead of a one-shot rewrite.

### Stage 1

Keep the current shell running for continuity, but start a new native iOS app for core flows.

### Stage 2

Replace the most important WebView flows with native screens.

### Stage 3

Retain web only for secondary or experimental surfaces.

## Priority map

### P0: must be native first

1. Splash and boot flow
2. Login / registration
3. License status check
4. Account center
5. Device binding / logout

Reason:

These flows define commercial control and trust. They should not depend on a remote web page rendering correctly.

### P1: should be native early

1. Home dashboard
2. Strong signals
3. Snapshots
4. Watchlist

Reason:

These are the most frequently used daily actions and the places where WebView friction is most visible.

### P2: can stay web temporarily

1. News detail
2. AI workflow or roundtable detail
3. less-frequent settings or informational pages

Reason:

These areas change faster and can stay flexible while the main product loop becomes native.

## Recommended iOS information architecture

Use a native tab structure:

1. Home
2. Signals
3. Snapshots
4. Watchlist
5. Account

### Home

Show:

- market date
- top strong signals
- key snapshot summary
- selected watchlist signals
- shortcuts into detail lists

### Signals

Use a list/card-first layout:

- signal grade
- signal summary
- industry
- risk
- favorite/watch action

Avoid a wide desktop-style table as the default mobile presentation.

### Snapshots

Group by session:

- 09:15
- 09:20
- 09:25
- 09:31
- 09:35
- 10:00
- 14:30

Each session should be a vertically scrollable list with concise cards, not a dense dashboard block.

### Watchlist

Show:

- favorite stocks
- current signal/risk summary
- recent movement
- quick remove and quick detail actions

### Account

Show:

- phone
- current plan
- expiry date
- current bound device
- logout
- contact support / reset device

## Data/API requirements

The native app should rely on APIs rather than embedded page rendering.

### Required API groups

1. Auth APIs
- register
- login
- refresh token
- logout

2. License APIs
- current license status
- expiry date
- feature entitlements

3. Device APIs
- bind current device
- inspect current device
- request unbind / reset

4. Market APIs
- home summary
- signals list
- snapshots list
- watchlist
- stock detail

## Mobile UX rules

### Use list and card layouts

Prefer:

- stacked cards
- segmented filters
- simple chips
- drill-down detail views

Avoid:

- horizontally oversized tables
- multiple nested scroll containers
- modal stacks on top of table scroll

### Keep one primary scroll context

For each screen, aim for one vertical scroll view.  
Do not reproduce the current web pattern of:

- page scroll
- inner table scroll
- modal scroll
- drawer scroll

all on the same user path.

### Use native navigation patterns

- TabView for main navigation
- NavigationStack for drill-down
- sheets only where they truly help

## Security/storage rules

Store in Keychain:

- access token
- refresh token
- generated device id

Store in app cache / local storage:

- recent lists
- display preferences
- non-sensitive UI state

## Suggested technical stack

- SwiftUI
- URLSession
- Codable models
- Keychain wrapper
- lightweight local cache

Optional later:

- background refresh
- push notifications
- analytics and crash reporting

## Suggested development phases

### Phase 1: bootstrap

1. new native project scaffold
2. auth flow
3. token + device id storage
4. account / license status screen

### Phase 2: main workflow

1. home dashboard
2. signals list
3. snapshot list
4. stock detail

### Phase 3: supporting workflow

1. watchlist management
2. membership center
3. device reset flow
4. support/contact flow

### Phase 4: web fallback integration

For remaining pages, embed WebView only as a secondary route, not the main app shell.

## Definition of done

The native transition is successful when:

1. login and membership status are native
2. signals and snapshots are native
3. day-to-day use no longer depends on the hosted `panel.html`
4. WebView is optional, not foundational

## Notes for future agents

- Do not rebuild the desktop web UI inside mobile one-to-one.
- Mobile should be designed as a separate product surface, not a compressed desktop dashboard.
- The highest-value change is moving core daily workflows to API-driven native screens.


