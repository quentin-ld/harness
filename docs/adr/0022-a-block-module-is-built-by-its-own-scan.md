# ADR 0022 — a block script module is built by its own scan

Status: accepted
Relates to: DESIGN.md section 6; `harness/project.py` (`detect_build_targets`, `build_command`, `start_command`); docs/MANIFEST.md section 2; ADR 0009 (a theme carries no test layer)

## Context

`holdmywp-theme`'s mega menu block declares `viewScriptModule`, and the harness
built it with the same single `wp-scripts build` invocation that covers the
theme's own bundle. On the front page of the dev site, WordPress 6.9.1 printed:

> Notice: La fonction WP_Script_Modules::register a été appelée de façon
> **incorrecte**. Le module de script ayant l'ID « holdmywp-mega-menu-block-view-script-module »
> a été ajouté avec des dépendances qui n'ont pas été enregistrées : wp-interactivity.

and the mega menu did nothing. The page carries no
`holdmywp-mega-menu-block-view-script-module` `<script type="module">` tag at
all — the module is registered against a dependency that does not exist, so it
never prints.

The cause is one line of `@wordpress/scripts` (`utils/config.js`): with
`--experimental-modules` it builds two webpack passes, and only the script pass
reads entry points from the command line.

```js
if ( process.env.WP_ENTRY ) {
	return buildType === 'script' ? JSON.parse( process.env.WP_ENTRY ) : {};
}
```

`WP_ENTRY` is set by the tool from the entry points listed in the command, which
is the shape the previous round chose deliberately — a scan returns *only* the
block entries, so a theme's own bundle living in the same tree is dropped, and
that was verified on this same theme before the entry list was introduced:

> `assets/build/index.js` and `index.css` were absent from the output.

So each extreme fails, and both failures are silent in opposite directions. With
the entry list, WordPress prints a notice and the block's module is never
loaded. With a scan, no notice is printed and a stylesheet the theme enqueues is
never written. Measured on holdmywp-theme, whose committed `assets/build` is the
first of the two:

| build | `view.js` | `view.asset.php` | `assets/build/index.css` |
|---|---|---|---|
| entry list (what was generated) | `const e=window.wp.interactivity` | `'dependencies' => ['wp-interactivity']` | present, 49.5 KB |
| scan (no entries) | `import{getContext as e,store as n}from"@wordpress/interactivity"` | `'dependencies' => ['@wordpress/interactivity'], 'type' => 'module'` | **absent** |

The block shipped with its own `package.json` until the harness fusion, run from
`inc/mega-menu-block/` — `wp-scripts build --webpack-copy-php --experimental-modules`,
no entry list, the block as the source directory — which is why the defect
appears exactly when the block moves under `assets/src/`.

## Decision

**A `block.json` field that declares a script module adds a second
`BuildTarget`, and that target carries no entries**, so `@wordpress/scripts`
scans for it:

```bash
wp-scripts build index=assets/src/index.js --output-path=assets/build \
  && wp-scripts build --webpack-copy-php --webpack-src-dir=assets/src \
     --experimental-modules --output-path=assets/build
```

- The first target holds the project's own bundles — `index.js` and the extras
  under `assets/src/js/` — because no `block.json` points at them, and an entry
  list is the only way to reach them.
- The second holds nothing and scans, which is the only way a module reaches its
  own pass. It also builds the block's classic entries and copies the metadata
  and the PHP beside them.
- Both write one output tree, so this is not a return of the two-tree shape the
  previous round removed: PHP still points at `assets/build`.
- **The order is load-bearing.** `--experimental-modules` is also what turns
  `output.clean` off — the flag exists so the two passes of one invocation do not
  clean each other — so the invocation that may clean has to run first. Reversed,
  the second build's output is deleted by the first.
- `start_command` watches every target rather than `targets[0]`, and asks both
  not to clean. A watch never returns, so `&&` cannot express it: the targets run
  at once and `wait` keeps `npm start` in the foreground. Two concurrent watchers
  sharing one `--output-path` clean each other's files out, and the loser stays
  missing until the next edit.
- A block that declares only classic fields — `viewScript`, `script`,
  `editorScript` — keeps the single invocation it has today, entry list and all.
  No module pass is wanted and `output.clean` should stay on.

**Rejected: a generated `webpack.config.js`.** `docs/MANIFEST.md` section 2
records why it was removed: `wp-scripts build` takes several positional entries,
so more than one bundle never needed one. A config here would also have to
re-derive wp-scripts' own entry scan to stay correct as blocks are added — the
one thing the entry list cannot do and the scan does.

**Rejected: dropping the entry list and letting both passes scan.** That is the
half the previous round measured and rejected, and the half that fails without a
notice: a theme's enqueues point at a file that is never written.

**Rejected: a `block.json` in the source root declaring the theme's own bundle
as one of its script fields.** It makes the scan see `index.js`, and it makes
WordPress enqueue the theme's bundle as an asset of a block nobody registers. The
build would be right and the metadata would be a lie.

**Rejected: declaring the theme's bundle a `viewScriptModule`.** The same lie,
with a module where there is no module.

## Consequences

- `holdmywp-theme`'s regenerated `npm run build` is two commands and `npm start`
  two watchers. It is the only project in the fleet whose generated scripts
  change, and the count is not an estimate: `find` over
  `~/_DDEV/_harness/wp-content/{plugins,themes}` (excluding `node_modules`,
  `vendor`, `build` and `.cache`) turns up **one** `block.json` in any source
  tree — this theme's — and it is the one that declares the module field. The
  other twelve projects have no block to compile.
- `assets/build/` for that theme has to be rebuilt. The committed output is the
  classic bundle, so until the theme is built again the notice stays on the page.
- `build_command` and `start_command` share a private `_invocation`, which is the
  only place `no_clean` is expressed. It is expressed there rather than in
  `detect_build_targets` because whether cleaning is wanted depends on the verb:
  a sequential build may clean and a concurrent watch may not.
- A second project that adds a script module receives the same two-target command
  with no generator change; a block that drops its module field goes back to one
  target, so the shape is derived from the tree and not declared anywhere.

## Proof

```bash
$ python3 -m unittest discover -s tests -t .
Ran 617 tests in 40.068s
OK

$ git diff --stat -- harness/project.py tests/test_project.py
 harness/project.py    | 148 ++++++++++++++++++++++++++++++++------------
 tests/test_project.py | 136 +++++++++++++++++++++++++++++++++++++-
 2 files changed, 249 insertions(+), 35 deletions(-)
```

`tests.test_project.BuildTargetTest` pins the two shapes, the module never
appearing in an entry list, the cleaning invocation running first, and both
start watchers carrying the flag:

```bash
$ python3 -m unittest tests.test_project
Ran 34 tests in 0.291s
OK
```

The blast radius over the whole fleet, before the one project was regenerated:

```bash
$ ./bin/harness sync --check --project holdmywp-theme
1 problem(s).
holdmywp-theme (theme, holdmywp)
  ! package.json [merge] drift  (keys: scripts)
```

And on the site, after `bin/harness build` in the theme: `view.asset.php`
carries `'dependencies' => ['@wordpress/interactivity'], 'type' => 'module'`, the
front page carries the module's `<script type="module">` tag, and the notice is
gone.
