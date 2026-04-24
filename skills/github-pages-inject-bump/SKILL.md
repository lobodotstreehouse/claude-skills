# github-pages-inject-bump

One-call deploy for Zoho-injected GitHub Pages scripts. Wraps the daily workflow:

1. commit + push the modified `inject-*.js` in the local repo (GitHub Pages auto-serves)
2. open the Zoho Sites editor (Sites adapter from `zoho-sessions`)
3. `fetch` the current header code
4. regex-bump `?v=N` for all matching inject refs
5. `$X.post` save back
6. `$X.post /publish`
7. `curl` the live URL until it serves the new `?v=N`

## Usage

```bash
# Full workflow: commit, push, bump, publish, verify
python3 bump.py publish /path/to/butler-button-variants/zoho-inject/inject-home-v2.js \
    --message "add analytics block" \
    --verify-url https://www.butlerbutton.co

# Skip git (file already committed & pushed)
python3 bump.py publish ... --skip-git

# Just check what version is live now
python3 bump.py verify https://www.butlerbutton.co
```

## Gotchas already handled

- **Sites fetch-POST returns `INVALID_TICKET`.** Writes go through `$X.post`; reads through plain fetch. The adapter enforces this.
- **Zoho SPA settle time.** Must wait for `window.$X` + `window.app` to exist and 3s after. Handled in `SitesSession.open_editor`.
- **Header code contains ALL page routes' inject refs.** We bump every `inject-*.js?v=N` so cross-page cache state stays consistent.
- **`ERR_ABORTED` on navigation.** Zoho's SPA sometimes aborts the initial load while it internally redirects. The Sites adapter tolerates this.
- **GitHub Pages propagation.** Live verify polls up to 60s; if your page-builder caches longer, increase the poll window.

## Defaults
Target: Butler Button primary site (`butlerbutton.co`).
- site_id: `413198000000002010`
- editor_host: `sitebuilder-60059075182.zohositescontent.in`

Override per invocation with `--site-id` / `--editor-host` for other Zoho sites.
