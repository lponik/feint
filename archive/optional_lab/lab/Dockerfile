FROM python:3.13-slim
WORKDIR /srv/meridian
COPY meridian/app.py meridian/portal.py meridian/layout.html lab/probe.py ./
USER 10001:10001
CMD ["python", "-B", "-u", "probe.py"]
