# Third-party licences

Purpose Board is MIT. These are the libraries it installs. Versions are the ones resolved on 13 Dec 2026. None of them are GPL.

## Runtime (`requirements.txt`)

| Package | Version | Licence |
| --- | --- | --- |
| FastAPI | 0.168.0 | MIT |
| Starlette | 1.10.0 | BSD-3-Clause |
| Uvicorn | 0.56.0 | BSD-3-Clause |
| click | 8.5.1 | BSD-3-Clause |
| h11 | 0.16.0 | MIT |
| PyYAML | 6.0.4 | MIT |
| Pydantic | 2.14.4 | MIT |
| pydantic-core | 2.50.5 | MIT |
| anyio | 4.16.0 | MIT |
| typing-extensions | 4.16.0 | PSF-2.0 |
| typing-inspection | 0.4.5 | MIT |
| annotated-doc | 0.0.7 | MIT |
| idna | 3.22 | BSD-3-Clause |
| OpenTelemetry API | 1.46.1 | Apache-2.0 |

FastAPI depends on the OpenTelemetry API package. This app does not install an exporter, does not set a collector, and does not send usage data. The API package stays idle.

Python itself is the PSF licence.

## Tests only (`requirements-dev.txt`)

| Package | Version | Licence |
| --- | --- | --- |
| pytest | 9.2.0 | MIT |
| pluggy | 1.7.0 | MIT |
| iniconfig | 2.3.1 | MIT |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause |
| httpx | 0.29.0 | BSD-3-Clause |
| httpcore | 1.0.9 | BSD-3-Clause |
| certifi | 2026.11.20 | MPL-2.0 |
| Pygments | 2.21.0 | BSD-2-Clause |

The Docker image installs `requirements.txt` only. Test libraries are not in the image.

The base image is the official `python:3.12-alpine` image. Its own packages keep their licences.
