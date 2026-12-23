# Replay backlog

The public repository runs the regular index at 10:23 UTC. Backlog slots at 00:47, 04:47, 12:47, 16:47 and 20:47 UTC share its replay-data concurrency group. Actions > Replay backlog > Run workflow starts one extra pass within the same allowance.

Each pass selects up to six events. First retry events with unresolved rows previously lacking a key, then unseen indexed broadcasts and priority events, then oldest unseen events. Recheck empty events after seven days. Completed searches stay with the daily refresh. The calendar count includes ineligible events.

Before YouTube calls, the job pushes a reservation to replay-data/quota.json. Five backlog and two daily or targeted batches each reserve 12 searches per Pacific day, including retries. Failed reservations stop before search. Failed jobs retain the reservation and defer selected backlog events 24 hours. Check failed runs in Actions. No partial refresh is published. The limit covers these workflows only. Check Google Cloud usage separately if other clients share the project. No new secrets or services required.

Run node --test replay-daily/test.mjs replay-daily/backlog.test.mjs on Node 24. Keep YOUTUBE_API_KEY in Actions secrets. Never promote discovery suggestions without review. See replay-daily/README.md for corrections.
