# Free static portfolio preview

The public tour and landing page can be exported as static HTML, CSS and JS without deploying the backend. The static build replaces the root workspace with the landing page, hides live-workspace links, and never uses API rewrites. It is not a full XportReady deployment. The app's normal standalone build remains unchanged.

## GitHub Pages (manual publish)

1. Open repository Settings → Pages.
2. Under Build and deployment, select GitHub Actions as the source.
3. Open Actions → Portfolio preview (GitHub Pages) → Run workflow → main.
4. Review the successful build and deployment job; use the URL displayed by the deployment environment.

The workflow builds and browser-tests a repository-subpath static site on every frontend push, uploads a downloadable static artifact, and only publishes when explicitly dispatched on main. For the current repository, the expected URL is https://faruuuqqq.github.io/xportready/ once Pages is enabled and deployment succeeds. This is not a verified live URL. A custom domain or repository rename requires adjusting the build base path.

## Local export

```bash
cd frontend
npm ci
NEXT_PUBLIC_PORTFOLIO_ONLY=true npm run build
python3 -m http.server 4173 --directory out
```

Open http://localhost:4173. For a subdirectory host, set NEXT_PUBLIC_PORTFOLIO_BASE_PATH at build time and mount the exported folder at that path. For a root-domain static host, leave it unset. Never inject secrets into NEXT_PUBLIC variables. No account credentials, environment secrets or personal documents belong in a static site.

## Full workspace

To demonstrate real API calls, document extraction, AI retrieval, organization roles and assessment persistence, use the authenticated Docker Compose profile. The static tour deliberately does not imitate live processing. A full hosted service requires a separate approved platform and security review.
