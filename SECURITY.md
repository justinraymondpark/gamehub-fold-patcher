# Security policy

## Supported code

Security fixes are provided for the current release of the patcher and the
exact upstream input versions listed in the README. Unsupported GameHub or
PC-engine files are intentionally rejected. Removing verification, using
modified patch scripts, or building with unpinned tools is outside the
supported security boundary.

This policy covers vulnerabilities in this repository's original patching,
validation, bootstrap, metadata, and signing workflow. Vulnerabilities in
GameHub, its PC engine, games, Android, controllers, or vendor services should
be reported privately to their respective maintainers rather than disclosed
through this project.

## Report privately

Use GitHub's **Security** tab and **Report a vulnerability** to open a private
vulnerability report. If private reporting is temporarily unavailable, open a
public issue containing only a request for private contact—do not include
technical details, logs, proof-of-concept material, or secrets.

Please include, when safe:

- affected patcher revision/commit;
- host OS and tool versions;
- supported input hashes (hashes only, not the APK files);
- a concise impact description and reproduction steps;
- whether signing keys, credentials, output integrity, or arbitrary file access
  may be affected;
- minimal redacted evidence.

Do not send GameHub/PC-engine APKs, output APKs, decompiled vendor code, game
files, keystores/private keys, passwords, auth tokens, account data, device
backups, complete bugreports, or unredacted logcat. If a secret may already be
exposed, rotate or revoke it immediately; do not wait for triage.

## Security expectations

The supported build is expected to:

- verify complete input hashes before decoding or patching;
- refuse missing, ambiguous, or changed patch anchors;
- download only declared open-source tooling and verify pinned digests;
- avoid evaluating or sourcing content from input APKs;
- keep temporary paths safely scoped and avoid overwriting input files;
- pass signing passwords by prompt or documented environment variables, never
  by command-line argument;
- omit passwords, private keys, absolute personal paths, and device identifiers
  from logs and build metadata;
- verify the final APK's alignment, signature, package identity, and hashes;
- make the engine self-repair fail closed for unknown identities and perform
  active/durable replacements atomically;
- preserve required missing/corrupt-engine recovery while preventing optional
  overwrite of a known healthy patched engine.

APK parsing and Android build tools process complex, potentially hostile file
formats. Use only known upstream inputs, keep your toolchain patched, and run
community forks or experimental updates in an isolated environment without
valuable credentials or signing keys.

## Signing-key safety

Your signing key controls updates to your locally installed clone. Use a
dedicated key, protect it with strong passwords, store backups securely, and do
not upload it to GitHub or CI. This source-only project does not need or accept
maintainer access to user keys.

If a clone signing key is compromised, stop using it for new builds. Android
will not accept a differently signed APK as an update to the existing clone;
after preserving needed data, users generally must uninstall that clone and
install a build signed with a new key. Uninstallation deletes clone app data.

## Disclosure and response

Maintainers will acknowledge a valid private report, reproduce it against the
supported version, prepare and test a fix, and coordinate a disclosure date
appropriate to the risk. Public credit is optional. Please allow reasonable
time for a fix before public disclosure.

The project will not accept reports whose requested remedy is to distribute
vendor APKs, bypass authentication/licensing/integrity systems, weaken hash or
signature checks, or collect user secrets.
