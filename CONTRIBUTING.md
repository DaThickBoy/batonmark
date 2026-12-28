# Contributing

Bug reports, questions and small fixes are welcome. For a larger change, open an issue first so we can agree on the direction. Please follow the [code of conduct](CODE_OF_CONDUCT.md).

To set up a checkout and run the tests, use Python 3.11 or later in a fresh virtual environment:

```sh
python -m pip install -e ".[test]"
python -m pytest
```

Keep contributions suitable for public release. Do not include private data, credentials, personal paths or third-party material without the necessary rights. The core targets Python 3.11 and later and has no runtime dependencies outside the standard library.

Sign off each commit using `git commit -s`. The sign-off indicates agreement with the Developer Certificate of Origin at [developercertificate.org](https://developercertificate.org/). Include meaningful tests and explain evidence contract changes. Security-sensitive changes and evidence contract changes require independent review before acceptance.

Public repositories, releases and publication require explicit project owner approval. Do not treat a review verdict in a receipt as authorization to publish.
