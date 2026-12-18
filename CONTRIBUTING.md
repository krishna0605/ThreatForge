# Contributing

Thank you for helping. Open an issue first if you plan a larger change, so we can agree on the direction.

1. Start the project with the steps in the [README](README.md#run-it-on-your-computer).
2. Make your change and add a test for it.
3. Run the tests of the part you changed.
4. Open a pull request and say what changes for the people who use ThreatForge.

## Tests

| Part | Command |
|---|---|
| Backend | `cd backend && python -m pytest` |
| Analysis service | `cd hf-ml-service && python -m pytest` |
| Website | `cd frontend && npm run lint && npm test` |
| Whole pages in real browsers | `cd frontend && npm run build && npm run test:browser` |
| Everything together | `python local/start.py check` |

## Security

Never add real malware, keys or personal data to the repository. If you find a security problem, please do not open a public issue. Write to me through [creative-engineer.dev](https://creative-engineer.dev/) instead.
