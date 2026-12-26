# Private demo staging

The rehearsal runs on an ephemeral Ubuntu runner with Docker. It uses Waitress for a single bounded WSGI process. The regular loopback launcher and the paid adapter stay out of this image. The Docker build needs registry and package access. The running demo needs no network, credentials, rate export or writable volume.

## Build and verify

From the repository root on Linux with Python 3.10+ and Docker, run the following command.

```bash
bash deploy/rehearse.sh
```

The script compares two allowlisted build archives, builds the pinned Python 3.13 image with a hash-checked Waitress wheel and prints the context SHA256 and image ID. Archive equality covers inputs. Docker image metadata may vary. Record the image ID, source revision, configuration and smoke results together. The ephemeral runner does not publish or retain the image.

Each run uses a non-root user, a read-only filesystem, no external network, 256 MiB and a 64-process limit. Smoke checks read the assets, require a live search to return 403 and verify the fictional New York total of $1,003. The script stops the healthy container, hides its demo inventory in a disposable container and checks for 503 responses from readiness and search while health stays available. It also rejects a broken configuration and restores the exact tested image with its original settings. Each run checks stdout for unique request IDs, the expected event fields and zero provider calls. This rehearses a configuration rollback in isolation. It does not test a public host or a traffic switch.

## Runtime

| Setting | Default | Meaning |
|---|---|---|
| PORT | 8080 | HTTP port inside the container |
| DEMO_HOST | 0.0.0.0 in the container | Direct launches default to loopback. The rehearsal publishes no port |
| DEMO_SEARCHES_PER_MINUTE | 60 | Fixed window per process, 1–600. Excess searches return 429 |
| FAREFORGE_DISABLE_LIVE | 0 in the local launcher | Set to 1 and restart the local launcher to block paid searches and refresh. Staging always blocks them |

Waitress has four threads, 32 connections, a ten-second idle timeout and an 8 KiB header limit. Search bodies are capped at 20,000 bytes. The staging budget is zero provider calls. Health and readiness bypass the search quota. Check `/api/health` for liveness and `/api/ready` for a complete $1,003 New York demo calculation. SIGTERM fails readiness and rejects new searches during a two-second drain. Allow at least ten seconds for shutdown.

## Recovery and ownership

1. Stop sending traffic if readiness fails, the reference total changes, or any provider call appears in staging. Investigate sustained 429 or 503 responses. The private rehearsal owner is the person running the check.
2. Keep the previous image and configuration on the private host before testing an update. Stop the candidate with `docker stop --time 10`. Restart the recorded image ID and previous settings with the same isolation flags as [the rehearsal](../deploy/rehearse.sh). Run `docker exec -i CONTAINER python - < deploy/smoke.py` before restoring traffic. Rebuild from the recorded commit and verify the input digest if the image was discarded.
3. Staging has no listing cache. Restarting the local launcher drops its in-memory cache and pending work. An already dispatched provider call may still incur a charge.
4. Request events go to stdout with a generated ID, mode, status, elapsed time, provider outcome, call count, cache hit and error category. The app keeps no event files. Use ephemeral logs only. Keep raw messages, balances, URLs, keys and provider responses out of logs. CI logs follow repository retention. Review access and set a deletion period before shipping logs elsewhere.

## Before any public launch

No public host or paid quota is approved here. The UI runs a fictional demo. Keep the provider key outside it. For future funded use, choose a managed runtime with an isolated private service, a managed secret store and a named operator for billing and availability alerts. Require a global spend ceiling across replicas. Estimate paid volume using up to four calls per ordinary search and 15 per expanded search, including refreshes, and verify actual plan pricing. Confirm display and redistribution rights, attribution, retention, transfer source permissions and privacy notices before exposing listings or collecting user data. See the [provider guide](PROVIDER_INTEGRATION.md).
