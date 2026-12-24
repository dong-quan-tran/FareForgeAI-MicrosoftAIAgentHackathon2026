# Working on FareForge AI

Help travelers compare the cash and points cost of flights and hotel stays. Read the README, current roadmap and travel deal auditor guidance before editing. Keep the keyless offline demo working. The original [project history](../docs/PROJECT_HISTORY.md) includes the hackathon brief and judging rubric.

Project requirements:
1. Maintain working local website and API, and ensure another computer can run the project from the exported ZIP/repo.
2. Search and compare flights + hotels from authorized sources when credentials are available; do not claim unsupported APIs or invent provider data.
3. Use **Fictional demo** for fixtures and **Live listing** for provider search results. Require evidence for checkout verification. Label a cash-derived points estimate **Estimated transfer**. Reserve **Award quote** for program-confirmed availability, points and fees.
4. Model traveler count, selected baggage, hotel mandatory charges, cancellation and comparability. Represent unknown fees as unknown rather than assuming a real zero.
5. Build a configurable card rewards/points model. Distinguish cash paid, points used, hypothetical points earned and economic value. Validate real card rules or label them assumptions.
6. Provide useful agent-generated reasoning grounded in returned offers (or deterministic logic if no LLM integration). Never invent award seats, transfers or booking URLs.
7. Use backend-only secrets, an `.env.example`, no real credentials in repository, reproducible setup and unit tests.
8. Implement one small improvement at a time, run tests, and report what works plus what remains unverified.
9. Include a portable Agent Skill (`SKILL.md`) and updated documentation. Test cold-start on a fresh machine/environment.
10. Do not execute payments, bookings, point transfers or card applications.
