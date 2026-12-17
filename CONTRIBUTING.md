# Contributing

Use synthetic examples and English documentation. Start with a small pull request describing the failure scenario, expected outcome and limitations. Run python3 -m unittest -v and include a regression test for behavior changes. Preserve offline execution, deterministic output and explicit unknown states. Avoid telemetry, production credentials and live infrastructure. See SECURITY.md for sensitive reports.

## S007–S008 · Public scenario lab

Contributors anywhere can propose reproducible safety exercises through a pull request. Start with [the shared cases](lab/scenarios.json). For a scenario contribution, add a single object to the array. Give it a unique lowercase id, 1–64 simulator steps and one expected decision per step. Use $ticket for the latest pending request. Use only the existing fictional inventory. Scenarios are data interpreted by the simulator, never shell commands.

Run `python3 -m unittest -v test_lab` and the full suite. Describe your hypothesis, expected failure, observed result and limitations in English. Translations may accompany the English version. Include no personal data. Follow SECURITY.md for sensitive findings.

Reviewers should inspect the diff before running any contributed code, reproduce in isolation, verify that the scenario tests the stated claim and record any disagreement in the pull request. Human review is required before integration. Passing a scenario demonstrates simulated behavior only. There is no automatic merge or publication.
