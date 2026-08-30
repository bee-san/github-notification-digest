# Contributing

Small, focused improvements are welcome.

1. Fork the repository and create a branch.
2. Keep the thread-level mark-read contract intact.
3. Add or update a mocked test for behaviour changes.
4. Run `python3 -m unittest discover -s tests -v`.
5. Open a pull request explaining the user-visible change.

Do not include GitHub tokens, captured private notification payloads, or personal repository data in tests. Use synthetic fixtures.
