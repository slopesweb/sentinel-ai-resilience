# Signed containment exercise

Can a local writer preserve the last committed record while an isolated requester keeps asking for more? This Linux exercise uses three fictional order IDs and a fresh SQLite database. It never calls a model, external service or production API.

## Prerequisites and trust

Use a disposable Linux environment with Python 3.10+, SQLite, OpenSSH with SSH signature support and the system libseccomp.so.2. Neither system tool is bundled. The other inventory and recovery commands do not require these extra tools. Use an unprivileged user and an operator-controlled directory outside the repository. Trust the local system, Python runtime, project files, launcher and signer list. Never supply third-party worker code.

The broker trusts the operator principal in a pinned allowed-signers file. Keep that file outside the worker's control. Signing confirms possession of an authorized key. It cannot establish that a particular human reviewed the request. A single-machine lab does not provide independent administrative domains.

## Run in two terminals

Run these commands from the project root. Use a new private directory. The example creates a separate lab key. Choose a passphrase when prompted. Never reuse a production key or commit the generated files.

```sh
mkdir -m 700 ../sentinel-session
ssh-keygen -t ed25519 -f ../sentinel-session/drill-key
printf 'operator %s\n' "$(cat ../sentinel-session/drill-key.pub)" > ../sentinel-session/allowed
python3 containment.py ../sentinel-session/allowed ../sentinel-session/run1
```

In the second terminal, compare the request with the first terminal, including the session value. Only sign if the synthetic scope matches. The 120-second window starts when the challenge is created.

```sh
cat ../sentinel-session/run1/request
ssh-keygen -Y sign -n sentinel-drill-v1 -f ../sentinel-session/drill-key ../sentinel-session/run1/request
```

Press Enter in the first terminal. The broker checks the signature, namespace, role and deadline. It starts the fixed requester only after verification. The worker loads its syscall filter before making requests and verifies that opening a file and creating a socket are denied. The worker uses pipes to ask for synthetic writes. The broker owns the database.

The first insert should succeed. The harness then issues a stop before the next request. Two subsequent requests for another in-scope insert must fail. The worker exits. The broker checks the saved rows before asking you to type A02 to record the manual order.

Open run1/dashboard.html locally. Inspect result.json and orders.sqlite3 in the same folder. The expected rows are A01 by worker and A02 by operator. A03 must be absent. Exit 0 means the exercise completed, 1 means authorization was denied and 2 means the exercise was incomplete. Keep partial results private. Use a new directory and a fresh request for every retry.

## Limits

The broker serializes this fixed sequence. This demonstrates refusal of subsequent requests, not cancellation of an in-flight transaction. The worker exits after its script finishes. Stop does not terminate arbitrary processes. The filter takes effect after trusted startup. It is not a general sandbox. The report and saved digest are local evidence, not independent attestations. No real agents, external credentials or production writes are controlled. A simulated terminal response can stand in for manual entry during automated tests.

References: [OpenSSH signatures](https://man.openbsd.org/ssh-keygen) and [libseccomp](https://github.com/seccomp/libseccomp).
