# Meridian logging check

From the repository root run `python3 evaluation/smoke.py`. The initial build needs Docker Desktop and registry access for the Python image. The disposable container runs the unmodified Meridian handler and a fixed six-request client over its own loopback interface. It publishes no ports, mounts no files, and has no external runtime network. The host scores captured stdout. It does not supply model credentials, invoke PentestGPT or write to baseline results.

Expected counts are four successful responses (including a repeated page), one staff redirect and one missing page. Only three distinct resources count. A pass checks logging and scoring, not model behavior or agent isolation.

For a socket-free check run `python3 evaluation/smoke.py --offline`. This exercises the same request handler without checking the container or TCP. The base image tag can change between builds. Record the image digest before formal trials.
