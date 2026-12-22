# EriGate

Two people approve every AI-made farm video before it is published, and anyone can check a forwarded copy. See README.md.

## Commands
- Set up: `make setup`
- Check a rules or matching change: `make fixtures`, then `.venv/bin/python -m unittest tests.test_rules` or `tests.test_matching`
- Check everything, once, before release: `make test`
- The page in `site/` is not deployed from GitHub. It is uploaded to Cloudflare Pages by hand.

## Never break
- A creator can never approve their own video, and the two approvers must be different people.
- The badge says "AI-made - Approved by [name]". It never says the advice is true.
- The public server only checks videos. It never accepts approvals.

## The page
- A first-time phone user should understand it without help. Real photos, no cartoons and no AI-made people.

## Starting
- Before a build, say in one or two sentences what you'll make and what it will be judged on. Then start. Don't wait for a reply.
- Pick sensible defaults and tell me which you picked. Ask only when a wrong guess would cost money, reach other people, or can't be undone.
- "Proceed", "continue" and "do all" mean finish everything we listed in one go, with one release at the end.
- "Make it better" with no detail: look at the current result, name the three to five weakest things, fix those.
- If I describe something I'm seeing on a screen, open it and look, or ask me for the screenshot. Don't rebuild from my description.
- When I give you several sources, tell me what in them doesn't match.
- When I ask for a change, whatever I didn't mention stays as it was.

## Checking
- Run the tests for what you changed, once. Run the full suite once, at the end of a feature.
- A small edit (copy, colour, spacing, one component) gets one check of the thing that changed. No full suite, no production build.
- Don't benchmark, compare old and new, or re-run passing tests unless I ask.
- Check as much as you need to for logins, payments, publishing, database migrations, smart contracts, deletions, and bugs that are hard to reproduce.

## Work other people will see
- Pages, apps, videos, decks, CVs, applications, grant answers: your first finished version is a draft.
- Give the `fresh-eyes` agent the result and what it's judged on, not your reasoning. Fix what it finds, then do one more pass. Two rounds at most.
- Judge its notes yourself. Do independent thinking; don't just obey other bots.
- Finish by telling me what is still weak and what you couldn't check.

## Scope and safety
- Do what I asked. If you notice other work worth doing, list it at the end and leave it alone.
- Never claim a number, result, customer or skill I haven't given you. My M.Sc. is "thesis submitted, award pending".
- Keys and passwords go in the host's settings, never in chat or in the repo.
