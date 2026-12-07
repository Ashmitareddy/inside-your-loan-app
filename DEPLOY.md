# Deploy, step by step

Everything here is free: a public GitHub repo plus Vercel's Hobby plan (personal,
non-commercial). You need to do the logins yourself. Each step says what to type or click.

## 1. Install the two CLIs (once)

```bash
brew install gh
```

```bash
npm i -g vercel
```

No Homebrew? Download `gh` from https://cli.github.com instead.

## 2. Log in to GitHub

```bash
gh auth login
```

Choose: **GitHub.com** → **HTTPS** → **Yes** (authenticate Git) → **Login with a web browser**.
Copy the one-time code, press Enter, paste it in the browser, and approve.

## 3. Create the public repo and push

Run this from the project folder (`project_1`):

```bash
gh repo create inside-your-loan-app --public --source . --remote origin --push
```

Then replace the `TODO-owner` placeholders with your GitHub username (the site footer, the README
and the Exodus User-Agent):

```bash
grep -rl "TODO-owner" --exclude-dir=node_modules --exclude-dir=.git . | xargs sed -i '' "s/TODO-owner/$(gh api user -q .login)/g"
```

```bash
git commit -am "chore: set GitHub username" && git push
```

## 4. Deploy on Vercel (website clicks, recommended)

1. Go to https://vercel.com/signup → **Continue with GitHub** → pick the **Hobby** plan.
2. **Add New… → Project** → find `inside-your-loan-app` → **Import**.
3. Set **Root Directory** to `web` (click *Edit* next to it). Vercel detects SvelteKit.
4. Leave the build settings alone: `web/vercel.json` already sets the build command (`npm run build`) and output folder (`build`).
5. Click **Deploy**. After about a minute you get `https://<something>.vercel.app`.
6. Optional: under **Settings → Domains**, rename the project domain to
   `inside-your-loan-app.vercel.app` if it's free. If you end up with a different URL, change
   `SITE` in `web/src/routes/+page.svelte` and the link at the top of `README.md`, then push.

Every `git push` to `main` now redeploys automatically.

## 4b. Or deploy with the CLI

```bash
cd web && vercel login
```

```bash
vercel --prod
```

Answer: set up and deploy → yes; scope → your account; link to existing → no;
name → `inside-your-loan-app`; directory → `./`. Keep the detected settings.

## 5. Check

- Open the live URL on your phone and search for an app in "Check yours".
- GitHub → **Actions** tab: the `ci` workflow should be green.
