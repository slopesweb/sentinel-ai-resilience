# S001 · Inventory guide

## Prepare a snapshot

1. Copy [the synthetic inventory](examples/inventory.json) to a private directory outside the checkout. Use a trusted machine. Keep both snapshots and command output private.
2. Assign stable aliases to each agent, accountable team and resource. Use separate agent IDs for independent identities. Use the same resource alias across snapshots.
3. Have the resource owner enumerate effective permissions, including inherited access. Record them in granted. Transcribe approved separately from an independently maintained authorization record. Use an empty approval list when no access is documented.
4. Review the [eight controls](README.md#run-a-private-review) against independent evidence. Keep the evidence, review date and alias mapping outside the JSON.
5. Run the current review and compare against a protected earlier copy. Investigate changes before adopting the new snapshot. Never overwrite the trusted copy automatically.

## Version 1 contract

Both files are strict UTF-8 JSON up to 1 MiB each. The root object contains integer version 1 and a nonempty agents array. Every row requires exactly these keys.

| Key | Value |
| --- | --- |
| id | Unique agent alias |
| owner | Accountable team alias |
| controls | Eight control keys with true, false or null values |
| granted | Unique permission strings, or null if access is unknown or incompletely mapped |
| approved | Unique permission strings from the independent approval record |

Aliases use 1–32 lowercase ASCII letters, digits, underscores or hyphens. Duplicate keys, duplicate grants within one list, extra fields and wildcards are invalid. An empty granted list asserts verified absence of access. Use null when unsure.

Each permission has four colon-separated fields, for example `prod:backup:archive:delete`.

| Field | Allowed values |
| --- | --- |
| Environment | dev, test, staging, prod |
| Resource class | repo, database, service, host, identity, secret, audit, backup |
| Resource | Alias |
| Action | read, write, delete, execute, admin |

Comparison uses exact equality. No role expansion or implicit permission hierarchy applies. Treat unmapped permissions as incomplete coverage. Never include passwords, tokens, account numbers or real hostnames.

## Interpret the output

The inventory lists owners and access. Gaps describe missing or unverified controls. Findings flag unknown access, grants outside the approved list, admin privileges, access to secrets, non-read operations on audit or backup resources, and production changes without a confirmed human gate. Approved grants can still trigger policy findings. One grant can trigger several rules.

With `--previous`, both inputs must use version 1. Changes include additions and removals of agents, owner changes, granted and approved permission differences and control transitions. New or removed agents generate one event each. An alias change appears as a removal and addition. Unknown access generates a visibility transition instead of inferred grant additions or removals. Any change returns 1, even a remediation. Run without comparison to assess the current snapshot alone.

These rules are review prompts. The tool cannot authenticate approvals, verify ownership, detect falsified snapshots, model indirect escalation paths or enforce access. An unchanged report only describes the submitted records.
