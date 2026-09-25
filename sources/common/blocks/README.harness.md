## Development

### Requirements

- PHP **{{PROJECT_PHP_MIN}}+** · WordPress **{{PROJECT_WP_MIN}}+** · Composer · Node.js LTS + npm
- Docker. Every command runs through `bin/harness`, which resolves the backend
  for you — DDEV first, then LocalWP, then the host. Nothing needs installing.

### Setup

```bash
composer install
npm install
bin/harness setup   # one-time: writes .config/wp-tests.env and the WP test stack
```

### Key commands

| Command | What it does |
|---------|--------------|
| `npm run test:all` | every linter, the unit suite and the integration suite |
| `npm run build:all` | `test:all`, then the `.pot`, then the bundle |
| `composer run verify:php` | the pre-push gate: standards, static analysis, unit suite |
| `composer run verify:all` | the same, plus the integration suite |
| `composer run test:integration` | the WordPress integration suite on its own |
| `composer run lint:wpcs` / `npm run lint` / `npm run lint:css` | WPCS, ESLint, Stylelint — the `:fix` variants rewrite |
| `composer run lint:pcp` | Plugin Check, where the project ships through WordPress.org |
| `composer run make:pot` | regenerate `languages/{{PROJECT_TEXT_DOMAIN}}.pot` |
| `npm run zip` | the distributable archive |

Assets: `npm start` to watch, `npm run build` for a one-shot bundle.

Anything without a script above goes through the runtime directly:

```bash
bin/harness doctor          # backend, tools, graft, manifest — run this first
bin/harness help            # every command
```

**Never call `php`, `composer`, `node`, `npm` or `wp` directly.** The backend is
resolved per project, and a direct call fails in a way that looks like a broken
project rather than a missing environment.
