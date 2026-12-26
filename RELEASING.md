# Releasing

A release is a tag `v1`, `v2`, `v3` and so on. The number is the sequence number of the signed
index, and ServiceRadar never replaces a catalog with one of a lower number.

The release workflow checks the repository, compiles all MIBs twice with the files in opposite
order, compares the two results, signs the index and publishes a GitHub release:

| File | Content |
| --- | --- |
| `<sha256>` | One zstd frame for each of `catalog.bin`, `detail.jsonl`, `report.json` and `sources.tar` |
| `serviceradar-mibs-v<N>.tar` | The index and all objects, for installations without internet |
| `index.json` | The signed index: names, sizes and SHA-256 of the files and their objects |

`index.json` has the form
`{"payload": "...", "signatures": [{"key_id": "...", "algorithm": "ed25519", "signature": "..."}]}`.
The payload and the signature are base64url without padding. The signature is over the decoded
bytes of the payload.

## Make a release

1. Merge the changes to `main`. The check workflow has to pass.
2. If the compiler has changed, put the full commit of `carverauto/serviceradar` in
   `COMPILER_COMMIT`. Use a commit of its `staging` branch, and merge that change too.
3. Tag `main` with the next number and push the tag:

   ```sh
   git fetch origin
   git tag -a v2 -m "v2" origin/main
   git push origin refs/tags/v2
   ```

4. Approve the `publish` job.

If a run fails for a passing reason, run the workflow again with the tag as its ref. If the
tagged commit is wrong, leave the tag and use the next number.

## Set up the repository once

Do this before the first release. The workflow fails until steps 1 to 4 are done.

1. Create the two keys on a trusted computer with OpenSSL 3, outside of any repository. The
   signing key is for every release. The recovery key is for the case that the signing key is
   lost or stolen.

   ```sh
   umask 077
   openssl genpkey -algorithm ed25519 -out mib-signing.pem
   openssl genpkey -algorithm ed25519 -out mib-recovery.pem
   for key in mib-signing mib-recovery; do
     printf '%s ' "$key"
     openssl pkey -in "$key.pem" -pubout -outform DER | tail -c 32 | base64 | tr '+/' '-_' | tr -d '='
   done
   ```

2. Put the two printed public keys in `release-keys.json`, the signing key as `active`. The same
   key names and public keys are compiled into ServiceRadar, so a new key only works for
   versions of ServiceRadar that know it.
3. In the settings of this repository, create the environment `release`. Add a required reviewer,
   and allow deployments only from tags that match `v*`. Then store the signing key in it:

   ```sh
   gh secret set MIB_SIGNING_KEY --env release --repo carverauto/serviceradar-mibs < mib-signing.pem
   ```

4. Set `COMPILER_COMMIT` as described above.
5. Add a tag ruleset for `v*` that lets only maintainers create a tag and lets nobody update or
   delete one. Turn on immutable releases.
6. Copy `mib-recovery.pem` to two offline media that are kept in different places. Check that
   each copy can be read. Then delete both `.pem` files from the computer. The recovery key is
   never stored in GitHub.

## Replace the signing key

If the signing key is lost or stolen, delete the secret `MIB_SIGNING_KEY` first. Then make a new
signing key with the next name, for example `mib-2026-2`, put it in `release-keys.json` and in the
environment, and add its public key to ServiceRadar.

Versions of ServiceRadar that do not know the new key accept the recovery key. Until they are
updated, sign with the recovery key on a trusted computer:

1. Push the tag as usual and let the `build` job finish. Reject the `publish` job.
2. Check out the tag, download the `release` artifact of the run and sign it:

   ```sh
   gh run download <run> --name release --dir release
   MIB_SIGNING_KEY="$(cat mib-recovery.pem)" python3 -m tools.sign_index --release v3 --directory release
   ```

3. Publish the files, with the index last:

   ```sh
   gh release create v3 --draft --verify-tag --title v3 --notes "Signed with the recovery key."
   gh release upload v3 release/objects/*
   gh release upload v3 release/serviceradar-mibs-v3.tar
   gh release upload v3 release/index.json
   gh release edit v3 --draft=false --latest
   ```
