# AGENTS.md — Web Admin

## Overview
React 19 + Vite 7 dashboard. Tailwind CSS v4 via `@tailwindcss/vite` plugin (not PostCSS). shadcn/ui components.

## Structure
```
src/
├── pages/           # Route pages: dashboard, accounts, approval-queue, scenarios, proxies, system-logs
├── components/
│   ├── ui/          # shadcn/ui primitives (button, card, input, table, etc.)
│   ├── layout/      # Sidebar layout with navigation
│   ├── app-provider.tsx    # Global state context
│   └── theme-provider.tsx  # Dark/light/system theme
├── lib/
│   ├── api.ts       # apiFetch() wrapper + loadAllData()
│   └── utils.ts     # cn() for Tailwind class merging
├── types/
│   └── index.ts     # TypeScript interfaces (Account, Draft, Scenario, etc.)
└── styles.css       # Tailwind v4 import + CSS variables for theming
```

## Key Patterns

### API Layer
- `apiFetch<T>(path, init?)` in `lib/api.ts` — wraps `fetch()`, auto-injects `X-Admin-Token` header
- `loadAllData()` fetches all 12 endpoints via `Promise.allSettled` (not `Promise.all`) so partial failures don't crash the UI
- Base URL: `VITE_API_BASE_URL` env var or `"/api"` (Vite dev proxy)
- Admin token stored in `localStorage` as `"adminToken"`

### State Management
- `AppProvider` (`components/app-provider.tsx`) — React Context with `data`, `loading`, `error`, `refresh`, `adminToken`
- `useApp()` hook is the standard way to consume global state in pages
- `refresh()` calls `loadAllData()` and updates context
- Pages never call `apiFetch` directly for reads; they use `useApp().data`

### Routing
- `react-router-dom` v7 with `BrowserRouter`
- Routes defined in `App.tsx`: `/dashboard`, `/accounts`, `/proxies`, `/scenarios`, `/approval-queue`, `/system-logs`
- `/` redirects to `/dashboard`

### shadcn/ui
- Components in `components/ui/` use Radix primitives + Tailwind
- `cn()` utility from `lib/utils.ts` merges Tailwind classes via `tailwind-merge` + `clsx`
- Custom variants via `class-variance-authority` (see `button.tsx`)

### Tailwind CSS v4
- Imported in `styles.css` via `@import "tailwindcss"`
- CSS variables for light/dark theming (see `:root` and `.dark` in `styles.css`)
- **Not** a PostCSS plugin — uses `@tailwindcss/vite` plugin in `vite.config.ts`

## Gotchas
- Docker container runs `npm install` on startup + uses named volume for `node_modules` (avoids `lightningcss` platform conflicts)
- `dist/` is in `.gitignore` but built automatically by `npm run build`
- All pages follow same loading/error pattern: spinner with `Activity` icon, error card with red border
- Wizard forms (e.g., Add Account) use local `useState`, not form libraries
