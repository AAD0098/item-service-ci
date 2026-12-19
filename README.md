# ds-project-5

DS Project 5 - Public repository with tracked engineering issues.

## CI and Integration Tests

GitHub Actions (`.github/workflows/ci.yml`) runs syntax checks and the test suite on every push and pull request.

## Run Tests Locally

```bash
python -m compileall -q .
python -m unittest -v
```
