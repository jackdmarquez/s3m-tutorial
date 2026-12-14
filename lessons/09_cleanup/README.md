# Lesson 9 · Clean up

**You end with:** nothing left running and no password lying around. **Time:** 5 min.

1. **Jobs:** make sure none of yours is still running. `python -m s3m_client job jobs --resource odo` (and `python -m s3m_client --enclave moderate job jobs --resource frontier` or `--resource lux` if you did lesson 3); if one is running, cancel it (dry run first):
   ```bash
   python -m s3m_client job cancel <jobid>
   python -m s3m_client job cancel <jobid> --yes
   ```
2. **Credentials on Odo:** the staged copy of your cluster password is readable by your project group. Remove it (and the rest if you like):
   ```bash
   ssh $ODO_LOGIN "rm -f $ODO_WORKDIR/.valkey-creds.json"
   ```
3. **Cluster:** delete it now unless you want it for later. This removes **all** its streams and cannot be undone:
   ```bash
   python -m s3m_client cluster delete $STREAM_CLUSTER
   python -m s3m_client cluster delete $STREAM_CLUSTER --yes
   ```
   Then your local copy of its password: `rm ~/.config/olcf/valkey-$STREAM_CLUSTER.json`.
   (Keeping it for another day? `python -m s3m_client cluster extend $STREAM_CLUSTER --yes` restarts its 7-day countdown.)
4. **Token:** it ends by itself when its lifetime ends. If you want it gone now: `rm ~/.config/olcf/s3m-*.token*` (removes both Open and Moderate tokens if present).
5. **Local test server**, if you used it: `scripts/local_redis.sh stop`.
6. **Check:** `python -m s3m_client cluster list` no longer shows your cluster.

## Where to go from here

- Replace the "work" in `consumer.py` with your own analysis, and the producer with your instrument or simulation.
- Read the [concepts](../../docs/02-concepts.md) on at-least-once delivery and make your processing safe to repeat.
- Features not covered because they are not approved for everyone yet are listed in [SCOPE.md](../../SCOPE.md).
